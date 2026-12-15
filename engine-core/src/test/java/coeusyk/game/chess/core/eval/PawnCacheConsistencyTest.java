package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A pawn-cache hit must return what a miss computes: the packed entry (pawn structure mg and eg, connected pawn
 * difference) round-trips, and the score does not depend on whether the entry was cached or recomputed.
 */
class PawnCacheConsistencyTest {

    @Test
    void cachedEvaluationEqualsFreshEvaluationOnEveryPosition() {
        List<Board> boards = PawnCacheAllocationTest.positions();
        Evaluator shared = new Evaluator();
        shared.enablePawnHashStats();

        for (int pass = 0; pass < 2; pass++) {
            for (int i = 0; i < boards.size(); i++) {
                Board board = boards.get(i);
                int fresh = new Evaluator().evaluate(board);
                assertEquals(fresh, shared.evaluate(board), "pass " + pass + ", " + board.toFen());
            }
        }
        assertTrue(shared.getPawnHashHitRate() > 0.5, "the second pass must be served from the cache");
    }

    @Test
    void repeatedEvaluationInReverseOrderIsStable() {
        List<Board> boards = PawnCacheAllocationTest.positions();
        Evaluator shared = new Evaluator();
        int[] expected = new int[boards.size()];
        for (int i = 0; i < expected.length; i++) expected[i] = new Evaluator().evaluate(boards.get(i));
        for (int round = 0; round < 3; round++) {
            for (int i = expected.length - 1; i >= 0; i--) {
                assertEquals(expected[i], shared.evaluate(boards.get(i)), "round " + round + ", " + boards.get(i).toFen());
            }
        }
    }
}
