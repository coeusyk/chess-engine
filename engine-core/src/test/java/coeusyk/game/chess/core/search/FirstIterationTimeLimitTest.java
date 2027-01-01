package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The first search of a fresh process spends tens of milliseconds in first-use setup that is charged to the clock, so
 * the soft limit can already have passed when the search starts. The soft limit decides whether to start another
 * iteration, so it must not stop the first one: without it the engine has no searched answer. The hard limit is
 * checked before the first iteration starts, and so are an external stop and the node budget. The clock is read at
 * every poll of the first 1024 polls, which covers a depth 1 search (about 60 polls from the start position), so a hard
 * limit that expires during the first iteration ends it too, with the best root move found so far or else the move the
 * root searches first. The origins here are set far from the limits (seconds against minutes), so no test depends on how
 * fast the machine runs.
 * <p>
 * Which tests fail on which earlier code. Without the loop head change of #427 three of them fail: the two
 * soft-limit-passed tests (the four argument and the three argument entry point) and the
 * stop-during-the-first-iteration test, because the loop head then aborted after one poll on the passed soft limit.
 * Without the unthrottled first 1024 clock reads, the hard-limit-during-the-first-iteration test fails, because the
 * clock was then read only once before depth 1 and the next time at poll 1024. The remaining five are guards for
 * behavior that must not change: passed hard limit, passed movetime, external stop before the search, exhausted node
 * budget and a fixed depth search.
 */
class FirstIterationTimeLimitTest {

    private static final long SECOND_NANOS = 1_000_000_000L;

    /**
     * Soft limit 89,970 ms and hard limit 179,910 ms (white to move, 3,600 s on the clock, the default move overhead
     * of a new TimeManager, 30 ms).
     */
    private static TimeManager longClock() {
        TimeManager clock = new TimeManager();
        clock.configureClock(Piece.White,3_600_000L, 3_600_000L, 0L, 0L, 0);
        assertTrue(clock.getSoftLimitMs() < 100_000L && clock.getHardLimitMs() > 150_000L,
                "soft " + clock.getSoftLimitMs() + " hard " + clock.getHardLimitMs());
        return clock;
    }

    private static boolean isLegalRootMove(Board board, Move move) {
        List<Move> legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        return move != null && legal.stream().anyMatch(m -> m.startSquare == move.startSquare && m.targetSquare == move.targetSquare);
    }

    @Test
    void aSoftLimitThatPassedBeforeTheSearchStillLetsDepthOneComplete() {
        TimeManager clock = longClock();
        clock.markRequestReceived(System.nanoTime() - 100 * SECOND_NANOS);
        Board board = new Board();

        SearchResult result = new Searcher().searchWithTimeManager(board, 64, clock, () -> false, null);

        assertTrue(clock.shouldStopSoft(), "the soft limit must have passed for this test to mean anything");
        assertFalse(clock.shouldStopHard(), "the hard limit must not have passed");
        assertEquals(1, result.depthReached(), "exactly the first iteration runs, the soft limit ends the search after it");
        assertNotNull(result.bestMove());
        assertFalse(result.principalVariation().isEmpty(), "the move comes from a search, not from the legal move fallback");
        assertFalse(result.aborted(), "the iteration finished, the soft limit only declined the next one");
        assertTrue(isLegalRootMove(board, result.bestMove()));
    }

    @Test
    void theThreeArgumentEntryPointAlsoCompletesDepthOne() {
        TimeManager clock = longClock();
        clock.markRequestReceived(System.nanoTime() - 100 * SECOND_NANOS);

        SearchResult result = new Searcher().searchWithTimeManager(new Board(), 64, clock);

        assertEquals(1, result.depthReached());
        assertFalse(result.principalVariation().isEmpty());
    }

    @Test
    void aHardLimitThatPassedBeforeTheSearchEndsItBeforeAnyIteration() {
        TimeManager clock = longClock();
        clock.markRequestReceived(System.nanoTime() - 200 * SECOND_NANOS);
        Board board = new Board();

        SearchResult result = new Searcher().searchWithTimeManager(board, 64, clock, () -> false, null);

        assertTrue(clock.shouldStopHard(), "the hard limit must have passed for this test to mean anything");
        assertEquals(0, result.depthReached());
        assertTrue(result.aborted());
        assertTrue(result.principalVariation().isEmpty(), "no search ran, so no principal variation");
        assertTrue(isLegalRootMove(board, result.bestMove()), "the legal move fallback must still answer");
    }

