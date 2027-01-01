package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;

/** Own differential driver over the compiled Java classes: reads cdriver's lines and recomputes each one. */
public final class Diff {

    private static final int[] CLOCKS = { 0, 1, 4, 50, 98, 99, 100 };

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            dump();
            return;
        }
        SyzygyTables tables = SyzygyTables.open(args[0]);
        SyzygyProbe probe = new SyzygyProbe(tables);
        LocalSyzygyProber[] probers = { new LocalSyzygyProber(tables, false), new LocalSyzygyProber(tables, true) };
        Method byDtz = LocalSyzygyProber.class.getDeclaredMethod("rankByDtz", Board.class, List.class, int[].class);
        Method byWdl = LocalSyzygyProber.class.getDeclaredMethod("rankByWdl", Board.class, List.class, int[].class);
        byDtz.setAccessible(true);
        byWdl.setAccessible(true);
        Field stack = Board.class.getDeclaredField("zobristStack");
        Field pointer = Board.class.getDeclaredField("zobristSP");
        stack.setAccessible(true);
        pointer.setAccessible(true);

        BufferedReader in = new BufferedReader(new InputStreamReader(System.in), 1 << 20);
        long positions = 0;
        long rankings = 0;
        long different = 0;
        String line;
        while ((line = in.readLine()) != null) {
            String[] parts = line.split("\t");
            boolean ranked = parts[1].equals("1");
            positions++;
            StringBuilder mine = new StringBuilder(parts[0]).append('\t').append(parts[1]);
            Board board = new Board(parts[0] + " 0 1");
            board.setSearchMode(true);
            String before = board.toFen();
            int wdl = probe.wdl(board);
            int dtz = probe.dtz(board);
            mine.append('\t').append(text(wdl)).append('\t').append(text(dtz));
            if (!before.equals(board.toFen())) mine.append("\tBOARD CHANGED");
            if (ranked) {
                for (int clock : CLOCKS) {
                    for (int repeated = 0; repeated <= (clock >= 4 ? 1 : 0); repeated++) {
                        Board root = new Board(parts[0] + " " + clock + " 80");
                        root.setSearchMode(true);
                        if (repeated == 1) {
                            // The current position, three fillers, the current position again: one repetition.
                            long[] history = (long[]) stack.get(root);
                            long hash = root.getZobristHash();
                            history[0] = hash;
                            history[1] = 1;
                            history[2] = 2;
                            history[3] = 3;
                            history[4] = hash;
                            pointer.setInt(root, 5);
                        }
                        if (root.hasRepeated() != (repeated == 1)) throw new IllegalStateException("history");
                        mine.append("\td").append(clock).append('.').append(repeated).append('=');
                        ranks(mine, probers[1], byDtz, root);
                        rankings++;
                    }
                }
                for (int rule = 1; rule >= 0; rule--) {
                    Board root = new Board(parts[0] + " 0 1");
                    root.setSearchMode(true);
                    mine.append("\tw").append(rule).append('=');
                    ranks(mine, probers[rule], byWdl, root);
                    rankings++;
                }
            }
            if (!mine.toString().equals(line)) {
                if (++different <= 12) {
                    System.out.println("fathom " + line);
                    System.out.println("java   " + mine);
                }
            }
        }
        System.out.println("positions " + positions + ", root rankings " + rankings + ", different lines " + different);
    }

    private static String text(int value) {
        return value == SyzygyProbe.FAILED ? "F" : Integer.toString(value);
    }

    private static void ranks(StringBuilder out, LocalSyzygyProber prober, Method method, Board root) throws Exception {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(root, moves);
        int[] ranks = new int[moves.size()];
        if (!(boolean) method.invoke(prober, root, moves, ranks)) {
            out.append('F');
            return;
        }
        TreeSet<String> text = new TreeSet<>();
        for (int i = 0; i < ranks.length; i++) text.add(uci(moves.get(i)) + ":" + ranks[i]);
        for (String move : text) out.append(move).append(',');
    }

    private static String uci(Move move) {
        String promotion = move.reaction != null && move.reaction.startsWith("promote-") ? move.reaction.substring(8) : "";
        return square(move.startSquare) + square(move.targetSquare) + promotion;
    }

    private static String square(int square) {
        return "" + (char) ('a' + square % 8) + (8 - square / 8);
    }

    private static void dump() throws Exception {
        long[][] binomial = field("BINOMIAL");
        long[][] pawnIndex = field("PAWN_INDEX");
        long[][] pawnFactor = field("PAWN_FACTOR");
        for (int k = 0; k < 7; k++)
            for (int n = 0; n < 64; n++) System.out.println("B " + k + " " + n + " " + Long.toUnsignedString(binomial[k][n]));
        for (int i = 0; i < 6; i++)
            for (int j = 0; j < 24; j++) System.out.println("P " + i + " " + j + " " + pawnIndex[i][j]);
        for (int i = 0; i < 6; i++)
            for (int f = 0; f < 4; f++) System.out.println("F " + i + " " + f + " " + pawnFactor[i][f]);
    }

    private static long[][] field(String name) throws Exception {
        Field field = SyzygyTables.class.getDeclaredField(name);
        field.setAccessible(true);
        return (long[][]) field.get(null);
    }
}
