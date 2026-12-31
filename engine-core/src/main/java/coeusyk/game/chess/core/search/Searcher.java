package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvalParams;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.NoOpSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.WDLResult;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.BooleanSupplier;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Searcher {
    @FunctionalInterface
    public interface IterationListener {
        void onIteration(IterationInfo info);

        /**
         * Called when a root iteration for {@code multipv} (1-based) at {@code depth} was stopped
         * before it found any move, and it is not the first line. There is no {@link IterationInfo}
         * to report for it (no move, no PV), so {@link #onIteration} is not called, which means a
         * listener that only watches {@code onIteration} sees the earlier lines of that depth and
         * then silence, indistinguishable from a position that simply has fewer legal moves than
         * the requested MultiPV width. A listener that must tell the two apart overrides this.
         * The default does nothing, so existing listeners (including lambdas) see no change. (#275)
         */
        default void onIterationAborted(int depth, int multipv) {
        }
    }

    private static final Logger LOG = LoggerFactory.getLogger(Searcher.class);
    private static final int INF = 1_000_000;
    static final int MATE_SCORE = 100_000;
    static final int MAX_PLY = 128;
    // The numerical constants of the pruning, reduction and extension group (aspiration delta, null move threshold,
    // futility, razoring, reverse futility, late move pruning, singular extension, delta pruning) are the final instance
    // fields declared with the feature flags below. Their production values are the defaults in EvalParams and each can
    // be moved with --param-overrides (#409); a Searcher copies them once, in its constructor.
    private static final int MAX_LEGAL_MOVES = 256;
    // Quiets remembered per node for the history malus; later ones simply get no malus.
    private static final int MAX_QUIETS_TRACKED = 64;
    // Reverse futility pruning: a non-PV node whose static eval clears beta by rfpMargin per remaining ply
    // (one ply less when improving) is returned without a search. Untuned starting point, see dev-entries.
    // -Dvex.rfp=off (or -Dvex.off=rfp) starts every Searcher with reverse futility pruning disabled, see
    // SearchSwitches. The default is on.
    static final int NO_REVERSE_FUTILITY_CUT = Integer.MIN_VALUE;
    // Late move pruning: at a non-PV node with 1 to 3 plies left, a quiet move that comes late in the ordering is
    // skipped without a search. The quiet-move counts are the established ones (Ethereal) for depth 1 to 3, in
    // position 0 for a node that is not improving and in position 1 for one that is (EvalParams.LMP_COUNT_* and
    // LMP_IMPROVING_COUNT_*; the production values are not tuned).
    // -Dvex.lmp=off (or -Dvex.off=lmp) disables it, so a benchmark or a match can compare against the same jar without it.
    private static final int MAX_CHECK_EXTENSIONS = 16;
    // Singular extension: a flat base offset (EvalParams.SINGULAR_EXTENSION_MARGIN) is added on top of
    // depth * EvalParams.SINGULAR_MARGIN_PER_PLY. Negative gives a tighter margin (more extensions).
    // C-4 SPRT result: -10 accepted H1 at +162 Elo (BonferroniM=2, TC=60+0.6).
    // Null move: threshold 4 won the C-5 SPRT (+90.3 Elo vs baseline, H1 accepted).
    private static final int TB_WIN_SCORE = MATE_SCORE - 2 * MAX_PLY;
    private static final int TB_LOSS_SCORE = -(MATE_SCORE - 2 * MAX_PLY);

    // Minimum material+PST advantage (white-positive, centipawns, MG scale) required for
    // contempt to activate.  Loaded from EvalParams.CONTEMPT_THRESHOLD at call-time so
    // the value can be overridden via the CLOP override file.
    // Default contempt value (centipawns) used by the UCI interface and the draw-failure
    // regression tests.  Derived from EvalParams.CONTEMPT_VALUE so both stay in sync when
    // the tuning default is adjusted.  Exposed as a public constant so tests can reference
    // it without hard-coding a magic number.
    public static final int DEFAULT_CONTEMPT_CP = EvalParams.CONTEMPT_VALUE;

    // Correction history: maps pawn structure to a static-eval bias.
    // Stored at GRAIN scale; applied as: adjustedEval = rawEval + ch[color][key] / GRAIN.
    private static final int CORRECTION_HISTORY_SIZE = 4096;
    private static final int CORRECTION_HISTORY_GRAIN = 256;
    private static final int CORRECTION_HISTORY_MAX = CORRECTION_HISTORY_GRAIN * 32;

    // LMR reduction formula divisor: 2*(ln2)^2 ≈ 0.961.
    // R = max(1, floor(1 + ln(depth)*ln(moveIndex) / divisor)), with divisor = EvalParams.LMR_LOG_DIVISOR_X100 / 100.
    // NOTE: the experiment registry (C-2) describes this as "2*ln(2) ≈ 1.386" — that is wrong.
    // The actual value is 2*(ln(2))^2 ≈ 0.961 (more aggressive: larger R at equal depth/move).
    // C-2 SPRT (phase13): divisor=1.7 H1 accepted (+41.6 Elo, 319 games). moveIndex>=4 unchanged.

    // Delta pruning thresholds used in quiescence search (EvalParams.DELTA_MARGIN, DELTA_MIN_PIECE_COUNT: the
    // minimum occupancy below which delta pruning is disabled, for endgame safety).
    // Values mirror the SEE piece table to keep material reasoning consistent.
    private static final int[] DELTA_PIECE_VALUES = { 0, 100, 320, 330, 500, 900, 0 };
    // Maximum extra plies the Q-search is allowed to recurse beyond the main-search horizon.
    // Prevents Q-search explosion on tactical positions with many long capture chains.
    private static final int MAX_Q_DEPTH = 6;
    // Additional plies allowed when in check beyond MAX_Q_DEPTH. Without this cap, check-chain
    // positions cause unbounded evasion trees (B^k nodes). The cap still gives 3 extra plies of
    // check resolution before forcing a stand-pat return.
    private static final int MAX_Q_CHECK_EXTENSION = 3;
    // Deepest ply at which alphaBeta still searches. A node at this ply is adjudicated exactly
    // (mate, stalemate, or the static eval) and does not recurse. Iterative deepening reaches depth
    // 127 and check extensions add up to 16 plies, so without a bound a node can sit at ply 143,
    // past staticEvalStack (MAX_PLY + 2 entries). The margin leaves room for the deepest quiescence
    // recursion (MAX_Q_DEPTH + MAX_Q_CHECK_EXTENSION plies) so that a mate found there is scored with
    // ply <= MAX_PLY, the largest distance isMateWindow and scoreToTT still recognise as mate. (#267)
    static final int MAX_SEARCH_PLY = MAX_PLY - MAX_Q_DEPTH - MAX_Q_CHECK_EXTENSION;

    private long nodesVisited;
    private long leafNodes;
    private long quiescenceNodes;
    private long checkExtensionsApplied;
    private long matingThreatExtensionsApplied;
    private long singularExtensionsApplied;
    private int seldepth;
    private long betaCutoffs;
    private long firstMoveCutoffs;
    private long ttHits;
    private long nullMoveCutoffs;
    private long lmrApplications;
    private long futilitySkips;
    private long deltaPruningSkips;
    // Issue #216: search-time instrumentation. pvNodeEvals/cutNodeEvals are cheap
    // increments (always on, like the counters above). evalNanos is gated behind
    // instrumentationEnabled -- a nanoTime() pair around every evaluate() call is
    // not free at this call frequency, so it stays zero-cost by default.
    private long evalNanos;
    private long pvNodeEvals;
    private long cutNodeEvals;
    private boolean instrumentationEnabled;
    private long phase21PvWide;
    private long phase21PvNull;
    private long phase21NonPvWide;
    private long phase21NonPvNull;
    private long phase21WideRazoringReturns;
    private long phase21WideFutilitySkips;
    private long phase21WideLosingCaptureSkips;
    private long phase21SiblingAtOrBelowAlpha;
    private long phase21SiblingInsideWindow;
    private long phase21SiblingAtOrAboveBeta;
    private long phase21LmrFailHighs;
    private long phase21LmrResearches;
    private long phase21RootAtOrBelowAlpha;
    private long phase21RootInsideWindow;
    private long phase21RootAtOrAboveBeta;
    private long phase21ZeroWindowProbes;
    private long phase21PvWideZeroWindowProbes;
    private long phase21RootWideZeroWindowProbes;
    private long phase21FullDepthZeroWindowProbes;
    private long phase21FullWindowResearches;
    private long phase21FullWindowResearchesPvOwned;
    private long phase21RootFullWindowResearches;
    private long phase21NonPvRazoringReturns;
    private long phase21NonPvFutilitySkips;
    private long phase21NonPvLosingCaptureSkips;

    // Node accounting (see NodeAccounting): plain counters over a whole search, reset once at its start and never read
    // by the search itself. A search entry is counted at the top of alphaBeta, which is not where nodesVisited is.
    // Every increment sits behind ACCT, a static final read once from -Dvex.nodeAccounting (false by default), so the
    // default search carries no accounting code after JIT compilation.
    private static final boolean ACCT = Board.NODE_ACCOUNTING;
    private long acctAbEntries;
    private long acctRootMakes;
    private long acctRootReSearches;
    private long acctReSearches;
    private long acctAbMakes;
    private long acctSingularMakes;
    private long acctNullMakes;
    private long acctQMakes;
    private long acctHorizonToQ;
    private long acctRazorQCalls;
    private long acctRazorReturns;
    private long acctRfpCuts;
    private long acctTtCuts;
    private long acctNullCuts;
    private long acctSyzygyReturns;
    private long acctDrawOrBoundary;
    private long acctAbortReturns;
    private long acctLegalityMakes;

    private TimeManager timeManager;
    private long searchStartNanos;

    private final int[][] pvTable = new int[MOVE_LIST_POOL_SIZE][MOVE_LIST_POOL_SIZE];
    private final int[] pvLength = new int[MOVE_LIST_POOL_SIZE];

    private final boolean moveOrderingEnabled;
    private final boolean aspirationWindowsEnabled;
    private final boolean nullMovePruningEnabled;
    private final boolean lmrEnabled;
    private final boolean futilityRazoringEnabled;
    private final boolean checkExtensionsEnabled;
    // The feature switches below are copied from SearchSwitches once, at construction, so the search reads no property.
    // Razoring and futility keep the bundle flag above (the constructor argument) and are also separate switches.
    private final boolean razoringEnabled;
    private final boolean futilityEnabled;
    private final boolean losingCapturePruningEnabled;
    private final boolean singularExtensionsEnabled;
    private final boolean correctionHistoryEnabled;
    private final boolean quietHistoryUpdatesEnabled;
    private final boolean continuationHistoryEnabled;
    private final boolean quiescenceDeltaPruningEnabled;
    private final boolean quiescenceSeeEnabled;
    // The numerical search constants of #409, copied from EvalParams once at construction (production values unless
    // --param-overrides moved them), so the search reads no static that can change and allocates nothing for them.
    private final int rfpMaxDepth = EvalParams.RFP_MAX_DEPTH;
    private final int rfpMargin = EvalParams.RFP_MARGIN;
    private final int futilityMarginDepth1 = EvalParams.FUTILITY_MARGIN_DEPTH_1;
    private final int futilityMarginDepth2 = EvalParams.FUTILITY_MARGIN_DEPTH_2;
    private final int razorMarginDepth1 = EvalParams.RAZOR_MARGIN_DEPTH_1;
    private final int razorMarginDepth2 = EvalParams.RAZOR_MARGIN_DEPTH_2;
    private final int lmpMaxDepth = EvalParams.LMP_MAX_DEPTH;
    // Late move pruning counts by [improving ? 1 : 0][depth], depth 0 unused.
    private final int[][] lmpQuietCounts = {
            {0, EvalParams.LMP_COUNT_1, EvalParams.LMP_COUNT_2, EvalParams.LMP_COUNT_3},
            {0, EvalParams.LMP_IMPROVING_COUNT_1, EvalParams.LMP_IMPROVING_COUNT_2, EvalParams.LMP_IMPROVING_COUNT_3}};
    private final int nullMoveDepthThreshold = EvalParams.NULL_MOVE_DEPTH_THRESHOLD;
    private final int aspirationInitialDeltaCp = EvalParams.ASPIRATION_INITIAL_DELTA_CP;
    private final int singularDepthThreshold = EvalParams.SINGULAR_DEPTH_THRESHOLD;
    private final int singularMarginPerPly = EvalParams.SINGULAR_MARGIN_PER_PLY;
    private final int singularExtensionMargin = EvalParams.SINGULAR_EXTENSION_MARGIN;
    private final int deltaMargin = EvalParams.DELTA_MARGIN;
    private final int deltaMinPieceCount = EvalParams.DELTA_MIN_PIECE_COUNT;
    private final double lmrLogDivisor = EvalParams.LMR_LOG_DIVISOR_X100 / 100.0;
    private boolean seeEnabled = true;
    // -Dvex.partialroot=off turns the use of an exact partial root result off, for A/B measurement of #356.
    private boolean partialRootResultEnabled;
    // -Dvex.failhighanswer=off turns the answer after a fail high off.
    private boolean failHighAnswerEnabled;
    private boolean reverseFutilityEnabled;
    private boolean lateMovePruningEnabled;
    private long lmpSkips;
    private final boolean mateVerificationEnabled;
    // Nodes of the last iteration that searched their skipped moves before they claimed to be mated.
    private long mateVerifications;
    // Late quiet pruning on the static value, see canPruneLateQuietOnStatic. -Dvex.off=late_quiet_static disables it.
    private static final int LATE_QUIET_MARGIN_PER_PLY = 40;
    private final boolean lateQuietStaticEnabled;
    // True while a search runs whose root has a bare king and no pawns. A score that an earlier search left at a greater
    // depth than a node asks for is not used then. Such scores keep a slow move in favour, and mates that a search from an
    // empty table finds in time come late, up to the fifty-move rule. The ending never leaves its class, so the root decides.
    // Results of the running search replace such entries whatever their depth. Kept, they would shut the new ones out.
    private boolean bareKingRoot;
    private long lateQuietStaticSkips;
    // Not final: replaceable via setEvaluatorStrategy (e.g. for NNUE), mirroring the
    // syzygyProber setter-injection pattern below. Defaults to classical so Searcher
    // is fully functional standalone (tests, tuner) without any wiring.
    private EvaluatorStrategy evaluator = new ClassicalEvaluator();
    // Razoring's margins were set on Classical's scores. On mating lines the network scores nodes far below alpha and
    // razoring pruned the mate, so the network path razors only where Classical scores the node (the endings
    // NnueEvaluator hands to Classical, where a search that starts inside them is then Classical's). See
    // docs/engineering/investigations/2026-12-19-empyrean-1-razoring-ablation.md. Set with the evaluator.
    private boolean razoringForEvaluator = true;
    private final MoveOrderer moveOrderer = new MoveOrderer();
    private final StaticExchangeEvaluator staticExchangeEvaluator = new StaticExchangeEvaluator();
    private final int[][] killerMoves = initKillerMoves();
    // Quiet history may outlive this Searcher: the UCI layer injects a per-game table and clears it on ucinewgame.
    private QuietHistory quietHistory = new QuietHistory();
    private int[][] historyHeuristic = quietHistory.table();
    // The continuation entries of quietHistory while a search runs with the feature on, else null.
    private short[] continuation;
    // The QuietHistory key of the move made at each ply of the current line, NO_MOVE for a null move.
    private final int[] lineKeys = initLineKeys();
    private final int[][] quietsTried = new int[MAX_PLY][MAX_QUIETS_TRACKED];
    private final int[][] correctionHistory = new int[2][CORRECTION_HISTORY_SIZE];
    private final int[] staticEvalStack = new int[MAX_PLY + 2];
    // Not final: can be replaced with a shared instance for Lazy SMP multi-threaded search.
    // Initialised with a 1 MB placeholder so that UciApplication's call to
    // setSharedTranspositionTable() does not orphan a full 64 MB array on every
    // search (main thread + each helper).  Any code that uses Searcher standalone
    // (tests, tuner) gets a working but small private TT; the UCI path always
    // replaces it with sharedTT before searching.
    private TranspositionTable transpositionTable = new TranspositionTable(1);
    private final int[][] lmrReductions = precomputeLmrReductions();
    /** Natural logarithms, kept: a searcher is built for every go, and computing them was most of that time (#601). */
    private static final double[] LN = new double[MAX_LEGAL_MOVES];
    static {
        for (int i = 1; i < LN.length; i++) LN[i] = Math.log(i);
    }

    // Per-thread pre-allocated move lists — one slot per ply level (MAX_PLY) plus
    // headroom for Q-search plies (MAX_Q_DEPTH) and a safety margin.
    // The DFS property guarantees at most one live frame per ply, so slots are never
    // aliased. Each helper-thread Searcher has its own pool (never shared).
    private static final int MOVE_LIST_POOL_SIZE = MAX_PLY + MAX_Q_DEPTH + 14; // 148

    private static final int MOVE_BUFFER_SIZE = 256;
    private final int[][] moveListPool = new int[MOVE_LIST_POOL_SIZE][MOVE_BUFFER_SIZE];
    // Root search still uses ArrayList<Move> (called ~10x per game move; trivial cost).
    private final ArrayList<Move> rootMoveList = new ArrayList<>(128);

    private static int[] initLineKeys() {
        int[] keys = new int[MAX_PLY];
        java.util.Arrays.fill(keys, QuietHistory.NO_MOVE);
        return keys;
    }

    private static int[][] initKillerMoves() {
        int[][] km = new int[MAX_PLY][2];
        for (int[] row : km) {
            row[0] = Move.NONE;
            row[1] = Move.NONE;
        }
        return km;
    }

    private Move rootTtMoveHint;

    private int multiPV = 1;
    private List<Move> searchMoves = List.of();

    private SyzygyProber syzygyProber = new NoOpSyzygyProber();
    private int syzygyProbeDepth = 1;
    @SuppressWarnings("unused") // setter is public API; a prober takes the rule when it is built
    private boolean syzygy50MoveRule = true;
    // The root moves this search may play, set once by rankRootMoves: searchMoves, or what the tables leave of the legal
    // moves. Empty means all.
    private List<Move> rootMovesAllowed = List.of();

    private boolean aborted;
    // The last pass of the running aspiration search that failed high, while its move has not been searched to the end
    // again; null otherwise. Set by searchRootWithAspiration, cleared by searchRoot.
    private RootResult unconfirmedFailHigh;
    // Whether the hard time limit of the running search has expired. Only then may a bound decide the answer (#356): a
    // stop command, a cancellation and a node limit do not count. False unless a timed search runs. Not private, so
    // that a test can let a node budget stand in for the clock.
    BooleanSupplier clockExpired = () -> false;
    /** Whether a clock leaves a blocking table probe at the root no more time. Never without a clock. */
    private BooleanSupplier rootProbeTimeSpent = () -> false;
    // Where the time of the last search went; written at the root only (see SearchTimeStats).
    private final SearchTimeStats timeStats = new SearchTimeStats();
    // Set by searchRoot when the root position itself has no legal moves (checkmate or
    // stalemate), so iterative deepening can tell a terminal root from a cancelled search.
    private boolean rootTerminal;
    // Optional per-search node budget (null unless go nodes <N> is active).
    private SearchNodeBudget nodeBudget;
    // Optional mate limit in plies for go mate N (0 = none). See setMateLimit.
    private int mateLimitPlies;
    // A table win at the root that was searched instead, because it would complete a repetition.
    private Move repeatingTableMove;

    // Penalty applied to draw-by-repetition and 50-move-rule draws when the side to move
    // has a clear material advantage (> CONTEMPT_THRESHOLD cp).  A positive value makes the
    // engine avoid draws when winning and accept them when losing.  Set via setContempt();
    // defaults to 0 (neutral) so that tests using new Searcher() are unaffected.
    private int contemptCp = 0;

    public Searcher() {
        this(true, true, true, true, true, true);
    }

    public Searcher(boolean moveOrderingEnabled) {
        this(moveOrderingEnabled, true, true, true, true, true);
    }

    Searcher(boolean moveOrderingEnabled, boolean aspirationWindowsEnabled) {
        this(moveOrderingEnabled, aspirationWindowsEnabled, true, true, true, true);
    }

    Searcher(boolean moveOrderingEnabled, boolean aspirationWindowsEnabled, boolean nullMovePruningEnabled) {
        this(moveOrderingEnabled, aspirationWindowsEnabled, nullMovePruningEnabled, true, true, true);
    }

    Searcher(
            boolean moveOrderingEnabled,
            boolean aspirationWindowsEnabled,
            boolean nullMovePruningEnabled,
            boolean lmrEnabled
    ) {
        this(moveOrderingEnabled, aspirationWindowsEnabled, nullMovePruningEnabled, lmrEnabled, true, true);
    }

    Searcher(
            boolean moveOrderingEnabled,
            boolean aspirationWindowsEnabled,
            boolean nullMovePruningEnabled,
            boolean lmrEnabled,
            boolean futilityRazoringEnabled
    ) {
        this(moveOrderingEnabled, aspirationWindowsEnabled, nullMovePruningEnabled, lmrEnabled, futilityRazoringEnabled, true);
    }

    Searcher(
            boolean moveOrderingEnabled,
            boolean aspirationWindowsEnabled,
            boolean nullMovePruningEnabled,
            boolean lmrEnabled,
            boolean futilityRazoringEnabled,
            boolean checkExtensionsEnabled
    ) {
        this(moveOrderingEnabled, aspirationWindowsEnabled, nullMovePruningEnabled, lmrEnabled,
                futilityRazoringEnabled, checkExtensionsEnabled, SearchSwitches.current());
    }

    /**
     * The constructor flags and the JVM level {@link SearchSwitches} are ANDed: a feature runs only when both allow it.
     * Tests pass their own switches here so one feature can be turned off without a new JVM.
     */
    Searcher(
            boolean moveOrderingEnabled,
            boolean aspirationWindowsEnabled,
            boolean nullMovePruningEnabled,
            boolean lmrEnabled,
            boolean futilityRazoringEnabled,
            boolean checkExtensionsEnabled,
            SearchSwitches switches
    ) {
        this.moveOrderingEnabled = moveOrderingEnabled;
        this.aspirationWindowsEnabled = aspirationWindowsEnabled && switches.on(SearchSwitches.Feature.ASPIRATION);
        this.nullMovePruningEnabled = nullMovePruningEnabled && switches.on(SearchSwitches.Feature.NMP);
        this.lmrEnabled = lmrEnabled && switches.on(SearchSwitches.Feature.LMR);
        this.futilityRazoringEnabled = futilityRazoringEnabled;
        this.checkExtensionsEnabled = checkExtensionsEnabled && switches.on(SearchSwitches.Feature.CHECK_EXT);
        this.razoringEnabled = switches.on(SearchSwitches.Feature.RAZORING);
        this.futilityEnabled = switches.on(SearchSwitches.Feature.FUTILITY);
        this.losingCapturePruningEnabled = switches.on(SearchSwitches.Feature.SEE_PRUNE);
        this.singularExtensionsEnabled = switches.on(SearchSwitches.Feature.SINGULAR);
        this.correctionHistoryEnabled = switches.on(SearchSwitches.Feature.CORR_HIST);
        this.quietHistoryUpdatesEnabled = switches.on(SearchSwitches.Feature.QUIET_HIST);
        this.continuationHistoryEnabled = switches.on(SearchSwitches.Feature.CONT_HIST);
        this.quiescenceDeltaPruningEnabled = switches.on(SearchSwitches.Feature.Q_DELTA);
        this.quiescenceSeeEnabled = switches.on(SearchSwitches.Feature.Q_SEE);
        this.partialRootResultEnabled = switches.on(SearchSwitches.Feature.PARTIAL_ROOT);
        this.failHighAnswerEnabled = switches.failHighAnswer();
        this.reverseFutilityEnabled = switches.on(SearchSwitches.Feature.RFP);
        this.lateMovePruningEnabled = switches.on(SearchSwitches.Feature.LMP);
        this.mateVerificationEnabled = switches.on(SearchSwitches.Feature.MATE_VERIFY);
        this.lateQuietStaticEnabled = switches.on(SearchSwitches.Feature.LATE_QUIET_STATIC);
    }

    /**
     * Sets the draw-contempt value in centipawns.
     * When the side to move has a material+PST advantage exceeding {@code CONTEMPT_THRESHOLD},
     * repetition and 50-move-rule draws return {@code -cp} (bad for the winning side).
     * When the side to move is behind by the same margin, they return {@code +cp} (good for
     * the losing side).  Balanced positions always return 0 regardless of this setting.
     * Insufficient-material draws always return 0 (they are genuine draws).
     *
     * @param cp contempt in centipawns; clamped to [0, 200]
     */
    public void setContempt(int cp) {
        this.contemptCp = Math.max(0, Math.min(200, cp));
    }

    public void setMultiPV(int multiPV) {
        this.multiPV = Math.max(1, multiPV);
    }

    /** Uses {@code history} for quiet-move ordering instead of a table private to this searcher. */
    public void setQuietHistory(QuietHistory history) {
        this.quietHistory = history != null ? history : new QuietHistory();
        this.historyHeuristic = this.quietHistory.table();
    }

    public void setSearchMoves(List<Move> searchMoves) {
        this.searchMoves = searchMoves != null ? searchMoves : List.of();
    }

    public void setRootTtMoveHintForTesting(Move rootTtMoveHint) {
        this.rootTtMoveHint = rootTtMoveHint;
    }

    void setSeeEnabledForTesting(boolean seeEnabled) {
        this.seeEnabled = seeEnabled;
    }

    void setPartialRootResultEnabledForTesting(boolean partialRootResultEnabled) {
        this.partialRootResultEnabled = partialRootResultEnabled;
    }

    void setReverseFutilityEnabledForTesting(boolean reverseFutilityEnabled) {
        this.reverseFutilityEnabled = reverseFutilityEnabled;
    }

    void setLateMovePruningEnabledForTesting(boolean lateMovePruningEnabled) {
        this.lateMovePruningEnabled = lateMovePruningEnabled;
    }

    long lateMovePruningSkipsForTesting() {
        return lmpSkips;
    }

    long mateVerificationsForTesting() {
        return mateVerifications;
    }

    long lateQuietStaticSkipsForTesting() {
        return lateQuietStaticSkips;
    }

    // Test-only views of the feature gates. They call the same predicates the search calls, so a test can tell which
    // switch each gate answers to (SearchSwitchExclusivityTest). Nothing here runs during a search.

    boolean canApplyRazoringForTesting(int depth, int alpha, int beta, boolean isPvNode, boolean inCheck, int staticEval) {
        return canApplyRazoring(depth, alpha, beta, isPvNode, inCheck, staticEval);
    }

    boolean canApplyFutilityPruningForTesting(int depth, int alpha, int beta, int staticEval, boolean isPvNode,
                                              boolean sideToMoveInCheck, boolean isQuiet, boolean moveGivesCheck) {
        return canApplyFutilityPruning(depth, alpha, beta, staticEval, isPvNode, sideToMoveInCheck, isQuiet,
                moveGivesCheck);
    }

    boolean canPruneLosingCaptureForTesting(int depth, boolean isLosingCapture, boolean isPvNode,
                                            boolean sideToMoveInCheck, boolean moveGivesCheck) {
        return canPruneLosingCapture(depth, isLosingCapture, isPvNode, sideToMoveInCheck, moveGivesCheck);
    }

    boolean aspirationWindowsEnabledForTesting() {
        return aspirationWindowsEnabled;
    }

    /** True when the correction history holds any non-zero entry, that is, when the search has written to it. */
    boolean correctionHistoryWrittenForTesting() {
        for (int[] side : correctionHistory) {
            for (int value : side) {
                if (value != 0) {
                    return true;
                }
            }
        }
        return false;
    }

    public void setTranspositionTableSizeMb(int sizeMb) {
        transpositionTable.resize(sizeMb);
    }

    /**
     * Replaces this searcher's private transposition table with the supplied shared
     * instance.  Used by Lazy SMP: all helper threads share one TT so each thread's
     * discoveries are immediately visible to the others.
     *
     * <p>The shared TT must already be sized appropriately before injection; calling
     * {@link #setTranspositionTableSizeMb} after this call would resize the shared
     * table for all threads simultaneously.
     *
     * @param tt shared {@link TranspositionTable} to inject; ignored if {@code null}
     */
    public void setSharedTranspositionTable(TranspositionTable tt) {
        if (tt != null) {
            this.transpositionTable = tt;
        }
    }

    public TranspositionTable.TTStats getTranspositionTableStats() {
        return transpositionTable.getStats();
    }

    /** Enables TT probe/hit statistics tracking. Off by default — see {@link TranspositionTable#enableStats()}. */
    void enableTTStats() {
        transpositionTable.enableStats();
    }

    /**
     * Enables pawn-hash statistics tracking in the evaluator. Resets counters.
     * Classical-only: a no-op when a non-classical strategy is active.
     */
    void enablePawnHashStats() {
        if (evaluator instanceof ClassicalEvaluator ce) {
            ce.enablePawnHashStats();
        }
    }

    /**
     * Returns the pawn-hash hit rate [0.0, 1.0] since stats were last enabled.
     * Classical-only: returns 0.0 when a non-classical strategy is active
     * (the concept does not apply — there is no pawn hash to report on).
     */
    double getPawnHashHitRate() {
        return evaluator instanceof ClassicalEvaluator ce ? ce.getPawnHashHitRate() : 0.0;
    }

    /**
     * Resizes the pawn hash table. Classical-only: a no-op when a non-classical
     * strategy is active. See {@link ClassicalEvaluator#setPawnHashSizeMb}.
     */
    public void setPawnHashSizeMb(int mb) {
        if (evaluator instanceof ClassicalEvaluator ce) {
            ce.setPawnHashSizeMb(mb);
        }
    }

    /**
     * Replaces this searcher's evaluator strategy. Defaults to {@link ClassicalEvaluator};
     * falls back to it if {@code strategy} is {@code null}.
     */
    public void setEvaluatorStrategy(EvaluatorStrategy strategy) {
        this.evaluator = strategy != null ? strategy : new ClassicalEvaluator();
        this.razoringForEvaluator = !(evaluator instanceof NnueEvaluator);
        if (instrumentationEnabled && evaluator instanceof NnueEvaluator ne) {
            ne.enableAccumulatorTiming();
        }
    }

    /**
     * Issue #216: opt-in search-time instrumentation (eval-time, NNUE accumulator-
     * update time, PV/cut-node eval frequency) -- off by default, zero added cost
     * to {@link #evaluate}'s hot path unless enabled. Call after {@link
     * #setEvaluatorStrategy} (or call this again after swapping evaluators) so a
     * newly-set {@link NnueEvaluator} also gets accumulator timing enabled.
     */
    public void setInstrumentationEnabled(boolean enabled) {
        this.instrumentationEnabled = enabled;
        if (enabled && evaluator instanceof NnueEvaluator ne) {
            ne.enableAccumulatorTiming();
        }
    }

    public void setSyzygyProber(SyzygyProber prober) {
        this.syzygyProber = prober != null ? prober : new NoOpSyzygyProber();
    }

    public void setSyzygyProbeDepth(int depth) {
        this.syzygyProbeDepth = Math.max(0, depth);
    }

    public void setSyzygy50MoveRule(boolean respect) {
        this.syzygy50MoveRule = respect;
    }

    /** Attaches an optional node budget ({@code null} clears any active budget). */
    public void setNodeBudget(SearchNodeBudget nodeBudget) {
        this.nodeBudget = nodeBudget;
    }

    /**
     * Mate search for {@code go mate N}: the iterative deepening loop ends only when a completed iteration scores a
     * mate delivered by the side to move within {@code moves} moves, that is a score of at least
     * {@code MATE_SCORE - (2 * moves - 1)}. A longer mate, or a mate against the side to move, no longer ends the search,
     * so it goes on to the depth, node, time or stop limit. The check is made once per completed iteration. Zero or a
     * negative value restores the default, where a mate score for either side ends the search.
     */
    public void setMateLimit(int moves) {
        this.mateLimitPlies = moves <= 0 ? 0 : (int) Math.min(2L * moves - 1, MAX_PLY);
    }

    /** True when a mate limit is set and {@code score} is a mate for the side to move within it. */
    public boolean isMateWithinLimit(int score) {
        return mateLimitPlies > 0 && score >= MATE_SCORE - mateLimitPlies;
    }

    public SearchResult searchNodes(Board board, long maxNodes) {
        setNodeBudget(SearchNodeBudget.unshared(maxNodes));
        try {
            return iterativeDeepening(board, MAX_PLY - 1, () -> false);
        } finally {
            setNodeBudget(null);
        }
    }

    /** Time-use counters of the most recent search (see {@link SearchTimeStats}). Valid once that search returned. */
    public SearchTimeStats timeStats() {
        return timeStats;
    }

    /**
     * Node accounting of the last search (a diagnostic, see {@link NodeAccounting}): an immutable copy of the counters
     * joined with the node totals of that search's result.
     */
    public NodeAccounting nodeAccounting(SearchResult result) {
        return new NodeAccounting(result.nodesVisited(), result.quiescenceNodes(), acctAbEntries, acctRootMakes, acctRootReSearches,
                acctAbMakes, acctReSearches,
                acctSingularMakes, acctNullMakes, acctQMakes, acctHorizonToQ, acctRazorQCalls, acctRazorReturns,
                acctRfpCuts, acctTtCuts, acctNullCuts, acctSyzygyReturns, acctDrawOrBoundary, acctAbortReturns,
                acctLegalityMakes);
    }

    public SearchResult searchDepth(Board board, int depth) {
        return iterativeDeepening(board, depth, () -> false);
    }

    public SearchResult iterativeDeepening(Board board, int maxDepth) {
        return iterativeDeepening(board, maxDepth, () -> false);
    }

    public SearchResult iterativeDeepening(Board board, int maxDepth, BooleanSupplier shouldAbort) {
        return iterativeDeepening(board, maxDepth, shouldAbort, shouldAbort, null);
    }

    public SearchResult searchWithTimeManager(Board board, int maxDepth, TimeManager timeManager) {
        timeManager.startNow();
        this.timeManager = timeManager;
        return timedDeepening(board, maxDepth, timeManager::shouldStopSoft, timeManager::shouldStopHard, null);
    }

    /** Iterative deepening on a clock, which {@link #clockExpired} reads while it runs. */
    private SearchResult timedDeepening(Board board, int maxDepth, BooleanSupplier softStop, BooleanSupplier hardStop,
                                        IterationListener listener) {
        clockExpired = timeManager::shouldStopHard;
        rootProbeTimeSpent = timeManager::isBlockingProbeTimeSpent;
        try {
            return iterativeDeepening(board, maxDepth, softStop, hardStop, listener);
        } finally {
            clockExpired = () -> false;
            rootProbeTimeSpent = () -> false;
        }
    }

    public SearchResult searchWithTimeManager(
            Board board,
            int maxDepth,
            TimeManager timeManager,
            BooleanSupplier externalStop,
            IterationListener listener
    ) {
        timeManager.startNow();
        this.timeManager = timeManager;
        BooleanSupplier softStop = () -> externalStop.getAsBoolean() || timeManager.shouldStopSoft();
        // The stop flag is read at every poll. The clock is read at every one of the first 1024 polls, which covers the
        // loop head before the first iteration and the whole of a depth 1 search (about 60 polls from the start
        // position), so the hard limit is enforced inside the first iteration. After that it is read once in 1024
        // polls (about a millisecond of search), because nanoTime costs about thirty times the flag. The unthrottled
        // reads add about 25 microseconds per search. An expired clock stays expired.
        return timedDeepening(board, maxDepth, softStop, throttledHardStop(timeManager, externalStop, new long[1]),
                listener);
    }

    /**
     * Hard stop of the timed path. {@code polls} is the poll counter, a long so that it cannot wrap to a negative value
     * (an int would reach that after about 2^31 polls of a long ponder or movetime search, and the window test below
     * would then read the clock at every poll again). It is a parameter so that a test can seed it.
     */
    static BooleanSupplier throttledHardStop(TimeManager timeManager, BooleanSupplier externalStop, long[] polls) {
        boolean[] expired = {false};
        return () -> externalStop.getAsBoolean() || expired[0]
                || ((polls[0]++ < 1024 || (polls[0] & 1023) == 1) && (expired[0] = timeManager.shouldStopHard()));
    }

    public SearchResult iterativeDeepening(
            Board board,
            int maxDepth,
            BooleanSupplier shouldStopSoft,
            BooleanSupplier shouldStopHard,
            IterationListener listener
    ) {
        return iterativeDeepening(board, maxDepth, 1, shouldStopSoft, shouldStopHard, listener);
    }

    /**
     * Iterative deepening with a configurable start depth.
     * Used by Lazy SMP helper threads to stagger entry depths and reduce
     * redundant shallow-depth work between threads.
     */
    public SearchResult iterativeDeepening(
            Board board,
            int maxDepth,
            int startDepth,
            BooleanSupplier shouldStopSoft,
            BooleanSupplier shouldStopHard,
            IterationListener listener
    ) {

        if (maxDepth < 1) {
            throw new IllegalArgumentException("depth must be >= 1");
        }

        int effectiveMaxDepth = Math.min(maxDepth, MAX_PLY - 1);
        int effectiveStartDepth = Math.max(1, Math.min(startDepth, effectiveMaxDepth));

        // Root change: every public entry point funnels through here, so this is the
        // single place to rebuild any incremental evaluator state from scratch.
        board.markSearchRoot();
        evaluator.reset(board);
        rankRootMoves(board);
        // orderedRootFallback takes a non-empty list as this search's root ordering.
        rootMoveList.clear();
        repeatingTableMove = null;

        Move previousBestMove = null;
        // Best root move of an iteration that was cut off before any depth completed.
        Move partialBestMove = null;
        int bestScore = 0;
        // Whether bestScore is only a lower bound. Only a cut iteration can set it, and it ends the loop.
        boolean lowerBound = false;
        int depthReached = 0;
        List<Move> bestPrincipalVariation = List.of();
        long totalNodes = 0;
        long totalLeafNodes = 0;
        long totalQuiescenceNodes = 0;
        long totalBetaCutoffs = 0;
        long totalFirstMoveCutoffs = 0;
        long totalTtHits = 0;
        long totalNullMoveCutoffs = 0;
        long totalLmrApplications = 0;
        long totalFutilitySkips = 0;
        long totalDeltaPruningSkips = 0;
        long totalEvalNanos = 0;
        long totalPvNodeEvals = 0;
        long totalCutNodeEvals = 0;
        long totalPhase21PvWide = 0;
        long totalPhase21PvNull = 0;
        long totalPhase21NonPvWide = 0;
        long totalPhase21NonPvNull = 0;
        long totalPhase21WideRazoringReturns = 0;
        long totalPhase21WideFutilitySkips = 0;
        long totalPhase21WideLosingCaptureSkips = 0;
        long totalPhase21SiblingAtOrBelowAlpha = 0;
        long totalPhase21SiblingInsideWindow = 0;
        long totalPhase21SiblingAtOrAboveBeta = 0;
        long totalPhase21LmrFailHighs = 0;
        long totalPhase21LmrResearches = 0;
        long totalPhase21RootAtOrBelowAlpha = 0;
        long totalPhase21RootInsideWindow = 0;
        long totalPhase21RootAtOrAboveBeta = 0;
        long totalPhase21ZeroWindowProbes = 0;
        long totalPhase21PvWideZeroWindowProbes = 0;
        long totalPhase21RootWideZeroWindowProbes = 0;
        long totalPhase21FullDepthZeroWindowProbes = 0;
        long totalPhase21FullWindowResearches = 0;
        long totalPhase21FullWindowResearchesPvOwned = 0;
        long totalPhase21RootFullWindowResearches = 0;
        long totalPhase21NonPvRazoringReturns = 0;
        long totalPhase21NonPvFutilitySkips = 0;
        long totalPhase21NonPvLosingCaptureSkips = 0;
        // Issue #216: NNUE accumulator-update cost is tracked inside NnueEvaluator
        // itself (an instance that may persist across many searches), so this
        // search's contribution is a before/after delta rather than a per-pvIndex
        // reset like the counters above. 0 for any evaluator that isn't NnueEvaluator
        // (mirrors the existing evaluator instanceof ClassicalEvaluator passthroughs).
        long accumulatorNanosBefore = evaluator instanceof NnueEvaluator ne ? ne.accumulatorUpdateNanos() : 0L;
        long[] nodesPerDepth = new long[effectiveMaxDepth + 1];

        aborted = false;
        unconfirmedFailHigh = null;
        timeStats.reset();
        long legalityMakesBefore = board.getLegalityMakes();
        acctAbEntries = 0;
        acctRootMakes = 0;
        acctRootReSearches = 0;
        acctReSearches = 0;
        acctAbMakes = 0;
        acctSingularMakes = 0;
        acctNullMakes = 0;
        acctQMakes = 0;
        acctHorizonToQ = 0;
        acctRazorQCalls = 0;
        acctRazorReturns = 0;
        acctRfpCuts = 0;
        acctTtCuts = 0;
        acctNullCuts = 0;
        acctSyzygyReturns = 0;
        acctDrawOrBoundary = 0;
        acctAbortReturns = 0;
        acctLegalityMakes = 0;
        checkExtensionsApplied = 0;
        matingThreatExtensionsApplied = 0;
        singularExtensionsApplied = 0;
        searchStartNanos = System.nanoTime();
        transpositionTable.resetStats();
        java.util.Arrays.fill(staticEvalStack, 0);
        continuation = continuationHistoryEnabled ? quietHistory.continuation() : null;
        bareKingRoot = (board.getWhitePawns() | board.getBlackPawns()) == 0 && NnueEvaluator.classicalOwns(board);

        // Tracks how many consecutive completed depths produced the same best move.
        // Used to scale the soft time limit: stable positions get a discount so the
        // engine stops early; positions where the best move just changed get extra time.
        int stableDepthCount = 0;
        if (timeManager != null) {
            timeManager.setStabilityScale(1.0);
        }

        for (int depth = effectiveStartDepth; depth <= effectiveMaxDepth; depth++) {
            // The soft limit only decides whether to start one more iteration. Before the first completes there is no
            // searched answer to give back, and in a fresh process the setup before this point (class initialisation,
            // the first move generation) can already have used it up, so only the hard stop applies until one does.
            if ((nodeBudget != null && nodeBudget.isExhausted())
                    || (depthReached == 0 ? shouldStopHard : shouldStopSoft).getAsBoolean()) {
                aborted = true;
                break;
            }

            // Snapshot best move before this depth so we can detect stability after.
            Move bestMoveBeforeDepth = previousBestMove;

            seldepth = 0;
            int maxCheckExtensions = getMaxCheckExtensionsForDepth(depth);
            List<Move> excludedMoves = new ArrayList<>();
            boolean depthAborted = false;
            boolean terminalRoot = false;

            long nodesBeforeDepth = totalNodes;
            for (int pvIndex = 0; pvIndex < multiPV; pvIndex++) {
                nodesVisited = 0;
                leafNodes = 0;
                quiescenceNodes = 0;
                betaCutoffs = 0;
                firstMoveCutoffs = 0;
                ttHits = 0;
                nullMoveCutoffs = 0;
                lmrApplications = 0;
                futilitySkips = 0;
                lmpSkips = 0;
                mateVerifications = 0;
                lateQuietStaticSkips = 0;
                deltaPruningSkips = 0;
                evalNanos = 0;
                pvNodeEvals = 0;
                cutNodeEvals = 0;
                phase21PvWide = 0;
                phase21PvNull = 0;
                phase21NonPvWide = 0;
                phase21NonPvNull = 0;
                phase21WideRazoringReturns = 0;
                phase21WideFutilitySkips = 0;
                phase21WideLosingCaptureSkips = 0;
                phase21SiblingAtOrBelowAlpha = 0;
                phase21SiblingInsideWindow = 0;
                phase21SiblingAtOrAboveBeta = 0;
                phase21LmrFailHighs = 0;
                phase21LmrResearches = 0;
                phase21RootAtOrBelowAlpha = 0;
                phase21RootInsideWindow = 0;
                phase21RootAtOrAboveBeta = 0;
                phase21ZeroWindowProbes = 0;
                phase21PvWideZeroWindowProbes = 0;
                phase21RootWideZeroWindowProbes = 0;
                phase21FullDepthZeroWindowProbes = 0;
                phase21FullWindowResearches = 0;
                phase21FullWindowResearchesPvOwned = 0;
                phase21RootFullWindowResearches = 0;
                phase21NonPvRazoringReturns = 0;
                phase21NonPvFutilitySkips = 0;
                phase21NonPvLosingCaptureSkips = 0;
                // pvTable and pvLength are pre-allocated; no per-depth allocation needed.
                RootResult iteration;
                if (pvIndex == 0 && aspirationWindowsEnabled && depth >= 4 && previousBestMove != null) {
                    iteration = searchRootWithAspiration(board, depth, previousBestMove, bestScore, shouldStopHard, maxCheckExtensions, excludedMoves);
                } else {
                    Move preferred = pvIndex == 0 ? previousBestMove : null;
                    iteration = searchRoot(board, depth, preferred, shouldStopHard, -INF, INF, maxCheckExtensions, excludedMoves);
                }

                totalNodes += nodesVisited;
                totalLeafNodes += leafNodes;
                totalQuiescenceNodes += quiescenceNodes;
                totalBetaCutoffs += betaCutoffs;
                totalFirstMoveCutoffs += firstMoveCutoffs;
                totalTtHits += ttHits;
                totalNullMoveCutoffs += nullMoveCutoffs;
                totalLmrApplications += lmrApplications;
                totalFutilitySkips += futilitySkips;
                totalDeltaPruningSkips += deltaPruningSkips;
                totalEvalNanos += evalNanos;
                totalPvNodeEvals += pvNodeEvals;
                totalCutNodeEvals += cutNodeEvals;
                totalPhase21PvWide += phase21PvWide;
                totalPhase21PvNull += phase21PvNull;
                totalPhase21NonPvWide += phase21NonPvWide;
                totalPhase21NonPvNull += phase21NonPvNull;
                totalPhase21WideRazoringReturns += phase21WideRazoringReturns;
                totalPhase21WideFutilitySkips += phase21WideFutilitySkips;
                totalPhase21WideLosingCaptureSkips += phase21WideLosingCaptureSkips;
                totalPhase21SiblingAtOrBelowAlpha += phase21SiblingAtOrBelowAlpha;
                totalPhase21SiblingInsideWindow += phase21SiblingInsideWindow;
                totalPhase21SiblingAtOrAboveBeta += phase21SiblingAtOrAboveBeta;
                totalPhase21LmrFailHighs += phase21LmrFailHighs;
                totalPhase21LmrResearches += phase21LmrResearches;
                totalPhase21RootAtOrBelowAlpha += phase21RootAtOrBelowAlpha;
                totalPhase21RootInsideWindow += phase21RootInsideWindow;
                totalPhase21RootAtOrAboveBeta += phase21RootAtOrAboveBeta;
                totalPhase21ZeroWindowProbes += phase21ZeroWindowProbes;
                totalPhase21PvWideZeroWindowProbes += phase21PvWideZeroWindowProbes;
                totalPhase21RootWideZeroWindowProbes += phase21RootWideZeroWindowProbes;
                totalPhase21FullDepthZeroWindowProbes += phase21FullDepthZeroWindowProbes;
                totalPhase21FullWindowResearches += phase21FullWindowResearches;
                totalPhase21FullWindowResearchesPvOwned += phase21FullWindowResearchesPvOwned;
                totalPhase21RootFullWindowResearches += phase21RootFullWindowResearches;
                totalPhase21NonPvRazoringReturns += phase21NonPvRazoringReturns;
                totalPhase21NonPvFutilitySkips += phase21NonPvFutilitySkips;
                totalPhase21NonPvLosingCaptureSkips += phase21NonPvLosingCaptureSkips;

                if (iteration.bestMove == null) {
                    if (pvIndex == 0) {
                        if (rootTerminal && !iteration.aborted) {
                            // Checkmated or stalemated root (#261): the terminal score is the
                            // exact result. Report it as completed, not as an aborted search.
                            bestScore = iteration.bestScore;
                            depthReached = depth;
                            terminalRoot = true;
                        } else {
                            depthAborted = true;
                        }
                    } else if (iteration.aborted && listener != null) {
                        listener.onIterationAborted(depth, pvIndex + 1);
                    }
                    break;
                }

                if (pvIndex == 0 && !iteration.aborted) {
                    previousBestMove = iteration.bestMove;
                    bestScore = iteration.bestScore;
                    depthReached = depth;
                    bestPrincipalVariation = iteration.principalVariation;
                    timeStats.recordCompletedDepth(depth, timeManager != null
                            ? timeManager.elapsedMs()
                            : (System.nanoTime() - searchStartNanos) / 1_000_000L, totalNodes);
                } else if (pvIndex == 0 && previousBestMove == null && partialBestMove == null) {
                    partialBestMove = iteration.bestMove;
                }

                // A cut-off iteration normally gives its answer back to the previous completed depth. When the cut-off
                // pass had already found a best move with an exact score (isExactRootScore), that move was fully
                // searched at this depth and beat every other root move searched so far, so it is a deeper answer
                // than the previous depth's. The depth reached stays the last completed one. Before any depth is complete it
                // does not replace a table move that is known to draw at least: the moves not yet searched can be better.
                boolean adopted = pvIndex == 0 && iteration.aborted && iteration.exactPartial && partialRootResultEnabled
                        && (depthReached > 0 || repeatingTableMove == null);
                // Neither adopted, nor a move that failed high (lowerBound, see answerOfCutPass), nor the fallback
                // answer of a search that has completed nothing yet.
                boolean discarded = pvIndex == 0 && iteration.aborted && !adopted && !iteration.lowerBound
                        && previousBestMove != null;
                if (adopted) {
                    timeStats.partialRootAdopted = true;
                    timeStats.partialRootChangedMove = previousBestMove != null && !sameMove(iteration.bestMove, previousBestMove);
                }
                if (adopted || iteration.lowerBound) {
                    previousBestMove = iteration.bestMove;
                    bestScore = iteration.bestScore;
                    bestPrincipalVariation = iteration.principalVariation;
                    lowerBound = iteration.lowerBound;
                }

                excludedMoves.add(iteration.bestMove);

                if (listener != null) {
                    long elapsedMs = timeManager != null
                            ? timeManager.searchedMs()
                            : (System.nanoTime() - searchStartNanos) / 1_000_000L;
                    IterationInfo info = new IterationInfo(
                            depth,
                            seldepth,
                            iteration.bestScore,
                            totalNodes,
                            elapsedMs,
                            transpositionTable.hashfull(),
                            iteration.principalVariation,
                            pvIndex + 1,
                            !iteration.aborted,
                            discarded,
                            iteration.lowerBound
                    );
                    listener.onIteration(info);
                }

                if (iteration.aborted) {
                    if (pvIndex == 0) {
                        depthAborted = true;
                    }
                    break;
                }
            }

            if (depthAborted) {
                // Only the first principal variation sets depthAborted, and the loop broke right after it, so
                // nodesVisited is the node count of this aborted iteration across its aspiration passes.
                timeStats.abortedDepth = depth;
                timeStats.abortedIterationNodes = nodesVisited;
                aborted = true;
                break;
            }

            if (terminalRoot) {
                break;
            }

            nodesPerDepth[depth] = totalNodes - nodesBeforeDepth;

            // --- Stability-based soft-limit scaling ---
            // Only active when a TimeManager is present (clock-based search) and once
            // we have at least depth 5 so the best move is reliable.
            if (timeManager != null && depth >= 5 && previousBestMove != null) {
                // Move has no equals(), so Object.equals compared references and never matched: the root move is a
                // fresh object each depth. sameMove compares squares and reaction, as the root ordering does.
                boolean sameMove = bestMoveBeforeDepth != null && sameMove(previousBestMove, bestMoveBeforeDepth);
                if (sameMove) {
                    stableDepthCount++;
                } else {
                    stableDepthCount = 0;
                }
                double scale;
                if (!sameMove) {
                    // Best move just changed — give extra time to resolve the instability.
                    scale = 1.20;
                } else if (stableDepthCount >= 3) {
                    // Stable for 3+ depths — position is clearly resolved, stop earlier.
                    scale = 0.75;
                } else if (stableDepthCount == 2) {
                    // Stable for 2 depths — apply a mild discount.
                    scale = 0.85;
                } else {
                    scale = 1.0;
                }
                timeManager.setStabilityScale(scale);
                timeStats.recordStabilityScale(timeManager.getStabilityScale());
            }

            // Stop before starting the next depth if the soft time budget or node budget is
            // already exceeded after completing this one.
            if ((nodeBudget != null && nodeBudget.isExhausted()) || shouldStopSoft.getAsBoolean()) {
                break;
            }

            // If a forced mate has been confirmed at this depth, there is no
            // benefit to searching deeper — the result cannot improve.
            if (mateLimitPlies > 0 ? isMateWithinLimit(bestScore)
                    : Math.abs(bestScore) >= MATE_SCORE - MAX_PLY) {
                break;
            }
            long elapsedMs = timeManager != null
                    ? timeManager.elapsedMs()
                    : (System.nanoTime() - searchStartNanos) / 1_000_000L;
            long nps = elapsedMs > 0 ? totalNodes * 1000L / elapsedMs : totalNodes;
            double fmcPct = totalBetaCutoffs > 0
                    ? 100.0 * totalFirstMoveCutoffs / totalBetaCutoffs : 0.0;
            double ebfNow = (depth >= 3 && nodesPerDepth[depth - 2] > 0)
                    ? Math.sqrt((double) nodesPerDepth[depth] / nodesPerDepth[depth - 2]) : 0.0;
            long accumulatorNanosNow = (evaluator instanceof NnueEvaluator ne ? ne.accumulatorUpdateNanos() : 0L) - accumulatorNanosBefore;
            double elapsedNanos = elapsedMs * 1_000_000.0;
            double evalPct = elapsedNanos > 0 ? 100.0 * totalEvalNanos / elapsedNanos : 0.0;
            double accPct = elapsedNanos > 0 ? 100.0 * accumulatorNanosNow / elapsedNanos : 0.0;
            LOG.debug(String.format("[BENCH] depth=%d nodes=%d qnodes=%d nps=%d cutoffs=%d firstMoveCutoff%%=%.1f tt_hits=%d ebf=%.2f nmp_cuts=%d lmr_apps=%d fut_skips=%d delta_prune=%d eval_pct=%.1f acc_pct=%.1f pv_evals=%d cut_evals=%d time=%dms",
                    depth, totalNodes, totalQuiescenceNodes, nps,
                    totalBetaCutoffs, fmcPct, totalTtHits, ebfNow,
                    totalNullMoveCutoffs, totalLmrApplications, totalFutilitySkips, totalDeltaPruningSkips,
                    evalPct, accPct, totalPvNodeEvals, totalCutNodeEvals, elapsedMs));
            if (instrumentationEnabled) {
                LOG.debug(String.format("[BENCH] phase21 depth=%d ab_calls=%d pv_wide=%d pv_null=%d nonpv_wide=%d nonpv_null=%d nonpv_wide_razor_returns=%d nonpv_wide_futility_skips=%d nonpv_wide_losing_capture_skips=%d pv_wide_full_window_research_le_alpha=%d pv_wide_full_window_research_inside=%d pv_wide_full_window_research_ge_beta=%d lmr_probes=%d lmr_fail_highs=%d lmr_researches=%d root_wide_full_window_research_le_alpha=%d root_wide_full_window_research_inside=%d root_wide_full_window_research_ge_beta=%d pvs_zero_window_probes=%d pv_wide_zero_window_probes=%d root_wide_zero_window_probes=%d full_depth_zero_window_probes=%d full_window_researches=%d full_window_researches_pv_owned=%d root_full_window_researches=%d nonpv_razor_returns=%d nonpv_futility_skips=%d nonpv_losing_capture_skips=%d",
                        depth, totalPhase21PvWide + totalPhase21PvNull + totalPhase21NonPvWide + totalPhase21NonPvNull,
                        totalPhase21PvWide, totalPhase21PvNull, totalPhase21NonPvWide, totalPhase21NonPvNull,
                        totalPhase21WideRazoringReturns, totalPhase21WideFutilitySkips, totalPhase21WideLosingCaptureSkips,
                        totalPhase21SiblingAtOrBelowAlpha, totalPhase21SiblingInsideWindow, totalPhase21SiblingAtOrAboveBeta,
                        totalLmrApplications, totalPhase21LmrFailHighs, totalPhase21LmrResearches,
                        totalPhase21RootAtOrBelowAlpha, totalPhase21RootInsideWindow, totalPhase21RootAtOrAboveBeta,
                        totalPhase21ZeroWindowProbes, totalPhase21PvWideZeroWindowProbes, totalPhase21RootWideZeroWindowProbes,
                        totalPhase21FullDepthZeroWindowProbes, totalPhase21FullWindowResearches,
                        totalPhase21FullWindowResearchesPvOwned, totalPhase21RootFullWindowResearches,
                        totalPhase21NonPvRazoringReturns, totalPhase21NonPvFutilitySkips, totalPhase21NonPvLosingCaptureSkips));
            }
        }

        // The budget ran out before any iteration completed: a nonterminal root still needs a legal answer.
        // Prefer what the cut-off first iteration had found, then the move the root searches first.
        Move resultMove = previousBestMove;
        if (resultMove == null && aborted) {
            // Nor does an unfinished first iteration outweigh a table move that is known to draw at least.
            resultMove = repeatingTableMove != null ? repeatingTableMove
                    : partialBestMove != null ? partialBestMove : orderedRootFallback(board);
        }

        double ebf = 0.0;
        if (depthReached >= 3 && nodesPerDepth[depthReached - 2] > 0) {
            ebf = Math.sqrt((double) nodesPerDepth[depthReached] / nodesPerDepth[depthReached - 2]);
        }

        long accumulatorNanos = (evaluator instanceof NnueEvaluator ne ? ne.accumulatorUpdateNanos() : 0L) - accumulatorNanosBefore;
        acctLegalityMakes = board.getLegalityMakes() - legalityMakesBefore;

        return new SearchResult(
            resultMove,
            bestScore,
            depthReached,
            bestPrincipalVariation,
            totalNodes,
            totalLeafNodes,
            totalQuiescenceNodes,
            totalNodes > 0 ? (double) totalTtHits / totalNodes : 0.0,
            totalBetaCutoffs,
            totalFirstMoveCutoffs,
            totalTtHits,
            ebf,
            aborted,
            totalNullMoveCutoffs,
            totalLmrApplications,
            totalFutilitySkips,
            totalDeltaPruningSkips,
            totalEvalNanos,
            accumulatorNanos,
            totalPvNodeEvals,
            totalCutNodeEvals,
            lowerBound
        );
    }

    /**
     * Tablebases that can rank the root moves leave only those of the best rank, which are then searched like any root,
     * so mate scores, searchmoves and the clock work as without them. MultiPV shows only the moves that are left.
     */
    private void rankRootMoves(Board board) {
        rootMovesAllowed = searchMoves;
        // Not in a mate search: the moves the tables prefer need not hold the shortest mate, and their scores prove none.
        if (!syzygyProber.isAvailable() || mateLimitPlies > 0
                || Long.bitCount(board.getAllOccupancy()) > syzygyProber.getPieceLimit()) {
            return;
        }
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        if (!searchMoves.isEmpty()) moves.removeIf(m -> !isExcludedMove(m, searchMoves));
        if (!moves.isEmpty() && syzygyProber.rankRootMoves(board, moves)) rootMovesAllowed = moves;
    }

    /**
     * The answer of a search that scored no root move: the move the root searches first, that is the table move of an
     * earlier search when it is legal here, else the first in the move ordering. Respects searchmoves and the
     * table ranking. Null when no move is left (a terminal root). Reads the table, the killers and the quiet history
     * and writes none of them.
     */
    private Move orderedRootFallback(Board board) {
        ArrayList<Move> moves = rootMoveList;
        // A root loop that ran left its ordered list here. It is not ordered again: quiet history and the root's table
        // entry can change while the first move is searched. An empty list means the stop came before the root loop.
        if (moves.isEmpty()) {
            new MovesGenerator(board, moves);
            if (!rootMovesAllowed.isEmpty()) {
                moves.removeIf(m -> !isExcludedMove(m, rootMovesAllowed));
            }
            if (moveOrderingEnabled) {
                Move first = rootFirstMove(rootTtMoveHint, null, transpositionTable.probeData(board.getZobristHash()));
                moveOrderer.orderMoves(board, moves, 0, first, killerMoves, historyHeuristic);
            }
        }
        return moves.isEmpty() ? null : moves.get(0);
    }

    private RootResult searchRootWithAspiration(
            Board board,
            int depth,
            Move preferredMove,
            int previousIterationScore,
            BooleanSupplier shouldStopHard,
            int maxCheckExtensions,
            List<Move> excludedRootMoves
    ) {
        int alpha = Math.max(-INF, previousIterationScore - aspirationInitialDeltaCp);
        int beta = Math.min(INF, previousIterationScore + aspirationInitialDeltaCp);
        int consecutiveFailures = 0;
        unconfirmedFailHigh = null;

        while (true) {
            long nodesBeforePass = nodesVisited;
            RootResult iteration = searchRoot(board, depth, preferredMove, shouldStopHard, alpha, beta, maxCheckExtensions, excludedRootMoves);
            if (iteration.aborted || iteration.bestMove == null) {
                if (iteration.aborted) {
                    timeStats.abortedInResearch = consecutiveFailures > 0;
                    return answerOfCutPass(iteration, preferredMove);
                }
                return iteration;
            }

            boolean failLow = iteration.bestScore <= alpha;
            boolean failHigh = iteration.bestScore >= beta;
            if (!failLow && !failHigh) {
                return iteration;
            }

            // The pass failed and is redone: count it and the nodes it spent.
            if (failLow) {
                timeStats.aspirationFailLows++;
            } else {
                timeStats.aspirationFailHighs++;
                unconfirmedFailHigh = iteration;
            }
            timeStats.aspirationWastedNodes += nodesVisited - nodesBeforePass;

            consecutiveFailures++;
            if (consecutiveFailures >= 2) {
                timeStats.aspirationFullWindowFallbacks++;
                RootResult fullWindow = searchRoot(board, depth, preferredMove, shouldStopHard, -INF, INF, maxCheckExtensions, excludedRootMoves);
                if (fullWindow.aborted) {
                    timeStats.abortedInResearch = true;
                    return answerOfCutPass(fullWindow, preferredMove);
                }
                return fullWindow;
            }

            int widenBy = aspirationInitialDeltaCp << consecutiveFailures;
            if (failLow) {
                alpha = Math.max(-INF, previousIterationScore - widenBy);
            } else {
                beta = Math.min(INF, previousIterationScore + widenBy);
            }
        }
    }

    /**
     * What a cut pass gives back. When the clock made the cut, a move that failed high in an earlier, finished pass of this depth and has not been
     * searched to the end again is the answer, ahead of the previous depth's move and of a lower exact score of another
     * move in the cut pass: it had just beaten the window at this depth. Its score is only a lower bound and is marked as
     * one wherever it is shown.
     *
     * <p>This is the narrow exception to the rule of #356, that a bound from an aborted iteration is never played,
     * allowed by the owner on 2026-12-26 (dev-entries/misc.md, "#356 is amended"). Nothing else of the cut pass may be
     * played unless its score is exact ({@link #isExactRootScore}).
     *
     * <p>The cut pass is returned as it is in four cases besides the switch. The clock has not expired, so a stop command,
     * a cancellation or a node limit made the cut, which the exception does not cover ({@link #clockExpired}). A mate or tablebase score of the move is a
     * distance and not a strength. A move of the cut pass that has already scored above the bound is not outranked by
     * it: "at least 571" does not say "better than 575". And when the move that failed high is the last depth's move, it
     * is played anyway and a bound in place of its score would change no move. That move is searched first in every pass
     * (only a root move hint set by a test goes ahead of it), so while a fail high by it stands the cut pass has finished
     * no move.
     */
    private RootResult answerOfCutPass(RootResult cut, Move lastDepthMove) {
        RootResult failHigh = unconfirmedFailHigh;
        if (failHigh == null || !failHighAnswerEnabled || Math.abs(failHigh.bestScore) >= TB_WIN_SCORE
                || sameMove(failHigh.bestMove, lastDepthMove) || cut.bestScore > failHigh.bestScore
                || !clockExpired.getAsBoolean()) {
            return cut;
        }
        return new RootResult(failHigh.bestMove, failHigh.bestScore, failHigh.principalVariation, true, false, true);
    }

    /**
     * The move ordered first at the root. The root is never stored in the table, so a root entry comes from an earlier
     * search (in play, usually ply 2 of the previous move's search) and does not change during this one. Before this
     * rule the entry outranked the preferred move (the last completed iteration's best) at every later
     * iteration. The entry is used only when there is no preferred move: the first
     * iteration and the MultiPV lines after the first.
     */
    static Move rootFirstMove(Move testHint, Move preferredMove, long rootTtData) {
        if (testHint != null) {
            return testHint;
        }
        if (preferredMove != null) {
            return preferredMove;
        }
        if (rootTtData != TranspositionTable.MISS && TranspositionTable.bestMoveOf(rootTtData) != Move.NONE) {
            int packed = TranspositionTable.bestMoveOf(rootTtData);
            return new Move(Move.from(packed), Move.to(packed), Move.reactionOf(packed));
        }
        return null;
    }

    private RootResult searchRoot(
            Board board,
            int depth,
            Move preferredMove,
            BooleanSupplier shouldStopHard,
            int rootAlpha,
            int rootBeta,
            int maxCheckExtensions,
            List<Move> excludedRootMoves
    ) {
        ArrayList<Move> moves = rootMoveList;
        moves.clear();
        new MovesGenerator(board, moves);
        // Terminal only if the position has no legal moves at all; an empty list after the
        // searchmoves / MultiPV exclusion filters below is not a terminal position.
        rootTerminal = moves.isEmpty() && excludedRootMoves.isEmpty();
        long rootTtData = transpositionTable.probeData(board.getZobristHash());

        if (!rootMovesAllowed.isEmpty()) {
            moves.removeIf(m -> !isExcludedMove(m, rootMovesAllowed));
        }

        if (!excludedRootMoves.isEmpty()) {
            moves.removeIf(m -> isExcludedMove(m, excludedRootMoves));
        }

        // Syzygy DTZ probe at root: if few pieces remain, ask the tablebase for the best move.
        // Not in a mate search: a tablebase score is never a mate score, so "go mate" would not end.
        if (syzygyProber.isAvailable()
                && mateLimitPlies == 0
                && excludedRootMoves.isEmpty()
                && Long.bitCount(board.getAllOccupancy()) <= syzygyProber.getPieceLimit()) {
            DTZResult dtzResult = syzygyProber.probeDTZ(board,
                    () -> rootProbeTimeSpent.getAsBoolean() || shouldStopHard.getAsBoolean());
            if (dtzResult.valid() && dtzResult.bestMoveUci() != null) {
                Move tbMove = findMoveByUci(moves, dtzResult.bestMoveUci());
                // A table win that would complete a repetition is searched instead, so that the win is not
                // given away. When lost or drawn, the repetition is welcome and the table move stands.
                if (tbMove != null) {
                    if (dtzResult.wdl() != WDLResult.WDL.WIN || !completesRepetition(board, tbMove)) {
                        int tbScore = wdlToScore(dtzResult.wdl());
                        return new RootResult(tbMove, tbScore, List.of(tbMove), false);
                    }
                    repeatingTableMove = tbMove;
                }
            }
        }

        if (moves.isEmpty()) {
            if (!excludedRootMoves.isEmpty()) {
                return new RootResult(null, 0, List.of(), false);
            }
            int terminalScore = evaluateTerminal(board, 0);
            return new RootResult(null, terminalScore, List.of(), false);
        }

        prioritizeMove(moves, preferredMove);
        if (moveOrderingEnabled) {
            Move ttMove = rootFirstMove(rootTtMoveHint, preferredMove, rootTtData);
            moveOrderer.orderMoves(board, moves, 0, ttMove, killerMoves, historyHeuristic);
        }

        Move bestMove = null;
        int bestScore = -INF;
        int alpha = rootAlpha;
        int beta = rootBeta;
        pvLength[0] = 0;
        boolean rootInCheck = board.isActiveColorInCheck();
        boolean rootExtensionApplied = checkExtensionsEnabled && rootInCheck && maxCheckExtensions > 0;
        int rootExtensionsUsed = rootExtensionApplied ? 1 : 0;
        int childDepth = rootExtensionApplied ? depth : depth - 1;
        childDepth = Math.max(0, childDepth);

        int rootMoveIndex = 0;
        for (Move move : moves) {
            if ((nodeBudget != null && nodeBudget.isExhausted()) || shouldStopHard.getAsBoolean()) {
                timeStats.abortedRootMovesDone = rootMoveIndex;
                timeStats.abortedRootMovesTotal = moves.size();
                return new RootResult(bestMove, bestScore, buildPrincipalVariation(), true,
                        isExactRootScore(bestMove, bestScore, rootAlpha, rootBeta));
            }

            if (ACCT) acctRootMakes++;
            lineKeys[0] = QuietHistory.key(board.getPiece(move.startSquare), move.targetSquare);
            board.makeMove(move);
            evaluator.onMake(board, move.pack(), board.lastCapturedPiece());
            boolean fullWindowResearch = false;
            int score;
            if (rootMoveIndex == 0) {
                score = -alphaBeta(
                    board,
                    childDepth,
                    1,
                    -beta,
                    -alpha,
                    shouldStopHard,
                    false,
                    rootExtensionsUsed,
                    maxCheckExtensions,
                    false
                );
            } else {
                if (instrumentationEnabled) {
                    phase21ZeroWindowProbes++;
                    phase21FullDepthZeroWindowProbes++;
                    if (beta - alpha > 1) phase21RootWideZeroWindowProbes++;
                }
                score = -alphaBeta(
                        board,
                        childDepth,
                        1,
                        -(alpha + 1),
                        -alpha,
                        shouldStopHard,
                        false,
                        rootExtensionsUsed,
                        maxCheckExtensions,
                        false
                );
                if (!aborted && score > alpha && score < beta) {
                    if (instrumentationEnabled) {
                        phase21FullWindowResearches++;
                        phase21FullWindowResearchesPvOwned++;
                        phase21RootFullWindowResearches++;
                    }
                    if (ACCT) acctRootReSearches++;
                    score = -alphaBeta(
                            board,
                            childDepth,
                            1,
                            -beta,
                            -alpha,
                            shouldStopHard,
                            false,
                            rootExtensionsUsed,
                            maxCheckExtensions,
                            false
                    );
                    fullWindowResearch = true;
                }
            }
            evaluator.onUnmake();
            board.unmakeMove();
            rootMoveIndex++;

            if (aborted) {
                // The move that was being searched did not finish, so it is not counted as done.
                timeStats.abortedRootMovesDone = rootMoveIndex - 1;
                timeStats.abortedRootMovesTotal = moves.size();
                return new RootResult(bestMove, bestScore, buildPrincipalVariation(), true,
                        isExactRootScore(bestMove, bestScore, rootAlpha, rootBeta));
            }

            // This pass has searched the move to the end, so what it says replaces the earlier fail high.
            if (unconfirmedFailHigh != null && sameMove(move, unconfirmedFailHigh.bestMove)) {
                unconfirmedFailHigh = null;
            }

            if (instrumentationEnabled && fullWindowResearch) {
                if (score <= alpha) phase21RootAtOrBelowAlpha++;
                else if (score >= beta) phase21RootAtOrAboveBeta++;
                else phase21RootInsideWindow++;
            }

            if (score > bestScore || bestMove == null) {
                bestScore = score;
                bestMove = move;

                pvTable[0][0] = move.pack();
                int childPvLength = pvLength[1];
                for (int i = 0; i < childPvLength; i++) {
                    pvTable[0][i + 1] = pvTable[1][i];
                }
                pvLength[0] = 1 + childPvLength;
            }

            if (score > alpha) {
                alpha = score;
            }

            if (alpha >= beta) {
                break;
            }
        }

        return new RootResult(bestMove, bestScore, buildPrincipalVariation(), false);
    }

    /**
     * Whether a root move's score is an exact value and not just a bound, given the window of the pass that produced
     * it. The first root move is searched with the whole window, and a later move is searched with a zero window and
     * only gets a full window re-search when it lands strictly inside the window, so a best score strictly between
     * the pass's alpha and beta came from a full window search and is exact. A score at or below alpha is an upper
     * bound (a fail low), one at or above beta a lower bound (a fail high), and a mate or tablebase score is a
     * distance, not a strength, so none of those may replace the previous iteration's answer as a result of the cut pass.
     * The one bound that may decide the move comes from an earlier, finished pass ({@link #answerOfCutPass}), and it
     * stays marked as a bound.
     */
    static boolean isExactRootScore(Move bestMove, int score, int rootAlpha, int rootBeta) {
        return bestMove != null && score > rootAlpha && score < rootBeta && Math.abs(score) < TB_WIN_SCORE;
    }

    private int alphaBeta(
            Board board,
            int depth,
            int ply,
            int alpha,
            int beta,
            BooleanSupplier shouldStopHard,
            boolean previousMoveWasNull,
            int extensionsUsed,
            int maxExtensions,
            boolean inSingularitySearch
    ) {
        boolean isPvNode = beta - alpha > 1;
        // Count every alphaBeta invocation at entry, before horizon/draw/TT/abort
        // returns, including null-move, singularity, LMR and retry calls. Root
        // and direct quiescence calls are excluded; this is not nodesVisited.
        if (instrumentationEnabled) {
            if (isPvNode) {
                if (beta - alpha > 1) phase21PvWide++;
                else phase21PvNull++;
            } else {
                if (beta - alpha > 1) phase21NonPvWide++;
                else phase21NonPvNull++;
            }
        }
        if (ACCT) acctAbEntries++;
        pvLength[ply] = 0;

        if (ply > seldepth) {
            seldepth = ply;
        }

        if ((nodeBudget != null && !nodeBudget.tryConsume()) || shouldStopHard.getAsBoolean()) {
            aborted = true;
            if (ACCT) acctAbortReturns++;
            return alpha;
        }

        // Draw detection: return a contempt-adjusted score for avoidable draws, 0 for genuine draws.
        // (Skip at root so searchRoot always returns a bestMove, never a raw draw score.)
        if (ply > 0) {
            if (board.isInsufficientMaterial()) {
                if (ACCT) acctDrawOrBoundary++;
                return 0; // genuine draw — always neutral
            }
            if (board.isFiftyMoveRuleDraw()) {
                if (ACCT) acctDrawOrBoundary++;
                // FIDE 9.6.2: a move that delivers checkmate wins even when it reaches the
                // 100th halfmove. Only the rare checked-and-clock>=100 node pays for the
                // legal-move check; ordinary nodes keep the O(1) draw test.
                if (board.isActiveColorInCheck() && board.isCheckmate()) {
                    return -MATE_SCORE + ply;
                }
                return contemptScore(board);
            }
            if (board.isRepetitionDraw()) {
                if (ACCT) acctDrawOrBoundary++;
                return contemptScore(board);
            }
        }

        // Draws above are already exact. Past this point a node would index arrays sized for
        // MAX_PLY, so stop here and adjudicate it without searching deeper.
        if (ply >= MAX_SEARCH_PLY) {
            if (ACCT) acctDrawOrBoundary++;
            return boundaryScore(board, ply);
        }

        int effectiveDepth = depth;
        boolean sideToMoveInCheck = board.isActiveColorInCheck();
        int currentExtensionsUsed = extensionsUsed;

        if (checkExtensionsEnabled && sideToMoveInCheck && currentExtensionsUsed < maxExtensions) {
            effectiveDepth = Math.min(MAX_PLY - 1, depth + 1);
            currentExtensionsUsed++;
            checkExtensionsApplied++;
        }

        if (effectiveDepth == 0) {
            // Mating-threat leaf extension: when alpha is already in mate territory
            // (a forced mate was found in another branch), extend 1 ply to check
            // whether this branch also resolves the position — avoids quiet-move
            // horizon blindness near a forced mating sequence.
            if (currentExtensionsUsed < maxExtensions && alpha >= MATE_SCORE - MAX_PLY) {
                effectiveDepth = 1;
                currentExtensionsUsed++;
                matingThreatExtensionsApplied++;
            } else {
                if (ACCT) acctHorizonToQ++;
                return quiescence(board, alpha, beta, ply, 0, shouldStopHard);
            }
        }

        long zobrist = board.getZobristHash();
        int alphaOrig = alpha;
        long ttData = transpositionTable.probeData(zobrist);
        boolean ttHit = ttData != TranspositionTable.MISS;
        // Issue #259: the key has no halfmove clock, so an entry deep enough to reach the fifty-move
        // boundary from here may have been searched at a clock where the rule never fired (or fired
        // where it would not now). Its score is not trusted, neither as a cutoff nor as the basis of a
        // singular-extension test, but its best move still orders the moves below. Repetition draws
        // against the game history are a separate, accepted graph-history effect: the table lives for one
        // game and is cleared on ucinewgame.
        boolean ttScoreUsable = ttHit
                && !fiftyMoveSensitive(board.getHalfmoveClock(), TranspositionTable.depthOf(ttData))
                && !(bareKingRoot && TranspositionTable.depthOf(ttData) > effectiveDepth
                        && transpositionTable.isFromEarlierSearch(ttData));
        Integer ttScore = ttScoreUsable ? applyTtBound(ttData, effectiveDepth, alpha, beta, ply) : null;
        // A PV node that returns an exact score from inside its window has no line below it: pvLength[ply] is still 0,
        // so the printed variation ends at this node, and on a warm table every PV node hits (#267). Such a node is
        // searched instead. A score outside the window (a bound, or an exact score at or beyond alpha or beta) is a
        // fail low or fail high that is not part of the variation, so it still cuts.
        if (ttScore != null && !(isPvNode && ttScore > alpha && ttScore < beta)) {
            ttHits++;
            if (ACCT) acctTtCuts++;
            return ttScore;
        }

        // Syzygy WDL probe in search: return tablebase score for positions with few pieces
        if (syzygyProber.isAvailable()
                && syzygyProber.allowsInteriorProbing()
                && effectiveDepth >= syzygyProbeDepth
                && Long.bitCount(board.getAllOccupancy()) <= syzygyProber.getPieceLimit()) {
            WDLResult wdlResult = syzygyProber.probeWDL(board);
            if (wdlResult.valid()) {
                int tbScore = wdlToScore(wdlResult.wdl());
                if (ACCT) acctSyzygyReturns++;
                return tbScore;
            }
        }

        int staticEval = evaluate(board);
        if (isPvNode) {
            pvNodeEvals++;
        } else {
            cutNodeEvals++;
        }

        // Derive a pawn-structure key for correction history lookup.
        int colorIdx = Piece.isWhite(board.getActiveColor()) ? 0 : 1;
        int pawnKey = (int)(((board.getWhitePawns() ^ board.getBlackPawns()) * 0x9E3779B97F4A7C15L) >>> 52);
        int staticEvalRaw = staticEval;
        // Apply accumulated correction bias (capped at ±32 cp).
        if (correctionHistoryEnabled) {
            staticEval += correctionHistory[colorIdx][pawnKey] / CORRECTION_HISTORY_GRAIN;
        }

        // Improving flag: true when eval is higher than 2 plies ago (same mover).
        // Used to tighten LMR when the position is declining.
        boolean improving = ply >= 2 && !sideToMoveInCheck
                && staticEval > staticEvalStack[ply - 2];
        staticEvalStack[ply] = staticEval;

        // Reverse futility pruning. The draw checks at the top of the node cover insufficient material, the
        // fifty-move rule and repetition only. Stalemate is found by move generation, and the side to move is not
        // in check here, so a stalemated node that is statically far ahead would be returned as a win. Confirm a
        // legal move exists first. The moves are generated again below only on the rare node that has none.
        // staticEvalStack[0] is never written, so `improving` at ply 2 compares against zero and is not used here.
        int reverseFutilityScore = reverseFutilityScore(board, ply, effectiveDepth, alpha, beta, isPvNode,
                sideToMoveInCheck, inSingularitySearch, improving && ply > 2, staticEval);
        if (reverseFutilityScore != NO_REVERSE_FUTILITY_CUT) {
            if (ACCT) acctRfpCuts++;
            return reverseFutilityScore;
        }

        if (canApplyRazoring(effectiveDepth, alpha, beta, isPvNode, sideToMoveInCheck, staticEval)
                && (razoringForEvaluator || NnueEvaluator.classicalOwns(board))) {
            if (ACCT) acctRazorQCalls++;
            int qScore = quiescence(board, alpha, alpha + 1, ply, 0, shouldStopHard);
            if (aborted) {
                if (ACCT) acctAbortReturns++;
                return alpha;
            }

            if (qScore <= alpha) {
                if (ACCT) acctRazorReturns++;
                if (instrumentationEnabled && !isPvNode) phase21NonPvRazoringReturns++;
                if (instrumentationEnabled && !isPvNode && beta - alpha > 1) {
                    phase21WideRazoringReturns++;
                }
                return qScore;
            }
        }

        if (nullMovePruningEnabled && canApplyNullMove(board, effectiveDepth, previousMoveWasNull, beta,
                sideToMoveInCheck, staticEval)) {
            int nullReduction = effectiveDepth > 6 ? 3 : 2;
            if (ACCT) acctNullMakes++;
            lineKeys[ply] = QuietHistory.NO_MOVE;
            Board.NullMoveState nullMoveState = board.makeNullMove();
            evaluator.onMakeNull();
            int nullScore = -alphaBeta(
                    board,
                effectiveDepth - nullReduction - 1,
                    ply + 1,
                    -beta,
                    -beta + 1,
                    shouldStopHard,
                    true,
                currentExtensionsUsed,
                maxExtensions,
                false
            );
            evaluator.onUnmakeNull();
            board.unmakeNullMove(nullMoveState);

            if (aborted) {
                if (ACCT) acctAbortReturns++;
                return alpha;
            }

            if (nullScore >= beta) {
                nullMoveCutoffs++;
                if (ACCT) acctNullCuts++;
                return beta;
            }
        }

        nodesVisited++;

        int poolIdx = Math.min(ply, MOVE_LIST_POOL_SIZE - 1);
        int[] moves = moveListPool[poolIdx];
        int moveCount = MovesGenerator.generate(board, moves);
        int ttMoveInt = ttHit ? TranspositionTable.bestMoveOf(ttData) : Move.NONE;
        int orderPly = Math.min(ply, MAX_PLY - 1);
        // Read before any child is searched: the entries of the earlier plies belong to this line until it returns.
        int onePlyBack = ply >= 1 ? lineKeys[ply - 1] : QuietHistory.NO_MOVE;
        int twoPliesBack = ply >= 2 ? lineKeys[ply - 2] : QuietHistory.NO_MOVE;
        if (moveOrderingEnabled) {
            moveOrderer.orderMoves(board, moves, moveCount, orderPly, ttMoveInt, killerMoves, historyHeuristic,
                    continuation, onePlyBack, twoPliesBack);
        }

        if (moveCount == 0) {
            leafNodes++;
            return evaluateTerminal(board, ply);
        }

        int singularMoveToExtend = Move.NONE;
        if (ttScoreUsable && canAttemptSingularity(effectiveDepth, ttData, inSingularitySearch, sideToMoveInCheck, alpha, beta)) {
            SingularityResult singularity = runSingularitySearch(
                    board,
                    moves,
                    moveCount,
                    TranspositionTable.bestMoveOf(ttData),
                    TranspositionTable.scoreOf(ttData),
                    effectiveDepth,
                    ply,
                    shouldStopHard,
                    currentExtensionsUsed,
                    maxExtensions
            );

            if (aborted) {
                return alpha;
            }

            if (singularity == SingularityResult.ABORTED || aborted) {
                return alpha;
            }

            if (singularity == SingularityResult.SINGULAR) {
                singularMoveToExtend = TranspositionTable.bestMoveOf(ttData);
            }
        }

        int bestScore = -INF;
        int bestMove = Move.NONE;
        int moveIndex = 0;
        // Late move pruning looks at the side that is about to move, and the board's active color changes in makeMove.
        boolean moverHasNonPawnMaterial = hasNonPawnMaterial(board, board.getActiveColor());
        int quietsSeen = 0;
        int quietsTriedCount = 0;
        int[] quietsTriedAtPly = quietsTried[Math.min(ply, MAX_PLY - 1)];
        // Moves skipped by losing-capture or futility pruning. They are kept at the front of the move list, over entries
        // the loop has already passed.
        int skippedCount = 0;
        boolean searchingSkipped = false;
        for (int mi = 0; ; mi++) {
            if (mi == moveCount) {
                // A mated score needs every legal move to lose, so a node may not claim one while moves are skipped
                // (#495). It searches them now, before the score is stored, returned or learned from. The two rules are
                // off in this pass, so it runs at most once.
                if (searchingSkipped || !mustSearchSkippedMoves(skippedCount, bestScore, alpha)) {
                    break;
                }
                mateVerifications++;
                searchingSkipped = true;
                moveCount = skippedCount;
                mi = 0;
            }
            if (searchingSkipped && bestScore > -(MATE_SCORE - MAX_PLY)) {
                break; // one move is not mated, so the claim is gone and the other moves may stay skipped
            }
            int move = moves[mi];
            boolean isQuiet = isQuietMove(board, move);
            boolean isCapture = moveOrderer.isCapture(board, move);
            boolean isKiller = isKillerMove(ply, move);
            boolean isTtMove = ttMoveInt != Move.NONE && move == ttMoveInt;
            // Read ordering score before makeMove. Metadata is owned by this DFS ply,
            // so child ordering cannot overwrite the parent's score vector.
            // Losing captures have score < 0 (LOSING_CAPTURE_BASE + seeScore, where seeScore < 0).
            // This avoids recomputing SEE here — it was already computed during orderMoves.
            // The skipped moves have left their places, so the scores no longer belong to them and are not read.
            boolean isLosingCapture = !searchingSkipped && isCapture && seeEnabled && moveOrderingEnabled
                    && moveOrderer.scoringBufferForPly(orderPly)[mi] < 0;

            // Pruning is decided before the move is made, so a pruned move costs no make, unmake or evaluator update.
            // Every prune is off for a checking move, so each asks "would this prune a quiet-side move?" first and
            // runs the check test only then.
            if (canPruneLosingCapture(
                    effectiveDepth,
                    isLosingCapture,
                    isPvNode,
                    sideToMoveInCheck,
                    false
            ) && !board.givesCheck(move)) {
                if (instrumentationEnabled && !isPvNode) phase21NonPvLosingCaptureSkips++;
                if (instrumentationEnabled && !isPvNode && beta - alpha > 1) {
                    phase21WideLosingCaptureSkips++;
                }
                moves[skippedCount++] = move;
                moveIndex++;
                continue;
            }

            if (isQuiet) {
                quietsSeen++;
                if (canPruneLateQuiet(effectiveDepth, quietsSeen, improving, isPvNode, sideToMoveInCheck, false,
                        isKiller, isTtMove, alpha, beta, bestScore, moverHasNonPawnMaterial)
                        && !board.givesCheck(move)) {
                    lmpSkips++;
                    moveIndex++;
                    continue;
                }
            }

            if (!searchingSkipped && canApplyFutilityPruning(
                    effectiveDepth,
                    alpha,
                    beta,
                    staticEval,
                    isPvNode,
                    sideToMoveInCheck,
                    isQuiet,
                    false
            ) && !board.givesCheck(move)) {
                futilitySkips++;
                if (instrumentationEnabled && !isPvNode) phase21NonPvFutilitySkips++;
                if (instrumentationEnabled && !isPvNode && beta - alpha > 1) {
                    phase21WideFutilitySkips++;
                }
                moves[skippedCount++] = move;
                moveIndex++;
                continue;
            }

            if (canPruneLateQuietOnStatic(effectiveDepth, moveIndex, isQuiet, isKiller, isTtMove, isPvNode,
                    sideToMoveInCheck, false, improving, staticEval, alpha, bestScore, moverHasNonPawnMaterial)
                    && !board.givesCheck(move)) {
                lateQuietStaticSkips++;
                moveIndex++;
                continue;
            }

            if (ACCT) acctAbMakes++;
            lineKeys[ply] = QuietHistory.key(board.getPiece(Move.from(move)), Move.to(move));
            board.makeMove(move);
            evaluator.onMake(board, move, board.lastCapturedPiece());

            boolean moveGivesCheck = board.isActiveColorInCheck();

            // Check for pawn promotion extension after move is made
            int childDepth = effectiveDepth - 1;
            int childExtensionsUsed = currentExtensionsUsed;
            if (shouldApplyPawnPromotionExtension(board, move, moveGivesCheck, currentExtensionsUsed, maxExtensions)) {
                childDepth = Math.min(MAX_PLY - 1, childDepth + 1);
                childExtensionsUsed++;
            }

            if (singularMoveToExtend != Move.NONE
                    && singularMoveToExtend == move
                    && childExtensionsUsed < maxExtensions) {
                childDepth = Math.min(MAX_PLY - 1, childDepth + 1);
                childExtensionsUsed++;
                singularExtensionsApplied++;
            }

            int score;
            boolean fullWindowResearch = false;
            boolean lmrMove = canApplyLmr(effectiveDepth, moveIndex, isQuiet, isKiller, isTtMove, sideToMoveInCheck, moveGivesCheck);
            if (lmrMove) {
                lmrApplications++;
                int reducedDepth = Math.max(1, childDepth - lateMoveReduction(effectiveDepth, moveIndex, improving));

                if (instrumentationEnabled) {
                    phase21ZeroWindowProbes++;
                    if (isPvNode) phase21PvWideZeroWindowProbes++;
                }
                score = -alphaBeta(
                        board,
                        reducedDepth,
                        ply + 1,
                        -(alpha + 1),
                        -alpha,
                        shouldStopHard,
                        false,
                        childExtensionsUsed,
                        maxExtensions,
                        false
                );
                if (!aborted && score > alpha) {
                    if (ACCT) acctReSearches++;
                    if (instrumentationEnabled) phase21LmrFailHighs++;
                    if (instrumentationEnabled) {
                        phase21LmrResearches++;
                        phase21ZeroWindowProbes++;
                        phase21FullDepthZeroWindowProbes++;
                        if (isPvNode) phase21PvWideZeroWindowProbes++;
                    }
                    score = -alphaBeta(
                            board,
                            childDepth,
                            ply + 1,
                            -(alpha + 1),
                            -alpha,
                            shouldStopHard,
                            false,
                            childExtensionsUsed,
                            maxExtensions,
                            false
                    );
                    if (!aborted && isPvNode && score > alpha && score < beta) {
                        if (ACCT) acctReSearches++;
                        if (instrumentationEnabled) {
                            phase21FullWindowResearches++;
                            phase21FullWindowResearchesPvOwned++;
                        }
                        score = -alphaBeta(
                                board,
                                childDepth,
                                ply + 1,
                                -beta,
                                -alpha,
                                shouldStopHard,
                                false,
                                childExtensionsUsed,
                                maxExtensions,
                                false
                        );
                        fullWindowResearch = true;
                    }
                }
            } else if (moveIndex == 0) {
                score = -alphaBeta(
                        board,
                        childDepth,
                        ply + 1,
                        -beta,
                        -alpha,
                        shouldStopHard,
                        false,
                        childExtensionsUsed,
                        maxExtensions,
                        false
                );
            } else {
                if (instrumentationEnabled) {
                    phase21ZeroWindowProbes++;
                    phase21FullDepthZeroWindowProbes++;
                    if (isPvNode) phase21PvWideZeroWindowProbes++;
                }
                score = -alphaBeta(
                        board,
                        childDepth,
                        ply + 1,
                        -(alpha + 1),
                        -alpha,
                        shouldStopHard,
                        false,
                        childExtensionsUsed,
                        maxExtensions,
                        false
                );
                if (!aborted && isPvNode && score > alpha && score < beta) {
                    if (ACCT) acctReSearches++;
                    if (instrumentationEnabled) {
                        phase21FullWindowResearches++;
                        phase21FullWindowResearchesPvOwned++;
                    }
                    score = -alphaBeta(
                            board,
                            childDepth,
                            ply + 1,
                            -beta,
                            -alpha,
                            shouldStopHard,
                            false,
                            childExtensionsUsed,
                            maxExtensions,
                            false
                    );
                    fullWindowResearch = true;
                }
            }

            if (instrumentationEnabled && fullWindowResearch && !lmrMove && isPvNode) {
                if (score <= alpha) phase21SiblingAtOrBelowAlpha++;
                else if (score >= beta) phase21SiblingAtOrAboveBeta++;
                else phase21SiblingInsideWindow++;
            }

            evaluator.onUnmake();
            board.unmakeMove();
            moveIndex++;

            if (aborted) {
                return bestScore == -INF ? alpha : bestScore;
            }

            if (score > bestScore) {
                bestScore = score;
                bestMove = move;

                pvTable[ply][0] = move;
                int childPvLength = pvLength[ply + 1];
                for (int i = 0; i < childPvLength; i++) {
                    pvTable[ply][i + 1] = pvTable[ply + 1][i];
                }
                pvLength[ply] = 1 + childPvLength;
            }

            if (score > alpha) {
                alpha = score;
            }

            if (alpha >= beta) {
                betaCutoffs++;
                if (moveIndex == 1) firstMoveCutoffs++;
                if (moveOrderingEnabled && isQuietMove(board, move)) {
                    storeKillerMove(ply, move);
                    if (quietHistoryUpdatesEnabled) {
                        updateHistory(move, board, depth);
                        for (int q = 0; q < quietsTriedCount; q++) {
                            quietHistory.penalize(board, quietsTriedAtPly[q], depth);
                        }
                    }
                    if (continuation != null) {
                        quietHistory.rewardContinuation(board, move, onePlyBack, twoPliesBack, depth);
                        for (int q = 0; q < quietsTriedCount; q++) {
                            quietHistory.penalizeContinuation(board, quietsTriedAtPly[q], onePlyBack, twoPliesBack, depth);
                        }
                    }
                }
                break;
            }
            if (moveOrderingEnabled && isQuiet && quietsTriedCount < MAX_QUIETS_TRACKED) {
                quietsTriedAtPly[quietsTriedCount++] = move;
            }
        }

        if (bestScore == -INF) {
            return alpha;
        }

        if (!aborted && bestScore != -INF) {
            TTBound bound = resolveBound(bestScore, alphaOrig, beta);
            // Issue #259: a score the fifty-move rule could have shaped is clock-specific, so it is not
            // stored at all; storing it would hand a clock-98 verdict to the same position at clock 0.
            if (!fiftyMoveSensitive(board.getHalfmoveClock(), effectiveDepth)) {
                // Near MAX_SEARCH_PLY the children are cut off by the ply guard, so this node was not
                // searched to effectiveDepth. Record only the depth that actually fit, otherwise a later,
                // shallower visit of the same position would take this score as a full-depth result. (#267)
                int searchedDepth = Math.min(effectiveDepth, MAX_SEARCH_PLY - ply);
                transpositionTable.store(zobrist, bestMove, searchedDepth, scoreToTT(bestScore, ply), bound, bareKingRoot);
            }

            // Update correction history: accumulate how much the search
            // score diverges from the raw static eval for this pawn structure.
            if (correctionHistoryEnabled && !inSingularitySearch && !sideToMoveInCheck) {
                int corrError = bestScore - staticEvalRaw;
                int weight = Math.min(CORRECTION_HISTORY_GRAIN, effectiveDepth * 16);
                correctionHistory[colorIdx][pawnKey] = Math.max(-CORRECTION_HISTORY_MAX,
                        Math.min(CORRECTION_HISTORY_MAX,
                                correctionHistory[colorIdx][pawnKey] + corrError * weight));
            }
        }

        return bestScore;
    }

    private boolean canApplyNullMove(Board board, int depth, boolean previousMoveWasNull, int beta,
                                      boolean inCheck, int staticEval) {
        boolean enoughDepthForNullMove = depth >= nullMoveDepthThreshold;
        boolean hasRemainingDepth = (depth - 2 - 1) > 0; // use minimum R=2 for depth gate
        boolean isMateWindow = Math.abs(beta) >= (MATE_SCORE - MAX_PLY);

        return enoughDepthForNullMove
            && hasRemainingDepth
                && !previousMoveWasNull
                && !inCheck
                && !isMateWindow
            && staticEval >= beta
                && hasNonPawnMaterial(board, board.getActiveColor());
    }

    /**
     * Reverse futility pruning gate. Package-private so the guards can be tested one at a time. It reuses the
     * guards the neighbouring pruning already relies on: no PV node, no check, no singularity verification child
     * (the first-level replies of the excluded-move search carry the flag), and a side to move with non-pawn
     * material (the zugzwang guard of null move). The window must be clear of the mate range and of the tablebase
     * range (tablebase scores sit below the mate range, so {@link #isMateWindow} alone does not cover them), and
     * the node must be clear of the fifty-move horizon that {@link #fiftyMoveSensitive} already models for the table.
     */
    boolean canApplyReverseFutility(Board board, int depth, int alpha, int beta, boolean isPvNode, boolean inCheck,
                                    boolean inSingularitySearch, boolean improving, int staticEval) {
        if (!futilityRazoringEnabled || isPvNode || inCheck || inSingularitySearch) {
            return false;
        }
        if (depth <= 0 || depth > rfpMaxDepth || isMateWindow(alpha, beta) || isTablebaseWindow(alpha, beta)) {
            return false;
        }
        if (Math.abs(staticEval) >= TB_WIN_SCORE - MAX_PLY || !hasNonPawnMaterial(board, board.getActiveColor())) {
            return false;
        }
        if (fiftyMoveSensitive(board.getHalfmoveClock(), depth)) {
            return false;
        }
        return staticEval - reverseFutilityMargin(depth, improving) >= beta;
    }

    /** Margin per remaining ply, one ply less when improving. At depth 1 there is no discount, so it never reaches zero. */
    private int reverseFutilityMargin(int depth, boolean improving) {
        return rfpMargin * (improving && depth > 1 ? depth - 1 : depth);
    }

    private boolean isTablebaseWindow(int alpha, int beta) {
        return Math.abs(alpha) >= TB_WIN_SCORE - MAX_PLY || Math.abs(beta) >= TB_WIN_SCORE - MAX_PLY;
    }

    /**
     * The score reverse futility pruning returns for this node, or {@link #NO_REVERSE_FUTILITY_CUT}. The gate
     * alone is not enough: a node with no legal move and no check is stalemate, which no earlier check in
     * alphaBeta detects, so a legal move must exist before the static eval is trusted as the node's value.
     * The value returned is {@code staticEval - margin}, which the gate guarantees is at least beta. Returning the
     * raw static eval would hand the parent a score that is a whole margin higher than the cut justifies, and a
     * parent whose children were all cut would store that as a tight table bound.
     */
    int reverseFutilityScore(Board board, int ply, int depth, int alpha, int beta, boolean isPvNode, boolean inCheck,
                             boolean inSingularitySearch, boolean improving, int staticEval) {
        if (!reverseFutilityEnabled
                || !canApplyReverseFutility(board, depth, alpha, beta, isPvNode, inCheck, inSingularitySearch,
                        improving, staticEval)) {
            return NO_REVERSE_FUTILITY_CUT;
        }
        return hasLegalMove(board, ply) ? staticEval - reverseFutilityMargin(depth, improving) : NO_REVERSE_FUTILITY_CUT;
    }

    /** True when the side to move has at least one legal move. Uses the node's own move buffer, as boundaryScore does. */
    private boolean hasLegalMove(Board board, int ply) {
        return MovesGenerator.hasLegalMove(board, moveListPool[Math.min(ply, MOVE_LIST_POOL_SIZE - 1)]);
    }

    private boolean canApplyRazoring(int depth, int alpha, int beta, boolean isPvNode,
                                      boolean inCheck, int staticEval) {
        if (!futilityRazoringEnabled || !razoringEnabled || isPvNode) {
            return false;
        }

        if (inCheck || isMateWindow(alpha, beta)) {
            return false;
        }

        if (depth <= 0 || depth > 2) {
            return false;
        }

        int margin = (depth == 1) ? razorMarginDepth1 : razorMarginDepth2;

        return (staticEval + margin) <= alpha;
    }

    private boolean canApplyFutilityPruning(
            int depth,
            int alpha,
            int beta,
            int staticEval,
            boolean isPvNode,
            boolean sideToMoveInCheck,
            boolean isQuiet,
            boolean moveGivesCheck
    ) {
        if (!futilityRazoringEnabled || !futilityEnabled || isPvNode || sideToMoveInCheck || !isQuiet
                || moveGivesCheck) {
            return false;
        }

        if (isMateWindow(alpha, beta)) {
            return false;
        }

        int margin = getFutilityMarginForDepth(depth);
        return margin > 0 && (staticEval + margin) <= alpha;
    }

    /**
     * Late move pruning gate. The quiet move number {@code quietsSeen} (1 based, counting the moves already skipped) is
     * compared with a depth dependent limit. Never at a PV node, in check, for a move that gives check, a killer or the
     * TT move, inside a mate-range window, or when the side to move has only pawns, where zugzwang makes skipping a
     * quiet move unsafe. It also needs a searched move with a score above the mated range first ({@code bestScore}
     * starts at -INF), so a node can never end with every move pruned.
     */
    boolean canPruneLateQuiet(int depth, int quietsSeen, boolean improving, boolean isPvNode, boolean sideToMoveInCheck,
                              boolean moveGivesCheck, boolean isKiller, boolean isTtMove, int alpha, int beta,
                              int bestScore, boolean moverHasNonPawnMaterial) {
        if (!lateMovePruningEnabled || depth < 1 || depth > lmpMaxDepth
                || isPvNode || sideToMoveInCheck || moveGivesCheck || isKiller || isTtMove
                || !moverHasNonPawnMaterial || isMateWindow(alpha, beta)
                || bestScore <= -(MATE_SCORE - MAX_PLY)) {
            return false;
        }
        return quietsSeen > lmpQuietCounts[improving ? 1 : 0][depth];
    }

    /**
     * Late quiet pruning on the static value. A quiet move that late move reductions would reduce is skipped at a node
     * outside the principal variation whose static value, plus {@link #LATE_QUIET_MARGIN_PER_PLY} for each ply left
     * after the reduction, is not above alpha. The margin is 0 when the reduction takes the whole depth, although the
     * reduced search would still have had one ply ({@code reducedDepth} is at least 1). Never for a checking move, a
     * killer or the TT move, in check, when the side to move has only pawns, or with alpha at a mate or tablebase
     * score. It also needs a searched move with a score above the mated range first, so a node never claims to be mated
     * because of moves it skipped. Its own switch turns it off. The {@code lmr} switch turns off reductions only: the
     * rule stays on, and with no reduction taken its margin covers all of {@code depth - 1}.
     */
    boolean canPruneLateQuietOnStatic(int depth, int moveIndex, boolean isQuiet, boolean isKiller, boolean isTtMove,
                                      boolean isPvNode, boolean sideToMoveInCheck, boolean moveGivesCheck,
                                      boolean improving, int staticEval, int alpha, int bestScore,
                                      boolean moverHasNonPawnMaterial) {
        if (!lateQuietStaticEnabled || isPvNode || !moverHasNonPawnMaterial
                || Math.abs(alpha) >= TB_WIN_SCORE - MAX_PLY || bestScore <= -(MATE_SCORE - MAX_PLY)
                || !isReducibleQuiet(depth, moveIndex, isQuiet, isKiller, isTtMove, sideToMoveInCheck, moveGivesCheck)) {
            return false;
        }
        int depthLeft = Math.max(0, depth - 1 - lateMoveReduction(depth, moveIndex, improving));
        return staticEval + LATE_QUIET_MARGIN_PER_PLY * depthLeft <= alpha;
    }

    private boolean canPruneLosingCapture(
            int depth,
            boolean isLosingCapture,
            boolean isPvNode,
            boolean sideToMoveInCheck,
            boolean moveGivesCheck
    ) {
        if (!isLosingCapture || !losingCapturePruningEnabled) {
            return false;
        }

        return depth <= 2
                && !isPvNode
                && !sideToMoveInCheck
                && !moveGivesCheck;
    }

    /**
     * True when a node is about to claim that it is mated although pruning skipped some of its moves. A node with no
     * searched move returns alpha, so alpha is its claim. Only losing-capture and futility pruning can lead here: late
     * move pruning and late quiet pruning need a searched move above the mated range first.
     */
    boolean mustSearchSkippedMoves(int skippedCount, int bestScore, int alpha) {
        return mateVerificationEnabled && skippedCount > 0
                && (bestScore == -INF ? alpha : bestScore) <= -(MATE_SCORE - MAX_PLY);
    }

    private boolean isMateWindow(int alpha, int beta) {
        return Math.abs(alpha) >= (MATE_SCORE - MAX_PLY) || Math.abs(beta) >= (MATE_SCORE - MAX_PLY);
    }

    private int getFutilityMarginForDepth(int depth) {
        return switch (depth) {
            case 1 -> futilityMarginDepth1;
            case 2 -> futilityMarginDepth2;
            default -> 0;
        };
    }

    private boolean hasNonPawnMaterial(Board board, int color) {
        if (Piece.isWhite(color)) {
            return (board.getWhiteRooks() | board.getWhiteKnights() | board.getWhiteBishops() | board.getWhiteQueens()) != 0L;
        } else {
            return (board.getBlackRooks() | board.getBlackKnights() | board.getBlackBishops() | board.getBlackQueens()) != 0L;
        }
    }

    private boolean canApplyLmr(
            int depth,
            int moveIndex,
            boolean isQuiet,
            boolean isKiller,
            boolean isTtMove,
            boolean sideToMoveInCheck,
            boolean moveGivesCheck
    ) {
        return lmrEnabled
                && isReducibleQuiet(depth, moveIndex, isQuiet, isKiller, isTtMove, sideToMoveInCheck, moveGivesCheck);
    }

    /** The moves and nodes late move reductions are made for, whether or not reductions are switched on. */
    private boolean isReducibleQuiet(int depth, int moveIndex, boolean isQuiet, boolean isKiller, boolean isTtMove,
                                     boolean sideToMoveInCheck, boolean moveGivesCheck) {
        return depth >= 3
                && moveIndex >= 4
                && isQuiet
                && !isKiller
                && !isTtMove
                && !sideToMoveInCheck
                && !moveGivesCheck;
    }

    /**
     * Plies taken off a reducible move at {@code moveIndex} (zero based), one more when the node is not improving. None
     * with reductions switched off: the late quiet rule then asks its margin for all of {@code depth - 1}, and the
     * divisor of the reduction table, a parameter of {@code lmr}, does nothing while its feature is off.
     */
    private int lateMoveReduction(int depth, int moveIndex, boolean improving) {
        if (!lmrEnabled) {
            return 0;
        }
        int reduction = lmrReductions[Math.min(depth, MAX_PLY - 1)][Math.min(moveIndex + 1, MAX_LEGAL_MOVES - 1)];
        return improving ? reduction : reduction + 1;
    }

    private boolean canAttemptSingularity(
            int depth,
            long ttData,
            boolean inSingularitySearch,
            boolean sideToMoveInCheck,
            int alpha,
            int beta
    ) {
        if (!singularExtensionsEnabled || inSingularitySearch || sideToMoveInCheck || isMateWindow(alpha, beta)) {
            return false;
        }

        if (depth < singularDepthThreshold || ttData == TranspositionTable.MISS || TranspositionTable.bestMoveOf(ttData) == Move.NONE) {
            return false;
        }

        if (TranspositionTable.depthOf(ttData) < (depth - 3)) {
            return false;
        }

        TTBound bound = TranspositionTable.boundOf(ttData);
        return bound == TTBound.EXACT || bound == TTBound.LOWER_BOUND;
    }

    private SingularityResult runSingularitySearch(
            Board board,
            int[] moves,
            int moveCount,
            int ttMoveInt,
            int ttScore,
            int depth,
            int ply,
            BooleanSupplier shouldStopHard,
            int extensionsUsed,
            int maxExtensions
    ) {
        if (ttMoveInt == Move.NONE) {
            return SingularityResult.NOT_SINGULAR;
        }

        int singularAlpha = ttScore - getSingularMargin(depth);
        int singularBeta = singularAlpha + 1;
        int reducedDepth = Math.max(1, depth / 2);

        boolean searchedAlternative = false;
        for (int i = 0; i < moveCount; i++) {
            int move = moves[i];
            if (move == ttMoveInt) {
                continue;
            }

            searchedAlternative = true;
            if (ACCT) acctSingularMakes++;
            lineKeys[ply] = QuietHistory.key(board.getPiece(Move.from(move)), Move.to(move));
            board.makeMove(move);
            evaluator.onMake(board, move, board.lastCapturedPiece());
            int score = -alphaBeta(
                    board,
                    Math.max(0, reducedDepth - 1),
                    ply + 1,
                    -singularBeta,
                    -singularAlpha,
                    shouldStopHard,
                    false,
                    extensionsUsed,
                    maxExtensions,
                    true
            );
            evaluator.onUnmake();
            board.unmakeMove();

            if (aborted) {
                return SingularityResult.ABORTED;
            }

            if (score >= singularBeta) {
                return SingularityResult.NOT_SINGULAR;
            }
        }

        return searchedAlternative ? SingularityResult.SINGULAR : SingularityResult.NOT_SINGULAR;
    }

    private int[][] precomputeLmrReductions() {
        // Formula: R = max(1, floor(1 + log2(depth) * log2(moveIndex) / 2))
        // log2(x) = ln(x) / ln(2).  Rewritten in terms of natural log:
        //   R = max(1, floor(1 + ln(depth)*ln(moveIndex) / lmrLogDivisor))
        int[][] reductions = new int[MAX_PLY][MAX_LEGAL_MOVES];
        for (int depth = 1; depth < MAX_PLY; depth++) {
            for (int moveIndex = 1; moveIndex < MAX_LEGAL_MOVES; moveIndex++) {
                int reduction = Math.max(
                        1,
                        (int) (1.0 + (LN[depth] * LN[moveIndex]) / lmrLogDivisor)
                );
                reductions[depth][moveIndex] = reduction;
            }
        }
        return reductions;
    }

    private boolean isKillerMove(int ply, int move) {
        if (ply < 0 || ply >= MAX_PLY) {
            return false;
        }

        return (killerMoves[ply][0] != Move.NONE && killerMoves[ply][0] == move)
                || (killerMoves[ply][1] != Move.NONE && killerMoves[ply][1] == move);
    }

    int getLmrReductionForTesting(int depth, int moveIndexOneBased) {
        int safeDepth = Math.max(0, Math.min(depth, MAX_PLY - 1));
        int safeMoveIndex = Math.max(0, Math.min(moveIndexOneBased, MAX_LEGAL_MOVES - 1));
        return lmrReductions[safeDepth][safeMoveIndex];
    }

    int[] lineKeysForTesting() {
        return lineKeys;
    }

    /** Number of times a verified-singular TT move received its extra ply since the last search began. */
    long singularExtensionsAppliedForTesting() {
        return singularExtensionsApplied;
    }

    int getSingularMarginForTesting(int depth) {
        return getSingularMargin(depth);
    }

    boolean canAttemptSingularityForTesting(int depth, long ttData, boolean inSingularitySearch, boolean sideToMoveInCheck) {
        return canAttemptSingularity(depth, ttData, inSingularitySearch, sideToMoveInCheck, -10_000, 10_000);
    }

    long getCheckExtensionsAppliedForTesting() {
        return checkExtensionsApplied;
    }

    long getMatingThreatExtensionsAppliedForTesting() {
        return matingThreatExtensionsApplied;
    }

    int getMaxCheckExtensionsForTesting(int initialDepth) {
        return getMaxCheckExtensionsForDepth(initialDepth);
    }

    private int getMaxCheckExtensionsForDepth(int initialDepth) {
        if (initialDepth <= 1) {
            return 0;
        }
        return Math.min(MAX_CHECK_EXTENSIONS, Math.max(0, initialDepth / 2));
    }

    private int getSingularMargin(int depth) {
        return depth * singularMarginPerPly + singularExtensionMargin;
    }

    private boolean shouldApplyPawnPromotionExtension(
            Board board,
            int move,
            boolean moveGivesCheck,
            int extensionsUsed,
            int maxExtensions
    ) {
        if (extensionsUsed >= maxExtensions) {
            return false;
        }

        if (moveGivesCheck) {
            return false;
        }

        int targetSquare = Move.to(move);
        int targetPiece = board.getPiece(targetSquare);
        
        if (Piece.type(targetPiece) != Piece.Pawn) {
            return false;
        }

        // Check if pawn is on 7th rank (white) or 2nd rank (black)
        int rankIndex = targetSquare / 8;
        boolean isWhitePawnOn7thRank = Piece.isWhite(targetPiece) && rankIndex == 1;
        boolean isBlackPawnOn2ndRank = Piece.isBlack(targetPiece) && rankIndex == 6;
        
        if (!isWhitePawnOn7thRank && !isBlackPawnOn2ndRank) {
            return false;
        }

        // The extension is tied to the SEE switch with the rest of the SEE-dependent logic. There used to
        // be a second condition here, evaluateSquareOccupation(board, targetSquare) >= 0, meant as "the
        // advance is not immediately losing". The checks above leave only a pawn that has just reached
        // its seventh rank, which cannot be a promotion square, so the value is 100 - bestReplyGain with
        // bestReplyGain at most the pawn's own value (the promotion bonus only applies to a capture on
        // the last rank). That makes it never negative: a pawn that hangs for nothing scores 0 and passed. The condition was always true, so it is removed rather than kept
        // as a gate that looks like one. A gate that really rejects hanging pawns would change the search
        // tree and is a separate strength experiment (#267).
        return seeEnabled;
    }

    int getFutilityMarginForTesting(int depth) {
        return getFutilityMarginForDepth(depth);
    }

    int getRazorMarginForTesting() {
        return razorMarginDepth1;
    }

    /**
     * The override-file keys with the value of the Searcher field each one feeds (#409), read from this instance's own
     * fields. A test compares it with the values it set, which catches a field filled from the wrong key. Nothing here
     * runs during a search.
     */
    java.util.Map<String, Integer> searchConstantsForTesting() {
        java.util.Map<String, Integer> m = new java.util.LinkedHashMap<>();
        m.put("RFP_MAX_DEPTH", rfpMaxDepth);
        m.put("RFP_MARGIN", rfpMargin);
        m.put("FUTILITY_MARGIN_DEPTH_1", futilityMarginDepth1);
        m.put("FUTILITY_MARGIN_DEPTH_2", futilityMarginDepth2);
        m.put("RAZOR_MARGIN_DEPTH_1", razorMarginDepth1);
        m.put("RAZOR_MARGIN_DEPTH_2", razorMarginDepth2);
        m.put("LMP_MAX_DEPTH", lmpMaxDepth);
        m.put("LMP_COUNT_1", lmpQuietCounts[0][1]);
        m.put("LMP_COUNT_2", lmpQuietCounts[0][2]);
        m.put("LMP_COUNT_3", lmpQuietCounts[0][3]);
        m.put("LMP_IMPROVING_COUNT_1", lmpQuietCounts[1][1]);
        m.put("LMP_IMPROVING_COUNT_2", lmpQuietCounts[1][2]);
        m.put("LMP_IMPROVING_COUNT_3", lmpQuietCounts[1][3]);
        m.put("NULL_MOVE_DEPTH_THRESHOLD", nullMoveDepthThreshold);
        m.put("LMR_LOG_DIVISOR_X100", (int) Math.round(lmrLogDivisor * 100.0));
        m.put("ASPIRATION_INITIAL_DELTA_CP", aspirationInitialDeltaCp);
        m.put("SINGULAR_DEPTH_THRESHOLD", singularDepthThreshold);
        m.put("SINGULAR_MARGIN_PER_PLY", singularMarginPerPly);
        m.put("SINGULAR_EXTENSION_MARGIN", singularExtensionMargin);
        m.put("DELTA_MARGIN", deltaMargin);
        m.put("DELTA_MIN_PIECE_COUNT", deltaMinPieceCount);
        return m;
    }

    boolean shouldApplyQuiescenceDepthCapForTesting(int qPly, boolean inCheck) {
        return shouldApplyQuiescenceDepthCap(qPly, inCheck);
    }

    /** Test accessor for quiescence — runs a single Q-search call with a no-abort supplier. */
    int quiescenceForTesting(Board board, int alpha, int beta, int qPly) {
        return quiescence(board, alpha, beta, 0, qPly, () -> false);
    }

    /**
     * Convert a root-relative mate score to a node-relative score for TT storage.
     * Non-mate scores pass through unchanged.
     * Root-relative: MATE_SCORE - plyOfCheckmate (from root). After adjustment the
     * stored value encodes plies-to-mate from THIS node, making it portable across
     * different plies where the same position is revisited in a later iteration.
     */
    static int scoreToTT(int score, int ply) {
        if (score >= MATE_SCORE - MAX_PLY) return score + ply;
        if (score <= -(MATE_SCORE - MAX_PLY)) return score - ply;
        return score;
    }

    /**
     * Convert a node-relative mate score retrieved from the TT back to a root-relative
     * score. Non-mate scores pass through unchanged.
     */
    static int scoreFromTT(int score, int ply) {
        if (score >= MATE_SCORE - MAX_PLY) return score - ply;
        if (score <= -(MATE_SCORE - MAX_PLY)) return score + ply;
        return score;
    }

    /**
     * True when a score for a node at {@code halfmoveClock} searched {@code depth} plies deep could have been
     * decided by the fifty-move rule, which the transposition-table key does not contain. Such a score must
     * neither be stored nor trusted across clocks (issue #259). The rule is checked on entry to every
     * {@code alphaBeta} node, so the deepest clock a subtree can see is {@code halfmoveClock + depth} plus
     * the extensions on the path, and captures and pawn moves only lower it. The extension allowance is the
     * largest any search can have ({@link #MAX_CHECK_EXTENSIONS}), not the current iteration's: entries
     * outlive the iteration, the {@code go} command and the helper thread that stored them, so a bound that
     * depends on who is asking would trust a deep entry stored under a large allowance at a shallow
     * iteration with a small one. Quiescence checks the rule too, and the quiet check evasions it can add are
     * not counted here.
     */
    static boolean fiftyMoveSensitive(int halfmoveClock, int depth) {
        return halfmoveClock + depth + MAX_CHECK_EXTENSIONS >= 100;
    }

    Integer applyTtBound(long ttData, int depth, int alpha, int beta, int ply) {
        if (ttData == TranspositionTable.MISS || TranspositionTable.depthOf(ttData) < depth) {
            return null;
        }
        int storedScore = TranspositionTable.scoreOf(ttData);

        // Issue #287: TT keys omit repetition history, so a cached mate-range cutoff of either
        // sign can bypass a descendant repetition draw. Check the stored score before ply
        // adjustment so even deep probe plies (distance + ply > MAX_PLY) cannot slip below
        // the threshold, while leaving the probed TT best move in place for move ordering.
        if (Math.abs(storedScore) >= MATE_SCORE - MAX_PLY) {
            return null;
        }
        int score = scoreFromTT(storedScore, ply);
        return switch (TranspositionTable.boundOf(ttData)) {
            case EXACT -> score;
            case LOWER_BOUND -> (score >= beta) ? score : null;
            case UPPER_BOUND -> (score <= alpha) ? score : null;
        };
    }

    private TTBound resolveBound(int bestScore, int alphaOrig, int beta) {
        if (bestScore <= alphaOrig) {
            return TTBound.UPPER_BOUND;
        }
        if (bestScore >= beta) {
            return TTBound.LOWER_BOUND;
        }
        return TTBound.EXACT;
    }

    private int quiescence(Board board, int alpha, int beta, int ply, int qPly, BooleanSupplier shouldStopHard) {
        quiescenceNodes++;

        if (ply > seldepth) {
            seldepth = ply;
        }

        if ((nodeBudget != null && !nodeBudget.tryConsume()) || shouldStopHard.getAsBoolean()) {
            aborted = true;
            return alpha;
        }

        // Alpha-beta checks the fifty-move rule at entry to quiescence. Deeper, only a check evasion can leave the clock
        // running, because every other move searched here is a capture or a pawn move. A mate given by that evasion
        // stands, and so does a stalemate, so the rare node at clock 100 looks for a legal move before it takes the draw.
        if (qPly > 0 && board.isFiftyMoveRuleDraw()) {
            if (hasLegalMove(board, ply)) {
                return contemptScore(board);
            }
            leafNodes++;
            return evaluateTerminal(board, ply);
        }

        // Alpha-beta checks repetition at entry to quiescence. Evasions can repeat deeper in the line.
        if (qPly > 0 && board.isRepetitionDraw()) {
            return contemptScore(board);
        }

        boolean inCheck = board.isActiveColorInCheck(); // O(1) — no move generation

        // Q-search ply limit: once we've gone MAX_Q_DEPTH extra plies past the main
        // search frontier, return a static eval. Prevents explosion on tactical positions
        // with many long capture/check chains (e.g., CPW pos4).
        // Never apply this cap while in check: legal evasions must still be searched.
        if (shouldApplyQuiescenceDepthCap(qPly, inCheck)) {
            return evaluate(board);
        }

        if (inCheck) {
            // Must search all legal evasions; no stand-pat (king in check = must evade or be mated)
            int poolIdxQ = Math.min(ply, MOVE_LIST_POOL_SIZE - 1);
            int[] legalMoves = moveListPool[poolIdxQ];
            int legalCount = MovesGenerator.generate(board, legalMoves);
            if (legalCount == 0) {
                leafNodes++;
                return evaluateTerminal(board, ply); // checkmate
            }

            int bestScore = -MATE_SCORE;
            for (int qi = 0; qi < legalCount; qi++) {
                int move = legalMoves[qi];
                if (ACCT) acctQMakes++;
                board.makeMove(move);
                evaluator.onMake(board, move, board.lastCapturedPiece());
                int score = -quiescence(board, -beta, -alpha, ply + 1, qPly + 1, shouldStopHard);
                evaluator.onUnmake();
                board.unmakeMove();

                if (aborted) {
                    return bestScore;
                }
                if (score > bestScore) {
                    bestScore = score;
                }
                if (score > alpha) {
                    alpha = score;
                }
                if (alpha >= beta) {
                    break;
                }
            }
            return bestScore;
        }

        int standPat = evaluate(board);
        if (standPat >= beta) {
            leafNodes++;
            return standPat;
        }
        if (standPat > alpha) {
            alpha = standPat;
        }

        // Delta pruning: enabled when not in a mate window and enough pieces remain
        // to avoid endgame horizon errors (e.g. KBvKN or KBNK insufficient-material cases).
        boolean deltaPruningAllowed = quiescenceDeltaPruningEnabled && !isMateWindow(alpha, beta)
                && Long.bitCount(board.getAllOccupancy()) > deltaMinPieceCount;

        // Node-level big-delta check: if even capturing the most valuable piece
        // plus the safety margin cannot raise alpha, skip move generation entirely.
        // A pawn on its seventh rank can promote as well, which adds the queen-for-pawn swing on top of
        // the best capture, and the per-move checks below already exempt promotions (#267).
        if (deltaPruningAllowed) {
            int bigDelta = DELTA_PIECE_VALUES[Piece.Queen] + deltaMargin;
            if (activeSideHasPawnOnSeventh(board)) {
                bigDelta += DELTA_PIECE_VALUES[Piece.Queen] - DELTA_PIECE_VALUES[Piece.Pawn];
            }
            if (standPat + bigDelta < alpha) {
                // The stalemate guard below is never reached from here, so it is applied here as well.
                if (Long.bitCount(board.getAllOccupancy()) <= 8 && !hasLegalMove(board, ply)) {
                    return 0; // stalemate
                }
                return standPat;
            }
        }

        int poolIdxQq = Math.min(ply, MOVE_LIST_POOL_SIZE - 1);
        int[] allQMoves = moveListPool[poolIdxQq];

        // ---- Stage 1: non-pawn captures and knight/rook/bishop/queen captures ----
        // Pawn captures are deferred to stage 2 so we can skip them entirely if a
        // beta cutoff fires here (saving ~10% Q-node cost in piece-rich positions).
        int stage1Raw = MovesGenerator.generateNonPawnCaptures(board, allQMoves);
        // Apply SEE filter: remove losing captures; always keep queen promotions.
        int qCount = 0;
        for (int i = 0; i < stage1Raw; i++) {
            int qm = allQMoves[i];
            if (seeEnabled && quiescenceSeeEnabled && moveOrderer.isCapture(board, qm)
                    && staticExchangeEvaluator.evaluate(board, qm) < 0) {
                continue;
            }
            allQMoves[qCount++] = qm;
        }

        int bestScore = standPat;
        for (int qi = 0; qi < qCount; qi++) {
            int move = allQMoves[qi];
            // Per-move delta pruning: skip non-promotion captures whose material gain
            // plus the safety margin still cannot raise alpha.
            if (deltaPruningAllowed && !Move.isPromotion(move)) {
                int captureGain = capturedPieceValueForDelta(board, move);
                if (standPat + captureGain + deltaMargin <= alpha) {
                    deltaPruningSkips++;
                    continue;
                }
            }

            if (ACCT) acctQMakes++;
            board.makeMove(move);
            evaluator.onMake(board, move, board.lastCapturedPiece());
            int score = -quiescence(board, -beta, -alpha, ply + 1, qPly + 1, shouldStopHard);
            evaluator.onUnmake();
            board.unmakeMove();

            if (aborted) {
                return bestScore;
            }
            if (score > bestScore) {
                bestScore = score;
            }
            if (score > alpha) {
                alpha = score;
            }
            if (alpha >= beta) {
                // Beta cutoff from non-pawn captures: skip pawn capture generation entirely.
                return bestScore;
            }
        }

        // ---- Stage 2: pawn captures and quiet pawn promotions ----
        // Only reached when stage 1 didn't produce a beta cutoff.
        int pawnStart = qCount;
        int pawnEnd   = MovesGenerator.appendPawnCaptures(board, allQMoves, pawnStart);
        // SEE filter: pawn captures in allQMoves[pawnStart..pawnEnd) written back in-place.
        int totalCount = pawnStart;
        for (int i = pawnStart; i < pawnEnd; i++) {
            int qm = allQMoves[i];
            if (seeEnabled && quiescenceSeeEnabled && moveOrderer.isCapture(board, qm)
                    && staticExchangeEvaluator.evaluate(board, qm) < 0) {
                continue;
            }
            allQMoves[totalCount++] = qm;
        }

        if (totalCount == 0) {
            // Stalemate guard: in endings with few pieces, verify that at least one quiet
            // move is available before returning stand-pat. Without this, a stalemated side
            // returns standPat (large negative) instead of 0.
            // Gate: only pay the full move-generation cost when ≤ 8 total pieces remain.
            if (Long.bitCount(board.getAllOccupancy()) <= 8) {
                int allCount = MovesGenerator.generate(board, allQMoves);
                if (allCount == 0) {
                    leafNodes++;
                    return 0; // stalemate
                }
            }
            leafNodes++;
            return standPat;
        }

        for (int qi = pawnStart; qi < totalCount; qi++) {
            int move = allQMoves[qi];
            if (deltaPruningAllowed && !Move.isPromotion(move)) {
                int captureGain = capturedPieceValueForDelta(board, move);
                if (standPat + captureGain + deltaMargin <= alpha) {
                    deltaPruningSkips++;
                    continue;
                }
            }

            if (ACCT) acctQMakes++;
            board.makeMove(move);
            evaluator.onMake(board, move, board.lastCapturedPiece());
            int score = -quiescence(board, -beta, -alpha, ply + 1, qPly + 1, shouldStopHard);
            evaluator.onUnmake();
            board.unmakeMove();

            if (aborted) {
                return bestScore;
            }
            if (score > bestScore) {
                bestScore = score;
            }
            if (score > alpha) {
                alpha = score;
            }
            if (alpha >= beta) {
                break;
            }
        }

        return bestScore;
    }

    private boolean shouldApplyQuiescenceDepthCap(int qPly, boolean inCheck) {
        return qPly >= (inCheck ? MAX_Q_DEPTH + MAX_Q_CHECK_EXTENSION : MAX_Q_DEPTH);
    }

    /** Square 0 is a8, so rank 7 is bits 8-15 for White and rank 2 is bits 48-55 for Black. */
    private static boolean activeSideHasPawnOnSeventh(Board board) {
        return board.getActiveColor() == Piece.White
                ? (board.getWhitePawns() & 0x000000000000FF00L) != 0L
                : (board.getBlackPawns() & 0x00FF000000000000L) != 0L;
    }

    private int capturedPieceValueForDelta(Board board, int move) {
        if (Move.isEnPassant(move)) {
            return DELTA_PIECE_VALUES[Piece.Pawn];
        }
        int captured = board.getPiece(Move.to(move));
        if (captured == Piece.None) {
            return 0;
        }
        return DELTA_PIECE_VALUES[Piece.type(captured)];
    }

    /**
     * Score of a node that sits at {@link #MAX_SEARCH_PLY}: exact for checkmate and stalemate (a legal
     * move test, run only at this ply), the static evaluation otherwise.
     */
    private int boundaryScore(Board board, int ply) {
        int[] moves = moveListPool[Math.min(ply, MOVE_LIST_POOL_SIZE - 1)];
        if (MovesGenerator.generate(board, moves) == 0) {
            leafNodes++;
            return evaluateTerminal(board, ply);
        }
        return evaluate(board);
    }

    /**
     * Score of a node with no legal move. Every caller has just generated the legal moves and found none,
     * so only the check state decides between mate and stalemate. Board.isCheckmate() would build a new
     * MovesGenerator and both move lists to rediscover that. (#270)
     */
    private int evaluateTerminal(Board board, int ply) {
        return board.isActiveColorInCheck() ? -MATE_SCORE + ply : 0;
    }

    private int evaluate(Board board) {
        if (!instrumentationEnabled) {
            return evaluator.evaluate(board);
        }
        long start = System.nanoTime();
        int result = evaluator.evaluate(board);
        evalNanos += System.nanoTime() - start;
        return result;
    }

    /**
     * Returns the draw score adjusted for contempt.
     * Uses the incrementally maintained MG material+PST score (O(1), already computed by Board).
     * <ul>
     *   <li>If the side to move is winning by &gt; CONTEMPT_THRESHOLD: returns {@code -contemptCp}
     *       (draw is bad for them — engine avoids it).</li>
     *   <li>If the side to move is losing by &gt; CONTEMPT_THRESHOLD: returns {@code +contemptCp}
     *       (draw is acceptable for them — engine accepts it).</li>
     *   <li>Otherwise: returns 0 (balanced — no contempt distortion).</li>
     * </ul>
     */
    private int contemptScore(Board board) {
        if (contemptCp == 0) return 0;
        // incMgScore is white-positive; flip sign for black to get side-to-move advantage.
        int incMg = board.getIncMgScore();
        int sideToMoveAdv = Piece.isWhite(board.getActiveColor()) ? incMg : -incMg;
        if (sideToMoveAdv >  EvalParams.CONTEMPT_THRESHOLD) return -contemptCp;
        if (sideToMoveAdv < -EvalParams.CONTEMPT_THRESHOLD) return  contemptCp;
        return 0;
    }

    /** True when the root move {@code move} draws by repetition, which one ply from the root means a third occurrence. */
    private static boolean completesRepetition(Board board, Move move) {
        board.makeMove(move);
        boolean draw = board.isRepetitionDraw();
        board.unmakeMove();
        return draw;
    }

    private int wdlToScore(WDLResult.WDL wdl) {
        if (wdl == null) {
            return 0;
        }
        return switch (wdl) {
            case WIN -> TB_WIN_SCORE;
            case LOSS -> TB_LOSS_SCORE;
            case DRAW -> 0;
        };
    }

    private Move findMoveByUci(List<Move> moves, String uci) {
        if (uci == null || uci.length() < 4) {
            return null;
        }
        int fromFile = uci.charAt(0) - 'a';
        int fromRank = uci.charAt(1) - '1';
        int toFile = uci.charAt(2) - 'a';
        int toRank = uci.charAt(3) - '1';
        // Convert a1=0 algebraic to a8=0 internal convention
        int fromSquare = (7 - fromRank) * 8 + fromFile;
        int toSquare = (7 - toRank) * 8 + toFile;

        String promoReaction = null;
        if (uci.length() > 4) {
            promoReaction = switch (uci.charAt(4)) {
                case 'q' -> "promote-q";
                case 'r' -> "promote-r";
                case 'b' -> "promote-b";
                case 'n' -> "promote-n";
                default -> null;
            };
        }

        for (Move move : moves) {
            if (move.startSquare == fromSquare && move.targetSquare == toSquare) {
                if (promoReaction == null || promoReaction.equals(move.reaction)) {
                    return move;
                }
            }
        }
        return null;
    }

    private void prioritizeMove(List<Move> moves, Move preferredMove) {
        if (preferredMove == null || moves.isEmpty()) {
            return;
        }

        int index = -1;
        for (int i = 0; i < moves.size(); i++) {
            if (sameMove(moves.get(i), preferredMove)) {
                index = i;
                break;
            }
        }

        if (index > 0) {
            Collections.swap(moves, 0, index);
        }
    }

    boolean shouldIncludeInQuiescenceForTesting(Board board, Move move) {
        return shouldIncludeInQuiescence(board, move.pack());
    }

    private boolean shouldIncludeInQuiescence(Board board, int move) {
        if (!isQuiescenceMove(board, move)) {
            return false;
        }

        return !seeEnabled || !quiescenceSeeEnabled || !moveOrderer.isCapture(board, move)
                || staticExchangeEvaluator.evaluate(board, move) >= 0;
    }

    private boolean isQuiescenceMove(Board board, int move) {
        boolean isQueenPromotion = Move.flag(move) == Move.FLAG_PROMO_Q;
        boolean isCapture = Move.isEnPassant(move) || board.getPiece(Move.to(move)) != Piece.None;
        return isCapture || isQueenPromotion;
    }

    private boolean isQuietMove(Board board, int move) {
        return !moveOrderer.isCapture(board, move) && !Move.isPromotion(move);
    }

    private void storeKillerMove(int ply, int move) {
        if (ply < 0 || ply >= MAX_PLY) {
            return;
        }

        if (killerMoves[ply][0] != Move.NONE && killerMoves[ply][0] == move) {
            return;
        }

        killerMoves[ply][1] = killerMoves[ply][0];
        killerMoves[ply][0] = move;
    }

    private void updateHistory(int move, Board board, int depth) {
        quietHistory.reward(board, move, depth);
    }

    private boolean sameMove(Move a, Move b) {
        if (a.startSquare != b.startSquare || a.targetSquare != b.targetSquare) {
            return false;
        }

        if (a.reaction == null) {
            return b.reaction == null;
        }

        return a.reaction.equals(b.reaction);
    }

    private List<Move> buildPrincipalVariation() {
        if (pvLength[0] <= 0) {
            return List.of();
        }

        List<Move> line = new ArrayList<>(pvLength[0]);
        for (int i = 0; i < pvLength[0]; i++) {
            int packed = pvTable[0][i];
            line.add(new Move(Move.from(packed), Move.to(packed), Move.reactionOf(packed)));
        }
        return List.copyOf(line);
    }

    private boolean isExcludedMove(Move move, List<Move> excluded) {
        for (Move ex : excluded) {
            if (move.startSquare == ex.startSquare
                    && move.targetSquare == ex.targetSquare
                    && Objects.equals(move.reaction, ex.reaction)) {
                return true;
            }
        }
        return false;
    }

    /**
     * {@code exactPartial} is only ever true on an aborted pass: the best move found so far has a score that is exact
     * (strictly inside the window the pass was searched with, and neither a mate nor a tablebase score), so it can be
     * used as the iteration's answer even though the pass did not finish (see {@link #isExactRootScore}).
     */
    private record RootResult(Move bestMove, int bestScore, List<Move> principalVariation, boolean aborted,
                              boolean exactPartial, boolean lowerBound) {
        RootResult(Move bestMove, int bestScore, List<Move> principalVariation, boolean aborted) {
            this(bestMove, bestScore, principalVariation, aborted, false, false);
        }

        RootResult(Move bestMove, int bestScore, List<Move> principalVariation, boolean aborted, boolean exactPartial) {
            this(bestMove, bestScore, principalVariation, aborted, exactPartial, false);
        }
    }

    private enum SingularityResult {
        /** Every searched alternative stayed below singularBeta; the TT move is singular. */
        SINGULAR,
        /** An alternative reached singularBeta, or no alternative was searched. */
        NOT_SINGULAR,
        /** Verification stopped before it established either result. */
        ABORTED
    }
}
