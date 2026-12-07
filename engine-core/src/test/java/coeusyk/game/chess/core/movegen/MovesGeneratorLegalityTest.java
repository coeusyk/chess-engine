package coeusyk.game.chess.core.movegen;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The int[] generators decide legality from bitboards. {@link Perft} walks the object based generator instead, so
 * neither it nor the search tests pin these generators to a known answer. Four checks do:
 * <ul>
 * <li>Reference perft counts through {@link MovesGenerator#generate}. These are the independent evidence for pins.</li>
 * <li>A comparison with the object based generator over random games from positions with pins, checks, en passant,
 * castling and promotions. That generator is an independent oracle for checks, king moves, en passant and castling
 * only. It keeps unpinned moves without making them and finds pins with a copy of the pin and between-squares logic
 * the int[] generators use, so a pin defect would be shared by both sides of this comparison.</li>
 * <li>The moves {@link MovesGenerator#generateCaptures} returns must be exactly the captures, en passant captures and
 * queen promotions in the legal list of {@code generate}, so a filter that drops a legal capture is caught even
 * though all capture generators share the filter.</li>
 * <li>The exact order of {@code generate} on four positions with a pin, a check evasion and en passant.</li>
 * </ul>
 */
class MovesGeneratorLegalityTest {

    private static final String START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    private static final String KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";
    private static final String CPW3 = "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1";
    private static final String CPW4 = "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1";
    private static final String CPW4_MIRROR = "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1";
    private static final String CPW5 = "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8";
    private static final String CPW6 = "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10";

    private static final String[] STARTS = {
            START, KIWIPETE, CPW3, CPW4, CPW4_MIRROR, CPW5, CPW6,
            // En passant: horizontal and diagonal pins, and an en passant capture that answers a check.
            "8/8/8/K2pP2r/8/8/8/4k3 w - d6 0 1",
            "8/8/8/8/k2Pp2R/8/8/4K3 b - d3 0 1",
            "7b/8/8/3pP3/8/8/1K6/4k3 w - d6 0 1",
            "8/8/8/2k5/3Pp3/8/8/4K3 b - d3 0 1",
            // Pins on every line with sliders on both sides, and checks that can be blocked or captured.
            "4k3/4r3/8/b6q/8/2N1R3/3PBP2/r2QK2R w K - 0 1",
            "R2qk2r/3pbp2/2n1r3/8/B6Q/8/4R3/4K3 b k - 0 1",
            // Double check, and king moves along the checking line.
            "4k3/8/8/8/8/5n2/4r3/4K3 w - - 0 1",
            "4k3/8/8/8/8/8/8/r3K2r w - - 0 1",
            // Castling out of, through and across attacked squares.
            "4k3/8/8/8/8/8/4r3/R3K2R w KQ - 0 1",
            "4k3/8/8/8/8/5r2/8/R3K2R w KQ - 0 1",
            "3rk3/8/8/8/8/8/8/R3K2R w KQ - 0 1",
            "1r2k3/8/8/8/8/8/8/R3K2R w KQ - 0 1",
            // Capture promotions, with a pinned pawn and a checking piece in reach.
            "r3k3/1P6/8/8/8/8/8/4K3 w q - 0 1",
            "3rk3/2P5/8/8/8/8/8/4K3 w - - 0 1",
            "2r1k3/3P4/8/8/8/8/8/2K5 w - - 0 1",
    };

    private static long perft(Board board, int depth, int[][] buffers) {
        int count = MovesGenerator.generate(board, buffers[depth]);
        if (depth == 1) return count;
        long nodes = 0;
        for (int i = 0; i < count; i++) {
            board.makeMove(buffers[depth][i]);
            nodes += perft(board, depth - 1, buffers);
            board.unmakeMove();
        }
        return nodes;
    }

    private static void assertPerft(String fen, long... expected) {
        int[][] buffers = new int[expected.length + 1][256];
        for (int depth = 1; depth <= expected.length; depth++) {
            assertEquals(expected[depth - 1], perft(new Board(fen), depth, buffers), fen + " depth " + depth);
        }
    }

    @Test
    void perftThroughTheIntGeneratorMatchesReferenceCounts() {
        assertPerft(START, 20L, 400L, 8902L, 197281L);
        assertPerft(KIWIPETE, 48L, 2039L, 97862L);
        assertPerft(CPW3, 14L, 191L, 2812L, 43238L);
        assertPerft(CPW4, 6L, 264L, 9467L, 422333L);
        assertPerft(CPW4_MIRROR, 6L, 264L, 9467L, 422333L);
        assertPerft(CPW5, 44L, 1486L, 62379L);
        assertPerft(CPW6, 46L, 2079L, 89890L);
    }

    @Test
    void agreesWithTheObjectGeneratorAndKeepsTheCaptureGeneratorsInStep() {
        Random random = new Random(400L);
        int[] moves = new int[256];
        int[] captures = new int[256];
        int[] staged = new int[256];
        int inCheck = 0;
        int enPassant = 0;
        int castling = 0;
        int promotions = 0;
        for (String start : STARTS) {
            for (int game = 0; game < 40; game++) {
                Board board = new Board(start);
                for (int ply = 0; ply < 60; ply++) {
                    String fen = board.toFen();
                    int count = MovesGenerator.generate(board, moves);
                    int[] expected = new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                            .mapToInt(move -> move.pack()).sorted().toArray();
                    int[] actual = Arrays.stream(moves, 0, count).sorted().toArray();
                    assertArrayEquals(expected, actual, "generate in " + fen);
                    if (board.isActiveColorInCheck()) inCheck++;
                    for (int i = 0; i < count; i++) {
                        if (Move.isEnPassant(moves[i])) enPassant++;
                        if (Move.isCastling(moves[i])) castling++;
                        if (Move.isPromotion(moves[i])) promotions++;
                    }

                    // generateCaptures is the staged pair in one call, and appendPawnCaptures from a non-zero start
                    // must leave the prefix alone. The tactical set is derived from the legal list: captures, en passant
                    // and queen promotions (capturing or not), the moves genPawnTactical and the piece loops emit.
                    int all = MovesGenerator.generateCaptures(board, captures);
                    int[] tactical = Arrays.stream(moves, 0, count).filter(move -> isTactical(board, move)).sorted().toArray();
                    assertArrayEquals(tactical, Arrays.stream(captures, 0, all).sorted().toArray(),
                            "generateCaptures against the tactical moves of generate in " + fen);
                    int nonPawn = MovesGenerator.generateNonPawnCaptures(board, staged);
                    int[] prefix = Arrays.copyOf(staged, nonPawn);
                    int stagedAll = MovesGenerator.appendPawnCaptures(board, staged, nonPawn);
                    assertArrayEquals(prefix, Arrays.copyOf(staged, nonPawn), "prefix in " + fen);
                    assertArrayEquals(Arrays.stream(captures, 0, all).sorted().toArray(),
                            Arrays.stream(staged, 0, stagedAll).sorted().toArray(), "staged captures in " + fen);
                    if (count == 0) break;
                    board.makeMove(moves[random.nextInt(count)]);
                }
            }
        }
        assertTrue(inCheck > 1000 && enPassant > 0 && castling > 0 && promotions > 0,
                "the corpus must reach the special cases: check " + inCheck + ", en passant " + enPassant
                        + ", castling " + castling + ", promotion " + promotions);
    }

    /** A capture, an en passant capture or a queen promotion. Castling, double pushes and under-promotions are not. */
    private static boolean isTactical(Board board, int move) {
        int flag = Move.flag(move);
        return flag == Move.FLAG_EN_PASSANT || flag == Move.FLAG_PROMO_Q
                || (flag == Move.FLAG_NORMAL && board.getPiece(Move.to(move)) != Piece.None);
    }

    /** UCI-style squares, with the board's index 0 on a8, then a suffix: c castling, d double push, ep en passant. */
    private static String name(int move) {
        int flag = Move.flag(move);
        String promotion = flag >= Move.FLAG_PROMO_Q ? "qrbn".substring(flag - Move.FLAG_PROMO_Q, flag - Move.FLAG_PROMO_Q + 1) : "";
        String suffix = flag == Move.FLAG_EN_PASSANT ? "ep" : Move.isCastling(move) ? "c" : flag == Move.FLAG_EP_TARGET ? "d" : "";
        return square(Move.from(move)) + square(Move.to(move)) + promotion + suffix;
    }

    private static String square(int index) {
        return "" + (char) ('a' + index % 8) + (8 - index / 8);
    }

    private static void assertOrder(String fen, String expected) {
        int[] moves = new int[256];
        int count = MovesGenerator.generate(new Board(fen), moves);
        String[] actual = Arrays.stream(moves, 0, count).mapToObj(MovesGeneratorLegalityTest::name).toArray(String[]::new);
        assertEquals(expected, String.join(" ", actual), "order of generate in " + fen);
    }

    /**
     * The filter keeps the order of the raw list. The expected lists were taken from the generator as it was before
     * direct legality (a jar built from develop sources, and the candidate returned the same lists), so they are a
     * frozen record of that order and change only if move generation order is changed on purpose.
     */
    @Test
    void generateKeepsTheOrderOfTheRawList() {
        // Queen pinned on the first rank (d1 moves only along it), castling, double pushes.
        assertOrder("4k3/4r3/8/b6q/8/2N1R3/3PBP2/r2QK2R w K - 0 1",
                "d2d3 d2d4d f2f3 f2f4d c3a4 c3b5 c3d5 c3e4 c3b1 c3a2 e2a6 e2b5 e2h5 e2c4 e2g4 e2d3 e2f3 e2f1 "
                        + "e3e7 e3e6 e3e5 e3e4 e3d3 e3f3 e3g3 e3h3 h1h5 h1h4 h1h3 h1h2 h1f1 h1g1 d1a1 d1b1 d1c1 "
                        + "e1f1 e1g1c");
        // Check by a bishop: two blocks by the knight and three king moves.
        assertOrder("4k3/8/8/8/1b6/8/5P2/RN2K2R w KQ - 0 1", "b1c3 b1d2 e1e2 e1f1 e1d1");
        // En passant that answers a check, listed first.
        assertOrder("8/8/8/2k5/3Pp3/8/8/4K3 b - d3 0 1", "e4d3ep c5c6 c5d5 c5c4 c5b5 c5b6 c5d6 c5d4 c5b4");
        // En passant that would expose the king along the rank is left out.
        assertOrder("8/8/8/K2pP2r/8/8/8/4k3 w - d6 0 1", "e5e6 a5a6 a5b5 a5a4 a5b6 a5b4");
    }
}
