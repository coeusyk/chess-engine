package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The correction history adds at most 32 cp to the static evaluation (#267, item 4). Its key, its saturation and its update
 * conditions were classed as design choices on #267, and that decision rests on this cap: a saturated or colour-blind entry
 * can move the evaluation by 32 cp and no more. The test reads the table after real searches and checks that the clamp
 * holds and that it is reached, so the bound is enforced by the clamp and not by small errors that never test it.
 *
 * <p>The searches are deterministic: one thread, a 16 MB table, no clock. The table is read by reflection so the engine
 * gains no test hook.
 */
class CorrectionHistoryBoundTest {

    private static final int DEPTH = 8;
    /** White wins the black queen for nothing: the static evaluation sees equal queens, the search a queen up. */
    private static final String HANGING_QUEEN = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1";
    private static final List<String> POSITIONS = List.of(
            HANGING_QUEEN,
            "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
            "r1bq1rk1/pp3pp1/2n1pn1p/3p4/2PP4/P1N1PN2/1P1B1PPP/R2QK2R w KQ - 0 1",
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");

    private static int staticInt(String name) throws ReflectiveOperationException {
        Field f = Searcher.class.getDeclaredField(name);
        f.setAccessible(true);
        return f.getInt(null);
    }

    private static int[][] table(Searcher searcher) throws ReflectiveOperationException {
        Field f = Searcher.class.getDeclaredField("correctionHistory");
        f.setAccessible(true);
        return (int[][]) f.get(searcher);
    }

    @Test
    void theAppliedCorrectionIsCappedAt32Centipawns() throws ReflectiveOperationException {
        assertEquals(32, staticInt("CORRECTION_HISTORY_MAX") / staticInt("CORRECTION_HISTORY_GRAIN"));
    }

    @Test
    void searchesNeverPushAnEntryPastTheClampAndALargeErrorReachesIt() throws ReflectiveOperationException {
        int max = staticInt("CORRECTION_HISTORY_MAX");
        for (String fen : POSITIONS) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            Board board = new Board(fen);
            board.setSearchMode(true);
            searcher.searchDepth(board, DEPTH);

            int largest = 0;
            for (int[] side : table(searcher)) {
                for (int value : side) {
                    largest = Math.max(largest, Math.abs(value));
                }
            }
            assertTrue(largest <= max, "an entry passed the clamp (" + largest + " > " + max + ") at " + fen);
            if (fen.equals(HANGING_QUEEN)) {
                assertEquals(max, largest, "a queen-sized search error should saturate an entry at " + fen);
            }
        }
    }
}
