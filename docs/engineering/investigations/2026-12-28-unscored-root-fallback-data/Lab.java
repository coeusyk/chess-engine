import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.QuietHistory;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.function.BooleanSupplier;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Deterministic checks D3 and D4 of the unscored root fallback. It uses only the public API of engine-core, so the same
 * class files run against the jar of the baseline and the jar of the change. A "poll" is one call of the hard stop.
 *
 * Lab sweep  NETWORK BENCH_FENS OUT SHARD NSHARDS
 * Lab answers NETWORK PGN OUT SHARD NSHARDS
 * Lab judge  NETWORK PGN ANSWERS OUT SHARD NSHARDS     (ANSWERS: the answers files of both builds, concatenated)
 */
public final class Lab {

    static NnueNetwork network;

    static final BooleanSupplier NEVER = () -> false;

    static Searcher searcher(String evaluator, TranspositionTable table, QuietHistory history) {
        Searcher s = new Searcher();
        s.setSharedTranspositionTable(table);
        s.setQuietHistory(history);
        if (evaluator.equals("nnue")) s.setEvaluatorStrategy(new NnueEvaluator(network));
        return s;
    }

    /** Stops from poll {@code stopAt} on. Notes the root loop's polls and the first root move from the board. */
    static final class Poll implements BooleanSupplier {
        static final StackWalker WALKER = StackWalker.getInstance();
        final long stopAt;
        final Board board;
        final long rootKey;
        final boolean trace;
        long polls;
        long childKey;
        boolean childSeen;
        final List<Long> rootPolls = new ArrayList<>();

        Poll(long stopAt) {
            this.stopAt = stopAt;
            this.board = null;
            this.rootKey = 0;
            this.trace = false;
        }

        Poll(Board board) {
            this.stopAt = Long.MAX_VALUE;
            this.board = board;
            this.rootKey = board.getZobristHash();
            this.trace = true;
        }

        @Override
        public boolean getAsBoolean() {
            polls++;
            if (trace) {
                if (!childSeen && board.getZobristHash() != rootKey) {
                    childSeen = true;
                    childKey = board.getZobristHash();
                }
                if (WALKER.walk(f -> f.skip(1).findFirst().map(StackWalker.StackFrame::getMethodName).orElse(""))
                        .equals("searchRoot")) {
                    rootPolls.add(polls);
                }
            }
            return polls >= stopAt;
        }
    }

    // ---------------------------------------------------------------- positions

    static String square(int s) {
        return "" + (char) ('a' + s % 8) + (8 - s / 8);
    }

    static String uci(Move m) {
        if (m == null) return "0000";
        String r = m.reaction == null || !m.reaction.startsWith("promote-") ? "" : m.reaction.substring(8);
        return square(m.startSquare) + square(m.targetSquare) + r;
    }

    static List<Move> legal(Board b) {
        ArrayList<Move> l = new ArrayList<>(64);
        new MovesGenerator(b, l);
        return l;
    }

    static Move byName(Board b, String name) {
        for (Move m : legal(b)) if (uci(m).equals(name)) return m;
        throw new IllegalStateException(name + " not legal in " + b.toFen());
    }

    /** A game position: the starting FEN and the moves played from it. */
    record Pos(String id, String fen, List<String> moves) {
        Board board(int n) {
            Board b = new Board(fen);
            for (int i = 0; i < n; i++) b.makeMove(byName(b, moves.get(i)));
            Board s = b.snapshotForSearch().newBoard();
            s.setSearchMode(true);
            return s;
        }

        Board board() {
            return board(moves.size());
        }
    }

    private static final Pattern SAN = Pattern.compile("([NBRQK])?([a-h])?([1-8])?x?([a-h][1-8])(=([NBRQ]))?");

