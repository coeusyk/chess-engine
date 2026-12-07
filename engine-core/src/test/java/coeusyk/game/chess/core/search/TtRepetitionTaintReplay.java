package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.notation.SanConverter;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.BooleanSupplier;

import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.START;
import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.legal;
import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.pgnMoves;
import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.withHistory;

/**
 * Issue #287 step 5 driver (Invariant initiative #399): how often does refusing repetition-tainted table entries
 * change a move or the score, over the history-bearing positions of the archived manual games, and does a tainted
 * entry ever return a score on a path where it does not hold.
 *
 * <p>Four arms, each with its own table (generation advanced before every search):
 * <ul>
 *   <li>KEPT: {@link Searcher#REP_TAINT_TRACK}, the table as shipped, taint only counted.</li>
 *   <li>REFUSE: {@link Searcher#REP_TAINT_REFUSE}, a tainted entry gives no score.</li>
 *   <li>PLACEBO, one arm per seed: {@link Searcher#REP_TAINT_PLACEBO}, an untainted entry that would give a cutoff is
 *       refused with a probability per stratum (remaining-depth bucket and bound type). The base rate is the REFUSE
 *       arm's refused tainted cutoffs of this search divided by the KEPT arm's untainted cutoff hits of this search.
 *       In the warm mode it is multiplied by the running ratio of target to actual refusals of this arm so far in the
 *       game (clamped to 0.1 to 10), because the trees of the arms differ. In the cold mode the placebo search is
 *       repeated once on a fresh table with the base rate scaled by the target to actual ratio of the first pass. The
 *       decision is a hash of (position key, remaining depth, seed), independent of visit order.</li>
 * </ul>
 * Modes: {@code warm} (default) keeps each arm's table across the selected positions of one game, in order, as in
 * play, with a fresh table per game, so the arms diverge from the first refusal on. {@code cold} gives every position
 * fresh tables, so only what happens inside one search is compared. The comparison of interest is REFUSE against
 * PLACEBO. KEPT is the baseline. PLACEBO seed 1 against seed 2 shows how far two arbitrary perturbations of the same
 * strength differ from each other.
 *
 * <p>Invalid reuse check. The KEPT arm hands the listener every {@code M}-th use of a tainted entry's score on a path
 * whose repetition-context signature differs from the one recorded at the store, and every {@code C}-th use of an
 * untainted entry's score as a control. The sampling is by a counter and so deterministic. After each search every
 * sampled event is verified with a cleared table, a fresh default Searcher and the alphaBeta arguments of the event:
 * a cold search of the node under the probing path's actual repetition window (full window, so the score is exact,
 * and the event's own window), the same node with no history, and, for tainted events whose storing context was
 * recorded, a cold search under the storing window. A stored claim is compatible with a cold exact score when it is
 * equal (EXACT), at most it (LOWER_BOUND) or at least it (UPPER_BOUND). Tainted event verdicts:
 * <ul>
 *   <li>VALID: compatible under the probing window;</li>
 *   <li>INVALID_CONFIRMED: incompatible under the probing window, the storing window reproduces the stored claim, and
 *       the cold score under the probing history differs from the cold score with no history, so the repetition
 *       history is what the result depends on;</li>
 *   <li>INVALID_CONTEXT_NOT_HISTORY: as above but the cold score is the same with and without history, so the
 *       difference between the two contexts is not the repetition history;</li>
 *   <li>INVALID_UNATTRIBUTED: incompatible, and the storing window does not reproduce the stored claim either, so
 *       search instability at that depth may explain it;</li>
 *   <li>INVALID_NO_STORE_CONTEXT: incompatible and no storing context was recorded;</li>
 *   <li>UNDETERMINED: the probing context cannot be rebuilt (the node follows a null move, or a hash mismatch).</li>
 * </ul>
 * Control events (untainted entries) are CLEAN_COMPATIBLE or CLEAN_INCOMPATIBLE under the probing window alone. Every
 * count is also split by whether the cold score depends on the history ({@code +histSens}).
 *
 * <p>Off by default. Run with {@code -Dvex.ttRepReplay=true -Dtest=TtRepetitionTaintReplay} and the environment
 * variables {@code VEX_TT_REP_REPLAY_DEPTHS} (comma separated, default 8), {@code VEX_TT_REP_REPLAY_MODE} (warm or
 * cold), {@code VEX_TT_REP_REPLAY_HASH_MB} (default 16), {@code VEX_TT_REP_REPLAY_MAX_POSITIONS},
 * {@code VEX_TT_REP_REPLAY_ONLY} (comma separated {@code game:ply} pairs), {@code VEX_TT_REP_REPLAY_SEEDS} (default
 * 1,2), {@code VEX_TT_REP_REPLAY_EVENT_MODS} and {@code VEX_TT_REP_REPLAY_CLEAN_MODS} (one value per depth, default 1
 * and 100).
 */
