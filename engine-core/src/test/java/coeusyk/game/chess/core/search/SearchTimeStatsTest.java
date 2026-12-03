package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SearchTimeStatsTest {

    private static final String MIDDLEGAME = "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/p1NP1N2/1PP1QPPP/R4RK1 w - - 0 10";

    @Test
    void completedSearchCountsEveryDepthAndAbortsNothing() {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(MIDDLEGAME);
        board.setSearchMode(true);

        SearchResult result = searcher.searchDepth(board, 6);
        SearchTimeStats stats = searcher.timeStats();

        assertEquals(6, result.depthReached());
        assertEquals(6, stats.completedIterations);
        assertEquals(0, stats.abortedDepth);
        assertEquals(0L, stats.abortedIterationNodes);
        assertEquals(result.nodesVisited(), stats.nodesAtDepth[6]);
        for (int d = 2; d <= 6; d++) {
            assertTrue(stats.nodesAtDepth[d] > stats.nodesAtDepth[d - 1], "nodes grow with depth at " + d);
        }
        assertTrue(stats.aspirationWastedNodes <= result.nodesVisited());
    }

    @Test
    void aDepthFinishedInZeroMillisecondsWithNoNodesIsStillInTheTrace() {
        // A warm search finishes depth 1 in 0 ms with 0 cumulative nodes; it must not read as "never ran".
        SearchTimeStats stats = new SearchTimeStats();
        stats.recordCompletedDepth(1, 0L, 0L);
        stats.recordCompletedDepth(2, 3L, 77L);
        assertTrue(stats.completedAtDepth[1]);
        assertFalse(stats.completedAtDepth[3]);
        assertEquals("1:0:0,2:3:77", stats.depthTrace());
        stats.reset();
        assertEquals("-", stats.depthTrace());
    }

    @Test
    void hardStopMidIterationRecordsTheAbortedIterationAndItsRootMoves() {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(MIDDLEGAME);
        board.setSearchMode(true);
        AtomicInteger polls = new AtomicInteger();

        SearchResult result = searcher.iterativeDeepening(
                board, 30, () -> false, () -> polls.incrementAndGet() > 200_000, null);
        SearchTimeStats stats = searcher.timeStats();

        assertTrue(result.aborted());
        assertTrue(stats.abortedDepth > 0, "an iteration was cut off");
        assertEquals(result.depthReached() + 1, stats.abortedDepth, "the cut-off depth follows the last completed one");
        assertEquals(result.depthReached(), stats.completedIterations);
        assertTrue(stats.abortedIterationNodes > 0);
        assertTrue(stats.abortedRootMovesTotal > 0);
        assertTrue(stats.abortedRootMovesDone >= 0 && stats.abortedRootMovesDone <= stats.abortedRootMovesTotal);
        String line = stats.toLine(result.depthReached(), 100L, 50L, 80L);
        assertFalse(line.isEmpty());
        // The trace lists every completed depth as depth:elapsedMs:cumulativeNodes, in depth order.
        String trace = line.substring(line.indexOf("depth_trace=") + "depth_trace=".length());
        String[] entries = trace.split(",");
        assertEquals(stats.completedIterations, entries.length);
        assertTrue(entries[entries.length - 1].startsWith(result.depthReached() + ":"));
    }
}
