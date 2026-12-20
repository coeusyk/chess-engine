package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

/** Offline probe, not engine code: the Classical evaluator with the exact outcome of king and pawn against king. Squares: a1 = 0, White has the pawn. */
public final class KpkProbe implements EvaluatorStrategy {
    static final int WIN_BONUS = 600;
    static final boolean[] WIN = solve();
    private final ClassicalEvaluator classical = new ClassicalEvaluator();

    static int index(int wtm, int wk, int bk, int p) { return ((wtm * 64 + wk) * 64 + bk) * 64 + p; }

    static boolean near(int a, int b) { return Math.max(Math.abs((a & 7) - (b & 7)), Math.abs((a >> 3) - (b >> 3))) <= 1; }

    static boolean pawnHits(int p, int s) { return (s >> 3) == (p >> 3) + 1 && Math.abs((s & 7) - (p & 7)) == 1; }

    /** A queen or rook on q reaches t, with the white king as the only blocker (the black king steps away or is the target). */
    static boolean hits(boolean queen, int q, int t, int wk) {
        int dr = (t >> 3) - (q >> 3), df = (t & 7) - (q & 7);
        if (q == t || !(dr == 0 || df == 0 || queen && Math.abs(dr) == Math.abs(df))) return false;
        int step = Integer.signum(dr) * 8 + Integer.signum(df);
        for (int s = q + step; s != t; s += step) if (s == wk) return false;
        return true;
    }

    static boolean promotes(int wk, int bk, int q) {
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

    static boolean[] solve() {
        boolean[] win = new boolean[2 * 64 * 64 * 64];
        for (boolean changed = true; changed; ) {
            changed = false;
            for (int wk = 0; wk < 64; wk++) for (int bk = 0; bk < 64; bk++) {
                if (near(wk, bk)) continue;
                for (int p = 8; p < 56; p++) {
                    if (p == wk || p == bk) continue;
                    int w = index(1, wk, bk, p), b = index(0, wk, bk, p);
                    if (!win[w] && !pawnHits(p, bk)) {
                        boolean r = false;
                        for (int t = 0; t < 64 && !r; t++) r = t != wk && t != p && near(wk, t) && !near(t, bk) && win[index(0, t, bk, p)];
                        int one = p + 8;
                        if (!r && one != wk && one != bk) {
                            r = one >= 56 ? promotes(wk, bk, one) : win[index(0, wk, bk, one)]
                                    || p < 16 && one + 8 != wk && one + 8 != bk && win[index(0, wk, bk, one + 8)];
                        }
                        if (r) changed = win[w] = true;
                    }
                    if (!win[b]) {
                        boolean any = false, all = true;
                        for (int t = 0; t < 64 && all; t++) {
                            if (t == bk || !near(bk, t) || near(t, wk) || pawnHits(p, t)) continue;
                            any = true;
                            all = t != p && win[index(1, wk, t, p)];
                        }
                        if (any && all) changed = win[b] = true;
                    }
                }
            }
        }
        return win;
    }

    /** 1 the side with the pawn wins, 0 a draw, -1 another kind of position. */
    static int outcome(Board board) {
        long wp = board.getWhitePawns(), bp = board.getBlackPawns();
        if (Long.bitCount(board.getAllOccupancy()) != 3 || Long.bitCount(wp | bp) != 1) return -1;
        int flip = wp != 0 ? 56 : 0;  // the engine counts from a8
        int strong = Long.numberOfTrailingZeros(wp != 0 ? board.getWhiteKing() : board.getBlackKing()) ^ flip;
        int weak = Long.numberOfTrailingZeros(wp != 0 ? board.getBlackKing() : board.getWhiteKing()) ^ flip;
        boolean strongToMove = Piece.isWhite(board.getActiveColor()) == (wp != 0);
        return WIN[index(strongToMove ? 1 : 0, strong, weak, Long.numberOfTrailingZeros(wp | bp) ^ flip)] ? 1 : 0;
    }

    @Override
    public int evaluate(Board board) {
        int outcome = outcome(board);
        if (outcome < 0) return classical.evaluate(board);
        if (outcome == 0) return 0;
        boolean strongToMove = Piece.isWhite(board.getActiveColor()) == (board.getWhitePawns() != 0);
        return classical.evaluate(board) + (strongToMove ? WIN_BONUS : -WIN_BONUS);
    }

    /** Prints FEN and outcome for the positions of a file. */
    public static void main(String[] a) throws Exception {
        long t = System.nanoTime(); solve(); System.err.println("solve ms " + (System.nanoTime() - t) / 1_000_000);
        for (String fen : java.nio.file.Files.readAllLines(java.nio.file.Path.of(a[0]))) System.out.println(fen + "\t" + outcome(new Board(fen)));
    }
}
