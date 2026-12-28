package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

/**
 * Each switch turns off its own feature and no other. {@link SearchSwitchEffectTest} shows that every key changes the
 * search, which a swap of two guard flags would also pass. Here every ablation key has an observable that belongs to its
 * feature alone: a counter the search keeps, a gate the search calls, or a table only that feature writes. The test
 * switches off one key at a time and asserts that exactly that observable goes quiet and the other fifteen stay active.
 *
 * <p>The observable of a feature must be active in the production search first, so a silent observable is never read as
 * a working switch.
 */
class SearchSwitchExclusivityTest {

    private static final String POSITION = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
    private static final int DEPTH = 10;

    /** Position with a rook-free ending where a knight capture loses the knight to a pawn (SEE below zero). */
    private static final String LOSING_CAPTURE = "4k3/5p2/4p3/8/5N2/8/8/4K3 w - - 0 1";
    private static final String RFP_NODE = "kb6/8/1Q6/8/8/8/8/4K2R b - - 0 1";

    /** One search at {@link #DEPTH} with the given switches, and the observables read from it. */
    private static Map<Feature, Boolean> activeFeatures(SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        QuietHistory quietHistory = new QuietHistory();
        searcher.setQuietHistory(quietHistory);
        Board board = new Board(POSITION);
        board.setSearchMode(true);
        SearchResult result = searcher.searchDepth(board, DEPTH);

        Map<Feature, Boolean> active = new EnumMap<>(Feature.class);
        active.put(Feature.NMP, result.nullMoveCutoffs() > 0);
        active.put(Feature.LMR, result.lmrApplications() > 0);
        active.put(Feature.FUTILITY, result.futilitySkips() > 0);
        active.put(Feature.LMP, searcher.lateMovePruningSkipsForTesting() > 0);
        active.put(Feature.LATE_QUIET_STATIC, searcher.lateQuietStaticSkipsForTesting() > 0);
        active.put(Feature.Q_DELTA, result.deltaPruningSkips() > 0);
        active.put(Feature.SINGULAR, searcher.singularExtensionsAppliedForTesting() > 0);
        active.put(Feature.CHECK_EXT, searcher.getCheckExtensionsAppliedForTesting() > 0);
        active.put(Feature.CORR_HIST, searcher.correctionHistoryWrittenForTesting());
        active.put(Feature.QUIET_HIST, written(quietHistory.table()));
        active.put(Feature.CONT_HIST, quietHistory.continuationForTesting() != null
                && java.util.stream.IntStream.range(0, quietHistory.continuation().length)
                        .anyMatch(i -> quietHistory.continuation()[i] != 0));
        active.put(Feature.ASPIRATION, searcher.aspirationWindowsEnabledForTesting());

        // Gates, called with arguments for which production says yes.
        active.put(Feature.RAZORING, searcher.canApplyRazoringForTesting(1, 0, 1, false, false, -1000));
        // The futility counter above comes from the search. The gate is asked too, so a swap with razoring shows twice.
        boolean futilityGate = searcher.canApplyFutilityPruningForTesting(1, 0, 1, -1000, false, false, true, false);
        active.merge(Feature.FUTILITY, futilityGate, (counter, gate) -> counter && gate);
        active.put(Feature.SEE_PRUNE, searcher.canPruneLosingCaptureForTesting(1, true, false, false, false));
        active.put(Feature.MATE_VERIFY, searcher.mustSearchSkippedMoves(1, -Searcher.MATE_SCORE + 9, 0));
        active.put(Feature.RFP, searcher.reverseFutilityScore(new Board(RFP_NODE), 5, 3, -1, 0, false, false, false, false,
                900) != Searcher.NO_REVERSE_FUTILITY_CUT);

        Board losing = new Board(LOSING_CAPTURE);
        active.put(Feature.Q_SEE, !searcher.shouldIncludeInQuiescenceForTesting(losing, findMove(losing, 37, 20)));

        // A node whose window lies above every score at its ply hands back its alpha. It runs a search, so it is last.
        int above = Searcher.MATE_SCORE;
        active.put(Feature.MATE_DISTANCE,
                searcher.searchNodeForTesting(new Board(LOSING_CAPTURE), 1, 4, above, above + 1) == above);
        return active;
    }

    private static boolean written(int[][] table) {
        for (int[] row : table) {
            for (int value : row) {
                if (value != 0) {
                    return true;
                }
            }
        }
        return false;
    }

    private static Move findMove(Board board, int start, int target) {
        List<Move> moves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        for (Move move : moves) {
            if (move.startSquare == start && move.targetSquare == target) {
                return move;
            }
        }
        fail("fixture move not found");
        return null;
    }

    @Test
    void everyObservableIsActiveInTheProductionSearch() {
        Map<Feature, Boolean> production = activeFeatures(SearchSwitches.production());
        for (Feature f : Feature.values()) {
            if (f == Feature.PARTIAL_ROOT) {
                continue;
            }
            assertTrue(production.get(f), f.key() + " observable must be active in production");
        }
        assertEquals(Feature.values().length - 1, production.size());
    }

    @Test
    void eachKeySwitchesOffItsOwnFeatureAndNoOther() {
        for (Feature off : Feature.values()) {
            if (off == Feature.PARTIAL_ROOT) {
                continue;
            }
            Map<Feature, Boolean> active = activeFeatures(SearchSwitches.withOff(off));
            for (Feature f : Feature.values()) {
                if (f == Feature.PARTIAL_ROOT) {
                    continue;
                }
                boolean expected = f != off;
                assertEquals(expected, active.get(f),
                        "with only " + off.key() + " off, the " + f.key() + " feature should be "
                                + (expected ? "active" : "off"));
            }
        }
    }
}
