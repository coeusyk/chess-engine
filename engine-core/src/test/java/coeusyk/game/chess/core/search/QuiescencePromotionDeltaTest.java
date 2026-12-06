package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The node-level big-delta check in quiescence assumes the best a move can gain is a queen plus the margin. A pawn
 * on the seventh rank can capture a rook and promote, which is worth more than that, so the check must not return
 * the stand-pat score for such a node when alpha sits above it (#267).
 */
class QuiescencePromotionDeltaTest {
    /** White pawn b7 can take the rook on a8 and promote. Static eval is far below the full search value. */
    private static final String PROMOTION_AVAILABLE = "r3k3/1P6/8/8/8/8/PPPP4/4K3 w - - 0 1";
    /** Same material with the pawn kept on the second rank: nothing can promote. */
    private static final String NO_PROMOTION = "r3k3/8/8/8/8/8/PPPP4/4K3 w - - 0 1";

    /** Queen value plus margin, the gain bound the node-level check applies without a promotion allowance. */
    private static final int PLAIN_BIG_DELTA = 900 + 200;

    /** The same position with colours and ranks mirrored, Black to move, so the other seventh-rank mask is used. */
    private static final String PROMOTION_AVAILABLE_BLACK = "4k3/pppp4/8/8/8/8/1p6/R3K3 b - - 0 1";

    @ParameterizedTest
    @ValueSource(strings = {PROMOTION_AVAILABLE, PROMOTION_AVAILABLE_BLACK})
    void aNarrowWindowDoesNotPruneAPositionWithAPromotionCapture(String fen) {
        int fullWindow = new Searcher().quiescenceForTesting(new Board(fen), -10000, 10000, 0);
        int standPat = new Evaluator().evaluate(new Board(fen));
        int alpha = fullWindow - 1;
        assertTrue(standPat + PLAIN_BIG_DELTA < alpha,
                "precondition: stand-pat " + standPat + " plus the plain big delta must sit below alpha " + alpha);

        int narrow = new Searcher().quiescenceForTesting(new Board(fen), alpha, 10000, 0);

        assertTrue(narrow > alpha,
                "full window value " + fullWindow + " is above alpha " + alpha + " but the narrow window returned " + narrow);
    }

    @Test
    void theNodePruneStillFiresWhenNothingCanPromote() {
        int standPat = new Evaluator().evaluate(new Board(NO_PROMOTION));
        int alpha = standPat + PLAIN_BIG_DELTA + 1;

        int narrow = new Searcher().quiescenceForTesting(new Board(NO_PROMOTION), alpha, 10000, 0);

        assertEquals(standPat, narrow);
    }
}
