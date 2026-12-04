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

    private static final long[] EXPECTED_NODES = {
        // Reverse futility pruning plus bounded quiet history with gravity updates and malus, one row per piece type
        // (QuietHistory.SIDE_AWARE off). The counts with the pruning alone were 8385, 1287, 8805, 3059 and 1580, with the
        // history alone 14528, 1274, 32305, 7035 and 7871, and on develop 14312, 1287, 32082, 6128 and 7831.
        // Late move pruning (candidate) on top of both: the same run with it off (-Dvex.lmp=off, or
        // Searcher.setLateMovePruningEnabledForTesting(false)) reproduces 7197, 1274, 9047, 3792 and 1364 exactly. The
        // fifth position searches more nodes with it (2056 against 1364) and the other three fewer.
        // The two #278 evaluation corrections on top (the shield-only opposite-flank discount and the pawn-structure
        // passed test for the rook behind a passer) moved the counts from 5534, 1274, 6669, 2744 and 2056. The shelter
        // fix alone moves only the fourth position (2744 to 2729, the kings are on opposite flanks there). The passer
        // test accounts for the rest: the fourth position has a white rook on b4 behind the b5 pawn, which the new test
        // no longer calls passed because a black pawn stands on the adjacent c-file. The first, third and fifth have
        // pawns the two tests disagree on but no rook behind one at the root, so their counts move only through lines
        // deeper in the tree. The second has none and does not move.
        5532,
        1274,
        9938,
        2372,
        1968,
    };

    /**
     * Best move as {start square, target square} and score. The moves are those of RFP plus history, and so are the
     * scores of the first, second and fifth positions. Late move pruning moves two scores: the third from -55 to -48
     * and the fourth from 1 to 14, which is the score the position had on develop before the history candidate.
     * The #278 corrections change one entry: the third position plays Ng4 (21, 38) at -55 instead of Qxb2 (33, 49) at
     * -48. The two moves were 7 cp apart, and the shelter fix alone leaves that position unchanged, so it is the
     * passer test acting on lines deeper than the root.
     */
    private static final int[][] EXPECTED_MOVE_AND_SCORE = {
        {52, 36, 25},
        {52, 36, 122},
        {21, 38, -55},
        {33, 37, 14},
        {11, 51, 1567},
    };

    @Test
    void nodeCountsAreStableForPhase21Pvs() {
        for (int i = 0; i < FENS.length; i++) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);

            Board board = new Board(FENS[i]);
            board.setSearchMode(true);

            SearchResult result = searcher.searchDepth(board, DEPTH);

            assertEquals(EXPECTED_NODES[i], result.nodesVisited(),
                "Node count drifted for FEN[" + i + "]=" + FENS[i]
                    + " — a search-shape change occurred. If intentional, "
                    + "re-capture golden values; otherwise this is a regression.");
            assertEquals(EXPECTED_MOVE_AND_SCORE[i][0], result.bestMove().startSquare, "best move start, FEN[" + i + "]");
            assertEquals(EXPECTED_MOVE_AND_SCORE[i][1], result.bestMove().targetSquare, "best move target, FEN[" + i + "]");
            assertEquals(EXPECTED_MOVE_AND_SCORE[i][2], result.scoreCp(), "score, FEN[" + i + "]");
        }
    }
}
