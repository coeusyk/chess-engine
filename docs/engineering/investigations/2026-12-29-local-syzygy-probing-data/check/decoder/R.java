import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.OutputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.*;

/** Random positions of every table, written as 19 byte records. args: path perTable seed chunk chunks */
public class R {
    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        SyzygyProbe probe = new SyzygyProbe(tables);
        int per = Integer.parseInt(args[1]);
        int chunk = Integer.parseInt(args[3]), chunks = Integer.parseInt(args[4]);
        TreeSet<String> names = new TreeSet<>();
        for (String d : args[0].split(":")) {
            for (String f : new File(d).list()) {
                if (f.endsWith(".rtbw") && new File(d, f.substring(0, f.length() - 1) + "z").isFile()) {
                    names.add(f.substring(0, f.length() - 5));
                }
            }
        }
        Method init = Board.class.getDeclaredMethod("initWithFEN", String.class);
        init.setAccessible(true);
        Field epField = Board.class.getDeclaredField("epTargetSquare");
        epField.setAccessible(true);
        Board board = new Board("8/8/8/8/8/8/8/K6k w - - 0 1");
        OutputStream out = new BufferedOutputStream(System.out, 1 << 16);
        int index = 0;
        long total = 0, changed = 0;
        for (String name : names) {
            if (index++ % chunks != chunk) continue;
            Random rng = new Random(Long.parseLong(args[2]) * 1000003 + name.hashCode());
            int v = name.indexOf('v');
            String base = name.substring(0, v) + name.substring(v + 1).toLowerCase();
            int n = base.length();
            boolean bothPawns = name.substring(0, v).contains("P") && name.substring(v + 1).contains("P");
            for (int made = 0; made < per; ) {
                boolean swap = rng.nextBoolean();
                StringBuilder sb = new StringBuilder();
                for (char c : base.toCharArray()) {
                    sb.append(swap ? (char) (Character.isUpperCase(c) ? Character.toLowerCase(c) : Character.toUpperCase(c)) : c);
                }
                String pieces = sb.toString();
                int[] sq = new int[n];
                char[] grid = new char[64];
                for (int i = 0; i < n; i++) {
                    int s;
                    do {
                        s = Character.toUpperCase(pieces.charAt(i)) == 'P' ? 8 + rng.nextInt(48) : rng.nextInt(64);
                    } while (grid[s] != 0);
                    grid[s] = pieces.charAt(i);
                    sq[i] = s;
                }
                boolean white = rng.nextBoolean();
                int ep = 0;
                if (bothPawns && rng.nextInt(3) == 0) {
                    for (int i = 0; i < n && ep == 0; i++) {
                        if (pieces.charAt(i) != (white ? 'p' : 'P') || sq[i] / 8 != (white ? 4 : 3)) continue;
                        int e = sq[i] + (white ? 8 : -8), from = sq[i] + (white ? 16 : -16);
                        if (grid[e] == 0 && grid[from] == 0) ep = e;
                    }
                }
                int wk = sq[pieces.indexOf('K')], bk = sq[pieces.indexOf('k')];
                if (Math.abs(wk % 8 - bk % 8) <= 1 && Math.abs(wk / 8 - bk / 8) <= 1) continue;
                StringBuilder fen = new StringBuilder();
                for (int r = 7; r >= 0; r--) {
                    int empty = 0;
                    for (int f = 0; f < 8; f++) {
                        char p = grid[r * 8 + f];
                        if (p == 0) { empty++; continue; }
                        if (empty > 0) fen.append(empty);
                        empty = 0;
                        fen.append(p);
                    }
                    if (empty > 0) fen.append(empty);
                    if (r > 0) fen.append('/');
                }
                fen.append(white ? " w - " : " b - ");
                if (ep == 0) fen.append('-');
                else fen.append((char) ('a' + ep % 8)).append((char) ('1' + ep / 8));
                fen.append(" 0 1");
                epField.setInt(board, -1);
                board.boardStates.clear();
                board.setSearchMode(true);
                init.invoke(board, fen.toString());
                if (board.isColorKingInCheck(white ? Piece.Black : Piece.White)) continue;
                long hash = board.getZobristHash(), occ = board.getAllOccupancy();
                int w = probe.wdl(board);
                int d = probe.dtz(board);
                if (board.getZobristHash() != hash || board.getAllOccupancy() != occ) changed++;
                byte[] rec = new byte[19];
                for (int i = 0; i < n; i++) { rec[i] = (byte) pieces.charAt(i); rec[7 + i] = (byte) sq[i]; }
                rec[14] = (byte) (white ? 1 : 0);
                rec[15] = (byte) ep;
                rec[16] = (byte) (w == SyzygyProbe.FAILED ? 127 : w);
                rec[17] = (byte) d;
                rec[18] = (byte) (d >> 8);
                out.write(rec);
                made++;
                total++;
            }
        }
        out.flush();
        System.err.println("R chunk " + chunk + " tables=" + names.size() + " positions=" + total + " boardChanged=" + changed);
    }
}
