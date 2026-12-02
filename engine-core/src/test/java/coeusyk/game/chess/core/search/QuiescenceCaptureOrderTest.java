package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

/** The quiescence ordering key: victim value first, cheapest attacker first, pawn captures included. */
class QuiescenceCaptureOrderTest {

    // Square indices count from a8 = 0 to h1 = 63, as the move generator does.
    private static final int A1 = 56;
    private static final int A2 = 48;
    private static final int D4 = 35;
    private static final int C5 = 26;
    private static final int E7 = 12;
    private static final int E8 = 4;

    @Test
    void pawnTakingQueenIsTriedBeforeQueenTakingPawn() {
        Board board = new Board("k7/8/8/2q5/3P4/8/p7/Q3K3 w - - 0 1");
        MoveOrderer orderer = new MoveOrderer();

        int pawnTakesQueen = orderer.quiescenceCaptureScore(board, Move.of(D4, C5));
        int queenTakesPawn = orderer.quiescenceCaptureScore(board, Move.of(A1, A2));

        assertTrue(pawnTakesQueen > queenTakesPawn,
                "PxQ " + pawnTakesQueen + " must outrank QxP " + queenTakesPawn);
    }

    @Test
    void quietQueenPromotionOutranksQueenTakingPawnButNotPawnTakingQueen() {
        Board promotion = new Board("k7/4P3/8/8/8/8/8/4K3 w - - 0 1");
        Board captures = new Board("k7/8/8/2q5/3P4/8/p7/Q3K3 w - - 0 1");
        MoveOrderer orderer = new MoveOrderer();

        int quietPromotion = orderer.quiescenceCaptureScore(promotion, Move.of(E7, E8, Move.FLAG_PROMO_Q));
        int queenTakesPawn = orderer.quiescenceCaptureScore(captures, Move.of(A1, A2));
        int pawnTakesQueen = orderer.quiescenceCaptureScore(captures, Move.of(D4, C5));

        assertTrue(quietPromotion > queenTakesPawn,
                "quiet promotion " + quietPromotion + " must outrank QxP " + queenTakesPawn);
        assertTrue(quietPromotion < pawnTakesQueen,
                "quiet promotion " + quietPromotion + " must rank below PxQ " + pawnTakesQueen);
    }
}
