package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A passed pawn whose stop square holds an enemy piece keeps only part of its rank bonus (half, by a one bit shift).
 * The residual study behind the change found such pawns overvalued by the rank bonus alone, by 0.56 of the tapered
 * bonus when the blocker is a piece and 0.79 when it is the king.
 */
class BlockedPasserTest {

    // White passer on e5, black knight blocking on e6.
    private static final String WHITE_BLOCKED = "4k3/8/4n3/4P3/8/8/8/4K3 w - - 0 1";
    // Same material, the knight on a6 so the stop square is empty.
    private static final String WHITE_FREE = "4k3/8/n7/4P3/8/8/8/4K3 w - - 0 1";
    // White pawn on e5 is not passed (black pawn on d7 attacks the file ahead), black knight on e6.
    private static final String WHITE_BLOCKED_NOT_PASSED = "4k3/3p4/4n3/4P3/8/8/8/4K3 w - - 0 1";
    private static final String WHITE_FREE_NOT_PASSED = "4k3/3p4/n7/4P3/8/8/8/4K3 w - - 0 1";

    private static long packed(String fen) {
        Board b = new Board(fen);
        return PawnStructure.blockedPasserPacked(b.getWhitePawns(), b.getBlackPawns(),
                b.getWhiteOccupancy(), b.getBlackOccupancy());
    }

    private static int mg(long p) { return (int) (p >> 32); }

    private static int eg(long p) { return (int) p; }

    @Test
    void correctionRemovesHalfTheRankBonusOfABlockedPasser() {
        long blocked = packed(WHITE_BLOCKED);
        int idx = 4; // fifth rank for white
        assertEquals(-(EvalParams.PASSED_PAWN_RANK_BONUS_MG[idx] >> 1), mg(blocked));
        assertEquals(-(EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx] >> 1), eg(blocked));
    }

    @Test
    void noCorrectionWithoutABlockerOrWithoutAPassedPawn() {
        assertEquals(0L, packed(WHITE_FREE));
        assertEquals(0L, packed(WHITE_BLOCKED_NOT_PASSED));
        assertEquals(0L, packed("4k3/8/4N3/4P3/8/8/8/4K3 w - - 0 1"), "own piece on the stop square is no blockade");
    }

    @Test
    void blackBlockedPasserIsTheMirrorImage() {
        long white = packed(WHITE_BLOCKED);
        long black = packed(EvaluatorTest.colorFlipFen(WHITE_BLOCKED));
        assertEquals(-mg(white), mg(black));
        assertEquals(-eg(white), eg(black));
    }

    /**
     * Raising the passed-pawn bonus must raise the score of a blocked passer by about half as much as that of the same
     * passer with a free stop square. Each reading uses its own evaluator because the pawn hash caches the rank bonus.
     */
    @Test
    void evaluatorCountsABlockedPasserAtHalfWeight() {
        int idx = 4;
        int baseEg = EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx];
        int step = 48;
        try {
            int blocked0 = new Evaluator().evaluate(new Board(WHITE_BLOCKED));
            int free0 = new Evaluator().evaluate(new Board(WHITE_FREE));
            int blockedNotPassed0 = new Evaluator().evaluate(new Board(WHITE_BLOCKED_NOT_PASSED));
            EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx] = baseEg + step;
            int blockedGain = new Evaluator().evaluate(new Board(WHITE_BLOCKED)) - blocked0;
            int freeGain = new Evaluator().evaluate(new Board(WHITE_FREE)) - free0;
            int notPassedGain = new Evaluator().evaluate(new Board(WHITE_BLOCKED_NOT_PASSED)) - blockedNotPassed0;

            // Phase is 1 of 24 in all three, so the endgame weight carries 23/24 of the step.
            assertTrue(freeGain >= 40, "free passer gain " + freeGain);
            assertTrue(Math.abs(blockedGain - freeGain / 2) <= 2,
                    "blocked gain " + blockedGain + " should be about half of the free gain " + freeGain);
            assertEquals(0, notPassedGain, "a pawn that is not passed carries no rank bonus");
        } finally {
            EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx] = baseEg;
        }
    }

    @Test
    void evaluationStaysColorSymmetricForBlockedPassers() {
        String[] fens = {
                WHITE_BLOCKED,
                WHITE_BLOCKED_NOT_PASSED,
                "8/8/3k4/3P4/8/8/8/4K3 b - - 0 1",
                "4k3/8/8/8/3p4/3K4/8/8 w - - 0 1",
                "r3k3/1P6/1n6/8/8/8/8/R3K3 w - - 0 1",
                "4k3/1p6/8/8/8/8/1P2P1p1/4K1B1 w - - 0 1",
        };
        for (String fen : fens) {
            int a = new Evaluator().evaluate(new Board(fen));
            int b = new Evaluator().evaluate(new Board(EvaluatorTest.colorFlipFen(fen)));
            assertEquals(a, b, fen);
        }
    }
}
