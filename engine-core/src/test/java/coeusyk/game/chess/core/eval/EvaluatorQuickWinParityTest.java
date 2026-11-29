package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.bitboard.AttackTables;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Verifies #277 classical evaluation quick wins remain behaviorally identical to the
 * pre-optimization evaluation logic across default zero-weight and custom nonzero configs.
 */
class EvaluatorQuickWinParityTest {

    private static final long NOT_A_FILE = ~0x0101010101010101L;
    private static final long NOT_H_FILE = ~0x8080808080808080L;
    private static final long NOT_AB_FILE = ~0x0303030303030303L;
    private static final long NOT_GH_FILE = ~0xC0C0C0C0C0C0C0C0L;

    @Test
    void knightAttacksLookupMatchesShiftFormulaOnAllSquares() {
        for (int sq = 0; sq < 64; sq++) {
            long bb = 1L << sq;
            long expected = ((bb >>> 17) & NOT_H_FILE)
                    | ((bb >>> 15) & NOT_A_FILE)
                    | ((bb >>> 10) & NOT_GH_FILE)
                    | ((bb >>> 6) & NOT_AB_FILE)
                    | ((bb << 6) & NOT_GH_FILE)
                    | ((bb << 10) & NOT_AB_FILE)
                    | ((bb << 15) & NOT_H_FILE)
                    | ((bb << 17) & NOT_A_FILE);
            assertEquals(expected, Attacks.knightAttacks(sq), "square " + sq);
            assertEquals(AttackTables.KNIGHT_ATTACKS[sq], Attacks.knightAttacks(sq), "table mismatch square " + sq);
        }
    }

    @Test
    void nonzeroBackwardPawnConfigRemainsActiveEvenThoughDefaultWeightsAreZero() {
        // White pawn on c3 is backward on an open/enemy-controlled c4 stop square (black pawn b5, white pawn d4).
        Board board = new Board("4k3/8/8/1p6/3P4/2P5/8/4K3 w - - 0 1");
        EvalConfig zeroConfig = Evaluator.DEFAULT_CONFIG;
        EvalConfig activeConfig = new EvalConfig(
                zeroConfig.bishopPairMg(), zeroConfig.bishopPairEg(),
                zeroConfig.rook7thMg(), zeroConfig.rook7thEg(),
                zeroConfig.rookOpenFileMg(), zeroConfig.rookOpenFileEg(),
                zeroConfig.rookSemiOpenFileMg(), zeroConfig.rookSemiOpenFileEg(),
                zeroConfig.knightOutpostMg(), zeroConfig.knightOutpostEg(),
                zeroConfig.connectedPawnMg(), zeroConfig.connectedPawnEg(),
                25, 15,
                zeroConfig.rookBehindPasserMg(), zeroConfig.rookBehindPasserEg()
        );

        int zeroEval = new Evaluator(zeroConfig).evaluate(board);
        int activeEval = new Evaluator(activeConfig).evaluate(board);
        assertNotEquals(zeroEval, activeEval, "Nonzero backwardPawn config must still apply penalty");
        assertTrue(activeEval < zeroEval, "Expected backward-pawn penalty for white c3 pawn");
    }

    @Test
    void defendedPieceIsNotPenalizedAsHangingBecauseActualAttackMasksIncludeFriendlySquares() {
        // White knight on c3 is attacked by Black bishop on b4 and defended solely by White queen on d2.
        // Mobility safeMask excludes friendly squares (c3), so reusing safeMask instead of raw pieceAttacks
        // would miss queen d2's defense of c3 and falsely score Nc3 as hanging.
        Board defended = new Board("4k3/8/8/8/1b6/2N5/3Q4/4K3 w - - 0 1");
        Board undefended = new Board("4k3/8/8/8/1b6/2N5/8/4K3 w - - 0 1");

        Evaluator eval = new Evaluator();
        assertEquals(0, parseHangingCp(eval.explainEval(defended)),
                "Defended knight must not incur hanging penalty");
        assertEquals(-26, parseHangingCp(eval.explainEval(undefended)),
                "Undefended knight must incur hanging penalty");
    }

    private static int parseHangingCp(String breakdown) {
        for (String line : breakdown.split("\\R")) {
            if (line.trim().startsWith("hanging")) {
                return parseScoreToken(line);
            }
        }
        throw new AssertionError("No hanging line in explainEval:\n" + breakdown);
    }

    private static int parseFinalScore(String breakdown) {
        String[] lines = breakdown.split("\\R");
        return parseScoreToken(lines[lines.length - 1]);
    }

    private static int parseScoreToken(String line) {
        for (String token : line.trim().split("\\s+")) {
            if (token.startsWith("+") || token.startsWith("-")) {
                return Integer.parseInt(token);
            }
        }
        throw new AssertionError("Could not parse score token from line: " + line);
    }

    @Test
    void evaluateAndExplainEvalAgreeAcrossRandomPlayPositionsIncludingHangingPieces() {
        Evaluator evaluator = new Evaluator();
        Random random = new Random(277_2026L);

        String[] seeds = {
                "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
                "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
                "6k1/5ppp/8/8/8/6N1/5PPP/6K1 w - - 0 1",
                "7k/6pp/1b6/8/8/8/6q1/K5R1 w - - 0 1"
        };

        for (String fen : seeds) {
            Board board = new Board(fen);
            for (int ply = 0; ply < 16; ply++) {
                int evalScore = evaluator.evaluate(board);
                String breakdown = evaluator.explainEval(board);
                int parsedFinal = parseFinalScore(breakdown);
                assertEquals(evalScore, parsedFinal, "evaluate vs explainEval mismatch at FEN " + board.toFen());

                List<Move> legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
                if (legal.isEmpty()) {
                    break;
                }
                board.makeMove(legal.get(random.nextInt(legal.size())));
            }
        }
    }
}
