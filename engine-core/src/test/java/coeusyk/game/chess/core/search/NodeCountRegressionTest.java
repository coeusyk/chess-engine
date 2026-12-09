package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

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
        // The opposite flank discount now applies to the pawn shield bonus only (#278), which moved the fourth count
        // from 2744 (kings on opposite flanks) and nothing else.
        // A PV node no longer returns an exact table score from inside its window (#267): the first count moved from 5534
        // to 5536 and the third from 6669 to 9579, the other three, the moves and the scores did not change.
        5536,
        1274,
        9579,
        2729,
        2056,
    };

    /**
     * Best move as {start square, target square} and score. The moves are those of RFP plus history, and so are the
     * scores of the first, second and fifth positions. Late move pruning moves two scores: the third from -55 to -48
     * and the fourth from 1 to 14, which is the score the position had on develop before the history candidate.
     */
    private static final int[][] EXPECTED_MOVE_AND_SCORE = {
        {52, 36, 25},
        {52, 36, 122},
        {33, 49, -48},
        {33, 37, 14},
        {11, 51, 1567},
    };

    /**
     * The same depth-8 searches with the countermove heuristic on, which is the default. The heuristic orders one more
     * quiet move after the killers, so the tree changes: {@code EXPECTED_NODES} above are the counts with it off, which
     * are the counts of develop before the heuristic.
     */
    private static final long[] EXPECTED_NODES_COUNTERMOVE = {
        6634, 1067, 9153, 2700, 2055,
    };

    private static final int[][] EXPECTED_MOVE_AND_SCORE_COUNTERMOVE = {
        // The second position now prefers e1d2 (60 to 51, score 121) to e2e4 (52 to 36, score 122), a one centipawn
        // tie in a king and pawn ending. Depth probe, heuristic on: e1d2 at depths 7 to 10 (94, 121, 132, 131 cp);
        // off: e1d2 (94), e2e4 (122), e1f2 (120) and e1f2 (126). The third keeps its move at -76 (was -48). The other
        // three are unchanged.
        {52, 36, 25},
        {60, 51, 121},
        {33, 49, -76},
        {33, 37, 14},
        {11, 51, 1567},
    };

    private record Run(long[] nodes, int[][] moveAndScore) { }

    private static Run run(SearchSwitches switches) {
        long[] nodes = new long[FENS.length];
        int[][] moveAndScore = new int[FENS.length][];
        for (int i = 0; i < FENS.length; i++) {
            Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
            searcher.setTranspositionTableSizeMb(16);

            Board board = new Board(FENS[i]);
            board.setSearchMode(true);

            SearchResult result = searcher.searchDepth(board, DEPTH);
            nodes[i] = result.nodesVisited();
            moveAndScore[i] = new int[] {result.bestMove().startSquare, result.bestMove().targetSquare, result.scoreCp()};
        }
        return new Run(nodes, moveAndScore);
    }

    /** The default search, countermove heuristic on. A drift here is a search-shape change. */
    @Test
    void nodeCountsAreStableForPhase21Pvs() {
        Run run = run(SearchSwitches.production());
        assertArrayEquals(EXPECTED_NODES_COUNTERMOVE, run.nodes(),
            "Node count drifted, so a search-shape change occurred. If intentional, re-capture golden values. "
                + "Otherwise this is a regression.");
        assertDeepEquals(EXPECTED_MOVE_AND_SCORE_COUNTERMOVE, run.moveAndScore());
    }

    /** With the countermove switch off the search is develop's search exactly. */
    @Test
    void countermoveOffReproducesTheCountsOfDevelop() {
        Run run = run(SearchSwitches.withOff(SearchSwitches.Feature.COUNTERMOVE));
        assertArrayEquals(EXPECTED_NODES, run.nodes(), "-Dvex.off=countermove must reproduce develop's node counts");
        assertDeepEquals(EXPECTED_MOVE_AND_SCORE, run.moveAndScore());
    }

    private static void assertDeepEquals(int[][] expected, int[][] actual) {
        for (int i = 0; i < expected.length; i++) {
            assertArrayEquals(expected[i], actual[i], "best move start, target and score, FEN[" + i + "]=" + FENS[i]);
        }
    }
}