class TtRepetitionTaintReplay {

    private static final int SWING_CP = 50;
    private static final int MATE_RANGE = Searcher.MATE_SCORE - Searcher.MAX_PLY;
    private static final int WIDE = 90_000;
    private static final int COLD_TABLE_MB = 1;
    private static final int STRATA = Searcher.REP_STRATA;
    private static final String[] BOUND_NAMES = {"EXACT", "LOWER", "UPPER"};

    /** One arm: a searcher with its own table and what it counted in its last search. */
    private static final class Arm {
        final Searcher searcher = new Searcher();
        final TranspositionTable table;
        final int hashMb;
        final int mode;
        long nanos;
        long[] counters = new long[5];
        long[][] strata = new long[4][STRATA];
        final long[] counterTotals = new long[5];
        final long[][] strataTotals = new long[4][STRATA];

        Arm(int mode, int hashMb) {
            this.mode = mode;
            this.hashMb = hashMb;
            table = new TranspositionTable(hashMb);
            searcher.setSharedTranspositionTable(table);
            searcher.setRepetitionTaintMode(mode);
        }

        Result run(Board board, int depth) {
            searcher.resetRepetitionTaintCounters();
            table.incrementGeneration();
            long t0 = System.nanoTime();
            SearchResult result = searcher.searchDepth(board, depth);
            nanos += System.nanoTime() - t0;
            counters = searcher.getRepetitionTaintCounters();
            strata = searcher.getRepetitionStratumCounters();
            for (int i = 0; i < 5; i++) {
                counterTotals[i] += counters[i];
            }
            for (int k = 0; k < 4; k++) {
                for (int s = 0; s < STRATA; s++) {
                    strataTotals[k][s] += strata[k][s];
                }
            }
            return new Result(result.bestMove() == null ? "none" : SanConverter.toUci(result.bestMove()),
                    result.scoreCp(), result.nodesVisited());
        }
    }

    private record Result(String move, int score, long nodes) {
    }

    /** Best move differs, or the score differs by more than 50 cp (a pair of mate-range scores does not count). */
    private static boolean affected(Result a, Result b) {
        boolean bothMate = Math.abs(a.score()) >= MATE_RANGE && Math.abs(b.score()) >= MATE_RANGE;
        return !a.move().equals(b.move()) || (!bothMate && Math.abs(a.score() - b.score()) > SWING_CP);
    }

    /** Counts over a set of positions. */
    private static final class Share {
        long n;
        long affected;
        long moveChanged;

        void add(Result a, Result b) {
            n++;
            if (affected(a, b)) {
                affected++;
            }
            if (!a.move().equals(b.move())) {
                moveChanged++;
            }
        }

        String text() {
            return affected + "/" + n + (n == 0 ? "" : String.format(" (%.1f%%)", 100.0 * affected / n))
                    + " moveChanged " + moveChanged;
        }
    }

    /** The four arms of one game (warm) or one position (cold), with the event samples of the KEPT arm. */
    private static final class ArmSet {
        final Arm kept;
        final Arm refuse;
        final Arm[] placebo;
        final List<Searcher.RepTaintEvent> events = new ArrayList<>();
        final List<Searcher.RepTaintEvent> cleanEvents = new ArrayList<>();
        final long[][] cumTarget;
        final long[][] cumActual;

        ArmSet(int np, int hashMb, long eventMod, long cleanMod) {
            kept = new Arm(Searcher.REP_TAINT_TRACK, hashMb);
            refuse = new Arm(Searcher.REP_TAINT_REFUSE, hashMb);
            placebo = new Arm[np];
            for (int i = 0; i < np; i++) {
                placebo[i] = new Arm(Searcher.REP_TAINT_PLACEBO, hashMb);
            }
            cumTarget = new long[np][STRATA];
            cumActual = new long[np][STRATA];
            kept.searcher.setRepetitionTaintListener(new Searcher.RepTaintListener() {
                @Override
                public void onDifferingContextCutoff(Searcher.RepTaintEvent event) {
                    events.add(event);
                }

                @Override
                public void onCleanCutoff(Searcher.RepTaintEvent event) {
                    cleanEvents.add(event);
                }
            });
            kept.searcher.setRepetitionEventSampling(eventMod, cleanMod);
        }
    }

