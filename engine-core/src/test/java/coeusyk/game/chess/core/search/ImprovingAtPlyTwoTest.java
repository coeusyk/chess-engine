package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A node decides `improving` by comparing its static evaluation with the one two plies up, which is the same side to
 * move. For a node at ply 2 that is the root. The root is searched by {@code searchRoot}, which calls its children at
 * ply 1 and never ran the node prelude, so {@code staticEvalStack[0]} stayed at the zero it is reset to. Every ply-2 node
 * then counted as improving exactly when its own evaluation was above zero, and late move reductions and late move
 * pruning used that flag. The root's static evaluation must be in slot 0 so ply 2 compares like every other ply.
 *
 * <p>The stack is read by reflection so the engine gains no test hook. The search is deterministic: one thread, a 16 MB
 * table, no clock.
 */
class ImprovingAtPlyTwoTest {

    /** Correction history moves a static evaluation by at most this much (CorrectionHistoryBoundTest). */
    private static final int CORRECTION_CAP_CP = 32;

    private static int[] stack(Searcher searcher) throws ReflectiveOperationException {
        Field f = Searcher.class.getDeclaredField("staticEvalStack");
        f.setAccessible(true);
        return (int[]) f.get(searcher);
    }

    private static void assertRootSlotHoldsRootEval(String fen) throws ReflectiveOperationException {
        Board board = new Board(fen);
        board.setSearchMode(true);
        int rootEval = new Evaluator().evaluate(board);

        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        searcher.searchDepth(board, 6);

        int slot = stack(searcher)[0];
        assertTrue(Math.abs(slot - rootEval) <= CORRECTION_CAP_CP,
                "staticEvalStack[0] = " + slot + " but the root's static evaluation is " + rootEval + " (" + fen + ")");
    }

    @Test
    void theRootSlotHoldsTheRootEvaluationWhenTheSideToMoveIsAhead() throws ReflectiveOperationException {
        // White to move with an extra rook: the root evaluation is far above zero.
        assertRootSlotHoldsRootEval("4k3/pppp4/8/8/8/8/PPPP4/R3K2R w KQ - 0 1");
    }

    @Test
    void theRootSlotHoldsTheRootEvaluationWhenTheSideToMoveIsBehind() throws ReflectiveOperationException {
        // Black to move a rook down: the root evaluation is far below zero, so a zero slot would call almost every
        // ply-2 node improving.
        assertRootSlotHoldsRootEval("4k3/pppp4/8/8/8/8/PPPP4/R3K2R b KQ - 0 1");
    }
}
