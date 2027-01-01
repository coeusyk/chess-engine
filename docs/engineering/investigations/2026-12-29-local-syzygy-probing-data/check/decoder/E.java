import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.BufferedOutputStream;
import java.io.OutputStream;
import java.lang.reflect.Method;

/** Every legal position of one material (pieces e.g. "KPkp"), written as 10 byte records. args: path pieces chunk chunks */
public class E {
    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        SyzygyProbe probe = new SyzygyProbe(tables);
        String pieces = args[1];
        int chunk = Integer.parseInt(args[2]), chunks = Integer.parseInt(args[3]);
        Method init = Board.class.getDeclaredMethod("initWithFEN", String.class);
        init.setAccessible(true);
        Board board = new Board("8/8/8/8/8/8/8/K6k w - - 0 1");
        java.lang.reflect.Field epField = Board.class.getDeclaredField("epTargetSquare");
        epField.setAccessible(true);
        OutputStream out = new BufferedOutputStream(System.out, 1 << 16);
        int n = pieces.length();
        int[] sq = new int[n];
        char[] grid = new char[64]; // a1 = 0
        byte[] rec = new byte[10];
        long total = 0, changed = 0;
        long combos = 1L << (6 * n);
        for (long c = 0; c < combos; c++) {
            boolean ok = true;
            long used = 0;
            for (int i = 0; i < n; i++) {
                sq[i] = (int) (c >>> (6 * (n - 1 - i))) & 63;
                if ((used & 1L << sq[i]) != 0) { ok = false; break; }
                used |= 1L << sq[i];
                if (Character.toUpperCase(pieces.charAt(i)) == 'P' && (sq[i] < 8 || sq[i] > 55)) { ok = false; break; }
            }
            if (!ok || sq[0] % chunks != chunk) continue;
            int wk = sq[pieces.indexOf('K')], bk = sq[pieces.indexOf('k')];
            if (Math.abs(wk % 8 - bk % 8) <= 1 && Math.abs(wk / 8 - bk / 8) <= 1) continue;
            java.util.Arrays.fill(grid, (char) 0);
            for (int i = 0; i < n; i++) grid[sq[i]] = pieces.charAt(i);
            String placement = placement(grid);
            for (int stm = 0; stm < 2; stm++) {
                boolean white = stm == 1;
                // ep = 0, then every double pushed enemy pawn with a pawn of ours beside it
                for (int e = -1; e < n; e++) {
                    int ep = 0;
                    if (e >= 0) {
                        char p = pieces.charAt(e);
                        if (p != (white ? 'p' : 'P') || sq[e] / 8 != (white ? 4 : 3)) continue;
                        boolean beside = false;
                        for (int i = 0; i < n; i++) {
                            if (pieces.charAt(i) == (white ? 'P' : 'p') && sq[i] / 8 == sq[e] / 8
                                    && Math.abs(sq[i] % 8 - sq[e] % 8) == 1) beside = true;
                        }
                        ep = sq[e] + (white ? 8 : -8);
                        int from = sq[e] + (white ? 16 : -16);
                        if (!beside || grid[ep] != 0 || grid[from] != 0) continue;
                    }
                    String fen = placement + (white ? " w - " : " b - ")
                            + (ep == 0 ? "-" : "" + (char) ('a' + ep % 8) + (char) ('1' + ep / 8)) + " 0 1";
                    // initWithFEN is only meant for a new board: it leaves an old en passant square behind
                    epField.setInt(board, -1);
                    board.boardStates.clear();
                    board.setSearchMode(true);
                    init.invoke(board, fen);
                    if (board.isColorKingInCheck(white ? Piece.Black : Piece.White)) continue;
                    long hash = board.getZobristHash(), occ = board.getAllOccupancy();
                    int epBefore = board.getEpTargetSquare();
                    int w, d;
                    try {
                        w = probe.wdl(board);
                        d = probe.dtz(board);
                    } catch (RuntimeException x) {
                        System.err.println("THREW on " + fen + " : " + x);
                        out.flush();
                        throw x;
                    }
                    if (board.getZobristHash() != hash || board.getAllOccupancy() != occ
                            || board.getEpTargetSquare() != epBefore) changed++;
                    for (int i = 0; i < 4; i++) rec[i] = (byte) (i < n ? sq[i] : 255);
                    rec[4] = (byte) stm;
                    rec[5] = (byte) ep;
                    rec[6] = (byte) (w == SyzygyProbe.FAILED ? 127 : w);
                    rec[8] = (byte) d;
                    rec[9] = (byte) (d >> 8);
                    out.write(rec);
                    total++;
                }
            }
        }
        out.flush();
        System.err.println("java " + pieces + " chunk " + chunk + "/" + chunks + " positions=" + total + " boardChanged=" + changed);
    }

    static String placement(char[] grid) {
        StringBuilder s = new StringBuilder(48);
        for (int r = 7; r >= 0; r--) {
            int empty = 0;
            for (int f = 0; f < 8; f++) {
                char p = grid[r * 8 + f];
                if (p == 0) { empty++; continue; }
                if (empty > 0) s.append(empty);
                empty = 0;
                s.append(p);
            }
            if (empty > 0) s.append(empty);
            if (r > 0) s.append('/');
        }
        return s.toString();
    }
}
