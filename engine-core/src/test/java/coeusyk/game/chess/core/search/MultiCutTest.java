package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Method;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The multicut of the singular search. A constant evaluation of 200 makes every searched move worth 200 to the side to
 * move at the node, so the table move (stored score 200) and every alternative beat {@code singularBeta = 200 - 54 + 1}.
 * A node that cuts returns 147, and a node that runs its move loop returns 200.
 */
class MultiCutTest {

    private static final String POSITION = "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1";
    private static final String NEAR_FIFTY = "4k3/8/8/8/8/8/4P3/4K3 w - - 95 80";
    private static final int DEPTH = 8;
    private static final int SCORE = 200;
    private static final int SINGULAR_BETA = 147;
    private static final int TT_MOVE = Move.of(52, 36, Move.FLAG_EP_TARGET);

    @Test
    void aZeroWindowNodeWithTwoMovesAboveBetaReturnsSingularBeta() throws Exception {
        assertEquals(SINGULAR_BETA, searchNode(SearchSwitches.production(), 99, 100));
    }

    @Test
    void theKeyOffRunsTheMoveLoop() throws Exception {
        assertEquals(SCORE, searchNode(SearchSwitches.withOff(Feature.MULTICUT), 99, 100));
    }

    @Test
    void aPrincipalVariationNodeRunsTheMoveLoop() throws Exception {
        assertEquals(SCORE, searchNode(SearchSwitches.production(), 0, 100));
    }

    @Test
    void aBetaAboveSingularBetaRunsTheMoveLoop() throws Exception {
        assertEquals(SCORE, searchNode(SearchSwitches.production(), 159, 160));
    }

    @Test
    void theGateNeedsEveryGuard() {
        Searcher searcher = searcher(SearchSwitches.production());
        Board board = new Board(POSITION);

        assertTrue(searcher.canMultiCut(board, DEPTH, SCORE, 99, 100), "zero window below singularBeta");
        assertTrue(searcher.canMultiCut(board, DEPTH, SCORE, SINGULAR_BETA - 1, SINGULAR_BETA), "beta at singularBeta");
        assertFalse(searcher.canMultiCut(board, DEPTH, SCORE, SINGULAR_BETA, SINGULAR_BETA + 1), "beta above it");
        assertFalse(searcher.canMultiCut(board, DEPTH, SCORE, 0, 100), "principal variation node");
        assertFalse(searcher.canMultiCut(board, DEPTH, Searcher.MATE_SCORE - 9, 99, 100), "mate score in the table");
        assertFalse(searcher.canMultiCut(board, DEPTH, SCORE, -99_700, -99_699), "tablebase range window");
        assertFalse(searcher.canMultiCut(new Board(NEAR_FIFTY), DEPTH, SCORE, 99, 100), "near the fifty-move rule");
        assertFalse(searcher(SearchSwitches.withOff(Feature.MULTICUT)).canMultiCut(board, DEPTH, SCORE, 99, 100), "key");
    }

    private static Searcher searcher(SearchSwitches switches) {
        return new Searcher(false, false, false, false, false, false, switches);
    }

    /** alphaBeta at a node whose table entry is one ply too shallow to cut, deep enough for the singular search. */
    private static int searchNode(SearchSwitches switches, int alpha, int beta) throws Exception {
        Board board = new Board(POSITION);
        board.setSearchMode(true);
        Searcher searcher = searcher(switches);
        searcher.setEvaluatorStrategy(position -> SCORE);
        TranspositionTable table = new TranspositionTable(1);
        table.store(board.getZobristHash(), TT_MOVE, DEPTH - 1, SCORE, TTBound.LOWER_BOUND);
        searcher.setSharedTranspositionTable(table);

        Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        alphaBeta.setAccessible(true);
        return (int) alphaBeta.invoke(searcher, board, DEPTH, 0, alpha, beta, (BooleanSupplier) () -> false, false, 0,
                0, false);
    }
}
