package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.eval.EvalParams;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.InvalidFenException;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.IterationInfo;
import coeusyk.game.chess.core.search.QuietHistory;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.SearchSwitches;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TimeManager;
import coeusyk.game.chess.core.book.OpeningBook;
import coeusyk.game.chess.core.search.TranspositionTable;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;
import coeusyk.game.chess.uci.syzygy.OnlineSyzygyProber;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class UciApplication {
    private static final Logger LOG = LoggerFactory.getLogger(UciApplication.class);
    private static final boolean SMP_DIAGNOSTICS = Boolean.getBoolean("vex.smp.diagnostics");
    private static final boolean TIME_DIAGNOSTICS = Boolean.getBoolean("vex.time.diagnostics");
    private static final String ENGINE_NAME = "Vex";
    private static final String ENGINE_AUTHOR = "coeusyk";
    private static final int MATE_SCORE = 100_000;
    private static final int MAX_PLY = 128;
    private static final int MAX_SEARCH_DEPTH = 127;

    Board board = new Board();
    /** The position command with moves that {@link #board} is the exact result of, or null. */
    private String playedCommand;
    private int multiPV = 1;
    private int pawnHashSizeMb = 1;
    // NNUE with the bundled Empyrean I is the default, with and without the vector module. The network is
    // resolved at the first isready or go (resolveNnueNetworkForSearch), since EvalType and EvalFile may
    // not be set yet before that. NNUE never falls back to Classical, as the default too: a named EvalFile that
    // fails to load, or a missing or changed bundled network (empty EvalFile), ends the
    // engine with status 2 and a reason.
    // Volatile because the search worker resolves the network after the command thread has applied later options.
    private volatile String evalType = "NNUE";
    private volatile String evalFile = "";
    // PR C-3 (issue #187): gates the sampled rebuild assertion inside NnueEvaluator's
    // onMake (zero overhead when false) and the nnue features/acc/verify UCI commands.
    private boolean nnueDebug = false;
    // Accepted so existing launchers keep working. NNUE always fails closed: an engine that cannot use
    // the network it needs (named or bundled) ends the process
    // (status 2) instead of falling back to Classical, whatever this says. The only thing it still adds is
    // the same exit for an unknown EvalType value. The engine only covers what it is told: an option that
    // arrives under a misspelled name is ignored under the UCI rules and leaves the default selected.
    private volatile boolean strictNnue = false;
    // The raw value of the last EvalType setoption that was neither Classical nor NNUE (null once a
    // valid value has been set). Only strict mode acts on it.
    private volatile String rejectedEvalType;
    // Cache of the last successfully loaded network, keyed by evalFile's value at
    // load time, so a network isn't re-read from disk on every go.
    private NnueNetwork nnueNetwork;
    private String loadedNnueFilePath;
    private int threads = 1;
    private long moveOverheadMs = 30;
    // The local tables of SyzygyPath, shared by every searching thread; null when there are none.
    private SyzygyTables syzygyTables;
    private boolean syzygyOnline = false;
    private OnlineSyzygyProber onlineSyzygyProber;
    private int syzygyProbeDepth = 1;
    private boolean syzygy50MoveRule = true;

    // Opening book
    private OpeningBook openingBook = new OpeningBook(50);
    private boolean ownBook = false;
    private String bookFile = "Performance.bin";
    private int bookDepth = 20;
    private int bookVariance = 50;
    private int contempt = 0;

    // Shared transposition table — a single instance sized by Hash setoption,
    // cleared on ucinewgame, and injected into every Searcher (main + helpers).
    private final TranspositionTable sharedTT = new TranspositionTable(64, SMP_DIAGNOSTICS);

    // Quiet history lives for a game: one table for the main searcher and one per Lazy SMP helper slot, handed to
    // each new Searcher and cleared with the transposition table. A table is only ever touched by the thread that
    // searches with it, and handleGo joins the previous worker and its helpers before a new go starts, so a
    // table is never used by two searches at once.
    private final QuietHistory mainQuietHistory = new QuietHistory();
    private final java.util.List<QuietHistory> helperQuietHistories = new java.util.ArrayList<>();
    private final AtomicLong searchSequence = new AtomicLong();

    // Number of physical (logical) processors available to this JVM.
    // Helpers are only spawned when there is at least one spare core beyond what
    // the main search thread needs (i.e. availableCores > 1).  On single-core
    // machines or heavily loaded environments this avoids halving the main
    // search's NPS due to CPU time-sharing.
    private static final int AVAILABLE_CORES = Runtime.getRuntime().availableProcessors();

    // Cached thread pool for Lazy SMP helper threads.
    // Helpers run one step below normal priority (NORM_PRIORITY - 1 = 4) so that
    // when they compete with the main search thread on the same core the main thread
    // wins, while still getting near-full throughput on idle/spare cores.
    // MIN_PRIORITY (1) mapped to THREAD_PRIORITY_IDLE on Windows and effectively
    // starved helpers of CPU time, negating the SMP benefit.
    private final ExecutorService smpExecutor = Executors.newCachedThreadPool(r -> {
        Thread t = new Thread(r, "smp-helper");
        t.setDaemon(true);
        t.setPriority(Thread.NORM_PRIORITY - 1);
        return t;
    });

    private final AtomicBoolean stopRequested = new AtomicBoolean(false);
    private volatile Move latestIterativeBestMove;
    private volatile Thread searchThread;

    /**
     * Everything the command thread and the search worker share for one {@code go}. It is built on the command
     * thread and published before the worker starts, so a {@code stop} or {@code ponderhit} that follows the
     * {@code go} immediately always finds it. A search worker is the only thing that prints its own
     * {@code bestmove}, and {@link #bestmoveEmitted} keeps that to one line. Forced-move and terminal answers have no
     * worker: {@code handleGo} prints them synchronously, once.
     */
    private static final class GoSession {
        /** {@code go infinite} and {@code go ponder}: no bestmove until {@code stop} or {@code ponderhit}. */
        final boolean hold;
        final boolean ponder;
        /** Null for depth and infinite searches. For ponder it starts in ponder mode. */
        final TimeManager timeManager;
        final int maxDepth;
        /** Node cap across main + helper threads, or <= 0 when unbounded. */
        final long maxNodes;
        /** {@code go mate N}: N, or 0 when there is no mate limit. */
        final int mateMoves;
        /**
         * {@code go mate N} with no other limit: the search ends by itself only when the mate is proven. Without a
         * proof the bestmove is held until {@code stop}, like {@code go infinite}.
         */
        final boolean holdUnlessMateProven;
        volatile boolean ponderHit;
        final AtomicBoolean bestmoveEmitted = new AtomicBoolean(false);

        GoSession(boolean hold, boolean ponder, TimeManager timeManager,
                  int maxDepth, long maxNodes, int mateMoves, boolean holdUnlessMateProven) {
            this.hold = hold;
            this.ponder = ponder;
            this.timeManager = timeManager;
            this.maxDepth = maxDepth;
            this.maxNodes = maxNodes;
            this.mateMoves = mateMoves;
            this.holdUnlessMateProven = holdUnlessMateProven;
        }
    }

    private volatile GoSession session;
    /**
     * Identity of the evaluator the shared transposition table currently holds scores for: "Classical" or
     * "NNUE:" plus the file path and the network's UUID, or null before the first search, when the table is empty.
     * Written only by a search worker, before it starts any helper and
     * after the previous worker has been joined, so no extra synchronization is needed (issue #259).
     */
    private String tableEvaluatorIdentity;
    /** Wakes a worker that is holding its bestmove back. Always set the flag first, then notify under this lock. */
    private final Object holdMonitor = new Object();

    private static final int DEFAULT_BENCH_DEPTH = BenchRunner.DEFAULT_DEPTH;
    private static final int WARM_UP_DEPTH = 4;

    /**
     * Test seam (issue #268): keeps a finished search worker alive this long after it has printed its bestmove and
     * drained its helpers, to simulate a worker that is slow to stop. Zero, and never set, in normal use.
     */
    private static final long TEST_DRAIN_DELAY_MS = Long.getLong("vex.test.drainDelayMs", 0L);

    /** Reports a startup configuration error on stderr and exits with status 2 (the engine never starts). */
    private static void failStartup(String message) {
        System.err.println("error: " + message);
        System.exit(2);
    }

    public static void main(String[] args) throws IOException {
        // The node accounting counters are compiled in or out by a static final of Board, read when that class is first
        // used, so the property has to be set before anything below touches the board or the search.
        if (java.util.Arrays.asList(args).contains("--bench-node-accounting")) {
            System.setProperty("vex.nodeAccounting", "true");
        }
        // Heap cap sanity check — must run before any large allocation.
        // Written to stderr with "info string" prefix so GUI logs see it without
        // breaking the UCI protocol (UCI parsers ignore unrecognised info tokens
        // and never read stderr).
        long maxHeapBytes = Runtime.getRuntime().maxMemory();
        final long WARN_THRESHOLD = 256L * 1024L * 1024L; // 256 MB
        if (maxHeapBytes < WARN_THRESHOLD) {
            long maxHeapMb = maxHeapBytes / (1024L * 1024L);
            System.err.println("info string WARNING: JVM heap cap is only " + maxHeapMb
                    + "mb. Recommend -Xmx512m or higher."
                    + " GC pauses may degrade search under multi-threading.");
        }

        // Fail closed on the search switches (-Dvex.off, -Dvex.rfp, ...) before anything else, so an unknown key or a
        // mistyped vex.* property stops the engine instead of playing as the production search.
        try {
            SearchSwitches.current();
        } catch (IllegalArgumentException e) {
            failStartup(e.getMessage());
        }

        // Apply eval-parameter overrides before any Evaluator is constructed so that
        // Evaluator.DEFAULT_CONFIG picks up the new TEMPO value at class-init time.
        // Fail closed: a missing path, a missing file, an unknown or malformed key or an out-of-range
        // value stops the engine with a message that names the problem, so a tuning run can never
        // play as the baseline by accident.
        boolean evaluationOverrides = false;
        for (int i = 0; i < args.length; i++) {
            if ("--param-overrides".equals(args[i])) {
                if (i + 1 >= args.length) {
                    failStartup("--param-overrides needs a file path");
                }
                java.nio.file.Path p = java.nio.file.Paths.get(args[i + 1]);
                if (!java.nio.file.Files.isRegularFile(p)) {
                    failStartup("--param-overrides file not found: " + args[i + 1]);
                }
                try {
                    java.util.Map<String, Integer> applied = EvalParams.loadOverrides(p);
                    java.util.Map<String, Integer> searchOff = EvalParams.searchValuesOffProduction();
                    // A moved constant of a feature that is switched off would be flat: refuse it like a bad key.
                    SearchSwitches.current().requireLiveParameters(searchOff);
                    System.err.println("info string param-overrides applied: " + applied);
                    if (!searchOff.isEmpty()) {
                        System.err.println("info string search parameters off production: " + searchOff);
                    }
                    if (applied.containsKey("CONTEMPT_VALUE")) {
                        System.err.println("info string WARNING: CONTEMPT_VALUE has no effect under UCI,"
                                + " use the Contempt option");
                    }
                    evaluationOverrides = EvalParams.hasEvaluationKey(applied.keySet());
                } catch (IllegalArgumentException e) {
                    failStartup(e.getMessage());
                }
                break;
            }
        }
        UciApplication app = new UciApplication();
        // --bench and --bench-raw measure Classical unless --eval-type says otherwise, whatever the default evaluator
        // of a session is: the recorded benchmark series are Classical's. The first line of the output names the evaluator.
        List<String> argList = List.of(args);
        if (argList.contains("--bench") || argList.contains("--bench-raw")) {
            app.evalType = "Classical";
        }
        // Issue #206: evaluator selection in the benchmark path. Only meaningful
        // combined with --bench; setting these on a normal UCI-session launch is
        // harmless (the same fields setoption already assigns during a session).
        for (int i = 0; i < args.length - 1; i++) {
            if ("--eval-type".equals(args[i])) {
                // Read as setoption reads it, so "nnue" is an NNUE request and an unknown name is reported.
                app.handleSetOption("setoption name EvalType value " + args[i + 1]);
            }
            if ("--eval-file".equals(args[i])) {
                app.evalFile = evalFileValue(args[i + 1]);
            }
        }
        if (evaluationOverrides && !"Classical".equalsIgnoreCase(app.evalType)) {
            System.err.println("info string WARNING: evaluation parameters belong to Classical, which is"
                    + " not the default evaluator: set EvalType to Classical");
        }
        boolean reportSearchTiming = java.util.Arrays.asList(args).contains("--bench-timing");
        // Diagnostic only: adds a node accounting summary after the bench output, which is otherwise unchanged.
        boolean reportNodeAccounting = java.util.Arrays.asList(args).contains("--bench-node-accounting");
        for (int i = 0; i < args.length; i++) {
            // --bench-raw: same 31-position suite/protocol as --bench, with the
            // per-node eval-timing instrumentation disabled (Phase 16 P16-2: a
            // production-like NPS number, distinct from --bench's always-on
            // attribution numbers). --bench itself is unchanged for compatibility
            // with existing scripts/docs that already report its instrumented number.
            if ("--bench-raw".equals(args[i])) {
                int depth = DEFAULT_BENCH_DEPTH;
                if (i + 1 < args.length) {
                    try {
                        depth = Integer.parseInt(args[i + 1]);
                        depth = Math.max(1, Math.min(MAX_SEARCH_DEPTH, depth));
                    } catch (NumberFormatException ignored) {
                    }
                }
                app.runBench(depth, false, reportSearchTiming, reportNodeAccounting);
                return;
            }
            if ("--bench".equals(args[i])) {
                int depth = DEFAULT_BENCH_DEPTH;
                if (i + 1 < args.length) {
                    try {
                        depth = Integer.parseInt(args[i + 1]);
                        depth = Math.max(1, Math.min(MAX_SEARCH_DEPTH, depth));
                    } catch (NumberFormatException ignored) {
                    }
                }
                app.runBench(depth, true, reportSearchTiming, reportNodeAccounting);
                return;
            }
        }
        try {
            app.run();
        } finally {
            app.openingBook.close();
        }
    }

    private void run() throws IOException {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));

        String line;
        while ((line = in.readLine()) != null) {
            // The request clock starts here, before any parsing or search setup, so a go is charged for all of it.
            long receivedNanos = System.nanoTime();
            line = line.trim();
            if (line.isEmpty()) {
                continue;
            }

            if ("uci".equals(line)) {
                System.out.println("id name " + ENGINE_NAME);
                System.out.println("id author " + ENGINE_AUTHOR);
                System.out.println("option name Hash type spin default 64 min 1 max 65536");
                System.out.println("option name PawnHashSize type spin default 1 min 1 max 256");
                System.out.println("option name MultiPV type spin default 1 min 1 max 500");
                System.out.println("option name MoveOverhead type spin default 30 min 0 max 5000");
                System.out.println("option name Threads type spin default 1 min 1 max 512");
                System.out.println("option name SyzygyPath type string default <empty>");
                System.out.println("option name SyzygyOnline type check default false");
                System.out.println("option name SyzygyProbeDepth type spin default 1 min 0 max 100");
                System.out.println("option name Syzygy50MoveRule type check default true");
                System.out.println("option name Ponder type check default false");
                System.out.println("option name OwnBook type check default false");
                System.out.println("option name BookFile type string default Performance.bin");
                System.out.println("option name BookDepth type spin default 20 min 0 max 50");
                System.out.println("option name BookVariance type spin default 50 min 0 max 100");
                System.out.println("option name Contempt type spin default 0 min 0 max 200");
                System.out.println("option name EvalType type combo default NNUE var Classical var NNUE");
                System.out.println("option name EvalFile type string default <empty>");
                System.out.println("option name NnueDebug type check default false");
                System.out.println("option name StrictNnue type check default false");
                printSearchSwitchesEcho();
                System.out.println("uciok");
            } else if ("isready".equals(line)) {
                enforceNnueRequest();
                warmUp();
                System.out.println("readyok");
            } else if ("ucinewgame".equals(line)) {
                drainSearch();
                board = new Board();
                playedCommand = null;
                // Full TT clear (not just age-bump) ensures no stale entries from
                // the previous game are visible to the next game's search.
                sharedTT.clear();
                // Quiet history is per game, so it is cleared here. Killers and correction history still start
                // empty because a new Searcher is constructed per go.
                clearQuietHistories();
                openingBook.close();
                session = null;
            } else if (line.startsWith("position")) {
                handlePosition(line);
            } else if (line.startsWith("setoption")) {
                handleSetOption(line);
            } else if (line.startsWith("go")) {
                enforceNnueRequest();
                handleGo(line, receivedNanos);
            } else if (line.startsWith("bench")) {
                enforceNnueRequest();
                String[] benchParts = line.split("\\s+");
                int benchDepth = DEFAULT_BENCH_DEPTH;
                if (benchParts.length > 1) {
                    try {
                        benchDepth = Integer.parseInt(benchParts[1]);
                        benchDepth = Math.max(1, Math.min(MAX_SEARCH_DEPTH, benchDepth));
                    } catch (NumberFormatException ignored) {
                    }
                }
                runBench(benchDepth, true);
            } else if ("stop".equals(line)) {
                // The running search prints its own bestmove. A stop with nothing running prints nothing.
                requestStop();
            } else if ("ponderhit".equals(line)) {
                handlePonderHit(receivedNanos);
            } else if ("quit".equals(line)) {
                break;
            } else if ("eval".equals(line)) {
                enforceNnueRequest();
                handleEval();
            } else if (line.startsWith("nnue ")) {
                enforceNnueRequest();
                handleNnueDebug(line);
            }

            System.out.flush();
        }
        // quit or end of input: ask the worker to stop and give it up to 2 s to print its bestmove and drain its
        // helpers. Then the process exits regardless: the worker and the helpers are daemon threads, so none of
        // them can outlive it, and a worker that is still busy is simply abandoned with the JVM.
        requestStop();
        stopAndJoinSearch();
        closeOnlineSyzygyProber();
        System.out.flush();
    }

    /** Opens the tables of SyzygyPath, or closes them for an empty value. */
    private void openSyzygyTables(String path) {
        boolean none = path.isEmpty() || "<empty>".equals(path);
        if (none && syzygyTables == null) {
            return;
        }
        // A running search reads the tables. The root entry of a ranked search in the shared table knows only the moves
        // that were left.
        drainSearch();
        sharedTT.clear();
        syzygyTables = null;
        if (none) {
            return;
        }
        SyzygyTables tables = SyzygyTables.open(path);
        if (tables.maxPieces() == 0) {
            System.out.println("info string no Syzygy tables found");
            return;
        }
        syzygyTables = tables;
        System.out.println("info string Syzygy tables found: " + tables.wdlFiles() + " WDL, " + tables.dtzFiles()
                + " DTZ, up to " + tables.maxPieces() + " pieces");
    }

    /** Local tables win over the online ones. Every searching thread gets a prober of its own over the same tables. */
    private void useLocalSyzygyTables(Searcher searcher) {
        searcher.setSyzygyProber(new LocalSyzygyProber(syzygyTables, syzygy50MoveRule));
        searcher.setSyzygyProbeDepth(syzygyProbeDepth);
        searcher.setSyzygy50MoveRule(syzygy50MoveRule);
    }

    // One prober per session keeps its position cache and HTTP client across `go` commands. The
    // 50-move flag is fixed at construction, so a change of that option builds a fresh one.
    private OnlineSyzygyProber onlineSyzygyProber() {
        if (onlineSyzygyProber != null && onlineSyzygyProber.respects50MoveRule() != syzygy50MoveRule) {
            closeOnlineSyzygyProber();
        }
        if (onlineSyzygyProber == null) {
            onlineSyzygyProber = new OnlineSyzygyProber(syzygy50MoveRule);
        }
        return onlineSyzygyProber;
    }

    private void closeOnlineSyzygyProber() {
        if (onlineSyzygyProber != null) {
            onlineSyzygyProber.close();
            onlineSyzygyProber = null;
        }
    }

    /**
     * PR C-3 (issue #187): {@code nnue features}/{@code nnue acc}/{@code nnue
     * verify} — gated behind {@code NnueDebug}, root-position-only (no persistent
     * live-search reference exists once {@code go} returns; see class-level note on
     * {@link #resolveNnueNetworkForSearch}). Builds a throwaway {@link NnueEvaluator}
     * over the current {@link #board}, matching {@link #handleEval}'s pattern —
     * never touches the live search's own evaluator instance.
     */
    private void handleNnueDebug(String line) {
        if (!nnueDebug) {
            System.out.println("info string nnue debug commands require NnueDebug=true");
            return;
        }
        if (!"NNUE".equals(evalType)) {
            System.out.println("info string nnue debug commands require EvalType=NNUE");
            return;
        }
        NnueEvaluator nnueEvaluator = buildRootNnueEvaluator();

        String subcommand = line.substring("nnue ".length()).trim();
        if ("features".equals(subcommand)) {
            printBreakdown(nnueEvaluator.dumpActiveFeatures(board));
        } else if ("acc".equals(subcommand)) {
            printBreakdown(nnueEvaluator.dumpAccumulators());
        } else if ("verify".equals(subcommand)) {
            printBreakdown(formatVerifyResult(nnueEvaluator.verifyAgainstRebuild(board)));
        } else {
            System.out.println("info string Unknown nnue subcommand '" + subcommand
                    + "' — expected features, acc, or verify.");
        }
    }

    /**
     * {@link NnueEvaluator.RebuildDiff}'s default record {@code toString()} prints
     * raw {@code perspectiveColor} ints ({@link Piece#White}=8, {@link
     * Piece#Black}=16) — opaque over a UCI console. Formats it the way {@link
     * NnueEvaluator#dumpAccumulators} already labels perspectives (white=/black=).
     */
    static String formatVerifyResult(NnueEvaluator.RebuildDiff diff) {
        if (diff.matches()) {
            return "verify: OK (incremental matches from-scratch rebuild)";
        }
        String perspective = diff.perspectiveColor() == Piece.White ? "white" : "black";
        return "verify: MISMATCH perspective=" + perspective
                + " index=" + diff.firstDivergingIndex()
                + " delta=" + diff.delta();
    }

    private void handleEval() {
        if ("NNUE".equals(evalType)) {
            printBreakdown(buildRootNnueEvaluator().explainEval(board));
            return;
        }
        coeusyk.game.chess.core.eval.Evaluator ev = new coeusyk.game.chess.core.eval.Evaluator();
        printBreakdown(ev.explainEval(board));
    }

    /**
     * Shared by both search-thread construction sites in {@code handleGo}: builds
     * the live search's own {@link NnueEvaluator}, configured with the current
     * {@link #nnueDebug} flag, so every future construction site stays in sync
     * with that flag by construction rather than by convention.
     */
    private NnueEvaluator newSearchNnueEvaluator(NnueNetwork network) {
        return new NnueEvaluator(network, nnueDebug);
    }

    /**
     * Shared by {@link #handleEval} and {@link #handleNnueDebug}: a throwaway,
     * non-debug-mode {@link NnueEvaluator} reset over the current root {@link
     * #board} — never the live search's own evaluator instance. Callers check that
     * {@code EvalType} is NNUE first; a network that cannot be used ends the process.
     */
    private NnueEvaluator buildRootNnueEvaluator() {
        NnueEvaluator nnueEvaluator = new NnueEvaluator(resolveNnueNetworkForSearch());
        nnueEvaluator.reset(board);
        return nnueEvaluator;
    }

    private static void printBreakdown(String breakdown) {
        for (String line : breakdown.split("\n")) {
            System.out.println("info string " + line);
        }
    }

    void handlePosition(String command) {
        String[] parts = command.split("\\s+");
        if (parts.length < 2) {
            return;
        }
        // The worker probes the opening book, which the reopen guard below can touch.
        drainSearch();

        int index = 1;
        String played = playedCommand;
        playedCommand = null;
        if (played != null && command.startsWith(played)
                && (command.length() == played.length() || command.charAt(played.length()) == ' ')) {
            // A GUI sends the whole game before every move. Only what is new is played: late in a long game the replay
            // took longer than the search (#601).
            parts = ("moves" + command.substring(played.length())).split("\\s+");
            index = 0;
        } else if ("startpos".equals(parts[index])) {
            board = new Board();
            index++;
        } else if ("fen".equals(parts[index])) {
            if (parts.length < index + 7) {
                refusePosition("a FEN needs six fields");
                return;
            }
            String fen = String.join(" ",
                    parts[index + 1],
                    parts[index + 2],
                    parts[index + 3],
                    parts[index + 4],
                    parts[index + 5],
                    parts[index + 6]);
            Board parsed;
            try {
                parsed = new Board(fen);
            } catch (InvalidFenException | IllegalStateException e) {
                // IllegalStateException: an en passant square is set and the side to move has no king.
                refusePosition(e.getMessage());
                return;
            }
            // Board takes positions that cannot be searched. A missing king, a king that can be taken, a pawn on
            // the last rank or a misplaced en passant square ends the process at a later move or go.
            if (!Board.isLegalFen(fen)) {
                refusePosition("illegal position (kings, back-rank pawns, check or en passant square)");
                return;
            }
            board = parsed;
            index += 7;
        } else {
            return;
        }

        if (index < parts.length && "moves".equals(parts[index])) {
            index++;
            for (; index < parts.length; index++) {
                Move move = findLegalMoveByUci(parts[index]);
                if (move == null) {
                    return;
                }
                board.makeMove(move);
            }
            playedCommand = command;
        }

        // Reopen book on the UCI main thread so the book is guaranteed open
        // before the next "go" arrives. This fixes the data race where ucinewgame
        // closed the book and the lazy reopen in runSearch() ran on the search thread
        // concurrently with setoption writes from the UCI thread.
        if (ownBook && !openingBook.isOpen()) {
            openNewBook();
        }
    }

    /** A refused position command changes nothing: the next go searches the position that was there before. */
    private static void refusePosition(String reason) {
        System.out.println("info string position refused: " + reason.replaceAll("\\R", " "));
    }

    private void handleSetOption(String command) {
        String[] tokens = command.split("\\s+");
        if (tokens.length == 0) {
            return;
        }

        int nameIndex = -1;
        int valueIndex = -1;
        for (int i = 0; i < tokens.length; i++) {
            String t = tokens[i];
            if (t.equalsIgnoreCase("name") && nameIndex < 0) {
                nameIndex = i;
            } else if (t.equalsIgnoreCase("value") && valueIndex < 0) {
                valueIndex = i;
            }
        }

        if (nameIndex < 0 || nameIndex + 1 >= tokens.length) {
            return;
        }

        int nameEnd = (valueIndex > nameIndex) ? valueIndex : tokens.length;
        StringBuilder nameBuilder = new StringBuilder();
        for (int i = nameIndex + 1; i < nameEnd; i++) {
            if (nameBuilder.length() > 0) {
                nameBuilder.append(' ');
            }
            nameBuilder.append(tokens[i]);
        }
        String optionName = nameBuilder.toString().trim();
        if (optionName.isEmpty()) {
            return;
        }
        String optionNameLower = optionName.toLowerCase();

        String valuePart = null;
        if (valueIndex >= 0 && valueIndex + 1 < tokens.length) {
            StringBuilder valueBuilder = new StringBuilder();
            for (int i = valueIndex + 1; i < tokens.length; i++) {
                if (valueBuilder.length() > 0) {
                    valueBuilder.append(' ');
                }
                valueBuilder.append(tokens[i]);
            }
            valuePart = valueBuilder.toString();
        }
        if (valuePart == null && valueIndex >= 0
                && ("evalfile".equals(optionNameLower) || "syzygypath".equals(optionNameLower))) {
            valuePart = ""; // a GUI clears these with a bare "value", as with <empty>
        }
        if (valuePart == null) {
            return;
        }

        if ("hash".equals(optionNameLower)) {
            try {
                int value = Integer.parseInt(valuePart);
                int newHashSizeMb = Math.max(1, Math.min(65536, value));
                drainSearch();
                sharedTT.resize(newHashSizeMb);
            } catch (NumberFormatException ignored) {
            }
        } else if ("multipv".equals(optionNameLower)) {
            try {
                int value = Integer.parseInt(valuePart);
                multiPV = Math.max(1, Math.min(500, value));
            } catch (NumberFormatException ignored) {
            }
        } else if ("moveoverhead".equals(optionNameLower)) {
            try {
                long value = Long.parseLong(valuePart);
                moveOverheadMs = Math.max(0, Math.min(5000, value));
            } catch (NumberFormatException ignored) {
            }
        } else if ("syzygypath".equals(optionNameLower)) {
            openSyzygyTables(valuePart.trim());
        } else if ("syzygyonline".equals(optionNameLower)) {
            syzygyOnline = "true".equalsIgnoreCase(valuePart);
            // The worker uses the prober, so wait for it, as Hash does.
            drainSearch();
            if (syzygyOnline) {
                // Building the first HTTP client of the process takes about 0.1 s, which must not come out of a move.
                onlineSyzygyProber();
            } else {
                closeOnlineSyzygyProber();
            }
        } else if ("syzygyprobedepth".equals(optionNameLower)) {
            try {
                int value = Integer.parseInt(valuePart);
                syzygyProbeDepth = Math.max(0, Math.min(100, value));
            } catch (NumberFormatException ignored) {
            }
        } else if ("syzygy50moverule".equals(optionNameLower)) {
            boolean respect = "true".equalsIgnoreCase(valuePart);
            if (respect != syzygy50MoveRule && syzygyTables != null) {
                // The root entry of a ranked search in the shared table knows only the moves left under the old rule.
                drainSearch();
                sharedTT.clear();
            }
            syzygy50MoveRule = respect;
        } else if ("threads".equals(optionNameLower)) {
            try {
                int value = Integer.parseInt(valuePart);
                threads = Math.max(1, Math.min(512, value));
            } catch (NumberFormatException ignored) {
            }
        } else if ("pawnhashsize".equals(optionNameLower)) {
            try {
                int value = Integer.parseInt(valuePart);
                pawnHashSizeMb = Math.max(1, Math.min(256, value));
            } catch (NumberFormatException ignored) {
            }
        } else if ("ponder".equals(optionNameLower)) {
            // acknowledged; ponder state is managed per-go via "go ponder"
        } else if ("ownbook".equals(optionNameLower)) {
            ownBook = "true".equalsIgnoreCase(valuePart);
        } else if ("bookfile".equals(optionNameLower)) {
            String trimmed = valuePart.trim();
            if (trimmed.contains("..") || trimmed.contains("\0") || trimmed.length() > 512) {
                LOG.warn("setoption BookFile rejected: invalid path '{}'",
                        trimmed.replaceAll("[\r\n\t]", "_"));
                return;
            }
            drainSearch();
            bookFile = trimmed;
            openNewBook();
        } else if ("bookdepth".equals(optionNameLower)) {
            try {
                bookDepth = Math.max(0, Math.min(50, Integer.parseInt(valuePart)));
            } catch (NumberFormatException ignored) {
            }
        } else if ("bookvariance".equals(optionNameLower)) {
            try {
                int newVariance = Math.max(0, Math.min(100, Integer.parseInt(valuePart)));
                drainSearch();
                bookVariance = newVariance;
                OpeningBook previous = openingBook;
                openingBook = new OpeningBook(bookVariance);
                previous.close();
                openNewBook();
            } catch (NumberFormatException ignored) {
            }
        } else if ("contempt".equals(optionNameLower)) {
            try {
                contempt = Math.max(0, Math.min(200, Integer.parseInt(valuePart)));
            } catch (NumberFormatException ignored) {
            }
        } else if ("evaltype".equals(optionNameLower)) {
            String trimmed = valuePart.trim();
            if ("classical".equalsIgnoreCase(trimmed)) {
                evalType = "Classical";
                rejectedEvalType = null;
            } else if ("nnue".equalsIgnoreCase(trimmed)) {
                // Whether this actually resolves to NNUE (valid EvalFile, loads OK) is
                // decided lazily at go-time — EvalFile may not be set yet.
                evalType = "NNUE";
                rejectedEvalType = null;
            } else {
                rejectedEvalType = trimmed;
                System.out.println("info string Unknown EvalType value '" + trimmed
                        + "' — expected Classical or NNUE. Keeping " + evalType + ".");
            }
        } else if ("evalfile".equals(optionNameLower)) {
            evalFile = evalFileValue(valuePart);
        } else if ("nnuedebug".equals(optionNameLower)) {
            nnueDebug = "true".equalsIgnoreCase(valuePart);
        } else if ("strictnnue".equals(optionNameLower)) {
            strictNnue = "true".equalsIgnoreCase(valuePart.trim());
        }
        // Unknown options are silently ignored per UCI spec.
    }

    /**
     * Resolves which {@link NnueNetwork} (if any) this search should use, called once
     * per {@code go} before the main searcher and any Lazy SMP helpers are
     * constructed — not once per thread, so the network is loaded and its info
     * strings are printed exactly once, not once per helper. Returns {@code null}
     * only when {@code EvalType} isn't {@code NNUE}. An NNUE request never falls back
     * to Classical: if the network named in {@code EvalFile}, or the bundled network
     * when it is empty, cannot be used, the engine exits with status 2.
     */
    private NnueNetwork resolveNnueNetworkForSearch() {
        if (!"NNUE".equals(evalType)) {
            return null;
        }
        if (nnueNetwork != null && evalFile.equals(loadedNnueFilePath)) {
            return nnueNetwork;
        }
        try {
            return loadAndCacheNetwork();
        } catch (Exception e) {
            nnueNetwork = null;
            loadedNnueFilePath = null;
            failNnue(unavailableReason(e));
            return null; // not reached: failNnue ends the process
        }
    }

    /**
     * Loads the network the options ask for, caches it, and prints its stored name and the SHA-256 of its file.
     * An empty {@code EvalFile} means the network bundled in the jar, checked against its expected SHA-256.
     */
    private NnueNetwork loadAndCacheNetwork() throws IOException {
        NnueNetwork loaded;
        String sha;
        if (evalFile.isEmpty()) {
            loaded = BundledNetwork.load();
            sha = BundledNetwork.SHA256 + " (bundled)";
        } else {
            // One read, so the network and the printed checksum come from the same bytes.
            byte[] bytes = Files.readAllBytes(Path.of(evalFile));
            loaded = NnueNetwork.load(bytes);
            sha = BundledNetwork.sha256(bytes);
        }
        nnueNetwork = loaded;
        loadedNnueFilePath = evalFile;
        System.out.println("info string NNUE network loaded: " + loaded.networkUuid());
        System.out.println("info string NNUE network sha256 " + sha);
        if (ModuleLayer.boot().findModule("jdk.incubator.vector").isEmpty()) {
            System.out.println("info string NNUE runs without the vector module and is slower; "
                    + "start java with --add-modules jdk.incubator.vector");
        }
        return loaded;
    }

    /** GUIs often send the advertised default "<empty>" literally: it means no file, so the bundled network. */
    private static String evalFileValue(String value) {
        String trimmed = value.trim();
        return "<empty>".equals(trimmed) ? "" : trimmed;
    }

    private String unavailableReason(Exception e) {
        String why = e.getMessage() != null ? e.getMessage() : e.toString(); // an empty file has no message
        return evalFile.isEmpty()
                ? "EvalType is NNUE, EvalFile is not set and " + why
                        + ". Use a complete engine-uci jar, name a network file in EvalFile, or set EvalType to Classical"
                : "cannot load EvalFile '" + evalFile + "': " + why
                        + ". Correct EvalFile, clear it to use the bundled network, or set EvalType to Classical";
    }

    private void openNewBook() {
        openingBook.close();
        String safeLog = bookFile.replaceAll("[\r\n\t]", "_");  // log injection guard

        java.nio.file.Path p = java.nio.file.Path.of(bookFile);

        // Step 1: absolute path — use directly.
        if (p.isAbsolute()) {
            try {
                openingBook.open(p);
            } catch (java.io.IOException e) {
                LOG.warn("Could not open book file '{}': {}", safeLog, e.getMessage());
            }
            if (!openingBook.isOpen()) {
                LOG.warn("Book file not found at absolute path '{}' — book disabled", safeLog);
            }
            return;
        }

        // Step 2: relative to the JAR directory (covers GUI launchers with arbitrary CWD).
        try {
            java.nio.file.Path jarLoc = java.nio.file.Path.of(
                UciApplication.class.getProtectionDomain().getCodeSource().getLocation().toURI()
            );
            java.nio.file.Path jarDir = jarLoc.getParent();
            if (jarDir != null) {
                try {
                    openingBook.open(jarDir.resolve(bookFile));
                } catch (java.io.IOException ignored) { /* fall through */ }
                if (openingBook.isOpen()) return;
            }
        } catch (Exception ignored) {
            // getCodeSource() can return null, or URI may be malformed — fall through.
        }

        // Step 3: relative to the working directory.
        try {
            openingBook.open(p);
        } catch (java.io.IOException ignored) { /* fall through */ }
        if (openingBook.isOpen()) return;

        // Step 4: classpath resource (only allow plain filenames, no directory traversal).
        if (!bookFile.contains("/") && !bookFile.contains("\\")) {
            openingBook.openFromClasspath("books/" + bookFile);
        }

        if (!openingBook.isOpen()) {
            LOG.warn("Book file '{}' not found at any location — book disabled", safeLog);
        }
    }

    /**
     * Why the evaluator the options ask for cannot be used, or null when the request can be honoured. NNUE, whether by
     * default or by request and with a named or the bundled network, never falls back to Classical, so this
     * does not depend on {@code StrictNnue}. That option only adds the check of an unknown {@code EvalType} value.
     * A network that loads is cached exactly as the normal resolver does, so the search that follows uses it
     * without reading the file again.
     */
    String nnueRequestFailure() {
        if (strictNnue && rejectedEvalType != null) {
            return "unknown EvalType value '" + rejectedEvalType + "', expected Classical or NNUE";
        }
        if (!"NNUE".equals(evalType)) {
            return null;
        }
        if (nnueNetwork != null && evalFile.equals(loadedNnueFilePath)) {
            return null;
        }
        try {
            loadAndCacheNetwork();
            return null;
        } catch (Exception e) {
            nnueNetwork = null;
            loadedNnueFilePath = null;
            return unavailableReason(e);
        }
    }

    /** Ends the process (status 2) when the requested network cannot be used and Classical must not take its place. */
    private void enforceNnueRequest() {
        String failure = nnueRequestFailure();
        if (failure != null) {
            failNnue(failure);
        }
    }

    private void failNnue(String reason) {
        System.out.println("info string NNUE " + (strictNnue ? "strict mode: " : "network unavailable: ") + reason);
        System.out.flush();
        System.exit(2);
    }

    private boolean warmedUp;

    /**
     * Pays the first-use cost of a search (class loading and initialisation, the first move generation, the first
     * Searcher) at the first isready, before any go. A go charges everything from its receipt to its clock, and in a
     * fresh process that cost is 55 to 70 ms, which is the whole budget of a short movetime. The search runs on a
     * private Searcher with its own small table, so no shared state (table, histories, board) is touched and
     * nothing is printed. It runs at most once, and any go (a searched one, a forced move or a terminal position)
     * counts as the first use, so an isready that arrives during a search or later in a game answers at once. A
     * failure of the warm-up is swallowed: isready must always answer readyok.
     */
    void warmUp() {
        if (warmedUp) {
            return;
        }
        warmedUp = true;
        try {
            runWarmUp();
        } catch (RuntimeException | Error e) {
            LOG.warn("warm-up failed, continuing without it", e);
        }
    }

    /** The warm-up itself, separate so a test can make it fail. */
    void runWarmUp() {
        Board warmBoard = new Board().snapshotForSearch().newBoard();
        new MovesGenerator(warmBoard).getActiveMoves(warmBoard.getActiveColor());
        TimeManager warmClock = new TimeManager();
        warmClock.configureMovetime(60_000L);
        new Searcher().searchWithTimeManager(warmBoard, WARM_UP_DEPTH, warmClock, () -> false, info -> { });
    }

    private void handleGo(String command, long receivedNanos) {
        warmedUp = true;
        drainSearch();

        long searchId = SMP_DIAGNOSTICS ? searchSequence.incrementAndGet() : 0L;
        stopRequested.set(false);
        latestIterativeBestMove = null;

        String[] goParts = command.split("\\s+");
        boolean isGoPonder = contains(goParts, "ponder");
        // go infinite, a bare go and go ponder answer only after stop (or ponderhit), however early the search finishes.
        GoLimits goLimits = parseGoLimits(goParts);
        boolean hold = goLimits.hold();
        Board.SearchSnapshot snapshot = board.snapshotForSearch();
        Board searchBoard = snapshot.newBoard();

        // Forced move detection: if exactly one legal move exists, play it
        // immediately without entering the search. Saves clock time in positions
        // where there is no choice (e.g. single legal reply to check).
        // Skip in ponder and infinite mode: they are held until stop or ponderhit.
        List<Move> legalMoves = new MovesGenerator(searchBoard).getActiveMoves(searchBoard.getActiveColor());
        if (!hold && legalMoves.size() == 1) {
            Move forcedMove = legalMoves.get(0);
            emitBestMove(forcedMove);
            System.out.flush();
            if (SMP_DIAGNOSTICS) {
                smpDiagnostic("search=" + searchId + " event=bestmove source=forced move="
                        + moveToUci(forcedMove) + " legal=true helpers_submitted=0");
            }
            return;
        }
        if (legalMoves.isEmpty()) {
            // Checkmate or stalemate — no move to play.
            LOG.warn("warn: handleGo called with 0 legal moves");
            emitBestMove(null);
            System.out.flush();
            if (SMP_DIAGNOSTICS) {
                smpDiagnostic("search=" + searchId + " event=bestmove source=terminal move=0000 legal=true helpers_submitted=0");
            }
            return;
        }

        // Built and published here, before the worker exists, so ponderhit and stop can never beat it.
        TimeManager timeManager = goLimits.hold && !isGoPonder
                ? null : buildTimeManager(goParts, searchBoard, isGoPonder, receivedNanos);
        int resolvedMaxDepth = resolveMaxDepth(goLimits, timeManager != null, goParts);
        GoSession goSession = new GoSession(goLimits.hold, isGoPonder, timeManager,
                resolvedMaxDepth, goLimits.nodes, goLimits.mateMoves,
                goLimits.mateMoves > 0 && !goLimits.hasDepth && goLimits.nodes == 0L && timeManager == null);
        session = goSession;
        Thread worker = new Thread(() -> runSearch(command, snapshot, searchBoard, searchId, legalMoves, goSession),
                "uci-search-thread");
        worker.setDaemon(true);
        searchThread = worker;
        worker.start();
    }

    /**
     * Time control for a go command, or null when it is a depth, nodes, or infinite search.
     * The manager keeps {@code receivedNanos} as its clock origin, so everything between the request
     * and the search is charged.
     */
    TimeManager buildTimeManager(String[] parts, Board searchBoard, boolean ponder, long receivedNanos) {
        TimeManager manager;
        if (contains(parts, "movetime")) {
            manager = new TimeManager();
            manager.setMoveOverheadMs(moveOverheadMs);
            // Zero or negative is raised to 1 ms, as depth, nodes and the options are raised to their minimum.
            // TimeManager rejects it, and that exception on the command thread would end the process.
            manager.configureMovetime(Math.max(1L, parseLongArg(parts, "movetime", 1000L)));
        } else if (contains(parts, "wtime") || contains(parts, "btime")) {
            manager = new TimeManager();
            manager.setMoveOverheadMs(moveOverheadMs);
            int moveNumber = Math.max(1, searchBoard.getFullMoves()) - 1;
            manager.configureClock(searchBoard.getActiveColor(),
                    parseLongArg(parts, "wtime", 0L), parseLongArg(parts, "btime", 0L),
                    parseLongArg(parts, "winc", 0L), parseLongArg(parts, "binc", 0L), moveNumber);
        } else {
            return null;
        }
        manager.markRequestReceived(receivedNanos);
        if (ponder) {
            manager.configurePonder();
        }
        return manager;
    }

    private void handlePonderHit(long receivedNanos) {
        GoSession current = session;
        if (current == null || !current.ponder || current.ponderHit) {
            return;
        }
        if (current.timeManager != null) {
            current.timeManager.configurePonderHit(receivedNanos);
        }
        synchronized (holdMonitor) {
            current.ponderHit = true;
            holdMonitor.notifyAll();
        }
    }

    /** Blocks a held search's bestmove until stop, ponderhit (ponder only) or a state change asks it to end. */
    private void awaitRelease(GoSession current) {
        synchronized (holdMonitor) {
            try {
                while (!stopRequested.get() && !(current.ponder && current.ponderHit)) {
                    holdMonitor.wait();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void runSearch(String command, Board.SearchSnapshot snapshot, Board searchBoard, long searchId,
                           List<Move> rootLegalMoves, GoSession goSession) {
        // Per-search abort flag for Lazy SMP helper threads.
        // Separate from the global stopRequested so setting it to true at the end
        // of this search does not bleed into the next search cycle.
        AtomicBoolean helperAbort = new AtomicBoolean(false);
        long searchStartedNanos = SMP_DIAGNOSTICS ? System.nanoTime() : 0L;
        AtomicLong helperAbortNanos = SMP_DIAGNOSTICS ? new AtomicLong() : null;
        AtomicLong bestmoveNanos = SMP_DIAGNOSTICS ? new AtomicLong() : null;
        AtomicInteger helperSubmissions = SMP_DIAGNOSTICS ? new AtomicInteger() : null;
        AtomicInteger helperStarts = SMP_DIAGNOSTICS ? new AtomicInteger() : null;
        AtomicInteger helperExits = SMP_DIAGNOSTICS ? new AtomicInteger() : null;
        AtomicInteger helperExceptions = SMP_DIAGNOSTICS ? new AtomicInteger() : null;
        List<Future<?>> helperFutures = new ArrayList<>();
        Move bestMoveToEmit = null;
        SearchResult result = null;
        boolean holdUnprovenMate = false;
        try {
            // Resolved once per go (not once per thread) so any fallback info string
            // prints exactly once; each thread below still gets its own NnueEvaluator
            // instance — never the same instance shared across threads.
            NnueNetwork nnueNetworkForSearch = resolveNnueNetworkForSearch();
            // The check at go ran on the command thread. An EvalFile or EvalType option that arrived after it
            // (UCI forbids setoption during a search, but nothing here enforces that) must not turn a strict
            // request into a Classical search, so strict mode re-checks where the network is resolved.
            if (nnueNetworkForSearch == null) {
                enforceNnueRequest();
            }
            // Issue #259: the shared table's entries are scores from one particular evaluator, and its
            // key does not say which. When the effective evaluator changes (Classical or NNUE, or a
            // different network, after any fallback has been applied) the entries are meaningless to
            // the next search, so clear them. This runs before any helper of this search is submitted
            // and after handleGo has joined the previous worker and its helpers, so nothing is
            // reading or writing the table while it is cleared.
            // The file path is part of the identity because the UUID inside a file is only unique if every
            // tool that writes networks makes it so: a copied or hand-edited header would otherwise let two
            // different networks share one.
            // A network's evaluator lets Classical score rook and bishop against rook when the root is in it. A game enters
            // that ending once, and a ponder search or an analysis can leave it again.
            String evaluatorIdentity = nnueNetworkForSearch == null
                    ? "Classical" : "NNUE:" + evalFile + "#" + nnueNetworkForSearch.networkUuid()
                            + (NnueEvaluator.isRookAndBishopAgainstRook(searchBoard) ? "#rook and bishop against rook" : "");
            if (tableEvaluatorIdentity != null && !evaluatorIdentity.equals(tableEvaluatorIdentity)) {
                sharedTT.clear();
                clearQuietHistories();
                System.out.println("info string transposition table cleared: evaluator changed");
            }
            tableEvaluatorIdentity = evaluatorIdentity;
            // --- Lazy SMP: launch N-1 helper threads before the main search ---
            // Each helper runs an independent iterative-deepening loop on its own
            // Board copy, all sharing the same TranspositionTable.  Helpers stop
            // when helperAbort or stopRequested becomes true.
            // Only spawn helpers when there are spare cores (AVAILABLE_CORES > 1)
            // to prevent helpers from stealing CPU from the main search thread
            // on single-core or heavily-loaded machines.
            int effectiveHelpers = Math.min(threads - 1, AVAILABLE_CORES - 1);
            // Bump the generation counter before any thread (main or helper) starts
            // writing to the shared TT for this position.  If this were called inside
            // searchWithTimeManager() instead, helpers submitted just before would
            // already be running at generation N while the main thread bumps to N+1,
            // immediately evicting any shallow entries deposited by the helpers.
            sharedTT.incrementGeneration();
            TranspositionTable.DiagnosticSnapshot helperSearchStart = SMP_DIAGNOSTICS
                    ? sharedTT.diagnosticSnapshot() : null;
            if (SMP_DIAGNOSTICS) {
                smpDiagnostic("search=" + searchId + " event=begin threads=" + threads
                        + " helpers=" + effectiveHelpers + " available_cores=" + AVAILABLE_CORES);
            }
            final SearchNodeBudget nodeBudget = goSession.maxNodes > 0L
                    ? (effectiveHelpers > 0
                        ? SearchNodeBudget.shared(goSession.maxNodes)
                        : SearchNodeBudget.unshared(goSession.maxNodes))
                    : null;
            if (effectiveHelpers > 0) {
                for (int i = 1; i <= effectiveHelpers; i++) {
                    // Stagger start depths per spec:
                    //   odd-indexed helpers (1, 3, 5,...) start at depth (i/2)+2
                    //   even-indexed helpers (2, 4, 6,...) start at depth 1
                    // This reduces redundant shallow-depth work and helps threads
                    // diverge earlier, improving TT utilisation.
                    final int startDepth = (i % 2 == 1) ? (i / 2) + 2 : 1;
                    final int helperId = i;
                    final QuietHistory helperQuietHistory = helperQuietHistory(i);
                    long submittedNanos = SMP_DIAGNOSTICS ? System.nanoTime() : 0L;
                    if (SMP_DIAGNOSTICS) {
                        helperSubmissions.incrementAndGet();
                        smpDiagnostic("search=" + searchId + " event=submit helper=" + helperId
                                + " ms=" + elapsedMillis(searchStartedNanos, submittedNanos)
                                + " start_depth=" + startDepth);
                    }
                    Future<?> helperFuture = smpExecutor.submit(() -> {
                        long helperStartedNanos = SMP_DIAGNOSTICS ? System.nanoTime() : 0L;
                        SearchResult helperResult = null;
                        Exception helperFailure = null;
                        if (SMP_DIAGNOSTICS) {
                            helperStarts.incrementAndGet();
                            sharedTT.beginHelperDiagnostics(searchId, helperId, helperSearchStart,
                                    () -> helperAbort.get() || stopRequested.get());
                            smpDiagnostic("search=" + searchId + " event=start helper=" + helperId
                                    + " ms=" + elapsedMillis(searchStartedNanos, helperStartedNanos));
                        }
                        try {
                            Searcher helper = new Searcher();
                            helper.setSharedTranspositionTable(sharedTT);
                            helper.setQuietHistory(helperQuietHistory);
                            helper.setPawnHashSizeMb(pawnHashSizeMb);
                            helper.setContempt(contempt);
                            if (nnueNetworkForSearch != null) {
                                helper.setEvaluatorStrategy(newSearchNnueEvaluator(nnueNetworkForSearch));
                            }
                            if (nodeBudget != null) {
                                helper.setNodeBudget(nodeBudget);
                            }
                            if (syzygyTables != null) {
                                useLocalSyzygyTables(helper);
                            }
                            java.util.function.BooleanSupplier helperStop = nodeBudget != null
                                    ? () -> helperAbort.get() || stopRequested.get() || nodeBudget.isExhausted()
                                    : () -> helperAbort.get() || stopRequested.get();
                            helperResult = helper.iterativeDeepening(
                                    snapshot.newBoard(),
                                    goSession.maxDepth,
                                    startDepth,
                                    helperStop,
                                    helperStop,
                                    null
                            );
                        } catch (Exception e) {
                            // Helper failures are swallowed; only the main thread result matters.
                            helperFailure = e;
                            if (SMP_DIAGNOSTICS) {
                                helperExceptions.incrementAndGet();
                                LOG.error("SMP helper exception search={} helper={}", searchId, helperId, e);
                            }
                        } finally {
                            if (SMP_DIAGNOSTICS) {
                                long exitedNanos = System.nanoTime();
                                TranspositionTable.HelperActivity activity = sharedTT.endHelperDiagnostics();
                                helperExits.incrementAndGet();
                                long abortNanos = helperAbortNanos.get();
                                long emittedNanos = bestmoveNanos.get();
                                String exitCause = helperFailure != null ? "exception"
                                        : helperResult == null ? "no-result"
                                        : !helperResult.aborted() ? "completed"
                                        : stopRequested.get() && !helperAbort.get() ? "stop-requested"
                                        : "helper-abort";
                                smpDiagnostic("search=" + searchId + " event=exit helper=" + helperId
                                        + " submit_ms=" + elapsedMillis(searchStartedNanos, submittedNanos)
                                        + " start_ms=" + elapsedMillis(searchStartedNanos, helperStartedNanos)
                                        + " exit_ms=" + elapsedMillis(searchStartedNanos, exitedNanos)
                                        + " abort_ms=" + elapsedMillisOrPending(searchStartedNanos, abortNanos)
                                        + " bestmove_ms=" + elapsedMillisOrPending(searchStartedNanos, emittedNanos)
                                        + " helper_elapsed_ns=" + (exitedNanos - helperStartedNanos)
                                        + " helper_nodes=" + (helperResult == null ? 0 : helperResult.nodesVisited())
                                        + " search_elapsed_ns=" + (exitedNanos - searchStartedNanos)
                                        + " exit_cause=" + exitCause
                                        + " completed_depth=" + (helperResult == null ? 0 : helperResult.depthReached())
                                        + " bestmove=" + (helperResult == null || helperResult.bestMove() == null
                                                ? "-" : moveToUci(helperResult.bestMove()))
                                        + " exception=" + (helperFailure == null ? "-" : helperFailure.getClass().getName())
                                        + " tt_reads=" + activity.reads() + " tt_writes=" + activity.writes()
                                        + " tt_other=" + activity.other()
                                        + " after_abort=" + activity.afterAbort()
                                        + " after_generation=" + activity.afterGeneration()
                                        + " after_clear=" + activity.afterClear()
                                        + " after_resize=" + activity.afterResize()
                                        + " reads_after_abort=" + activity.readsAfterAbort()
                                        + " writes_after_abort=" + activity.writesAfterAbort()
                                        + " other_after_abort=" + activity.otherAfterAbort()
                                        + " reads_after_generation=" + activity.readsAfterGeneration()
                                        + " writes_after_generation=" + activity.writesAfterGeneration()
                                        + " other_after_generation=" + activity.otherAfterGeneration()
                                        + " reads_after_clear=" + activity.readsAfterClear()
                                        + " writes_after_clear=" + activity.writesAfterClear()
                                        + " other_after_clear=" + activity.otherAfterClear()
                                        + " reads_after_resize=" + activity.readsAfterResize()
                                        + " writes_after_resize=" + activity.writesAfterResize()
                                        + " other_after_resize=" + activity.otherAfterResize());
                            }
                        }
                    });
                    helperFutures.add(helperFuture);
                }
            }

            // --- Main search ---
            String[] parts = command.split("\\s+");
            boolean isPonder = contains(parts, "ponder");

            // Opening book probe — skip when pondering (we're searching the opponent's position).
            // Book is guaranteed open if handlePosition() ran before this go (see reopen guard there).
            // go mate N never takes a book move: a book move proves no mate.
            // Nor does go searchmoves: the book move need not be in the list.
            List<Move> searchMovesList = parseSearchMoves(parts, searchBoard);
            if (ownBook && !isPonder && goSession.mateMoves == 0 && searchMovesList.isEmpty()) {
                long halfMoves = 2L * (Math.max(1, searchBoard.getFullMoves()) - 1)
                        + (Piece.isWhite(searchBoard.getActiveColor()) ? 0 : 1);
                if (halfMoves < bookDepth * 2L) {
                    Move bookMove = openingBook.probe(searchBoard);
                    if (bookMove != null) {
                        bestMoveToEmit = bookMove;
                        return;
                    }
                }
            }

            Searcher searcher = new Searcher();
            searcher.setSharedTranspositionTable(sharedTT);
            searcher.setQuietHistory(mainQuietHistory);
            searcher.setPawnHashSizeMb(pawnHashSizeMb);
            searcher.setContempt(contempt);
            if (nnueNetworkForSearch != null) {
                searcher.setEvaluatorStrategy(newSearchNnueEvaluator(nnueNetworkForSearch));
            }
            if (multiPV > 1) {
                searcher.setMultiPV(multiPV);
            }

            // Configure Syzygy probing
            if (syzygyTables != null) {
                useLocalSyzygyTables(searcher);
            } else if (syzygyOnline) {
                searcher.setSyzygyProber(onlineSyzygyProber());
                searcher.setSyzygyProbeDepth(syzygyProbeDepth);
                searcher.setSyzygy50MoveRule(syzygy50MoveRule);
            }

            if (!searchMovesList.isEmpty()) {
                searcher.setSearchMoves(searchMovesList);
            }

            if (nodeBudget != null) {
                searcher.setNodeBudget(nodeBudget);
            }
            searcher.setMateLimit(goSession.mateMoves);
            java.util.function.BooleanSupplier searchStop = nodeBudget != null
                    ? () -> stopRequested.get() || nodeBudget.isExhausted()
                    : stopRequested::get;

            if (goSession.timeManager != null) {
                result = searcher.searchWithTimeManager(
                        searchBoard,
                        goSession.maxDepth,
                        goSession.timeManager,
                        searchStop,
                        this::printInfoLine
                );
            } else {
                result = searcher.iterativeDeepening(
                        searchBoard,
                        goSession.maxDepth,
                        searchStop,
                        searchStop,
                        this::printInfoLine
                );
            }

            bestMoveToEmit = result.bestMove() != null ? result.bestMove() : latestIterativeBestMove;
            holdUnprovenMate = goSession.holdUnlessMateProven && !searcher.isMateWithinLimit(result.scoreCp());
            if (TIME_DIAGNOSTICS) {
                // Opt-in measurement line for time-management work; stderr only, so UCI stdout is untouched.
                var tm = goSession.timeManager;
                System.err.println("TIMEDIAG " + searcher.timeStats().toLine(result.depthReached(),
                        tm != null ? tm.elapsedMs() : -1L,
                        tm != null ? tm.getSoftLimitMs() : -1L,
                        tm != null ? tm.getHardLimitMs() : -1L));
            }
        } finally {
            // Emit the main-thread result promptly, then drain owned helpers before
            // marking this search idle. UCI mutations join this thread as the
            // quiescence boundary for all of its workers.
            if (SMP_DIAGNOSTICS) {
                helperAbortNanos.compareAndSet(0L, System.nanoTime());
            }
            helperAbort.set(true);
            Move ponderMove = result != null ? result.ponderMove() : null;
            Move found = bestMoveToEmit != null ? bestMoveToEmit : latestIterativeBestMove;
            // Aborted before depth 1 finished: a null move is only right for a terminal position.
            Move toEmit = found == null && !rootLegalMoves.isEmpty() ? rootLegalMoves.get(0) : found;
            if (goSession.hold || holdUnprovenMate) {
                if (SMP_DIAGNOSTICS) {
                    smpDiagnostic("search=" + searchId + " event=hold");
                }
                awaitRelease(goSession);
            }
            if (SMP_DIAGNOSTICS) {
                bestmoveNanos.set(System.nanoTime());
            }
            if (goSession.bestmoveEmitted.compareAndSet(false, true)) {
                emitBestMove(toEmit, ponderMove);
            }
            System.out.flush();
            if (SMP_DIAGNOSTICS) {
                String source = result != null && result.bestMove() != null ? "main-result"
                        : result == null && bestMoveToEmit != null ? "book"
                        : toEmit != null ? "latest-iterative" : "none";
                boolean legal = toEmit == null
                        ? rootLegalMoves.isEmpty()
                        : rootLegalMoves.stream().anyMatch(move -> moveToUci(move).equals(moveToUci(toEmit)));
                String mainPv = result == null || result.principalVariation().isEmpty() ? "-"
                        : result.principalVariation().stream().map(UciApplication::moveToUci)
                                .collect(java.util.stream.Collectors.joining(","));
                smpDiagnostic("search=" + searchId + " event=bestmove source=" + source
                        + " move=" + (toEmit == null ? "0000" : moveToUci(toEmit))
                        + " legal=" + legal
                        + " main_depth=" + (result == null ? 0 : result.depthReached())
                        + " main_move=" + (result == null || result.bestMove() == null
                                ? "-" : moveToUci(result.bestMove()))
                        + " latest_move=" + (latestIterativeBestMove == null
                                ? "-" : moveToUci(latestIterativeBestMove))
                        + " main_score_cp=" + (result == null ? 0 : result.scoreCp())
                        + " main_score_lowerbound=" + (result != null && result.lowerBound())
                        + " main_nodes=" + (result == null ? 0 : result.nodesVisited())
                        + " main_qnodes=" + (result == null ? 0 : result.quiescenceNodes())
                        + " main_tt_hits=" + (result == null ? 0 : result.ttHits())
                        + " main_pv=" + mainPv
                        + " aborted=" + (result != null && result.aborted())
                        + " helper_submitted=" + helperSubmissions.get()
                        + " helper_started=" + helperStarts.get()
                        + " helper_exited=" + helperExits.get()
                        + " helper_pending=" + (helperSubmissions.get() - helperExits.get())
                        + " helper_exceptions=" + helperExceptions.get()
                        + " abort_ms=" + elapsedMillis(searchStartedNanos, helperAbortNanos.get())
                        + " bestmove_ms=" + elapsedMillis(searchStartedNanos, bestmoveNanos.get())
                        + " search_elapsed_ns=" + (bestmoveNanos.get() - searchStartedNanos));
            }
            for (Future<?> helperFuture : helperFutures) {
                try {
                    helperFuture.get();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                } catch (ExecutionException e) {
                    LOG.error("SMP helper execution failure search={}", searchId, e.getCause());
                }
            }
            if (SMP_DIAGNOSTICS) {
                long drainedNanos = System.nanoTime();
                smpDiagnostic("search=" + searchId + " event=drained"
                        + " helper_submitted=" + helperSubmissions.get()
                        + " helper_started=" + helperStarts.get()
                        + " helper_exited=" + helperExits.get()
                        + " helper_pending=" + (helperSubmissions.get() - helperExits.get())
                        + " helper_exceptions=" + helperExceptions.get()
                        + " drain_elapsed_ns=" + (drainedNanos - searchStartedNanos)
                        + " hashfull=" + sharedTT.hashfull());
            }
            if (TEST_DRAIN_DELAY_MS > 0) {
                try {
                    Thread.sleep(TEST_DRAIN_DELAY_MS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        }
    }

    private void requestStop() {
        stopRequested.set(true);
        synchronized (holdMonitor) {
            holdMonitor.notifyAll();
        }
    }

    /**
     * Stops the running search and waits for its worker, and through it the helpers, to finish. It waits as long as
     * that takes: a command that changes engine state, or starts the next search, must never overlap the old worker,
     * and skipping or dropping it would leave the next command running against stale state. Only quit and end of
     * input use the bounded {@link #stopAndJoinSearch()} on its own.
     */
    /** The history table of Lazy SMP helper slot {@code slot} (1-based), created on first use. Called by the search worker. */
    private QuietHistory helperQuietHistory(int slot) {
        synchronized (helperQuietHistories) {
            while (helperQuietHistories.size() < slot) {
                helperQuietHistories.add(new QuietHistory());
            }
            return helperQuietHistories.get(slot - 1);
        }
    }

    /** Forgets all quiet history. Callers run it with no search active (after drainSearch, or in the worker before helpers start). */
    private void clearQuietHistories() {
        mainQuietHistory.clear();
        synchronized (helperQuietHistories) {
            for (QuietHistory history : helperQuietHistories) {
                history.clear();
            }
        }
    }

    private void drainSearch() {
        if (stopAndJoinSearch()) {
            return;
        }
        System.out.println("info string search is slow to stop, waiting for it before continuing");
        System.out.flush();
        Thread current = searchThread;
        boolean interrupted = false;
        while (current.isAlive()) {
            try {
                current.join();
            } catch (InterruptedException e) {
                interrupted = true; // keep waiting: giving up here would let the next command overlap the worker
            }
        }
        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    /** Bounded: asks the worker to stop and waits up to 2 s. True if it has finished. */
    private boolean stopAndJoinSearch() {
        Thread current = searchThread;
        if (current == null) return true;
        requestStop();
        try {
            current.join(2000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        return !current.isAlive();
    }

    private static void smpDiagnostic(String event) {
        System.err.println("SMPDIAG " + event);
    }

    private static long elapsedMillis(long startNanos, long eventNanos) {
        return (eventNanos - startNanos) / 1_000_000L;
    }

    private static String elapsedMillisOrPending(long startNanos, long eventNanos) {
        return eventNanos == 0L ? "pending" : Long.toString(elapsedMillis(startNanos, eventNanos));
    }

    private void runBench(int depth, boolean instrumentationEnabled) {
        runBench(depth, instrumentationEnabled, false);
    }

    /** Prints the switches that are off, so a log shows what ran. Prints nothing for the production search. */
    static void printSearchSwitchesEcho() {
        String echo = SearchSwitches.current().echoLine();
        if (echo != null) {
            System.out.println(echo);
        }
    }

    private void runBench(int depth, boolean instrumentationEnabled, boolean reportSearchTiming) {
        runBench(depth, instrumentationEnabled, reportSearchTiming, false);
    }

    private void runBench(int depth, boolean instrumentationEnabled, boolean reportSearchTiming,
                          boolean reportNodeAccounting) {
        printSearchSwitchesEcho();
        if (!"NNUE".equals(evalType)) {
            new BenchRunner().run(depth, null, "Classical", instrumentationEnabled, reportSearchTiming,
                    reportNodeAccounting);
            return;
        }
        NnueNetwork network = resolveNnueNetworkForSearch(); // ends the process when the network cannot be used
        new BenchRunner().run(depth, () -> new NnueEvaluator(network),
                "NNUE (" + network.networkUuid() + ")", instrumentationEnabled, reportSearchTiming,
                reportNodeAccounting);
    }

    private void printInfoLine(IterationInfo info) {
        if (info.completed() && info.multipv() == 1 && !info.pv().isEmpty()) {
            latestIterativeBestMove = info.pv().get(0);
        }
        System.out.println(infoLine(info, multiPV > 1));
    }

    /**
     * The info line for an iteration. A discarded one (see {@link IterationInfo}) reports only its totals: its move is
     * not the one that will be played. Marking its score as a bound would not be enough, because Cute Chess 1.5.1 reads
     * {@code score cp N upperbound} as an exact score and takes the depth and the variation of any info line. A lower
     * bound line (a move that failed high, see {@link IterationInfo}) is the answer, so it keeps its move and is marked
     * {@code lowerbound}; a reader that ignores the mark takes the bound for the score.
     */
    static String infoLine(IterationInfo info, boolean showMultiPv) {
        StringBuilder sb = new StringBuilder("info");
        if (!info.discarded()) {
            appendResult(sb, info, showMultiPv);
        }

        long timeMs = info.timeMs();
        long nps = timeMs > 0 ? info.nodes() * 1000L / timeMs : 0;
        sb.append(" nodes ").append(info.nodes());
        sb.append(" nps ").append(nps);
        sb.append(" time ").append(timeMs);
        sb.append(" hashfull ").append(info.hashfull());

        if (!info.discarded() && !info.pv().isEmpty()) {
            sb.append(" pv");
            for (Move move : info.pv()) {
                sb.append(' ').append(moveToUci(move));
            }
        }
        return sb.toString();
    }

    private static void appendResult(StringBuilder sb, IterationInfo info, boolean showMultiPv) {
        sb.append(" depth ").append(info.depth());
        sb.append(" seldepth ").append(info.seldepth());

        if (showMultiPv) {
            sb.append(" multipv ").append(info.multipv());
        }

        int score = info.scoreCp();
        if (Math.abs(score) >= MATE_SCORE - MAX_PLY) {
            int mateInPly = MATE_SCORE - Math.abs(score);
            int mateInMoves = (mateInPly + 1) / 2;
            if (score < 0) {
                mateInMoves = -mateInMoves;
            }
            sb.append(" score mate ").append(mateInMoves);
        } else {
            sb.append(" score cp ").append(score);
        }
        if (info.lowerBound()) {
            sb.append(" lowerbound");
        }
    }

    private void emitBestMove(Move move) {
        if (move == null) {
            System.out.println("bestmove 0000");
        } else {
            System.out.println("bestmove " + moveToUci(move));
        }
    }

    private void emitBestMove(Move move, Move ponderMove) {
        if (move == null) {
            System.out.println("bestmove 0000");
            return;
        }
        if (ponderMove != null) {
            System.out.println("bestmove " + moveToUci(move) + " ponder " + moveToUci(ponderMove));
        } else {
            System.out.println("bestmove " + moveToUci(move));
        }
    }

    private Move findLegalMoveByUci(String uciMove) {
        List<Move> legalMoves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        for (Move move : legalMoves) {
            if (moveToUci(move).equals(uciMove)) {
                return move;
            }
        }
        return null;
    }

    static String moveToUci(Move move) {
        StringBuilder builder = new StringBuilder();
        builder.append(squareToUci(move.startSquare));
        builder.append(squareToUci(move.targetSquare));

        if ("promote-q".equals(move.reaction)) builder.append('q');
        if ("promote-r".equals(move.reaction)) builder.append('r');
        if ("promote-b".equals(move.reaction)) builder.append('b');
        if ("promote-n".equals(move.reaction)) builder.append('n');

        return builder.toString();
    }

    private static String squareToUci(int square) {
        int file = square % 8;
        int rank = 8 - (square / 8);
        char fileChar = (char) ('a' + file);
        return "" + fileChar + rank;
    }

    private boolean contains(String[] parts, String token) {
        for (String part : parts) {
            if (token.equals(part)) {
                return true;
            }
        }
        return false;
    }

    private long parseLongArg(String[] parts, String key, long fallback) {
        for (int i = 0; i < parts.length - 1; i++) {
            if (key.equals(parts[i])) {
                try {
                    return Long.parseLong(parts[i + 1]);
                } catch (NumberFormatException ignored) {
                    return fallback;
                }
            }
        }
        return fallback;
    }

    private int parseDepthArg(String[] parts, String key, int fallback) {
        long rawDepth = parseLongArg(parts, key, fallback);
        long clampedDepth = Math.max(1L, Math.min((long) MAX_SEARCH_DEPTH, rawDepth));
        return (int) clampedDepth;
    }

    private record GoLimits(boolean hold, boolean hasDepth, int depth, long nodes, int mateMoves) {
    }

    /** The go tokens that set a limit. A go with none of them (searchmoves aside) is an unlimited search. */
    private static final String[] LIMIT_TOKENS = {"ponder", "infinite", "depth", "nodes", "mate", "movetime",
            "wtime", "btime", "winc", "binc", "movestogo"};

    private boolean isBareGo(String[] parts) {
        for (String token : LIMIT_TOKENS) {
            if (contains(parts, token)) {
                return false;
            }
        }
        return true;
    }

    private GoLimits parseGoLimits(String[] parts) {
        // A bare go has no limit at all and runs like go infinite: until stop.
        boolean hold = contains(parts, "ponder") || contains(parts, "infinite") || isBareGo(parts);
        boolean hasDepth = contains(parts, "depth");
        int depth = hasDepth ? parseDepthArg(parts, "depth", 4) : 0;
        long nodes = contains(parts, "nodes")
                ? Math.max(1L, parseLongArg(parts, "nodes", 1L))
                : 0L;
        // go mate N: a missing, unparsable or non-positive N sets no mate limit.
        int mateMoves = (int) Math.max(0L, Math.min(MAX_SEARCH_DEPTH, parseLongArg(parts, "mate", 0L)));
        return new GoLimits(hold, hasDepth, depth, nodes, mateMoves);
    }

    private int resolveMaxDepth(GoLimits limits, boolean hasTimeManager, String[] parts) {
        if (limits.nodes() > 0L) {
            return limits.hasDepth() ? limits.depth() : MAX_SEARCH_DEPTH;
        }
        if (hasTimeManager) {
            return 64;
        }
        // go mate N searches deeper than the default 4 plies, until the mate is proven, a given limit or stop.
        return parseDepthArg(parts, "depth", limits.hold() || limits.mateMoves() > 0 ? MAX_SEARCH_DEPTH : 4);
    }

    private List<Move> parseSearchMoves(String[] parts, Board searchBoard) {
        List<Move> result = new ArrayList<>();
        boolean inSearchMoves = false;
        List<Move> legalMoves = new MovesGenerator(searchBoard).getActiveMoves(searchBoard.getActiveColor());

        for (String part : parts) {
            if ("searchmoves".equals(part)) {
                inSearchMoves = true;
                continue;
            }
            if (!inSearchMoves) {
                continue;
            }
            // Stop collecting if we hit another known go sub-command
            if ("wtime".equals(part) || "btime".equals(part) || "winc".equals(part)
                    || "binc".equals(part) || "movestogo".equals(part) || "depth".equals(part)
                    || "nodes".equals(part) || "mate".equals(part) || "movetime".equals(part)
                    || "infinite".equals(part) || "ponder".equals(part)) {
                break;
            }
            for (Move legal : legalMoves) {
                if (moveToUci(legal).equals(part)) {
                    result.add(legal);
                    break;
                }
            }
        }
        return result;
    }
}
