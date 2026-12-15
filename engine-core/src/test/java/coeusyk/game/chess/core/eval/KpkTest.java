package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.io.InputStream;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Checks {@link Kpk} and generates its table. The solver here covers all 48 pawn squares and uses no symmetry, so
 * comparing it with the lookup also checks the mirroring. Squares of the solver: a1 = 0, White has the pawn.
 */
class KpkTest {

    private static final int DRAWN = 0;
    private static final int PROBE = 10;
    /** Wins of every legal and illegal index, illegal ones are never wins. */
    private static final boolean[] SOLVED = solve();

    // ------------------------------------------------------------------ table

    @Test
    void embeddedTableIsTheGeneratedOne() throws Exception {
        try (InputStream in = Kpk.class.getResourceAsStream("kpk.bin")) {
            assertArrayEquals(pack(), in.readAllBytes(), "regenerate kpk.bin with KpkTest.main");
        }
    }

    @Test
    void everyLegalPositionIsFoundForBothColoursAndAllFiles() {
        int positions = 0;
        int wins = 0;
        for (int side = 0; side < 2; side++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    for (int p = 8; p < 56; p++) {
                        if (!legal(side == 1, wk, bk, p)) continue;
                        boolean win = SOLVED[index(side, wk, bk, p)];
                        positions++;
                        if (win) wins++;
                        assertEquals(win ? PROBE + Kpk.WIN_BONUS : DRAWN, adjustWhitePawn(side == 1, wk, bk, p));
                        assertEquals(win ? -PROBE - Kpk.WIN_BONUS : DRAWN, adjustBlackPawn(side == 1, wk, bk, p));
                    }
                }
            }
        }
        assertEquals(331_352, positions);
        assertEquals(WINS_IN_TOTAL, wins);
    }

    /** Counted from Syzygy by the reference script of the investigation, not by the solver here. */
    private static final int WINS_IN_TOTAL = 222_564;

    @Test
    void illegalPositionsAreNeverWins() {
        for (int side = 0; side < 2; side++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    for (int p = 8; p < 56; p++) {
                        if (legal(side == 1, wk, bk, p) || wk == bk || wk == p || bk == p) continue;
                        assertEquals(DRAWN, adjustWhitePawn(side == 1, wk, bk, p));
                        assertEquals(DRAWN, adjustBlackPawn(side == 1, wk, bk, p));
                    }
                }
            }
        }
    }

    /**
     * Every entry agrees with its successors under the rules of the engine's own move generator: the pawn side wins
     * when a move reaches a win, and the other side is lost when it has a move and all of them reach a win.
     */
    @Test
    void everyEntryAgreesWithItsSuccessorsUnderTheEngineRules() {
        for (int side = 0; side < 2; side++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    for (int p = 8; p < 56; p++) {
                        if ((p & 7) > 3 || !legal(side == 1, wk, bk, p)) continue;
                        Board board = new Board(fen(side == 1, wk, bk, p));
                        List<Move> moves = moves(board);
                        boolean any = false;
                        boolean all = !moves.isEmpty();
                        for (Move move : moves) {
                            board.makeMove(move);
                            boolean win = pawnSideWins(board);
                            board.unmakeMove();
                            any |= win;
                            all &= win;
                        }
                        if (SOLVED[index(side, wk, bk, p)] != (side == 1 ? any : all)) {
                            throw new AssertionError(board.toFen());
                        }
                    }
                }
            }
        }
    }

    private static boolean pawnSideWins(Board board) {
        if (board.getWhitePawns() != 0) return lookup(board);
        if ((board.getWhiteQueens() | board.getWhiteRooks()) == 0) return false;
        List<Move> replies = moves(board);
        if (replies.isEmpty()) return board.isActiveColorInCheck();
        for (Move reply : replies) {
            board.makeMove(reply);
            boolean taken = (board.getWhiteQueens() | board.getWhiteRooks()) == 0;
            board.unmakeMove();
            if (taken) return false;
        }
        return true;
    }

    // ------------------------------------------------------------- evaluation

    @ParameterizedTest
    @CsvSource(delimiter = '|', value = {
            "4k3/8/4K3/4P3/8/8/8/8 w - - 0 1     | true   | king on the sixth rank in front of the pawn",
            "4k3/8/4K3/4P3/8/8/8/8 b - - 0 1     | true   | the same with the other side to move",
            "8/8/8/4k3/8/4K3/4P3/8 w - - 0 1     | false  | the weak king has the opposition",
            "8/8/8/4k3/8/4K3/4P3/8 b - - 0 1     | true   | the strong king has the opposition",
            "k7/8/1K6/P7/8/8/8/8 w - - 0 1       | false  | rook pawn with the king in the corner",
            "7k/8/6K1/7P/8/8/8/8 w - - 0 1       | false  | rook pawn on the mirrored file",
            "4k3/4P3/4K3/8/8/8/8/8 b - - 0 1     | false  | stalemate",
            "K1k5/P7/8/8/8/8/8/8 w - - 0 1       | false  | stalemate of the side with the pawn",
            "8/3P4/3K4/8/8/8/8/k7 w - - 0 1      | true   | promotion",
            "8/4P3/8/8/8/8/5k2/K7 b - - 0 1      | true   | the pawn cannot be caught",
            "8/8/8/8/8/1k6/1P6/K7 b - - 0 1      | false  | the weak king stands next to the pawn"})
    void knownEndings(String fen, boolean win, String what) {
        Evaluator evaluator = new Evaluator();
        for (String position : List.of(fen, EvaluatorTest.colorFlipFen(fen), mirrorFiles(fen))) {
            Board board = new Board(position);
            int score = evaluator.evaluate(board);
            boolean pawnSideToMove = Piece.isWhite(board.getActiveColor()) == (board.getWhitePawns() != 0);
            if (win) assertTrue(pawnSideToMove ? score > 0 : score < 0, what + ": " + position + " " + score);
            else assertEquals(0, score, what + ": " + position);
        }
    }

    /** A won ending is better than a draw and worse than the queen ending it leads to. */
    @Test
    void wonEndingsLieBetweenADrawAndEveryQueenEnding() {
        Evaluator evaluator = new Evaluator();
        int lowest = Integer.MAX_VALUE;
        int highest = Integer.MIN_VALUE;
        int lowestQueen = Integer.MAX_VALUE;
        for (int side = 0; side < 2; side++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    if (near(wk, bk)) continue;
                    for (int s = 0; s < 64; s++) {
                        if (s >= 8 && s < 56 && legal(side == 1, wk, bk, s) && SOLVED[index(side, wk, bk, s)]) {
                            int score = whiteScore(evaluator, new Board(fen(side == 1, wk, bk, s)));
                            lowest = Math.min(lowest, score);
                            highest = Math.max(highest, score);
                        }
                        if (s != wk && s != bk && (side == 0 || !hits(true, s, bk, wk))) {
                            lowestQueen = Math.min(lowestQueen,
                                    whiteScore(evaluator, new Board(placement(side == 1, wk, bk, s, 'Q'))));
                        }
                    }
                }
            }
        }
        assertTrue(lowest > 0, "lowest won ending: " + lowest);
        assertTrue(highest < lowestQueen, "highest won ending " + highest + ", lowest queen ending " + lowestQueen);
    }

    /** The won score is not flat: with the kings in place, every step of the pawn to the sixth or seventh rank raises it. */
    @Test
    void advancingThePawnRaisesTheWonScore() {
        Evaluator evaluator = new Evaluator();
        int compared = 0;
        for (int side = 0; side < 2; side++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    for (int p = 32; p < 48; p++) {
                        if (!legal(side == 1, wk, bk, p) || !legal(side == 1, wk, bk, p + 8)
                                || !SOLVED[index(side, wk, bk, p)] || !SOLVED[index(side, wk, bk, p + 8)]) continue;
                        int before = whiteScore(evaluator, new Board(fen(side == 1, wk, bk, p)));
                        int after = whiteScore(evaluator, new Board(fen(side == 1, wk, bk, p + 8)));
                        assertTrue(after > before, "pawn on " + p + ", kings " + wk + " " + bk + ": " + before + " to " + after);
                        compared++;
                    }
                }
            }
        }
        assertTrue(compared > 50_000, "compared " + compared);
    }

    @Test
    void otherMaterialIsUnchanged() {
        for (String fen : List.of(
                "4k3/8/8/8/8/8/8/4K3 w - - 0 1", "4k3/8/8/8/8/8/4P3/R3K3 w - - 0 1", "4k3/4p3/8/8/8/8/4P3/4K3 w - - 0 1",
                "4k3/8/8/8/8/8/3PP3/4K3 w - - 0 1", "4k3/8/8/8/8/8/8/Q3K3 w - - 0 1", "4k3/8/8/8/8/8/8/N3K3 b - - 0 1")) {
            Board b = new Board(fen);
            for (int score : new int[] {-321, 0, 57}) {
                assertEquals(score, Kpk.adjust(b.getWhiteOccupancy() | b.getBlackOccupancy(), b.getWhiteKing(),
                        b.getBlackKing(), b.getWhitePawns(), b.getBlackPawns(), true, score), fen);
            }
        }
        // Three pieces without two kings, and a pawn on the last rank: no table entry, no exception.
        assertEquals(57, Kpk.adjust(7L << 8, 0, 1L << 8, 1L << 9, 0, true, 57));
        assertEquals(57, Kpk.adjust(1L | 1L << 20 | 1L << 40, 1L << 20, 1L << 40, 1L, 0, true, 57));
    }

    @Test
    void theLookupAllocatesNothing() {
        var threads = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        long sum = adjustWhitePawn(true, 4, 60, 12);
        long id = Thread.currentThread().threadId();
        threads.getThreadAllocatedBytes(id);
        long before = threads.getThreadAllocatedBytes(id);
        for (int i = 0; i < 20_000; i++) sum += adjustWhitePawn((i & 1) == 0, i & 7, 56 + (i & 7), 8 + i % 48);
        assertEquals(0, threads.getThreadAllocatedBytes(id) - before, "bytes, " + sum);
    }

    // ---------------------------------------------------------------- helpers

    private static int whiteScore(Evaluator evaluator, Board board) {
        int score = evaluator.evaluate(board);
        return Piece.isWhite(board.getActiveColor()) ? score : -score;
    }

    private static List<Move> moves(Board board) {
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor());
    }

    private static boolean lookup(Board b) {
        return Kpk.adjust(b.getWhiteOccupancy() | b.getBlackOccupancy(), b.getWhiteKing(), b.getBlackKing(),
                b.getWhitePawns(), b.getBlackPawns(), Piece.isWhite(b.getActiveColor()), PROBE) != DRAWN;
    }

    private static int adjustWhitePawn(boolean strongToMove, int wk, int bk, int p) {
        long strong = 1L << (wk ^ 56), weak = 1L << (bk ^ 56), pawn = 1L << (p ^ 56);
        return Kpk.adjust(strong | weak | pawn, strong, weak, pawn, 0L, strongToMove, PROBE);
    }

    /** The same position with the colours exchanged. */
    private static int adjustBlackPawn(boolean strongToMove, int wk, int bk, int p) {
        long strong = 1L << wk, weak = 1L << bk, pawn = 1L << p;
        return Kpk.adjust(strong | weak | pawn, weak, strong, 0L, pawn, !strongToMove, -PROBE);
    }

    private static String fen(boolean whiteToMove, int wk, int bk, int p) {
        return placement(whiteToMove, wk, bk, p, 'P');
    }

    private static String placement(boolean whiteToMove, int wk, int bk, int square, char piece) {
        StringBuilder out = new StringBuilder();
        for (int rank = 7; rank >= 0; rank--) {
            int empty = 0;
            for (int file = 0; file < 8; file++) {
                int s = rank * 8 + file;
                char c = s == wk ? 'K' : s == bk ? 'k' : s == square ? piece : '.';
                if (c == '.') {
                    empty++;
                } else {
                    if (empty > 0) out.append(empty);
                    empty = 0;
                    out.append(c);
                }
            }
            if (empty > 0) out.append(empty);
            if (rank > 0) out.append('/');
        }
        return out.append(whiteToMove ? " w - - 0 1" : " b - - 0 1").toString();
    }

    private static String mirrorFiles(String fen) {
        String[] fields = fen.split(" ", 2);
        StringBuilder out = new StringBuilder();
        for (String rank : fields[0].split("/")) {
            if (!out.isEmpty()) out.append('/');
            out.append(new StringBuilder(rank).reverse());
        }
        return out.append(' ').append(fields[1]).toString();
    }

    // -------------------------------------------------------- solver and file

    /** Writes the table to the given path. Run it after a change of the layout. */
    public static void main(String[] args) throws Exception {
        Files.write(Path.of(args[0]), pack());
    }

    private static byte[] pack() {
        ByteBuffer out = ByteBuffer.allocate(2 * 24 * 64 * Long.BYTES);
        for (int side = 0; side < 2; side++) {
            for (int p = 8; p < 56; p++) {
                if ((p & 7) > 3) continue;
                for (int wk = 0; wk < 64; wk++) {
                    long bits = 0;
                    for (int bk = 0; bk < 64; bk++) {
                        if (SOLVED[index(side, wk, bk, p)]) bits |= 1L << bk;
                    }
                    out.putLong(Kpk.word(side == 1, p, wk) * Long.BYTES, bits);
                }
            }
        }
        return out.array();
    }

    private static int index(int side, int wk, int bk, int p) {
        return ((side * 64 + wk) * 64 + bk) * 64 + p;
    }

    private static boolean legal(boolean whiteToMove, int wk, int bk, int p) {
        return !near(wk, bk) && p != wk && p != bk && !(whiteToMove && pawnHits(p, bk));
    }

    /** Same square or next to each other. */
    private static boolean near(int a, int b) {
        return Math.max(Math.abs((a & 7) - (b & 7)), Math.abs((a >> 3) - (b >> 3))) <= 1;
    }

    private static boolean pawnHits(int p, int s) {
        return (s >> 3) == (p >> 3) + 1 && Math.abs((s & 7) - (p & 7)) == 1;
    }

    /** A queen or rook on {@code q} reaches {@code t}. Only the white king blocks, the black king is the target or moves away. */
    private static boolean hits(boolean queen, int q, int t, int wk) {
        int dr = (t >> 3) - (q >> 3), df = (t & 7) - (q & 7);
        if (q == t || !(dr == 0 || df == 0 || queen && Math.abs(dr) == Math.abs(df))) return false;
        int step = Integer.signum(dr) * 8 + Integer.signum(df);
        for (int s = q + step; s != t; s += step) if (s == wk) return false;
        return true;
    }

    /** A queen or a rook on {@code q} wins: it cannot be taken at once and the reply is not stalemate. */
    private static boolean promotionWins(int wk, int bk, int q) {
        if (q == wk || q == bk) return false;
        for (boolean queen : new boolean[] {true, false}) {
            boolean moves = false, takes = false;
            for (int t = 0; t < 64; t++) {
                if (t == bk || !near(bk, t) || near(t, wk)) continue;
                if (t == q) takes = true;
                else if (!hits(queen, q, t, wk)) moves = true;
            }
            if (!takes && (moves || hits(queen, q, bk, wk))) return true;
        }
        return false;
    }

    /** Least fixed point: a position becomes a win only through wins found before, so a cycle is a draw. */
    private static boolean[] solve() {
        boolean[] win = new boolean[2 * 64 * 64 * 64];
        for (boolean changed = true; changed; ) {
            changed = false;
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    for (int p = 8; p < 56; p++) {
                        int strong = index(1, wk, bk, p), weak = index(0, wk, bk, p);
                        if (!win[strong] && legal(true, wk, bk, p) && strongWins(win, wk, bk, p)) changed = win[strong] = true;
                        if (!win[weak] && legal(false, wk, bk, p) && weakLoses(win, wk, bk, p)) changed = win[weak] = true;
                    }
                }
            }
        }
        return win;
    }

    private static boolean strongWins(boolean[] win, int wk, int bk, int p) {
        for (int t = 0; t < 64; t++) {
            if (t != wk && t != p && near(wk, t) && !near(t, bk) && win[index(0, t, bk, p)]) return true;
        }
        int one = p + 8, two = p + 16;
        if (one == wk || one == bk) return false;
        if (one >= 56) return promotionWins(wk, bk, one);
        return win[index(0, wk, bk, one)] || p < 16 && two != wk && two != bk && win[index(0, wk, bk, two)];
    }

    private static boolean weakLoses(boolean[] win, int wk, int bk, int p) {
        boolean any = false;
        for (int t = 0; t < 64; t++) {
            if (t == bk || !near(bk, t) || near(t, wk) || pawnHits(p, t)) continue;
            if (t == p || !win[index(1, wk, t, p)]) return false;
            any = true;
        }
        return any;
    }
}
