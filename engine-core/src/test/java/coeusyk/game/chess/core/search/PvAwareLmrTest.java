package coeusyk.game.chess.core.search;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * Pins PV-aware LMR (Horizon, #401): a quiet move is eligible from the second move (0-based index 1) at a non-PV node and
 * from the third (index 2) at a PV node, and a PV node reduces one ply less than the table. The +1 when not improving is
 * the existing rule. A reduction of 0 means the move is searched without a reduced probe.
 */
class PvAwareLmrTest {

    @Test
    void eligibilityStartsEarlierAndOneMoveLaterAtPvNodes() {
        assertEquals(1, Searcher.firstLmrMoveIndex(false));
        assertEquals(2, Searcher.firstLmrMoveIndex(true));
    }

    @Test
    void aPvNodeReducesOnePlyLessThanTheTableAndNotImprovingAddsOne() {
        assertEquals(1, Searcher.lmrReduction(1, false, true));
        assertEquals(2, Searcher.lmrReduction(1, false, false));
        assertEquals(0, Searcher.lmrReduction(1, true, true));
        assertEquals(1, Searcher.lmrReduction(1, true, false));
        assertEquals(3, Searcher.lmrReduction(3, false, true));
        assertEquals(2, Searcher.lmrReduction(3, true, true));
        assertEquals(3, Searcher.lmrReduction(3, true, false));
    }
}
