package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

import java.lang.reflect.Method;
import java.util.List;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Level-2 ordered node-trace hash self-tests (plan section 5, item 2).
 *
 * <p>Run with {@code -Dvex.traceHash=true} to exercise the full-search trace assertions. The direct
 * ordering-sensitivity test always runs.
 */
class OrderedNodeTraceHashTest {

    private static final String START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    private static final String KIWIPETE_FEN =
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";

    @Test
    void swappingTwoMovesChangesTheOrderedTraceHash() {
        int moveA = Move.of(52, 36); // e2e4
        int moveB = Move.of(51, 35); // d2d4

        Searcher first = new Searcher();
        first.resetNodeTrace();
        first.recordNodeTrace(2, 1, 0, moveA);
        first.recordNodeTrace(2, 1, 1, moveB);

        Searcher swapped = new Searcher();
        swapped.resetNodeTrace();
        swapped.recordNodeTrace(2, 1, 0, moveB);
        swapped.recordNodeTrace(2, 1, 1, moveA);

        assertEquals(2L, first.nodeTraceCount());
        assertEquals(2L, swapped.nodeTraceCount());
        assertNotEquals(first.nodeTraceHash(), swapped.nodeTraceHash(),
                "a one-move ordering swap must alter the ordered trace hash");
    }

    @Test
    @EnabledIfSystemProperty(named = "vex.traceHash", matches = "true")
    void traceHashIsDeterministicAndDetectsPlantedOneMoveOrderingChange() throws Exception {
        record Case(String fen, int plantedTtMove) {}
        List<Case> cases = List.of(
                new Case(START_FEN, Move.of(55, 47)), // h2h3
                new Case(KIWIPETE_FEN, Move.of(48, 40)) // a2a3
        );
        for (Case c : cases) {
            long firstHash = runAlphaBeta(c.fen(), 3, null);
            long secondHash = runAlphaBeta(c.fen(), 3, null);
            assertEquals(firstHash, secondHash, "identical runs must match for " + c.fen());

            // Seed a legal non-first TT move at depth 1 (too shallow to cut, just enough to reorder slot 0).
            TranspositionTable seeded = new TranspositionTable(1);
            Board b = new Board(c.fen());
            b.setSearchMode(true);
            seeded.store(b.getZobristHash(), c.plantedTtMove(), 1, 0, TTBound.UPPER_BOUND);
            long shiftedHash = runAlphaBeta(c.fen(), 3, seeded);

            assertNotEquals(firstHash, shiftedHash,
                    "a planted one-move ordering change must flip the ordered trace hash for " + c.fen());
        }
    }

    private static long runAlphaBeta(String fen, int depth, TranspositionTable table) throws Exception {
        Searcher searcher = new Searcher();
        if (table != null) {
            searcher.setSharedTranspositionTable(table);
        } else {
            searcher.setTranspositionTableSizeMb(1);
        }
        searcher.setInstrumentationEnabled(false);
        searcher.resetNodeTrace();
        Board board = new Board(fen);
        board.setSearchMode(true);
        Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        alphaBeta.setAccessible(true);
        // Full PV window guarantees RFP, razoring and NMP cannot short-circuit before move ordering.
        alphaBeta.invoke(searcher, board, depth, 0, -30_000, 30_000, (BooleanSupplier) () -> false, false, 0, 4, false);
        assertTrue(searcher.nodeTraceCount() > 0, "search must record made moves for " + fen);
        return searcher.nodeTraceHash();
    }
}
