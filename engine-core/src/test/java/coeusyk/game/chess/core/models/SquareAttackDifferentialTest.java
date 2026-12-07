package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * {@link Board#isSquareAttackedBy(int, int)} against a square by square walker that shares no code with it, for every
 * square and both colors, over seeded random games from positions with pins, promotions, castling and en passant.
 */
class SquareAttackDifferentialTest {

    private static final String[] STARTS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            "qqqqk3/8/8/8/8/8/8/BNRQKRNB w - - 0 1",
    };

    @Test
    void matchesAnIndependentWalkerOnEverySquare() {
        Random random = new Random(415L);
        for (String start : STARTS) {
            for (int game = 0; game < 40; game++) {
                Board board = new Board(start);
                for (int ply = 0; ply < 60; ply++) {
                    assertAllSquares(board);
                    List<Move> moves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
                    if (moves.isEmpty()) break;
                    board.makeMove(moves.get(random.nextInt(moves.size())));
                }
            }
        }
    }

    private static void assertAllSquares(Board board) {
        for (int sq = 0; sq < 64; sq++) {
            for (int color : new int[]{Piece.White, Piece.Black}) {
                int square = sq;
                assertEquals(attacked(board, sq, color), board.isSquareAttackedBy(sq, color),
                        () -> "square " + square + " color " + color + " in " + board.toFen());
            }
        }
    }

    // Square 0 is a8, so row 0 is rank 8 and White pawns move toward smaller rows.
    private static boolean attacked(Board board, int sq, int color) {
        int row = sq / 8;
        int col = sq % 8;
        int pawnRow = color == Piece.White ? row + 1 : row - 1;
        if (is(board, pawnRow, col - 1, color, Piece.Pawn) || is(board, pawnRow, col + 1, color, Piece.Pawn)) return true;
        for (int dr = -2; dr <= 2; dr++) {
            for (int dc = -2; dc <= 2; dc++) {
                if (Math.abs(dr * dc) == 2 && is(board, row + dr, col + dc, color, Piece.Knight)) return true;
            }
        }
        for (int dr = -1; dr <= 1; dr++) {
            for (int dc = -1; dc <= 1; dc++) {
                if (dr == 0 && dc == 0) continue;
                if (is(board, row + dr, col + dc, color, Piece.King)) return true;
                int slider = dr == 0 || dc == 0 ? Piece.Rook : Piece.Bishop;
                for (int r = row + dr, c = col + dc; r >= 0 && r < 8 && c >= 0 && c < 8; r += dr, c += dc) {
                    if (board.getPiece(r * 8 + c) == Piece.None) continue;
                    if (is(board, r, c, color, slider) || is(board, r, c, color, Piece.Queen)) return true;
                    break;
                }
            }
        }
        return false;
    }

    private static boolean is(Board board, int row, int col, int color, int type) {
        return row >= 0 && row < 8 && col >= 0 && col < 8 && board.getPiece(row * 8 + col) == (color | type);
    }
}
