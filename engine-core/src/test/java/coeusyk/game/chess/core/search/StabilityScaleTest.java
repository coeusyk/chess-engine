package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The best-move stability scale of the soft time limit (#356). The scale compared the previous and the current root
 * move with Object.equals, which is reference equality for Move, so it matched never and every depth from 5 on was
 * scored as "the best move just changed" (scale 1.20). The discounts for a stable move (0.85 and 0.75) were
 * unreachable in a real search.
 */
class StabilityScaleTest {

    /** White wins an undefended queen with Qxd5+ and keeps doing so at every depth. */
    private static final String STABLE_BEST_MOVE = "k7/8/8/3q4/8/8/8/K2Q4 w - - 0 1";

    private static SearchTimeStats clockedSearch(String fen) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(fen);
        board.setSearchMode(true);
        TimeManager clock = new TimeManager();
        clock.configureClock(board.getActiveColor(), 20_000, 20_000, 50, 50);
        SearchResult result = searcher.searchWithTimeManager(board, 30, clock);
        assertTrue(result.depthReached() >= 8, "the position is searched deep enough for the stability rule: " + result.depthReached());
        return searcher.timeStats();
    }

    @Test
    void aBestMoveThatNeverChangesReachesTheStableDiscounts() {
        SearchTimeStats stats = clockedSearch(STABLE_BEST_MOVE);
        assertEquals(0.75, stats.stabilityScaleLow, 1e-9, "stable for three or more depths");
    }

    /**
     * {@code go movetime} asks for a fixed time. The scale shortened it to 75 percent once the best move was stable,
     * although it was made for the allocation from a clock. The budget here is 1,000 seconds with 800 already used, so
     * the time the test itself takes does not matter.
     */
    @Test
    void aStableMoveDoesNotShortenAFixedMoveTime() {
        TimeManager manager = new TimeManager();
        manager.configureMovetime(1_000_000L);
        assertFalse(stopsWithAStableMoveAfter800Seconds(manager), "a fixed time is used in full");

        manager.configurePonder();
        manager.configurePonderHit(System.nanoTime());
        assertFalse(stopsWithAStableMoveAfter800Seconds(manager), "also after a ponder hit");

        // Soft limit 996 s: the discount still applies to a budget taken from a clock, on a reused manager too.
        manager.configureClock(Piece.White, 14_940_000L, 14_940_000L, 0L, 0L, 40);
        assertTrue(stopsWithAStableMoveAfter800Seconds(manager), "a clock budget still ends early");

        manager.configurePonder();
        manager.configurePonderHit(System.nanoTime());
        assertTrue(stopsWithAStableMoveAfter800Seconds(manager), "a clock budget after a ponder hit too");

        manager.configureMovetime(1_000_000L);
        assertFalse(stopsWithAStableMoveAfter800Seconds(manager), "and a fixed time after a clock does not");
    }

    /** The ponder hit arrives while the search runs, 800 of the 1,000 seconds ago. */
    @Test
    void aFixedMoveTimeStaysFixedWhenThePonderHitArrivesDuringTheSearch() {
        TimeManager manager = new TimeManager();
        manager.configureMovetime(1_000_000L);
        manager.configurePonder();
        manager.startNow();
        manager.setStabilityScale(0.75);
        manager.configurePonderHit(System.nanoTime() - 800_000_000_000L);
        manager.setStabilityScale(0.75);
        assertFalse(manager.shouldStopSoft());
    }

    @Test
    void aChangedMoveDoesNotExtendAFixedMoveTime() {
        TimeManager manager = new TimeManager();
        manager.configureMovetime(1_000_000L);
        manager.markRequestReceived(System.nanoTime() - 1_100_000_000_000L);
        manager.startNow();
        manager.setStabilityScale(1.20);
        assertTrue(manager.shouldStopSoft(), "1,100 of 1,000 seconds are used");
    }

    private static boolean stopsWithAStableMoveAfter800Seconds(TimeManager manager) {
        manager.markRequestReceived(System.nanoTime() - 800_000_000_000L);
        manager.startNow();
        manager.setStabilityScale(0.75);
        return manager.shouldStopSoft();
    }

    @Test
    void aFixedMoveTimeSearchReportsThatNoScaleWasApplied() {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(STABLE_BEST_MOVE);
        board.setSearchMode(true);
        TimeManager manager = new TimeManager();
        manager.configureMovetime(3_600_000L);
        SearchResult result = searcher.searchWithTimeManager(board, 9, manager);
        assertTrue(result.depthReached() >= 8, "deep enough for the stability rule: " + result.depthReached());
        assertEquals(1.0, searcher.timeStats().stabilityScaleLow, 1e-9);
        assertEquals(1.0, searcher.timeStats().stabilityScaleHigh, 1e-9);
    }

    @Test
    void theScaleIsNotStuckAtTheInstabilityValue() {
        SearchTimeStats stats = clockedSearch(STABLE_BEST_MOVE);
        assertTrue(stats.stabilityScaleLow < 1.0, "some depth was scored as stable");
        assertTrue(stats.toLine(8, 100L, 50L, 80L).contains("scale_low=0.75"));
    }
}
