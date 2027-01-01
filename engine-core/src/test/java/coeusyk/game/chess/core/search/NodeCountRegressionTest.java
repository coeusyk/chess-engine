package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * Pins exact depth-8 node counts on five positions from {@code BenchRunner}'s
 * suite for the Phase 21 PVS search shape.
 */
class NodeCountRegressionTest {

    private static final int DEPTH = 8;

    private static final String[] FENS = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39",
        "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
    };

    /** The search without continuation history ({@code -Dvex.off=cont_hist}). */
    private static final long[] EXPECTED_NODES_WITHOUT_CONTINUATION = {
        // Reverse futility pruning plus bounded quiet history with gravity updates and malus, one row per piece type
        // (QuietHistory.SIDE_AWARE off). The counts with the pruning alone were 8385, 1287, 8805, 3059 and 1580, with the
        // history alone 14528, 1274, 32305, 7035 and 7871, and on develop 14312, 1287, 32082, 6128 and 7831.
        // Late move pruning (candidate) on top of both: the same run with it off (-Dvex.lmp=off, or
        // Searcher.setLateMovePruningEnabledForTesting(false)) reproduces 7197, 1274, 9047, 3792 and 1364 exactly. The
        // fifth position searches more nodes with it (2056 against 1364) and the other three fewer.
        // The opposite flank discount now applies to the pawn shield bonus only (#278), which moved the fourth count
        // from 2744 (kings on opposite flanks) and nothing else.
        // A PV node no longer returns an exact table score from inside its window (#267): the first count moved from 5534
        // to 5536 and the third from 6669 to 9579, the other three, the moves and the scores did not change.
        // A passed pawn blocked by an enemy piece keeps half of its rank bonus (BlockedPasserTest): the second count moved from
        // 1274 to 1278, the fourth from 2729 to 3893 and the fifth from 2056 to 1467; the first and third did not move.
        // The second position is king and pawn against king. Exact knowledge (Kpk) moved its count from 1278 to 1052, and the move
        // from e2e4, which throws the win away in Syzygy, to e1d2, which keeps it. The other four did not move.
        // Late quiet pruning on the static value (-Dvex.off=late_quiet_static restores the counts above) skips late quiets
        // at nodes outside the principal variation that are not above alpha. It changes the tree wherever the side to move
        // has pieces: the first count moved from 5536 to 4956, the third from 9579 to 7813, the fourth from 3893 to 4783 and
        // the fifth from 1467 to 1679. King and pawn against king did not move.
        4956,
        1052,
        7813,
        4783,
        1679,
    };

    /**
     * Best move as {start square, target square} and score. The moves are those of RFP plus history, and so are the
     * scores of the first, second and fifth positions. Late move pruning moves two scores: the third from -55 to -48
     * and the fourth from 1 to 14, which is the score the position had on develop before the history candidate.
     */
    private static final int[][] EXPECTED_MOVE_AND_SCORE_WITHOUT_CONTINUATION = {
        {52, 36, 25},
        {60, 51, 520},
        {33, 49, -51},
        {24, 16, 0},
        {11, 51, 1584},
    };
    // The blockade correction moved the fourth position from Rb4-f4 with 14 to Ka5-a6 with 0 at depth 8. This is a depth-8
    // outlier, not a tie: the candidate plays Rb4xf4 at depths 6, 7, 9, 10 and 12 (+6, +4, +26, +26, +61) and Ka5-a6 only at
    // depth 8, and the node count goes from 2729 to 3893. The fifth score moved from 1567 to 1581 with the same move.
    // Late quiet pruning keeps all five moves and moves two scores: the third from -48 to -51 and the fifth from 1581 to 1584.

    /**
     * The production search. Continuation history changes the order of the quiets and with it every count. The moves are the
     * same as without it. Before late quiet pruning the counts were 6224, 1070, 6875, 3407 and 1342 and the scores 23, 520,
     * -39, -2 (with Rb4xf4) and 1556, which -Dvex.off=late_quiet_static still gives.
     */
    private static final long[] EXPECTED_NODES = {5003, 1070, 6530, 3952, 1342};

    private static final int[][] EXPECTED_MOVE_AND_SCORE = {
        {52, 36, 25},
        {60, 51, 520},
        {33, 49, -48},
        {24, 16, 0},
        {11, 51, 1556},
    };

    @Test
    void nodeCountsAreStableForPhase21Pvs() {
        assertPins(SearchSwitches.production(), EXPECTED_NODES, EXPECTED_MOVE_AND_SCORE);
    }

    @Test
    void withoutContinuationHistoryTheSearchIsTheOneBeforeIt() {
        assertPins(SearchSwitches.withOff(SearchSwitches.Feature.CONT_HIST), EXPECTED_NODES_WITHOUT_CONTINUATION,
                EXPECTED_MOVE_AND_SCORE_WITHOUT_CONTINUATION);
    }

    private static void assertPins(SearchSwitches switches, long[] nodes, int[][] moveAndScore) {
        for (int i = 0; i < FENS.length; i++) {
            Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
            searcher.setTranspositionTableSizeMb(16);

            Board board = new Board(FENS[i]);
            board.setSearchMode(true);

            SearchResult result = searcher.searchDepth(board, DEPTH);

            assertEquals(nodes[i], result.nodesVisited(),
                "Node count drifted for FEN[" + i + "]=" + FENS[i]
                    + " — a search-shape change occurred. If intentional, "
                    + "re-capture golden values; otherwise this is a regression.");
            assertEquals(moveAndScore[i][0], result.bestMove().startSquare, "best move start, FEN[" + i + "]");
            assertEquals(moveAndScore[i][1], result.bestMove().targetSquare, "best move target, FEN[" + i + "]");
            assertEquals(moveAndScore[i][2], result.scoreCp(), "score, FEN[" + i + "]");
        }
    }
}