    @Test
    void aMovetimeWhoseSoftAndHardLimitsPassedStillEndsBeforeAnyIteration() {
        TimeManager clock = new TimeManager();
        clock.configureMovetime(100L);
        clock.markRequestReceived(System.nanoTime() - 10 * SECOND_NANOS);
        Board board = new Board();

        SearchResult result = new Searcher().searchWithTimeManager(board, 64, clock, () -> false, null);

        assertEquals(0, result.depthReached());
        assertTrue(result.aborted());
        assertTrue(isLegalRootMove(board, result.bestMove()));
    }

    @Test
    void anExternalStopRaisedBeforeTheSearchEndsItBeforeAnyIteration() {
        TimeManager clock = longClock();
        clock.markRequestReceived(System.nanoTime() - 100 * SECOND_NANOS);
        Board board = new Board();

        SearchResult result = new Searcher().searchWithTimeManager(board, 64, clock, () -> true, null);

        assertEquals(0, result.depthReached());
        assertTrue(result.aborted());
        assertTrue(result.principalVariation().isEmpty(), "no search ran, so no principal variation");
        assertTrue(isLegalRootMove(board, result.bestMove()));
    }

    @Test
    void anExternalStopDuringTheFirstIterationEndsItAndTheFallbackStillAnswers() {
        TimeManager clock = longClock();
        clock.markRequestReceived(System.nanoTime() - 100 * SECOND_NANOS);
        Board board = new Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
        int[] polls = {0};

        // The loop head asks only the hard supplier while no iteration has completed, and it says go on. The stop is
        // raised from the seventh poll on, which is inside depth 1 (the root polls once per move).
        SearchResult result = new Searcher().searchWithTimeManager(board, 64, clock, () -> ++polls[0] > 6, null);

        assertEquals(0, result.depthReached());
        assertTrue(result.aborted());
        assertTrue(polls[0] > 6 && polls[0] < 200, "the stop must be seen promptly, polls " + polls[0]);
        assertTrue(isLegalRootMove(board, result.bestMove()));
    }

    /** Reads the hard limit through a counter and reports it expired from read {@code expireOnRead} on. */
    private static final class ExpiringClock extends TimeManager {
        private final int expireOnRead;
        private int reads;

        private ExpiringClock(int expireOnRead) {
            this.expireOnRead = expireOnRead;
            configureMovetime(3_600_000L);
        }

        @Override
        public boolean shouldStopHard() {
            return ++reads >= expireOnRead;
        }
    }

    @Test
    void aHardLimitThatExpiresDuringTheFirstIterationEndsItWithALegalMove() {
        ExpiringClock clock = new ExpiringClock(12);
        Board board = new Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");

        SearchResult result = new Searcher().searchWithTimeManager(board, 64, clock, () -> false, null);

        // The clock is read at every poll of a depth 1 search, so the twelfth read ends it. With one read per 1024
        // polls the first iteration would have run to completion (about 100 polls from this position).
        assertEquals(12, clock.reads);
        assertEquals(0, result.depthReached());
        assertTrue(result.aborted());
        assertTrue(isLegalRootMove(board, result.bestMove()));
    }

    @Test
    void anExhaustedNodeBudgetStillEndsTheSearchBeforeAnyIteration() {
        TimeManager clock = longClock();
        clock.markRequestReceived(System.nanoTime() - 100 * SECOND_NANOS);
        Board board = new Board();
        Searcher searcher = new Searcher();
        SearchNodeBudget budget = SearchNodeBudget.unshared(1);
        assertTrue(budget.tryConsume());
        searcher.setNodeBudget(budget);

        SearchResult result = searcher.searchWithTimeManager(board, 64, clock, () -> false, null);

        assertEquals(0, result.depthReached());
        assertTrue(result.aborted());
        assertTrue(isLegalRootMove(board, result.bestMove()));
    }

    @Test
    void aFixedDepthSearchIsUnchanged() {
        SearchResult result = new Searcher().searchDepth(new Board(), 4);

        assertEquals(4, result.depthReached());
        assertFalse(result.aborted());
    }
}
