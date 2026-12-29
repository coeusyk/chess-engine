import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.TreeMap;

/** usage: Diff python|fathom TABLE_PATH FILE... ; python files hold FEN|wdl|dtz, fathom files FEN|wdl|dtz|rootwdl */
public class Diff {
    static final int FAILED = SyzygyProbe.FAILED;

    public static void main(String[] args) throws Exception {
        boolean fathom = args[0].equals("fathom");
        SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(args[1]));
        Map<String, long[]> byTable = new TreeMap<>(); // rows, wdl compared, dtz compared, wdl bad, dtz bad, ep rows
        long rows = 0, wdlCompared = 0, dtzCompared = 0, wdlBad = 0, dtzBad = 0, ep = 0, epOnly = 0, cursed = 0, changed = 0;
        int[] moves = new int[256];
        for (int f = 2; f < args.length; f++) {
            try (BufferedReader in = Files.newBufferedReader(Path.of(args[f]))) {
                for (String line; (line = in.readLine()) != null; ) {
                    String[] p = line.split("\\|");
                    Board board = new Board(p[0]);
                    String before = board.toFen();
                    long hash = board.getZobristHash();
                    board.setSearchMode(true);
                    Integer expWdl = null, expDtz = null;
                    if (!fathom) {
                        expWdl = Integer.parseInt(p[1]);
                        if (!p[2].equals("-")) expDtz = Integer.parseInt(p[2]);
                    } else {
                        if (!p[1].equals("x")) expWdl = Integer.parseInt(p[1]) - 2;
                        if (p[2].equals("mate")) expDtz = -1;
                        else if (p[2].equals("stale")) expDtz = 0;
                        else if (!p[2].equals("x")) {
                            int sign = Integer.signum(Integer.parseInt(p[3]) - 2);
                            expDtz = sign * Integer.parseInt(p[2]);
                        }
                    }
                    int wdl = probe.wdl(board);
                    int dtz = probe.dtz(board);
                    if (!board.toFen().equals(before) || board.getZobristHash() != hash) changed++;
                    String table = material(p[0]);
                    long[] t = byTable.computeIfAbsent(table, k -> new long[6]);
                    rows++; t[0]++;
                    boolean isEp = !p[0].split(" ")[3].equals("-");
                    if (isEp) {
                        ep++; t[5]++;
                        int n = coeusyk.game.chess.core.movegen.MovesGenerator.generate(board, moves);
                        boolean only = n > 0;
                        for (int i = 0; i < n; i++) only &= coeusyk.game.chess.core.models.Move.isEnPassant(moves[i]);
                        if (only) epOnly++;
                    }
                    if (Math.abs(wdl) == 1) cursed++;
                    if (expWdl != null) {
                        wdlCompared++; t[1]++;
                        if (wdl != expWdl) { wdlBad++; t[3]++; if (wdlBad <= 10) System.out.println("WDL " + line + " got " + wdl); }
                    }
                    if (expDtz != null) {
                        dtzCompared++; t[2]++;
                        if (dtz != expDtz) { dtzBad++; t[4]++; if (dtzBad <= 10) System.out.println("DTZ " + line + " got " + dtz); }
                    }
                }
            }
        }
        System.out.println("reference=" + args[0]);
        System.out.println("table(material) rows wdlCompared dtzCompared wdlMismatch dtzMismatch epRows");
        for (Map.Entry<String, long[]> e : byTable.entrySet()) {
            long[] t = e.getValue();
            System.out.println(e.getKey() + " " + t[0] + " " + t[1] + " " + t[2] + " " + t[3] + " " + t[4] + " " + t[5]);
        }
        System.out.println("tables=" + byTable.size() + " rows=" + rows + " wdlCompared=" + wdlCompared + " dtzCompared="
                + dtzCompared + " wdlMismatch=" + wdlBad + " dtzMismatch=" + dtzBad + " epRows=" + ep + " epOnlyMove=" + epOnly
                + " cursedOrBlessed=" + cursed + " boardNotRestored=" + changed);
    }

    /** The table name of the position: the stronger side first, as the files spell it. */
    static String material(String fen) {
        String board = fen.split(" ")[0];
        String white = side(board, true), black = side(board, false);
        boolean swap = black.length() > white.length() || black.length() == white.length() && rank(black).compareTo(rank(white)) < 0;
        return swap ? black + "v" + white : white + "v" + black;
    }

    static String side(String board, boolean white) {
        StringBuilder s = new StringBuilder();
        for (char type : "KQRBNP".toCharArray())
            for (char c : board.toCharArray())
                if (c == (white ? type : Character.toLowerCase(type))) s.append(type);
        return s.toString();
    }

    static String rank(String side) {
        StringBuilder s = new StringBuilder();
        for (char c : side.toCharArray()) s.append("KQRBNP".indexOf(c));
        return s.toString();
    }
}
