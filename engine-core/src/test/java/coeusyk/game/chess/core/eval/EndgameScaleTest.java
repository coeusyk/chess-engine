package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** The material predicates of {@link EndgameScale}: which configurations are scaled, and the near misses that are not. */
class EndgameScaleTest {

    private static final int N = EndgameScale.NONE;

    /** FEN then the expected factor. Every row is also checked colour flipped, which must give the same factor. */
    private static final Object[][] CASES = {
            // scaled
            {"8/8/4k3/8/8/2N5/3N4/4K3 w - - 0 1", EndgameScale.KNN_V_K},
            {"7k/8/8/8/8/1b6/8/2B1KB2 w - - 0 1", EndgameScale.KBB_V_KB},
            {"7k/8/8/8/8/1b6/8/2B1K1B1 w - - 0 1", EndgameScale.KBB_V_KB},     // bishops on the same colour
            {"8/8/4k3/8/r7/8/8/4KB1R w - - 0 1", EndgameScale.KRB_V_KR},
            {"7k/7P/6P1/8/5p2/8/7B/K4b2 w - - 0 1", EndgameScale.OPPOSITE_BISHOPS},          // two pawns up
            {"4k3/8/8/4p3/8/4P3/3P4/3BK1b1 w - - 0 1", EndgameScale.OPPOSITE_BISHOPS},       // one pawn up
            {"4k3/4p3/8/8/8/8/4P3/3BK1b1 w - - 0 1", EndgameScale.OPPOSITE_BISHOPS},         // equal pawns
            // real wins and neighbouring endings that are not scaled
            {"8/8/4k3/8/8/8/8/2B1KN2 w - - 0 1", N},                          // K+B+N v K
            {"8/8/4k3/8/8/8/8/2B1KB2 w - - 0 1", N},                          // K+B+B v K
            {"8/8/4k3/8/8/8/8/R2BK3 w - - 0 1", N},                           // K+R+B v K
            {"8/8/4k3/8/8/8/8/R3K3 w - - 0 1", N},                            // K+R v K
            {"8/8/4k3/8/8/8/8/Q3K3 w - - 0 1", N},                            // K+Q v K
            {"8/8/4k3/8/8/8/8/2B1KB2 w - - 0 1", N},
            {"4n3/8/4k3/8/8/8/8/2B1KB2 w - - 0 1", N},                        // K+B+B v K+N, a known win
            {"8/8/4k3/7p/8/2N5/3N4/4K3 w - - 0 1", N},                        // K+N+N v K+P, can be won
            {"4k3/8/8/8/8/PPP5/8/3BK1b1 w - - 0 1", N},                       // opposite bishops, three pawns up
            {"4k3/8/8/4p3/8/4P3/3P4/3B1K1B w - - 0 1", N},                    // two bishops and two pawns v a pawn
            {"4k3/4p3/8/8/8/1b6/4P3/3BK3 w - - 0 1", N},                      // bishops on the same colour, with pawns
            {"4k3/8/8/8/8/8/PP6/3BK3 w - - 0 1", N},                          // bishop and pawns v king
            {"4k3/8/8/p7/8/8/P7/3BK3 w - - 0 1", N},                          // B+P v P
            {"8/8/4k3/8/r7/8/8/4KN1R w - - 0 1", N},                          // K+R+N v K+R, not in the audit
            {"4k3/pp6/8/8/8/8/PP6/R3K3 w - - 0 1", N},                        // a rook up with pawns
            {"3qk3/8/8/8/8/8/8/2B1KB2 w - - 0 1", N},                         // a queen on the board
            {"4k3/8/8/2b5/8/3q4/8/2B1KB2 w - - 0 1", N},
            {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", N},
    };

    @Test
    void factorsMatchTheDocumentedCasesAndNothingElse() {
        for (Object[] row : CASES) {
            String fen = (String) row[0];
            int expected = (Integer) row[1];
            assertEquals(expected, EndgameScale.factor(new Board(fen)), fen);
            String flipped = EvaluatorTest.colorFlipFen(fen);
            assertEquals(expected, EndgameScale.factor(new Board(flipped)), "colour flipped: " + flipped);
        }
    }

    @Test
    void oppositeBishopsAreScaledUpToATwoPawnDifferenceOnly() {
        assertEquals(EndgameScale.OPPOSITE_BISHOPS, EndgameScale.factor(new Board("4k3/8/8/8/8/PP6/8/3BK1b1 w - - 0 1")));
        assertEquals(N, EndgameScale.factor(new Board("4k3/8/8/8/8/PPP5/8/3BK1b1 w - - 0 1")));
    }

    @Test
    void applyTruncatesTowardZeroSoAScoreAndItsNegationScaleAlike() {
        for (int score = -3000; score <= 3000; score += 7) {
            for (int factor : new int[] {EndgameScale.KNN_V_K, EndgameScale.KBB_V_KB, EndgameScale.KRB_V_KR,
                    EndgameScale.OPPOSITE_BISHOPS}) {
                assertEquals(-EndgameScale.apply(score, factor), EndgameScale.apply(-score, factor));
            }
        }
        assertEquals(1234, EndgameScale.apply(1234, N));
    }

    @Test
    void theScalingGateCoversTheHighestPhaseOfAnyCase() {
        // K+R+B v K+R: bishop 1 + two rooks 2 each.
        Board krbkr = new Board("8/8/4k3/8/r7/8/8/4KB1R w - - 0 1");
        int phase = Long.bitCount(krbkr.getWhiteBishops()) + 2 * Long.bitCount(krbkr.getWhiteRooks() | krbkr.getBlackRooks());
        assertEquals(EndgameScale.MAX_PHASE, phase);
    }
}
