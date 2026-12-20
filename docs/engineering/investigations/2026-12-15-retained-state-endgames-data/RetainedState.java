package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLongArray;

/**
 * Repeats the searches of a game as the UCI layer makes them (a new Searcher for every go, with the shared transposition table and the
 * quiet history handed over) and searches each position under four starting states: both tables kept, the transposition table cleared,
 * the quiet history cleared, both cleared. Compile and run it against the jar under test.
 *
 *   RetainedState GAMES.tsv NODES [first|last|all]     one line per game: id, FEN, moves; Vex plays every second move from the first
 */
public final class RetainedState {
    static Method toUci;
    static Field table;
    static Field generation;

    static void open() throws Exception {
        toUci = Class.forName("coeusyk.game.chess.uci.UciApplication").getDeclaredMethod("moveToUci", Move.class);
        toUci.setAccessible(true);
        table = TranspositionTable.class.getDeclaredField("table");
        table.setAccessible(true);
        generation = TranspositionTable.class.getDeclaredField("currentGeneration");
        generation.setAccessible(true);
    }

    static String uci(Move m) throws Exception {
        return m == null ? "-" : (String) toUci.invoke(null, m);
    }

    static Board board(String fen, List<String> moves) throws Exception {
        Board board = new Board(fen);
        for (String wanted : moves) {
            Move found = null;
            for (Move m : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
                if (uci(m).equals(wanted)) found = m;
            }
            board.makeMove(found);
        }
        return board.snapshotForSearch().newBoard();
    }

    static TranspositionTable copy(TranspositionTable from) throws Exception {
        TranspositionTable to = new TranspositionTable(64);
        AtomicLongArray a = (AtomicLongArray) table.get(from);
        AtomicLongArray b = (AtomicLongArray) table.get(to);
        for (int i = 0; i < a.length(); i++) {
            long v = a.getPlain(i);
            if (v != 0L) b.setPlain(i, v);
        }
        generation.setByte(to, generation.getByte(from));
        return to;
    }

    /** The same table with every entry at depth 0: moves still order the search, no score is deep enough to cut or to test a singular move. */
    static TranspositionTable movesOnly(TranspositionTable from) throws Exception {
        TranspositionTable to = copy(from);
        AtomicLongArray b = (AtomicLongArray) table.get(to);
        for (int i = 0; i < b.length(); i += 2) {
            long check = b.getPlain(i), data = b.getPlain(i + 1), key = check ^ data;
            if (check == 0L && data == 0L) continue;
            long shallow = data & ~(0xFFL << 10);
            b.setPlain(i, key ^ shallow);
            b.setPlain(i + 1, shallow);
        }
        return to;
    }

    static QuietHistory copy(QuietHistory from) {
        QuietHistory to = new QuietHistory();
        for (int r = 0; r < QuietHistory.ROWS; r++) System.arraycopy(from.table()[r], 0, to.table()[r], 0, QuietHistory.SQUARES);
        return to;
    }

    /** One go of the UCI layer with Threads 1, MultiPV 1, Contempt 0 and the Classical evaluator. */
    static String search(Board board, TranspositionTable tt, QuietHistory history, long nodes, StringBuilder trail) throws Exception {
        return search(board, tt, history, nodes, trail, List.of());
    }

    static String search(Board board, TranspositionTable tt, QuietHistory history, long nodes, StringBuilder trail, List<Move> only) throws Exception {
        tt.incrementGeneration();
        SearchNodeBudget budget = SearchNodeBudget.unshared(nodes);
        Searcher s = new Searcher();
        s.setSharedTranspositionTable(tt);
        s.setQuietHistory(history);
        s.setPawnHashSizeMb(1);
        if (Boolean.getBoolean("kpk")) s.setEvaluatorStrategy(new KpkProbe());
        s.setContempt(0);
        s.setNodeBudget(budget);
        if (!only.isEmpty()) s.setSearchMoves(only);
        long[] last = new long[3];
        List<String> iterations = new ArrayList<>();
        SearchResult r = s.iterativeDeepening(board, 127, budget::isExhausted, budget::isExhausted, i -> {
            if (i.discarded()) return;  // the last printed line can be a cut-off iteration whose partial result was kept
            last[0] = i.depth();
            last[1] = i.scoreCp();
            last[2] = i.nodes();
            try {
                iterations.add("[" + i.depth() + ",\"" + uci(i.pv().isEmpty() ? null : i.pv().get(0)) + "\"," + i.scoreCp() + "," + i.completed() + "]");
            } catch (Exception e) {
                throw new IllegalStateException(e);
            }
        });
        trail.append(String.join(",", iterations));
        return "\"move\":\"" + uci(r.bestMove()) + "\",\"depth\":" + last[0] + ",\"score\":" + last[1] + ",\"nodes\":" + last[2];
    }

    static void print(String id, int ply, String state, String result, StringBuilder trail) {
        System.out.println("{\"id\":\"" + id + "\",\"ply\":" + ply + ",\"state\":\"" + state + "\"," + result + ",\"iterations\":[" + trail + "]}");
    }

