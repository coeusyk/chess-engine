import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.BufferedReader;
import java.io.FileReader;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Reads "FEN|..." lines, prints "wdl|dtz" per line, and checks the whole board state is unchanged. */
public class P {
    static final List<Field> FIELDS = new ArrayList<>();
    static {
        for (Field f : Board.class.getDeclaredFields()) {
            if (Modifier.isStatic(f.getModifiers())) continue;
            String n = f.getName();
            // scratch or lazy caches that probes may legitimately touch
            if (n.equals("unmakePool") || n.equals("attackedByWhite") || n.equals("attackedByBlack")
                    || n.equals("attackedSquaresValid") || n.equals("zobristStack")) continue;
            f.setAccessible(true);
            FIELDS.add(f);
        }
    }

    static String snapshot(Board b) throws Exception {
        StringBuilder s = new StringBuilder(b.toFen());
        for (Field f : FIELDS) {
            Object v = f.get(b);
            s.append(';').append(f.getName()).append('=');
            if (v instanceof int[] a) s.append(Arrays.toString(a));
            else if (v instanceof boolean[] a) s.append(Arrays.toString(a));
            else if (v instanceof java.util.List<?> l) s.append(l.size()).append(':').append(l.hashCode());
            else s.append(v);
        }
        Field st = Board.class.getDeclaredField("zobristStack");
        st.setAccessible(true);
        Field sp = Board.class.getDeclaredField("zobristSP");
        sp.setAccessible(true);
        s.append(Arrays.toString(Arrays.copyOf((long[]) st.get(b), (int) sp.get(b))));
        return s.toString();
    }

    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        SyzygyProbe probe = new SyzygyProbe(tables);
        System.err.println("maxPieces=" + tables.maxPieces() + " wdl=" + tables.wdlFiles() + " dtz=" + tables.dtzFiles());
        Method init = Board.class.getDeclaredMethod("initWithFEN", String.class);
        init.setAccessible(true);
        Board board = new Board("8/8/8/8/8/8/8/K6k w - - 0 1");
        boolean checkState = args.length > 2 && args[2].equals("state");
        int n = 0, changed = 0, exceptions = 0;
        try (BufferedReader in = new BufferedReader(new FileReader(args[1]));
             PrintWriter out = new PrintWriter(System.out)) {
            String line;
            while ((line = in.readLine()) != null) {
                int bar = line.indexOf('|');
                String fen = bar < 0 ? line : line.substring(0, bar);
                board.boardStates.clear();
                board.movesPlayed.clear();
                board.setSearchMode(true);
                init.invoke(board, fen);
                boolean search = (n & 1) == 0;
                board.setSearchMode(search);
                String before = checkState ? snapshot(board) : null;
                long hash = board.getZobristHash();
                long occ = board.getAllOccupancy();
                String res;
                try {
                    int w = probe.wdl(board);
                    int d = probe.dtz(board);
                    res = (w == SyzygyProbe.FAILED ? "F" : Integer.toString(w)) + "|"
                            + (d == SyzygyProbe.FAILED ? "F" : Integer.toString(d));
                } catch (Throwable t) {
                    exceptions++;
                    res = "X|" + t;
                }
                if (board.getZobristHash() != hash || board.getAllOccupancy() != occ) changed++;
                if (checkState && !before.equals(snapshot(board))) changed++;
                out.println(res);
                n++;
            }
        }
        System.err.println("probed=" + n + " boardChanged=" + changed + " exceptions=" + exceptions);
    }
}
