package coeusyk.game.chess.core.search;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * Pins the adaptive null-move reduction (Horizon, #401): R = 3 + depth / 6 + min(3, (staticEval - beta) / 200), and a
 * null child depth that never goes below 0. alphaBeta hands only a depth of exactly 0 to quiescence, so a negative child
 * depth would be searched as a full node.
 */
class NullMoveReductionTest {

    @Test
    void reductionGrowsWithDepthAndWithTheMarginAboveBeta() {
        assertEquals(3, Searcher.nullMoveReduction(4, 100, 100));
        assertEquals(3, Searcher.nullMoveReduction(5, 299, 100));   // 199 above beta is below one step
        assertEquals(4, Searcher.nullMoveReduction(6, 100, 100));
        assertEquals(4, Searcher.nullMoveReduction(4, 300, 100));
        assertEquals(6, Searcher.nullMoveReduction(12, 300, 100));
        assertEquals(5, Searcher.nullMoveReduction(12, 299, 100));
        assertEquals(6, Searcher.nullMoveReduction(4, 900, 100));   // the margin term is capped at 3
        assertEquals(6, Searcher.nullMoveReduction(4, 30_000, 100));
        assertEquals(8, Searcher.nullMoveReduction(13, 2_000, -500));
    }

    @Test
    void theNullChildDepthIsNeverNegative() {
        assertEquals(0, Searcher.nullMoveChildDepth(4, 3));
        assertEquals(0, Searcher.nullMoveChildDepth(4, 6));
        assertEquals(1, Searcher.nullMoveChildDepth(6, 4));
        assertEquals(6, Searcher.nullMoveChildDepth(12, 5));
    }
}