    /** Sums over a depth, filled from the arm sets as they are retired. */
    private static final class Totals {
        final int np;
        long keptNanos;
        long refuseNanos;
        final long[] placeboNanos;
        final long[] keptCounters = new long[5];
        final long[] refuseCounters = new long[5];
        final long[][] placeboCounters;
        final long[][] keptStrata = new long[4][STRATA];
        final long[][] refuseStrata = new long[4][STRATA];
        final long[][][] placeboStrata;
        long overflow;

        Totals(int np) {
            this.np = np;
            placeboNanos = new long[np];
            placeboCounters = new long[np][5];
            placeboStrata = new long[np][4][STRATA];
        }

        void retire(ArmSet set) {
            overflow += set.kept.searcher.repetitionStoreContextOverflow();
            keptNanos += set.kept.nanos;
            refuseNanos += set.refuse.nanos;
            addTo(keptCounters, set.kept.counterTotals);
            addTo(refuseCounters, set.refuse.counterTotals);
            addTo(keptStrata, set.kept.strataTotals);
            addTo(refuseStrata, set.refuse.strataTotals);
            for (int i = 0; i < np; i++) {
                placeboNanos[i] += set.placebo[i].nanos;
                addTo(placeboCounters[i], set.placebo[i].counterTotals);
                addTo(placeboStrata[i], set.placebo[i].strataTotals);
            }
        }
    }

    private static String uci(int packed) {
        int from = Move.from(packed);
        int to = Move.to(packed);
        String promo = switch (Move.flag(packed)) {
            case Move.FLAG_PROMO_Q -> "q";
            case Move.FLAG_PROMO_R -> "r";
            case Move.FLAG_PROMO_B -> "b";
            case Move.FLAG_PROMO_N -> "n";
            default -> "";
        };
        return "" + (char) ('a' + from % 8) + (8 - from / 8) + (char) ('a' + to % 8) + (8 - to / 8) + promo;
    }

    private static final Method ALPHA_BETA;