    static Move san(Board b, String san) {
        String s = san.replaceAll("[+#!?]", "");
        if (s.startsWith("O-O")) {
            boolean longCastle = s.startsWith("O-O-O");
            for (Move m : legal(b)) {
                if (Piece.type(b.getPiece(m.startSquare)) == Piece.King
                        && m.targetSquare - m.startSquare == (longCastle ? -2 : 2)) return m;
            }
            return null;
        }
        Matcher mt = SAN.matcher(s);
        if (!mt.matches()) return null;
        int type = mt.group(1) == null ? Piece.Pawn : switch (mt.group(1)) {
            case "N" -> Piece.Knight;
            case "B" -> Piece.Bishop;
            case "R" -> Piece.Rook;
            case "Q" -> Piece.Queen;
            default -> Piece.King;
        };
        Move found = null;
        for (Move m : legal(b)) {
            if (Piece.type(b.getPiece(m.startSquare)) != type || !square(m.targetSquare).equals(mt.group(4))) continue;
            if (mt.group(2) != null && square(m.startSquare).charAt(0) != mt.group(2).charAt(0)) continue;
            if (mt.group(3) != null && square(m.startSquare).charAt(1) != mt.group(3).charAt(0)) continue;
            if (mt.group(6) != null) {
                if (m.reaction == null || !m.reaction.equals("promote-" + mt.group(6).toLowerCase())) continue;
            } else if (m.reaction != null && m.reaction.startsWith("promote-")) {
                continue;
            }
            if (found != null) throw new IllegalStateException("ambiguous " + san);
            found = m;
        }
        return found;
    }

    /** D4: positions after 200, 250 and 310 half moves of every game, two legal moves or more, once per FEN. */
    static List<Pos> heldOut(Path pgn) throws Exception {
        int[] marks = {200, 250, 310};
        List<Pos> out = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        int games = 0, failed = 0, duplicates = 0, forced = 0;
        for (String game : Files.readString(pgn).split("(?=\\[Event )")) {
            if (game.isBlank()) continue;
            games++;
            Matcher fm = Pattern.compile("\\[FEN \"([^\"]+)\"\\]").matcher(game);
            String fen = fm.find() ? fm.group(1) : "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
            String body = game.replaceAll("(?m)^\\[.*$", "").replaceAll("\\{[^}]*}", " ");
            List<String> sans = new ArrayList<>();
            for (String t : body.split("\\s+")) {
                t = t.replaceAll("^\\d+\\.+", "");
                if (t.isEmpty() || t.equals("1-0") || t.equals("0-1") || t.equals("1/2-1/2") || t.equals("*")) continue;
                sans.add(t);
            }
            if (sans.size() <= marks[0]) continue;
            Board b = new Board(fen);
            List<String> names = new ArrayList<>();
            int next = 0;
            for (int i = 0; i < sans.size() && next < marks.length; i++) {
                if (i == marks[next]) {
                    if (legal(b).size() < 2) forced++;
                    else if (!seen.add(b.toFen())) duplicates++;
                    else out.add(new Pos("g" + games + "-ply" + i, fen, new ArrayList<>(names)));
                    next++;
                    if (next >= marks.length) break;
                }
                Move m = san(b, sans.get(i));
                if (m == null) {
                    failed++;
                    break;
                }
                names.add(uci(m));
                b.makeMove(m);
            }
        }
        System.err.println("games " + games + ", SAN failures " + failed + ", duplicates " + duplicates
                + ", one legal move " + forced + ", positions " + out.size());
        return out;
    }

    // ---------------------------------------------------------------- D3

    record State(TranspositionTable table, QuietHistory history, Board board) {
    }

    static State state(Pos p, boolean warm, String evaluator, int mb, long polls) {
        TranspositionTable table = new TranspositionTable(mb);
        QuietHistory history = new QuietHistory();
        if (warm) {
            table.incrementGeneration();
            searcher(evaluator, table, history)
                    .iterativeDeepening(p.board(p.moves().size() - 2), 64, NEVER, new Poll(polls), null);
        }
        table.incrementGeneration();
        return new State(table, history, p.board());
    }

    static SearchResult run(State st, String evaluator, List<Move> searchMoves, int startDepth, int maxDepth, Poll poll) {
        Searcher s = searcher(evaluator, st.table, st.history);
        s.setSearchMoves(searchMoves);
        return s.iterativeDeepening(st.board, maxDepth, startDepth, NEVER, poll, null);
    }

