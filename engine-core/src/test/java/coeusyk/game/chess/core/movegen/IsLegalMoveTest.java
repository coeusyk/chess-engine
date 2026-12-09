package coeusyk.game.chess.core.movegen;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * {@link MovesGenerator#isLegalMove} must accept exactly the moves {@link MovesGenerator#generate} returns, flag
 * included. The table move of a staged node is searched on this answer alone, so a stale, colliding or wrongly
 * flagged table move that it accepted would be searched in a position where it is illegal. Every 16 bit value is
 * tried on each position, which covers every from, to and flag combination a table entry can carry.
 */
class IsLegalMoveTest {

    private static final String[] FENS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            // Kiwipete: both castles, pins, captures and promotions nearby.
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
            // En passant available, and one where the en passant capture would expose the king.
            "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
            "8/8/8/KPp4r/8/8/8/7k w - c6 0 1",
            // Check evasions: single check, double check, pinned pieces.
            "4k3/8/8/8/8/8/4r3/4K3 w - - 0 1",
            "4k3/8/8/8/1b6/8/3N4/4K2r w - - 0 1",
            "4k3/4r3/8/8/8/8/4N3/4K3 w - - 0 1",
            "4k3/8/8/8/8/5n2/4r3/4K3 w - - 0 1",
            // Castling path attacked, rook missing, king moved rights still set by FEN.
            "r3k2r/8/8/8/8/5q2/8/R3K2R w KQkq - 0 1",
            "r3k2r/8/8/8/8/8/8/R3K1R1 w Qkq - 0 1",
            // Promotions, quiet and capturing.
            "1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1",
            "4k3/8/8/8/8/8/p7/1R2K3 b - - 0 1",
    };

    @Test
    void acceptsExactlyTheGeneratedLegalMovesOnReferencePositions() {
        for (String fen : FENS) {
            assertMatchesGenerator(board(fen), fen);
        }
    }

    @Test
    void acceptsExactlyTheGeneratedLegalMovesAlongRandomGames() {
        Random random = new Random(0x7E57ED);
        int[] moves = new int[256];
        for (String fen : new String[] {FENS[0], FENS[1], FENS[3], FENS[5]}) {
            for (int game = 0; game < 4; game++) {
                Board board = board(fen);
                for (int ply = 0; ply < 60; ply++) {
                    int count = MovesGenerator.generate(board, moves);
                    if (count == 0) {
                        break;
                    }
                    assertMatchesGenerator(board, fen + " game " + game + " ply " + ply);
                    board.makeMove(moves[random.nextInt(count)]);
                }
            }
        }
    }

    @Test
    void rejectsTheNoneSentinelAndOutOfRangeValues() {
        Board board = board(FENS[0]);
        int[] scratch = new int[256];
        assertFalse(MovesGenerator.isLegalMove(board, Move.NONE, scratch));
        assertFalse(MovesGenerator.isLegalMove(board, 0x10000, scratch));
        assertFalse(MovesGenerator.isLegalMove(board, Integer.MIN_VALUE, scratch));
        assertTrue(MovesGenerator.isLegalMove(board, Move.of(52, 36, Move.FLAG_EP_TARGET), scratch));
        assertFalse(MovesGenerator.isLegalMove(board, Move.of(52, 36), scratch), "a double push needs its flag");
    }

    private static void assertMatchesGenerator(Board board, String label) {
        int[] legal = new int[256];
        int count = MovesGenerator.generate(board, legal);
        boolean[] expected = new boolean[0x10000];
        for (int i = 0; i < count; i++) {
            expected[legal[i]] = true;
        }
        int[] scratch = new int[256];
        int accepted = 0;
        for (int packed = 0; packed < 0x10000; packed++) {
            boolean actual = MovesGenerator.isLegalMove(board, packed, scratch);
            if (actual != expected[packed]) {
                assertEquals(expected[packed], actual,
                        label + ": move from " + Move.from(packed) + " to " + Move.to(packed)
                                + " flag " + Move.flag(packed));
            }
            if (actual) {
                accepted++;
            }
        }
        assertEquals(count, accepted, label + ": number of accepted moves");
    }

    private static Board board(String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return board;
    }
}
