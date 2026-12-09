package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Behaviour of the conservative endgame scaling (#403, Track A item 1). The drawn endings are the material
 * configurations of the #262 false-resignation audit: K+N+N v K, K+B+B v K+B, K+R+B v K+R, and B+2P v B+P with pawns on
 * g6 and h7 (taken to be opposite-coloured bishops, the audit does not say). The audit records no FENs, so the
 * positions below are built to the same material. Before the scaling they scored 289 to 821 cp. Each is evaluated for
 * White and, colour flipped, for Black. The winning controls must keep a clearly winning score. B+P v P, the fifth
 * audited case, is deliberately not scaled (see {@link EndgameScale}).
 */
class EndgameScaleEvalTest {

    private final Evaluator evaluator = new Evaluator();

    /** Static score from White's point of view. */
    private int whitePov(String fen) {
        Board board = new Board(fen);
        int score = evaluator.evaluate(board);
        return Piece.isWhite(board.getActiveColor()) ? score : -score;
    }

    // ---- drawn or drawish endings: the magnitude must be small, whichever colour has the extra material ----

    /** FEN then the largest acceptable magnitude in centipawns. */
    private static final Object[][] DRAWN = {
            // K+N+N v K (tablebase draw, scored -6.6 to -7.6 in the audit): at most 1/16 of the raw score.
            {"k7/8/1K6/3N4/8/8/8/3N4 b - - 0 1", 80},
            {"8/8/4k3/8/8/2N5/3N4/4K3 w - - 0 1", 80},
            // K+B+B v K+B (scored -4.1 to -4.6).
            {"7k/8/8/8/8/1b6/8/2B1KB2 w - - 0 1", 100},
            {"4k3/8/8/2b5/8/8/8/2B1KB2 b - - 0 1", 100},
            // K+R+B v K+R (R v R+B in the audit, scored -4.0 to -4.1).
            {"8/8/4k3/8/r7/8/8/4KB1R w - - 0 1", 150},
            // Opposite-coloured bishops with pawns on g6 and h7 (B+2P v B+P in the audit, scored -5.7 to -6.3).
            {"7k/7P/6P1/8/5p2/8/7B/K4b2 w - - 0 1", 200},
            // Opposite-coloured bishops, one pawn up.
            {"4k3/8/8/4p3/8/4P3/3P4/3BK1b1 w - - 0 1", 100},
    };

    @Test
    void drawnEndingsAreScoredAsClearlyDrawish() {
        StringBuilder report = new StringBuilder();
        for (Object[] row : DRAWN) {
            String fen = (String) row[0];
            int limit = (Integer) row[1];
            String flipped = EvaluatorTest.colorFlipFen(fen);
            int white = whitePov(fen);
            int black = whitePov(flipped);
            if (Math.abs(white) > limit || Math.abs(black) > limit) {
                report.append(fen).append(" -> ").append(white).append(" (colour flipped ").append(black)
                        .append("), limit ").append(limit).append('\n');
            }
        }
        assertEquals("", report.toString(), "drawn endings scored above their limit:\n" + report);
    }

    // ---- real wins must stay clearly winning ----

    /** FEN (White has the winning side) then the smallest acceptable score for White in centipawns. */
    private static final Object[][] WINNING = {
            {"8/8/4k3/8/8/8/8/2B1KN2 w - - 0 1", 300},               // K+B+N v K
            {"8/8/4k3/8/8/8/8/2B1KB2 w - - 0 1", 300},               // K+B+B v K, opposite colours
            {"8/8/4k3/8/8/8/8/R2BK3 w - - 0 1", 400},                // K+R+B v K
            {"8/8/4k3/8/8/8/8/R3K3 w - - 0 1", 400},                 // K+R v K
            {"8/8/4k3/8/8/8/8/Q3K3 w - - 0 1", 700},                 // K+Q v K
            {"4k3/pp6/8/8/8/8/PP6/R3K3 w - - 0 1", 400},             // a rook up with pawns
            {"8/8/8/4k3/8/8/PPP5/1K6 w - - 0 1", 200},               // pawn ending, three pawns up
            {"4k3/8/8/8/8/PPP5/8/3BK1b1 w - - 0 1", 250},            // opposite-coloured bishops, three pawns up
            {"4k3/8/8/8/8/8/P6P/2B2K1b w - - 0 1", 200},             // opposite-coloured bishops, two far-apart passers
    };

    @Test
    void realWinsKeepAClearlyWinningScore() {
        StringBuilder report = new StringBuilder();
        for (Object[] row : WINNING) {
            String fen = (String) row[0];
            int floor = (Integer) row[1];
            String flipped = EvaluatorTest.colorFlipFen(fen);
            int white = whitePov(fen);
            int black = whitePov(flipped);
            if (white < floor || -black < floor) {
                report.append(fen).append(" -> ").append(white).append(" (colour flipped ").append(black)
                        .append("), floor ").append(floor).append('\n');
            }
        }
        assertEquals("", report.toString(), "winning positions scored below their floor:\n" + report);
    }

    // ---- legally dead material scores exactly 0, so a trade into it is not an improvement ----

    private static final String[] DEAD = {
            "8/8/4k3/8/8/8/8/4K3 w - - 0 1",           // K v K
            "8/8/4k3/8/8/8/8/3NK3 w - - 0 1",          // K+N v K
            "8/8/4k3/8/8/8/8/3BK3 b - - 0 1",          // K+B v K
            "4k3/8/8/8/8/1b6/8/3BK3 w - - 0 1",        // K+B v K+B, same colour
            "4k3/8/8/8/8/8/8/3BK3 w - - 0 1",
    };

    /** The example from review: White to move can trade rooks into K+B v K. */
    private static final String ROOK_TRADE = "8/8/8/8/8/4k3/R3r3/1B4K1 w - - 0 1";
    private static final String AFTER_TRADE = "8/8/8/8/8/8/4k3/1B4K1 w - - 0 1";    // after Rxe2+ Kxe2

    @Test
    void legallyDeadMaterialEvaluatesToExactlyZeroForBothColours() {
        for (String fen : DEAD) {
            assertTrue(new Board(fen).isInsufficientMaterial(), fen);
            assertEquals(0, evaluator.evaluate(new Board(fen)), fen);
            String flipped = EvaluatorTest.colorFlipFen(fen);
            assertTrue(new Board(flipped).isInsufficientMaterial(), flipped);
            assertEquals(0, evaluator.evaluate(new Board(flipped)), flipped);
        }
    }

    @Test
    void aTradeIntoAKingAndBishopEndingIsNotAnImprovement() {
        Board after = new Board(AFTER_TRADE);
        assertTrue(after.isInsufficientMaterial());
        int before = whitePov(ROOK_TRADE);
        int traded = whitePov(AFTER_TRADE);
        assertEquals(0, traded);
        assertTrue(before > 0 && before <= 150, "K+R+B v K+R should be a small plus for White, was " + before);
        assertTrue(traded <= before, "after the trade " + traded + ", before " + before);
    }

    @Test
    void searchDoesNotChooseTheRookTradeIntoADeadDraw() {
        // Depth 1 is the discriminating one: the capture leads straight into quiescence, which stood pat on the
        // static score of K+B v K (+296). From depth 3 the dead position is reached by the search itself and scores 0,
        // so the deeper runs only confirm the move stays the same.
        int a2 = 48;
        int e2 = 52;
        for (int depth : new int[] {1, 2, 4, 6}) {
            coeusyk.game.chess.core.search.Searcher searcher = new coeusyk.game.chess.core.search.Searcher();
            searcher.setTranspositionTableSizeMb(16);
            coeusyk.game.chess.core.search.SearchResult result = searcher.searchDepth(new Board(ROOK_TRADE), depth);
            boolean isTrade = result.bestMove().startSquare == a2 && result.bestMove().targetSquare == e2;
            assertTrue(!isTrade, "depth " + depth + ": the search chose Rxe2 into K+B v K, score " + result.scoreCp());
            assertTrue(result.scoreCp() < 200, "depth " + depth + ": score " + result.scoreCp());
        }
    }

    // ---- mirror symmetry on the new cases ----

    @Test
    void scaledAndControlPositionsAreColourSymmetric() {
        int checked = 0;
        for (Object[][] table : new Object[][][] {DRAWN, WINNING}) {
            for (Object[] row : table) {
                String fen = (String) row[0];
                assertEquals(evaluator.evaluate(new Board(fen)), evaluator.evaluate(new Board(EvaluatorTest.colorFlipFen(fen))), fen);
                checked++;
            }
        }
        assertTrue(checked >= 15);
    }
}