    /** The bench positions cold, their two-ply successors warm, a checkmate and a stalemate. */
    static List<Object[]> sweepStates(Path bench) throws Exception {
        List<Object[]> states = new ArrayList<>();
        List<String> fens = new ArrayList<>();
        for (String line : Files.readAllLines(bench)) {
            if (!line.isBlank() && !line.startsWith("#")) fens.add(line.split("\t")[0].strip());
        }
        int n = 0;
        for (String fen : fens) {
            n++;
            states.add(new Object[] {new Pos("bench" + n, fen, List.of()), false});
            Board b = new Board(fen);
            b.setSearchMode(true);
            SearchResult r = new Searcher().searchDepth(b, 4);
            if (r.principalVariation().size() >= 2) {
                List<String> two = List.of(uci(r.principalVariation().get(0)), uci(r.principalVariation().get(1)));
                Pos child = new Pos("bench" + n + "+2", fen, two);
                if (!legal(child.board()).isEmpty()) states.add(new Object[] {child, true});
            }
        }
        states.add(new Object[] {new Pos("checkmate", "7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", List.of()), false});
        states.add(new Object[] {new Pos("stalemate", "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", List.of()), false});
        return states;
    }

    static void sweep(Path bench, PrintWriter out, int shard, int shards) throws Exception {
        List<Object[]> states = sweepStates(bench);
        for (int i = shard; i < states.size(); i += shards) {
            Pos p = (Pos) states.get(i)[0];
            boolean warm = (Boolean) states.get(i)[1];
            for (String evaluator : new String[] {"classical", "nnue"}) {
                List<Move> all = legal(p.board());
                List<List<Move>> restrictions = new ArrayList<>();
                restrictions.add(List.of());
                List<Move> everySecond = new ArrayList<>();
                for (int j = 1; j < all.size(); j += 2) everySecond.add(all.get(j));
                if (!everySecond.isEmpty()) restrictions.add(everySecond);
                for (List<Move> searchMoves : restrictions) {
                    for (int startDepth : new int[] {1, 5}) {
                        sweepOne(p, warm, evaluator, searchMoves, startDepth, out);
                    }
                }
            }
            out.flush();
        }
    }

    static void sweepOne(Pos p, boolean warm, String evaluator, List<Move> searchMoves, int startDepth, PrintWriter out) {
        int maxDepth = startDepth == 1 ? 3 : startDepth;
        State st = state(p, warm, evaluator, 1, 2000);
        Poll full = new Poll(st.board);
        run(st, evaluator, searchMoves, startDepth, maxDepth, full);
        String first = "0000";
        List<String> legalNames = new ArrayList<>();
        for (Move m : legal(st.board)) {
            legalNames.add(uci(m));
            st.board.makeMove(m);
            if (full.childSeen && st.board.getZobristHash() == full.childKey) first = uci(m);
            st.board.unmakeMove();
        }
        TreeSet<Long> cuts = new TreeSet<>(List.of(1L, 2L));
        for (long r : full.rootPolls) {
            if (r > 1) cuts.add(r - 1);
            cuts.add(r);
            cuts.add(r + 1);
        }
        if (!full.rootPolls.isEmpty()) {
            long p1 = full.rootPolls.get(0);
            long p2 = full.rootPolls.size() > 1 ? full.rootPolls.get(1) : full.polls + 1;
            cuts.add((p1 + p2) / 2);
        }
        long secondRootPoll = full.rootPolls.size() > 1 && (searchMoves.isEmpty() ? legalNames.size() : searchMoves.size()) > 1
                ? full.rootPolls.get(1) : Long.MAX_VALUE;
        List<String> allowed = searchMoves.isEmpty() ? legalNames : searchMoves.stream().map(Lab::uci).toList();
        String key = p.id() + "\t" + (warm ? "warm" : "cold") + "\t" + evaluator + "\t"
                + (searchMoves.isEmpty() ? "all" : "restricted") + "\t" + startDepth;
        for (long cut : cuts) {
            State s = state(p, warm, evaluator, 1, 2000);
            SearchResult r = run(s, evaluator, searchMoves, startDepth, maxDepth, new Poll(cut));
            String answer = uci(r.bestMove());
            boolean ok = answer.equals("0000") ? legalNames.isEmpty() : allowed.contains(answer);
            out.println(key + "\t" + cut + "\t" + answer + "\t" + r.depthReached() + "\t" + r.scoreCp() + "\t"
                    + (r.depthReached() >= startDepth || cut >= secondRootPoll ? "scored" : "unscored") + "\t" + first
                    + "\t" + (ok ? "legal" : "ILLEGAL") + "\t" + (legalNames.isEmpty() ? "0000" : legalNames.get(0)));
        }
    }

