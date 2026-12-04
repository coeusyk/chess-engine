package coeusyk.game.chess.core.movegen;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** MovesGenerator.hasLegalMove must give the answer of generate(...) > 0 in every position, check, pin and en passant included. */
class HasLegalMoveTest {

    private static final int[] FULL = new int[256];
    private static final int[] SCRATCH = new int[256];

    private static boolean full(Board board) {
        return MovesGenerator.generate(board, FULL) > 0;
    }

    private static long walk(Board board, int depth, int[][] buffers, int ply) {
        assertEquals(full(board), MovesGenerator.hasLegalMove(board, SCRATCH), "ply " + ply + ", zobrist " + board.getZobristHash());
        if (depth == 0) {
            return 1;
        }
        int[] moves = buffers[ply];
        int count = MovesGenerator.generate(board, moves);
        long nodes = 0;
        for (int i = 0; i < count; i++) {
            board.makeMove(moves[i]);
            nodes += walk(board, depth - 1, buffers, ply + 1);
            board.unmakeMove();
        }
        return nodes;
    }

    private static void walkPosition(String fen, int depth) {
        Board board = fen == null ? new Board() : new Board(fen);
        assertTrue(walk(board, depth, new int[depth + 1][256], 0) > 0);
    }

    @Test
    void agreesWithTheFullGeneratorAtEveryNodeOfThePerftPositions() {
        walkPosition(null, 4);
        walkPosition("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3);
        walkPosition("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4);
        walkPosition("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 3);
        walkPosition("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3);
        walkPosition("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 3);
    }

    @Test
    void agreesOnPositionsWithFewOrNoLegalMoves() {
        // Stalemate, mate, and positions where only a pinned piece, the king, or en passant can move.
        String[] fens = {
                "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",
                "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1",
                "k7/8/8/8/8/8/r7/K1r5 w - - 0 1",
                "8/8/8/8/8/5k2/8/5K1R w - - 0 1",
                "8/8/8/8/k2pP3/8/8/4K3 b - e3 0 1",
                "4k3/8/8/8/8/8/4r3/4K3 w - - 0 1",
                "6k1/5ppp/8/8/8/8/5PPP/r5K1 w - - 0 1",
                "k7/8/8/8/8/1q6/1P6/K7 w - - 0 1",
                "k7/P7/K7/8/8/8/8/8 b - - 0 1",
                "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
        };
        for (String fen : fens) {
            assertEquals(full(new Board(fen)), MovesGenerator.hasLegalMove(new Board(fen), SCRATCH), fen);
        }
    }

    @Test
    void knowsStalemateAndMateHaveNoLegalMoveAndTheStartPositionHasOne() {
        assertFalse(MovesGenerator.hasLegalMove(new Board("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"), SCRATCH));
        assertFalse(MovesGenerator.hasLegalMove(new Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1"), SCRATCH));
        assertTrue(MovesGenerator.hasLegalMove(new Board(), SCRATCH));
    }

    @Test
    void aPinnedPawnPushIsNotALegalMove() {
        // White king a2, pawn b2 pinned along the second rank by the rook on h2, and the king's other squares are
        // covered by the rooks on h1 and h3. The push b3 is pseudo-legal but exposes the king: stalemate.
        Board board = new Board("7k/8/8/8/8/7r/KP5r/7r w - - 0 1");
        assertFalse(full(board));
        assertFalse(MovesGenerator.hasLegalMove(board, SCRATCH));
    }

    @Test
    void aPinnedSliderIsTheOnlyMoverAndItsMovesAlongThePinLineAreLegal() {
        // King a1 is boxed in by the rook on h2 (a2 and b2). The white rook on b1 is pinned along the first rank by the
        // rook on h1, but it can slide along the pin line and capture the pinner. The shortcut skips pinned pieces, so the
        // fallback has to find those moves: the answer is true.
        Board board = new Board("k7/8/8/8/8/8/7r/KR5r w - - 0 1");
        assertTrue(full(board));
        assertTrue(MovesGenerator.hasLegalMove(board, SCRATCH));
    }

    @Test
    void aPinnedKnightIsTheOnlyMoverAndHasNoLegalMove() {
        // Same box, with a knight on b1 pinned along the rank: every knight move exposes the king, stalemate.
        Board board = new Board("k7/8/8/8/8/8/7r/KN5r w - - 0 1");
        assertFalse(full(board));
        assertFalse(MovesGenerator.hasLegalMove(board, SCRATCH));
    }

    @Test
    void aBlockedPawnWithAnEmptySquareBehindItIsNotAMoveForEitherColor() {
        // Catches a push shift in the wrong direction: the pawn cannot move forward, but the square behind it is empty.
        // Black king h8 stalemated by the queen on f7 and king on g6, black pawn a6 blocked by the white pawn on a5.
        Board black = new Board("7k/5Q2/p5K1/P7/8/8/8/8 b - - 0 1");
        assertFalse(full(black));
        assertFalse(MovesGenerator.hasLegalMove(black, SCRATCH));
        // The same position with the colors swapped and the board turned over: white king h1, pawn a3 blocked by a4.
        Board white = new Board("8/8/8/8/p7/P5k1/5q2/7K w - - 0 1");
        assertFalse(full(white));
        assertFalse(MovesGenerator.hasLegalMove(white, SCRATCH));
    }

    @Test
    void blackToMoveMirrorsAndABlackPromotionPush() {
        // Mirror of the pinned pawn stalemate for black: king a7, pawn b7 pinned along the seventh rank by the rook on h7.
        Board stalemate = new Board("7R/kp5R/7R/8/8/8/8/K7 b - - 0 1");
        assertFalse(full(stalemate));
        assertFalse(MovesGenerator.hasLegalMove(stalemate, SCRATCH));
        // A black pawn on a2 pushes to a1 and promotes; the black king has moves too, the pawn is not pinned.
        Board promotion = new Board("4k3/8/8/8/8/8/p7/7K b - - 0 1");
        assertTrue(full(promotion));
        assertTrue(MovesGenerator.hasLegalMove(promotion, SCRATCH));
    }

    @Test
    void aPinnedPawnAndPinnedPiecesDoNotCountAsFreeMoves() {
        // The white rook on b1 is pinned to the king on e1 by the black rook on a1. The shortcut skips pinned pieces
        // and the full generator decides, so the answer must still be the generator's.
        String fen = "7k/8/8/8/8/8/8/rR2K3 w - - 0 1";
        assertEquals(full(new Board(fen)), MovesGenerator.hasLegalMove(new Board(fen), SCRATCH));
        assertTrue(MovesGenerator.hasLegalMove(new Board(fen), SCRATCH));
    }
}
