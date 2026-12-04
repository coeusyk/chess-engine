package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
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

    @Test
    void theScaleIsNotStuckAtTheInstabilityValue() {
        SearchTimeStats stats = clockedSearch(STABLE_BEST_MOVE);
        assertTrue(stats.stabilityScaleLow < 1.0, "some depth was scored as stable");
        assertTrue(stats.toLine(8, 100L, 50L, 80L).contains("scale_low=0.75"));
    }
}