    static {
        try {
            ALPHA_BETA = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                    int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
            ALPHA_BETA.setAccessible(true);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    /** A cold alphaBeta call: cleared table, fresh default Searcher, the same flags as the replay arms. */
    private static int cold(Board board, int depth, int ply, int alpha, int beta, int maxExtensions) throws Exception {
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(new TranspositionTable(COLD_TABLE_MB));
        int d = board.isActiveColorInCheck() ? Math.max(0, depth - 1) : depth; // the check extension adds the ply back
        return (int) ALPHA_BETA.invoke(searcher, board, d, ply, alpha, beta, (BooleanSupplier) () -> false, false, 0,
                maxExtensions, false);
    }

    private static boolean compatible(TTBound bound, int claim, int exact) {
        return switch (bound) {
            case EXACT -> exact == claim;
            case LOWER_BOUND -> exact >= claim;
            case UPPER_BOUND -> exact <= claim;
        };
    }

    private record Verdict(String name, boolean historySensitive, String detail) {
        String key() {
            return name + (historySensitive ? "+histSens" : "");
        }
    }

    private static Verdict verify(Searcher.RepTaintEvent e, boolean clean) {
        try {
            if (e.window() == null) {
                return new Verdict("UNDETERMINED", false, "no window (null move before the node)");
            }
            if (Board.fromRepetitionContext(e.nodeFen(), e.window(), e.windowRoot()) == null) {
                return new Verdict("UNDETERMINED", false, "probe context hash mismatch");
            }
            int exactProbe = cold(Board.fromRepetitionContext(e.nodeFen(), e.window(), e.windowRoot()),
                    e.entryDepth(), e.ply(), -WIDE, WIDE, e.maxExtensions());
            int windowProbe = cold(Board.fromRepetitionContext(e.nodeFen(), e.window(), e.windowRoot()),
                    e.entryDepth(), e.ply(), e.alpha(), e.beta(), e.maxExtensions());
            Board bare = new Board(e.nodeFen());
            bare.setSearchMode(true);
            bare.markSearchRoot();
            int exactBare = cold(bare, e.entryDepth(), e.ply(), -WIDE, WIDE, e.maxExtensions());
            boolean historySensitive = exactProbe != exactBare;
            String detail = "coldProbeExact=" + exactProbe + " coldProbeWindow=" + windowProbe + " coldNoHistory="
                    + exactBare;
            boolean compatProbe = compatible(e.bound(), e.returned(), exactProbe);
            if (clean) {
                return new Verdict(compatProbe ? "CLEAN_COMPATIBLE" : "CLEAN_INCOMPATIBLE", historySensitive, detail);
            }
            Searcher.StoreContext stored = e.stored();
            Integer exactStore = null;
            if (stored != null) {
                Board storeBoard = Board.fromRepetitionContext(stored.fen(), stored.window(), stored.windowRoot());
                if (storeBoard != null) {
                    exactStore = cold(storeBoard, stored.depth(), stored.ply(), -WIDE, WIDE, e.maxExtensions());
                    detail += " coldStoreExact=" + exactStore + " storedCtx(depth=" + stored.depth() + ",bound="
                            + stored.bound() + ",score=" + stored.score() + ")";
                }
            }
            if (compatProbe) {
                return new Verdict("VALID", historySensitive, detail);
            }
            if (exactStore == null) {
                return new Verdict("INVALID_NO_STORE_CONTEXT", historySensitive, detail);
            }
            if (!compatible(stored.bound(), stored.score(), exactStore)) {
                return new Verdict("INVALID_UNATTRIBUTED", historySensitive, detail);
            }
            return new Verdict(historySensitive ? "INVALID_CONFIRMED" : "INVALID_CONTEXT_NOT_HISTORY",
                    historySensitive, detail);
        } catch (Exception ex) {
            return new Verdict("UNDETERMINED", false, ex.toString());
        }
    }

    private static List<Long> longs(String env, String fallback) {
        List<Long> out = new ArrayList<>();
        for (String s : System.getenv().getOrDefault(env, fallback).split(",")) {
            out.add(Long.parseLong(s.trim()));
        }
        return out;
    }

    @Test
    @EnabledIfSystemProperty(named = "vex.ttRepReplay", matches = "true")
    void replayArchivedGames() throws Exception {
        List<Long> depthsL = longs("VEX_TT_REP_REPLAY_DEPTHS", "8");
        List<Long> seeds = longs("VEX_TT_REP_REPLAY_SEEDS", "1,2");
        List<Long> eventMods = longs("VEX_TT_REP_REPLAY_EVENT_MODS", "1");
        List<Long> cleanMods = longs("VEX_TT_REP_REPLAY_CLEAN_MODS", "100");
        boolean coldMode = System.getenv().getOrDefault("VEX_TT_REP_REPLAY_MODE", "warm").equals("cold");
        int hashMb = Integer.parseInt(System.getenv().getOrDefault("VEX_TT_REP_REPLAY_HASH_MB", "16"));
        int maxPositions = Integer.parseInt(System.getenv().getOrDefault("VEX_TT_REP_REPLAY_MAX_POSITIONS",
                String.valueOf(Integer.MAX_VALUE)));
        String only = System.getenv().getOrDefault("VEX_TT_REP_REPLAY_ONLY", "");
        Set<String> onlySet = only.isBlank() ? Set.of() : Set.of(only.split(","));

        Path games = Path.of("../docs/engineering/investigations/2026-11-27-manual-games/games");
        List<Path> files = new ArrayList<>();
        try (var stream = Files.newDirectoryStream(games, "*.pgn")) {
            stream.forEach(files::add);
        }
        files.sort(null);

        // Selection first, so the count of history-bearing positions is known before the first search.
        List<String> names = new ArrayList<>();
        List<List<String>> movesOf = new ArrayList<>();
        List<List<Integer>> plies = new ArrayList<>();
        int selectedTotal = 0;
        for (Path file : files) {
            String name = file.getFileName().toString().replaceFirst("\\.pgn$", "");
            List<String> moves = pgnMoves(file);
            List<Integer> selected = new ArrayList<>();
            Board running = new Board();
            for (int ply = 1; ply <= moves.size(); ply++) {
                running.makeMove(legal(running, moves.get(ply - 1)));
                if (running.getHalfmoveClock() < 4 || running.isCheckmate()) {
                    continue;
                }
                if (!onlySet.isEmpty() && !onlySet.contains(name + ":" + ply)) {
                    continue;
                }
                selected.add(ply);
            }
            names.add(name);
            movesOf.add(moves);
            plies.add(selected);
            selectedTotal += selected.size();
            System.out.println("TT-REP-REPLAY selected game " + name + " positions " + selected.size());
        }
        System.out.println("TT-REP-REPLAY selected total " + selectedTotal + " depths " + depthsL + " seeds " + seeds
                + " mode " + (coldMode ? "cold" : "warm") + " hashMb " + hashMb + " maxPositions " + maxPositions
                + " eventMods " + eventMods + " cleanMods " + cleanMods);
        System.out.println("TT-REP-REPLAY\t" + String.join("\t", "game", "ply", "depth", "occ", "move:K/R/P..",
                "score:K/R/P..", "affRK", "affPK:P..", "affRP:P..", "keptTaintedCutoffs", "keptDiffCtxCutoffs",
                "refusedHits", "refusedCutoffs", "refusedCutoffsDiffCtx", "cumRefused", "placeboRefused:P..",
                "nodes:K/R/P.."));

        for (int d = 0; d < depthsL.size(); d++) {
            long eventMod = eventMods.get(Math.min(d, eventMods.size() - 1));
            long cleanMod = cleanMods.get(Math.min(d, cleanMods.size() - 1));
            runDepth(depthsL.get(d).intValue(), coldMode, hashMb, maxPositions, eventMod, cleanMod, seeds, names,
                    movesOf, plies, selectedTotal);
        }
    }

    private void runDepth(int depth, boolean coldMode, int hashMb, int maxPositions, long eventMod, long cleanMod,
            List<Long> seeds, List<String> names, List<List<String>> movesOf, List<List<Integer>> plies,
            int selectedTotal) throws Exception {
        int np = seeds.size();
        long searched = 0;
        Share all = new Share();       // REFUSE against KEPT, all rows
        Share groupB = new Share();    // ... rows where REFUSE refused a cutoff on a context-differing entry
        Share groupC = new Share();    // ... rows where it refused cutoffs, none context-differing
        Share groupNone = new Share(); // ... rows where it refused no cutoff
        Share[] placeboAll = new Share[np];   // PLACEBO against KEPT
        Share[] placeboB = new Share[np];
        Share[] placeboC = new Share[np];
        Share[] refPlAll = new Share[np];     // REFUSE against PLACEBO
        Share[] refPlB = new Share[np];
        Share[] refPlC = new Share[np];
        for (int i = 0; i < np; i++) {
            placeboAll[i] = new Share();
            placeboB[i] = new Share();
            placeboC[i] = new Share();
            refPlAll[i] = new Share();
            refPlB[i] = new Share();
            refPlC[i] = new Share();
        }
        Share placeboPair = new Share();      // PLACEBO seed 1 against PLACEBO seed 2 (needs two seeds)
        long warnings = 0;
        long eventsSampled = 0;
        long cleanSampled = 0;
        Map<String, Long> verdicts = new TreeMap<>();
        Map<String, Long> cleanVerdicts = new TreeMap<>();
        long verifyNanos = 0;
        Totals totals = new Totals(np);

        ArmSet set = null;
        for (int g = 0; g < names.size() && searched < maxPositions; g++) {
            if (plies.get(g).isEmpty()) {
                continue;
            }
            if (!coldMode) {
                // A fresh table per game stands in for ucinewgame.
                set = new ArmSet(np, hashMb, eventMod, cleanMod);
            }
            long cumRefused = 0;
            long[] cumPlacebo = new long[np];
            for (int ply : plies.get(g)) {
                if (searched >= maxPositions) {
                    break;
                }
                if (coldMode) {
                    set = new ArmSet(np, hashMb, eventMod, cleanMod);
                    cumRefused = 0;
                    cumPlacebo = new long[np];
                }
                List<String> prefix = movesOf.get(g).subList(0, ply);
                Board keptBoard = withHistory(START, prefix);
                Board refuseBoard = withHistory(START, prefix);
                keptBoard.setSearchMode(true);
                refuseBoard.setSearchMode(true);
                int occ = keptBoard.reversibleOccurrenceCount();
                String rootFen = keptBoard.toFen();

                set.events.clear();
                set.cleanEvents.clear();
                Result rk = set.kept.run(keptBoard, depth);
                Result rr = set.refuse.run(refuseBoard, depth);

                double[] base = new double[STRATA];
                for (int s = 0; s < STRATA; s++) {
                    long clean = set.kept.strata[1][s];
                    base[s] = clean > 0 ? Math.min(1.0, (double) set.refuse.strata[2][s] / clean) : 0.0;
                }
                Result[] rp = new Result[np];
                for (int i = 0; i < np; i++) {
                    double[] rates = new double[STRATA];
                    for (int s = 0; s < STRATA; s++) {
                        double m = coldMode ? 1.0
                                : Math.max(0.1, Math.min(10.0,
                                        (set.cumTarget[i][s] + 1.0) / (set.cumActual[i][s] + 1.0)));
                        rates[s] = Math.min(1.0, base[s] * m);
                    }
                    Arm arm = set.placebo[i];
                    arm.searcher.setPlaceboRates(rates, seeds.get(i));
                    Board board = withHistory(START, prefix);
                    board.setSearchMode(true);
                    rp[i] = arm.run(board, depth);
                    if (coldMode) {
                        // One correction pass on a fresh table: scale the base rate by target over actual.
                        double[] corrected = new double[STRATA];
                        boolean changed = false;
                        for (int s = 0; s < STRATA; s++) {
                            long target = set.refuse.strata[2][s];
                            long actual = arm.strata[3][s];
                            corrected[s] = actual > 0 ? Math.min(1.0, rates[s] * target / actual) : rates[s];
                            changed |= corrected[s] != rates[s];
                        }
                        if (changed) {
                            Arm second = new Arm(Searcher.REP_TAINT_PLACEBO, hashMb);
                            second.searcher.setPlaceboRates(corrected, seeds.get(i));
                            Board board2 = withHistory(START, prefix);
                            board2.setSearchMode(true);
                            rp[i] = second.run(board2, depth);
                            // the second pass replaces the first in the totals
                            set.placebo[i] = second;
                            arm = second;
                        }
                    }
                    for (int s = 0; s < STRATA; s++) {
                        set.cumTarget[i][s] += set.refuse.strata[2][s];
                        set.cumActual[i][s] += arm.strata[3][s];
                    }
                    cumPlacebo[i] += sum(arm.strata[3]);
                }

                cumRefused += set.refuse.counters[1];
                searched++;
                boolean diffRefused = set.refuse.counters[4] > 0;
                boolean anyRefusedCutoff = set.refuse.counters[3] > 0;
                all.add(rk, rr);
                (diffRefused ? groupB : anyRefusedCutoff ? groupC : groupNone).add(rk, rr);
                for (int i = 0; i < np; i++) {
                    placeboAll[i].add(rk, rp[i]);
                    refPlAll[i].add(rp[i], rr);
                    if (diffRefused) {
                        placeboB[i].add(rk, rp[i]);
                        refPlB[i].add(rp[i], rr);
                    } else if (anyRefusedCutoff) {
                        placeboC[i].add(rk, rp[i]);
                        refPlC[i].add(rp[i], rr);
                    }
                }
                if (np >= 2) {
                    placeboPair.add(rp[0], rp[1]);
                }
                if (cumRefused == 0 && !rk.equals(rr)) {
                    warnings++;
                    System.out.println("TT-REP-REPLAY WARN " + names.get(g) + " ply " + ply
                            + " refuse arm differs while nothing was refused yet");
                }
                for (int i = 0; i < np; i++) {
                    if (cumPlacebo[i] == 0 && !rk.equals(rp[i])) {
                        warnings++;
                        System.out.println("TT-REP-REPLAY WARN " + names.get(g) + " ply " + ply + " placebo seed "
                                + seeds.get(i) + " differs while nothing was refused yet");
                    }
                }
                StringBuilder moves = new StringBuilder(rk.move() + "/" + rr.move());
                StringBuilder scores = new StringBuilder(rk.score() + "/" + rr.score());
                StringBuilder nodes = new StringBuilder(rk.nodes() + "/" + rr.nodes());
                StringBuilder affPK = new StringBuilder();
                StringBuilder affRP = new StringBuilder();
                StringBuilder refusedP = new StringBuilder();
                for (int i = 0; i < np; i++) {
                    moves.append("/").append(rp[i].move());
                    scores.append("/").append(rp[i].score());
                    nodes.append("/").append(rp[i].nodes());
                    affPK.append(i == 0 ? "" : ":").append(affected(rk, rp[i]));
                    affRP.append(i == 0 ? "" : ":").append(affected(rp[i], rr));
                    refusedP.append(i == 0 ? "" : ":").append(sum(set.placebo[i].strata[3]));
                }
                System.out.println("TT-REP-REPLAY\t" + names.get(g) + "\t" + ply + "\t" + depth + "\t" + occ
                        + "\t" + moves + "\t" + scores + "\t" + affected(rk, rr) + "\t" + affPK + "\t" + affRP
                        + "\t" + set.kept.counters[3] + "\t" + set.kept.counters[4] + "\t" + set.refuse.counters[1]
                        + "\t" + set.refuse.counters[3] + "\t" + set.refuse.counters[4] + "\t" + cumRefused + "\t"
                        + refusedP + "\t" + nodes);
                System.out.println("TT-REP-ROOT\t" + names.get(g) + "\t" + ply + "\t" + depth + "\t" + rootFen
                        + "\thistory " + String.join(" ", prefix));

                // Verify the sampled events of this search (KEPT arm) deterministically, after the search.
                int index = 0;
                for (Searcher.RepTaintEvent e : set.events) {
                    index++;
                    eventsSampled++;
                    long v0 = System.nanoTime();
                    Verdict verdict = verify(e, false);
                    verifyNanos += System.nanoTime() - v0;
                    verdicts.merge(verdict.key(), 1L, Long::sum);
                    printEvent("TT-REP-EVENT", names.get(g), ply, depth, index, e, verdict);
                }
                index = 0;
                for (Searcher.RepTaintEvent e : set.cleanEvents) {
                    index++;
                    cleanSampled++;
                    long v0 = System.nanoTime();
                    Verdict verdict = verify(e, true);
                    verifyNanos += System.nanoTime() - v0;
                    cleanVerdicts.merge(verdict.key(), 1L, Long::sum);
                    printEvent("TT-REP-CLEAN", names.get(g), ply, depth, index, e, verdict);
                }
                if (coldMode) {
                    totals.retire(set);
                }
            }
            if (!coldMode) {
                totals.retire(set);
            }
        }

        String d = "depth " + depth;
        String p = "TT-REP-REPLAY SUMMARY " + d + " ";
        System.out.println(p + "searched " + searched + " of " + selectedTotal + " warnings " + warnings);
        System.out.println(p + "A refuse vs kept, all rows: " + all.text());
        System.out.println(p + "B refuse vs kept, rows with a refused context-differing cutoff: " + groupB.text());
        System.out.println(p + "C refuse vs kept, rows with refused cutoffs but none context-differing: "
                + groupC.text());
        System.out.println(p + "refuse vs kept, rows with no refused cutoff: " + groupNone.text());
        for (int i = 0; i < np; i++) {
            String s = "placebo seed " + seeds.get(i);
            System.out.println(p + s + " vs kept, all rows: " + placeboAll[i].text());
            System.out.println(p + s + " vs kept, rows of B: " + placeboB[i].text());
            System.out.println(p + s + " vs kept, rows of C: " + placeboC[i].text());
            System.out.println(p + "refuse vs " + s + ", all rows: " + refPlAll[i].text());
            System.out.println(p + "refuse vs " + s + ", rows of B: " + refPlB[i].text());
            System.out.println(p + "refuse vs " + s + ", rows of C: " + refPlC[i].text());
        }
        if (np >= 2) {
            System.out.println(p + "placebo seed " + seeds.get(0) + " vs placebo seed " + seeds.get(1)
                    + ", all rows: " + placeboPair.text());
        }
        System.out.println(p + "counters kept taintedStores " + totals.keptCounters[0] + " taintedHits "
                + totals.keptCounters[1] + " diffCtxHits " + totals.keptCounters[2] + " taintedCutoffs "
                + totals.keptCounters[3] + " diffCtxCutoffs " + totals.keptCounters[4]);
        System.out.println(p + "counters refuse taintedStores " + totals.refuseCounters[0] + " refusedHits "
                + totals.refuseCounters[1] + " diffCtxHits " + totals.refuseCounters[2] + " refusedCutoffs "
                + totals.refuseCounters[3] + " diffCtxRefusedCutoffs " + totals.refuseCounters[4]);
        // Targets and actuals. The refuse arm's refused tainted cutoffs are the placebo's target, per stratum.
        System.out.println(p + "refusals total: refuse arm refused tainted cutoffs " + sum(totals.refuseStrata[2])
                + " (target for each placebo); kept arm untainted cutoff hits " + sum(totals.keptStrata[1])
                + ", tainted cutoff hits " + sum(totals.keptStrata[0]));
        for (int i = 0; i < np; i++) {
            System.out.println(p + "refusals total: placebo seed " + seeds.get(i) + " target "
                    + sum(totals.refuseStrata[2]) + " actual " + sum(totals.placeboStrata[i][3]) + " of "
                    + sum(totals.placeboStrata[i][1]) + " untainted cutoff hits seen; tainted cutoff hits used "
                    + sum(totals.placeboStrata[i][0]) + ", taintedStores " + totals.placeboCounters[i][0]);
        }
        StringBuilder header = new StringBuilder("TT-REP-REPLAY STRATA " + d
                + "\tstratum(depthBucket,bound)\tkeptTaintedCutoffs\tkeptCleanCutoffs\trefuseRefusedTainted(target)");
        for (long s : seeds) {
            header.append("\tplacebo").append(s).append("(actual/eligible)");
        }
        System.out.println(header);
        for (int s = 0; s < STRATA; s++) {
            StringBuilder line = new StringBuilder("TT-REP-REPLAY STRATA " + d + "\t" + (s / 3) + "," + BOUND_NAMES[s % 3]
                    + "\t" + totals.keptStrata[0][s] + "\t" + totals.keptStrata[1][s] + "\t"
                    + totals.refuseStrata[2][s]);
            for (int i = 0; i < np; i++) {
                line.append("\t").append(totals.placeboStrata[i][3][s]).append("/")
                        .append(totals.placeboStrata[i][1][s]);
            }
            System.out.println(line);
        }
        System.out.println(p + "events: differing-context tainted cutoffs in the kept arm " + totals.keptCounters[4]
                + ", sampled and verified " + eventsSampled + " (every " + eventMod + "th), verdicts " + verdicts);
        System.out.println(p + "control: untainted cutoffs in the kept arm " + sum(totals.keptStrata[1])
                + ", sampled and verified " + cleanSampled + " (every " + cleanMod + "th), verdicts "
                + cleanVerdicts);
        System.out.println(p + "storeContextOverflow " + totals.overflow);
        System.out.println(p + "cpuSeconds kept " + totals.keptNanos / 1e9 + " refuse " + totals.refuseNanos / 1e9
                + " placebo " + Arrays.toString(Arrays.stream(totals.placeboNanos).mapToDouble(n -> n / 1e9).toArray())
                + " verification " + verifyNanos / 1e9);
    }

    private static void printEvent(String tag, String game, int rootPly, int depth, int index,
            Searcher.RepTaintEvent e, Verdict verdict) {
        StringBuilder path = new StringBuilder();
        int[] made = e.pathMoves();
        for (int m = rootPly; m < made.length; m++) {
            path.append(path.length() == 0 ? "" : " ").append(uci(made[m]));
        }
        System.out.println(tag + "\t" + game + "\t" + rootPly + "\t" + depth + "\t" + index + "\tply=" + e.ply()
                + "\tdepthArg=" + e.depthArg() + "\tentryDepth=" + e.entryDepth() + "\tbound=" + e.bound()
                + "\tstored=" + e.storedScore() + "\twindow=" + e.alpha() + "," + e.beta() + "\treturned="
                + e.returned() + "\t" + verdict.key() + "\t" + verdict.detail() + "\tnullOnPath="
                + e.nullMoveOnPath() + "\tpath=" + path + "\tnodeFen=" + e.nodeFen());
    }

    private static long sum(long[] a) {
        long t = 0;
        for (long v : a) {
            t += v;
        }
        return t;
    }

    private static void addTo(long[] into, long[] from) {
        for (int i = 0; i < into.length; i++) {
            into[i] += from[i];
        }
    }

    private static void addTo(long[][] into, long[][] from) {
        for (int i = 0; i < into.length; i++) {
            addTo(into[i], from[i]);
        }
    }
}
