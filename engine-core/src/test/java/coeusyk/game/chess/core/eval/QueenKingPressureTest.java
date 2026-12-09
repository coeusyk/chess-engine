package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A queen that aims at the enemy king zone adds attacker pressure like any other piece. ATK_WEIGHT_QUEEN used
 * to be 0, which made the queen invisible to the attack-unit model while its rook and knight partners counted.
 */
class QueenKingPressureTest {
    // White Qg4 and Rh3 both reach the black king zone (g6 and h7). Black has no pawn on g or h.
    private static final String WHITE_ATTACKS = "r4rk1/ppp2p2/8/8/6Q1/7R/PPP2PPP/6K1 w - - 0 1";
    // The same position with the colours swapped.
    private static final String BLACK_ATTACKS = "6k1/ppp2ppp/7r/6q1/8/8/PPP2P2/R4RK1 b - - 0 1";

    private static int evalWithQueenWeight(String fen, int weight) {
        int saved = EvalParams.ATK_WEIGHT_QUEEN;
        try {
            EvalParams.ATK_WEIGHT_QUEEN = weight;
            return new Evaluator().evaluate(new Board(fen));
        } finally {
            EvalParams.ATK_WEIGHT_QUEEN = saved;
        }
    }

    @Test
    void theDefaultQueenWeightIsPositive() {
        assertTrue(EvalParams.ATK_WEIGHT_QUEEN > 0, "a queen must count as an attacker of the king zone");
    }

    @Test
    void aQueenAimedAtTheKingZoneRaisesTheAttackersScore() {
        int withQueenCounted = new Evaluator().evaluate(new Board(WHITE_ATTACKS));
        int queenIgnored = evalWithQueenWeight(WHITE_ATTACKS, 0);
        assertTrue(withQueenCounted > queenIgnored,
                "queen pressure on the king zone must lift the attacker's score: " + withQueenCounted + " vs " + queenIgnored);
    }

    @Test
    void theQueenTermIsColourSymmetric() {
        assertEquals(new Evaluator().evaluate(new Board(WHITE_ATTACKS)), new Evaluator().evaluate(new Board(BLACK_ATTACKS)));
        assertEquals(evalWithQueenWeight(WHITE_ATTACKS, 7), evalWithQueenWeight(BLACK_ATTACKS, 7));
    }

    @Test
    void aQueenOutsideTheKingZoneAddsNothing() {
        // Queen on d1 sees the d-file and the diagonals through e2 and c2, none of which reach f6-h8.
        String fen = "6k1/5ppp/8/8/8/8/5PPP/3Q2K1 w - - 0 1";
        assertEquals(evalWithQueenWeight(fen, 0), evalWithQueenWeight(fen, 9));
    }
}