    // ---------------------------------------------------------------- D4

    static void answers(Path pgn, PrintWriter out, int shard, int shards) throws Exception {
        List<Pos> positions = heldOut(pgn);
        for (int i = shard; i < positions.size(); i += shards) {
            Pos p = positions.get(i);
            for (String evaluator : new String[] {"classical", "nnue"}) {
                for (long polls : new long[] {2000, 50000}) {
                    State st = state(p, true, evaluator, 16, polls);
                    long data = st.table.probeData(st.board.getZobristHash());
                    boolean tableMove = data != TranspositionTable.MISS
                            && TranspositionTable.bestMoveOf(data) != Move.NONE;
                    SearchResult r = run(st, evaluator, List.of(), 1, 64, new Poll(1));
                    if (r.depthReached() != 0) throw new IllegalStateException("scored " + p.id());
                    out.println(p.id() + "\t" + evaluator + "\t" + polls + "\t" + uci(r.bestMove()) + "\t"
                            + (tableMove ? "table-move" : "no-table-move"));
                }
            }
            out.flush();
        }
    }

    static int judged(Pos p, String evaluator, List<Move> searchMoves) {
        Board board = p.board();
        TranspositionTable table = new TranspositionTable(16);
        table.incrementGeneration();
        Searcher s = searcher(evaluator, table, new QuietHistory());
        s.setSearchMoves(searchMoves);
        SearchResult r = s.iterativeDeepening(board, 9);
        return r.scoreCp();
    }

    static void judge(Path pgn, Path answers, PrintWriter out, int shard, int shards) throws Exception {
        List<Pos> positions = heldOut(pgn);
        Map<String, Set<String>> wanted = new LinkedHashMap<>();
        for (String line : Files.readAllLines(answers)) {
            String[] f = line.split("\t");
            wanted.computeIfAbsent(f[0] + "\t" + f[1], k -> new TreeSet<>()).add(f[3]);
        }
        for (int i = shard; i < positions.size(); i += shards) {
            Pos p = positions.get(i);
            for (String evaluator : new String[] {"classical", "nnue"}) {
                StringBuilder sb = new StringBuilder(p.id() + "\t" + evaluator + "\t" + judged(p, evaluator, List.of()));
                for (String name : wanted.get(p.id() + "\t" + evaluator)) {
                    sb.append('\t').append(name).append(':')
                            .append(judged(p, evaluator, List.of(byName(p.board(), name))));
                }
                out.println(sb);
            }
            out.flush();
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        network = NnueNetwork.load(Path.of(args[1]));
        boolean judge = mode.equals("judge");
        int o = judge ? 4 : 3;
        try (PrintWriter out = new PrintWriter(args[o])) {
            int shard = Integer.parseInt(args[o + 1]), shards = Integer.parseInt(args[o + 2]);
            switch (mode) {
                case "sweep" -> sweep(Path.of(args[2]), out, shard, shards);
                case "answers" -> answers(Path.of(args[2]), out, shard, shards);
                case "judge" -> judge(Path.of(args[2]), Path.of(args[3]), out, shard, shards);
                default -> throw new IllegalArgumentException(mode);
            }
        }
    }
}