    /** The last position of each line: the table's entries after each root move, more starting states, and every root move on its own. */
    static void detail(String file, long nodes) throws Exception {
        for (String line : Files.readAllLines(Path.of(file))) {
            String[] f = line.split("\t");
            List<String> moves = List.of(f[2].split(" "));
            TranspositionTable tt = new TranspositionTable(64);
            QuietHistory history = new QuietHistory();
            int last = moves.size() - 1;
            for (int ply = 0; ply < last; ply += 2) {
                Board b = board(f[1], moves.subList(0, ply));
                if (new MovesGenerator(b).getActiveMoves(b.getActiveColor()).size() > 1) search(b, tt, history, nodes, new StringBuilder());
            }
            List<String> before = moves.subList(0, last);
            StringBuilder trail = new StringBuilder();
            print(f[0], last, "kept, table moves only", search(board(f[1], before), movesOnly(tt), copy(history), nodes, trail), trail);
            trail = new StringBuilder();
            print(f[0], last, "kept, board without game history", search(new Board(board(f[1], before).toFen()).snapshotForSearch().newBoard(), copy(tt),
                    copy(history), nodes, trail), trail);
            for (long n : new long[] {500_000, 1_000_000, 1_500_000, 3_000_000, 4_000_000, 6_000_000, 8_000_000}) {
                trail = new StringBuilder();
                print(f[0], last, "kept at " + n, search(board(f[1], before), copy(tt), copy(history), n, trail), new StringBuilder());
                trail = new StringBuilder();
                print(f[0], last, "both_cleared at " + n, search(board(f[1], before), new TranspositionTable(64), new QuietHistory(), n, trail), new StringBuilder());
            }
            TranspositionTable after = copy(tt);
            search(board(f[1], before), after, copy(history), nodes, new StringBuilder());
            Board root = board(f[1], before);
            for (Move m : new MovesGenerator(root).getActiveMoves(root.getActiveColor())) {
                Board child = board(f[1], before);
                child.makeMove(m);
                trail = new StringBuilder();
                String alone = search(board(f[1], before), new TranspositionTable(64), new QuietHistory(), nodes, trail, List.of(m));
                System.out.println("{\"id\":\"" + f[0] + "\",\"root_move\":\"" + uci(m) + "\",\"entry_before\":" + entry(tt, child) + ",\"entry_after\":"
                        + entry(after, child) + "," + alone + "}");
            }
        }
    }

    static String entry(TranspositionTable tt, Board b) {
        TranspositionTable.Entry e = tt.probe(b.getZobristHash());
        return e == null ? "null" : "{\"score_for_root\":" + -e.score() + ",\"bound\":\"" + e.bound() + "\",\"depth\":" + e.depth() + "}";
    }

    public static void main(String[] args) throws Exception {
        open();
        long nodes = Long.parseLong(args[1]);
        if (args[2].equals("detail")) {
            detail(args[0], nodes);
            return;
        }
        if (args[2].equals("cold")) {  // one search from empty tables per line: kind, FEN, the one move that keeps the outcome
            for (String line : Files.readAllLines(Path.of(args[0]))) {
                String[] f = line.split("\t");
                StringBuilder trail = new StringBuilder();
                String result = search(board(f[1], List.of()), new TranspositionTable(64), new QuietHistory(), nodes, trail);
                System.out.println("{\"kind\":\"" + f[0] + "\",\"fen\":\"" + f[1] + "\",\"want\":\"" + f[2] + "\"," + result
                        + ",\"iterations\":[" + trail + "]}");
            }
            return;
        }
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            String[] f = line.split("\t");
            List<String> moves = List.of(f[2].split(" "));
            TranspositionTable tt = new TranspositionTable(64);
            QuietHistory history = new QuietHistory();
            for (int ply = 0; ply < moves.size(); ply += 2) {
                if (new MovesGenerator(board(f[1], moves.subList(0, ply))).getActiveMoves(
                        board(f[1], moves.subList(0, ply)).getActiveColor()).size() == 1) continue;  // UCI plays it without a search
                boolean wanted = args[2].equals("all") || ply + 2 >= moves.size();
                for (String state : wanted ? new String[] {"tt_cleared", "history_cleared", "both_cleared", "table_moves_only", "kept"} : new String[] {"kept"}) {
                    TranspositionTable t = state.equals("kept") ? tt : state.equals("history_cleared") ? copy(tt) : state.equals("table_moves_only") ? movesOnly(tt) : new TranspositionTable(64);
                    QuietHistory h = state.equals("kept") ? history : state.equals("tt_cleared") || state.equals("table_moves_only") ? copy(history) : new QuietHistory();
                    StringBuilder trail = new StringBuilder();
                    String result = search(board(f[1], moves.subList(0, ply)), t, h, nodes, trail);
                    System.out.println("{\"id\":\"" + f[0] + "\",\"ply\":" + ply + ",\"state\":\"" + state + "\",\"played\":\"" + moves.get(ply)
                            + "\"," + result + ",\"iterations\":[" + trail + "]}");
                }
            }
        }
    }
}
