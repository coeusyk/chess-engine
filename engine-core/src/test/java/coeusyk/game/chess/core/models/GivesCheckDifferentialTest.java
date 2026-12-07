package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * {@link Board#givesCheck(int)} must agree with making the move and testing for check, for every legal move. The search
 * prunes on it, so a single disagreement changes the tree.
 */
class GivesCheckDifferentialTest {

    private static final String[] STARTS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            // Castling checks with the rook, short and long, for both colors.
            "5k2/8/8/8/8/8/8/4K2R w K - 0 1",
            "3k4/8/8/8/8/8/8/R3K3 w Q - 0 1",
            "4k2r/8/8/8/8/8/8/5K2 b k - 0 1",
            "r3k3/8/8/8/8/8/8/3K4 b q - 0 1",
            // En passant: the capturing pawn checks, and removing both pawns uncovers a rook or a bishop.
            "8/4k3/8/3pP3/8/8/8/4K3 w - d6 0 1",
            "8/8/8/k2pP2R/8/8/8/4K3 w - d6 0 1",
            "8/1k6/8/3pP3/8/8/6B1/4K3 w - d6 0 1",
            "4k3/8/8/8/K2Pp2r/8/8/8 b - d3 0 1",
            // Promotions: direct and discovered checks, underpromotion included.
            "8/2P1k3/8/8/8/8/8/4K3 w - - 0 1",
            "4k3/8/8/8/8/8/5p2/2K5 b - - 0 1",
            "B7/1P6/8/8/8/8/6k1/4K3 w - - 0 1",
            // Discovered checks by a king, a knight and a pawn stepping off a line.
            "4k3/8/8/8/8/8/4K3/4R3 w - - 0 1",
            "4k3/8/8/8/4N3/8/8/4RK2 w - - 0 1",
            "7k/8/8/8/3P4/8/1B6/4K3 w - - 0 1",
    };

    private int castlingChecks;
    private int enPassantChecks;
    private int promotionChecks;
    private int checks;

    @Test
    void agreesWithMakingTheMove() {
        Random random = new Random(271L);
        for (String start : STARTS) {
            for (int game = 0; game < 120; game++) {
                Board board = new Board(start);
                for (int ply = 0; ply < 40; ply++) {
                    int[] moves = new int[256];
                    int count = MovesGenerator.generate(board, moves);
                    if (count == 0) break;
                    for (int i = 0; i < count; i++) {
                        assertAgrees(board, moves[i]);
                    }
                    board.makeMove(moves[random.nextInt(count)]);
                }
            }
        }
        assertTrue(castlingChecks > 0 && enPassantChecks > 0 && promotionChecks > 0 && checks > 1000,
                "the corpus must exercise the special checks: castling " + castlingChecks + ", en passant "
                        + enPassantChecks + ", promotion " + promotionChecks + ", all " + checks);
    }

    private void assertAgrees(Board board, int move) {
        boolean predicted = board.givesCheck(move);
        String fen = board.toFen();
        board.makeMove(move);
        boolean actual = board.isActiveColorInCheck();
        board.unmakeMove();
        assertEquals(actual, predicted, () -> "move " + Move.from(move) + "-" + Move.to(move) + " flag "
                + Move.flag(move) + " in " + fen);
        if (actual) {
            checks++;
            if (Move.isCastling(move)) castlingChecks++;
            if (Move.isEnPassant(move)) enPassantChecks++;
            if (Move.isPromotion(move)) promotionChecks++;
        }
    }
}
