package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SearchNodeBudgetTest {

    @Test
    void budgetEnforcesExactLimitAcrossUnsharedCalls() {
        SearchNodeBudget budget = SearchNodeBudget.unshared(3);
        assertTrue(budget.tryConsume());
        assertFalse(budget.isExhausted());
        assertTrue(budget.tryConsume());
        assertFalse(budget.isExhausted());
        assertTrue(budget.tryConsume());
        assertTrue(budget.isExhausted());
        assertFalse(budget.tryConsume());
        assertEquals(3L, budget.nodesConsumed());
    }

    @Test
    void sharedBudgetCapsTotalConsumptionAcrossConcurrentThreads() throws Exception {
        SearchNodeBudget budget = SearchNodeBudget.shared(250);
        int threads = 4;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        long[] acquired = new long[threads];
        try {
            List<Future<?>> futures = new java.util.ArrayList<>();
            for (int t = 0; t < threads; t++) {
                final int idx = t;
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    try {
                        start.await();
                    } catch (InterruptedException ignored) {
                        Thread.currentThread().interrupt();
                    }
                    long count = 0;
                    while (budget.tryConsume()) {
                        count++;
                    }
                    acquired[idx] = count;
                }));
            }
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();
            for (Future<?> f : futures) {
                f.get(5, TimeUnit.SECONDS);
            }
        } finally {
            pool.shutdownNow();
        }
        long sum = 0;
        for (long c : acquired) {
            sum += c;
        }
        assertEquals(250L, sum, "Concurrent threads must collectively claim exactly the budget");
        assertEquals(250L, budget.nodesConsumed());
        assertTrue(budget.isExhausted());
    }

    @Test
    void nonPositiveLimitIsRejected() {
        assertThrows(IllegalArgumentException.class, () -> SearchNodeBudget.unshared(0));
        assertThrows(IllegalArgumentException.class, () -> SearchNodeBudget.shared(-10));
    }

    @Test
    void searchNodesStopsCleanlyAndBoundsVisitedNodes() {
        Board board = new Board();
        SearchNodeBudget budget = SearchNodeBudget.unshared(500);
        Searcher searcher = new Searcher();
        searcher.setNodeBudget(budget);

        SearchResult result = searcher.iterativeDeepening(board, 64, () -> false);

        assertNotNull(result.bestMove(), "Bounded search must return a legal best move");
        assertTrue(isLegal(board, result.bestMove()));
        assertTrue(budget.isExhausted());
        assertEquals(500L, budget.nodesConsumed());
        assertTrue(result.nodesVisited() <= 500L,
                "nodesVisited (" + result.nodesVisited() + ") must not exceed node budget 500");
    }

    @Test
    void searchNodesOfOneReturnsLegalFallbackRespectingSearchMoves() {
        Board board = new Board();
        List<Move> legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        Move allowed = legal.stream()
                .filter(m -> m.startSquare == 52 && m.targetSquare == 36) // e2e4
                .findFirst()
                .orElseThrow();

        Searcher searcher = new Searcher();
        searcher.setSearchMoves(List.of(allowed));
        SearchResult result = searcher.searchNodes(board, 1);

        assertNotNull(result.bestMove());
        assertEquals(allowed.pack(), result.bestMove().pack());
    }

    @Test
    void searchNodesSingleThreadIsReproducibleAcrossFreshRuns() {
        Board boardOne = new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4");
        Board boardTwo = new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4");

        SearchResult first = new Searcher().searchNodes(boardOne, 600);
        SearchResult second = new Searcher().searchNodes(boardTwo, 600);

        assertNotNull(first.bestMove());
        assertEquals(first.bestMove().pack(), second.bestMove().pack());
        assertEquals(first.scoreCp(), second.scoreCp());
        assertEquals(first.depthReached(), second.depthReached());
        assertEquals(first.nodesVisited(), second.nodesVisited());
    }

    @Test
    void searchNodesOnCheckmatedRootReturnsNullMoveAsTerminal() {
        Board mated = new Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1");
        SearchResult result = new Searcher().searchNodes(mated, 100);
        assertNull(result.bestMove());
        assertFalse(result.aborted());
    }

    private static boolean isLegal(Board board, Move candidate) {
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .anyMatch(m -> m.pack() == candidate.pack());
    }
}
