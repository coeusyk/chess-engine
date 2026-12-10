package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;

/**
 * The root never stores into the table, so a root entry is left over from an earlier search. These tests pin the order
 * of precedence for the move searched first at the root: the test hint, then the preferred move (the last completed
 * iteration's best), and the stale table entry only when there is no preferred move.
 */
class RootFirstMoveTest {

    private static final long ROOT_KEY = 0x1234_5678_9ABC_DEF1L;

    /** A table entry for the root holding {@code packedMove}, read back as the search reads it. */
    private static long rootEntry(int packedMove) {
        TranspositionTable table = new TranspositionTable(1);
        table.store(ROOT_KEY, packedMove, 6, 25, TTBound.EXACT);
        long data = table.probeData(ROOT_KEY);
        assertEquals(packedMove, TranspositionTable.bestMoveOf(data));
        return data;
    }

    @Test
    void thePreferredMoveGoesAheadOfAStaleTableEntry() {
        Move preferred = new Move(12, 28, null);
        long entry = rootEntry(Move.of(6, 21));

        assertSame(preferred, Searcher.rootFirstMove(null, preferred, entry));
    }

    @Test
    void theTableEntryIsUsedWhenThereIsNoPreferredMove() {
        int stored = Move.of(6, 21, Move.FLAG_NORMAL);
        Move first = Searcher.rootFirstMove(null, null, rootEntry(stored));

        assertEquals(stored, first.pack());
    }

    @Test
    void aPromotionInTheTableEntryKeepsItsPiece() {
        int stored = Move.of(52, 60, Move.FLAG_PROMO_N);
        Move first = Searcher.rootFirstMove(null, null, rootEntry(stored));

        assertEquals(stored, first.pack());
    }

    @Test
    void theTestHintStillOutranksEverything() {
        Move hint = new Move(1, 18, null);
        Move preferred = new Move(12, 28, null);

        assertSame(hint, Searcher.rootFirstMove(hint, preferred, rootEntry(Move.of(6, 21))));
    }

    @Test
    void withNoHintNoPreferredMoveAndAMissThereIsNoFirstMove() {
        assertNull(Searcher.rootFirstMove(null, null, TranspositionTable.MISS));
    }
}
