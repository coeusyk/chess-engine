package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.notation.SanConverter;
import java.io.BufferedWriter;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BooleanSupplier;

/** The three modes of SPEC.md for one Vex build. */
public final class LabHarness {
    private static NnueNetwork net;
    private static String evalName;
    private static double scale;
    private static int hash;
    private static String engine;

    private LabHarness() {
    }

    public static void main(String[] a) throws Exception {
        System.setProperty("vex.nodeAccounting", "true");
        Map<String, String> o = new HashMap<>();
        for (int i = 1; i < a.length; i += 2) o.put(a[i].substring(2), a[i + 1]);
        engine = o.getOrDefault("engine", "vex");
        evalName = o.getOrDefault("eval", "classical");
        scale = Double.parseDouble(o.getOrDefault("eval-scale", "1"));
        hash = Integer.parseInt(o.getOrDefault("hash", "64"));
        if (o.containsKey("net")) net = NnueNetwork.load(Path.of(o.get("net")));
        if (evalName.equals("sfnet")) {
            System.load(Path.of(o.get("sfnet-lib")).toAbsolutePath().toString());
            if (LabSfNet.init("") != 0) throw new IllegalStateException("sfnet init");
        }
        List<String> jobs = Files.readAllLines(Path.of(o.get("jobs"))).stream().filter(l -> !l.isBlank()).toList();
        try (PrintWriter out = new PrintWriter(new BufferedWriter(new java.io.FileWriter(o.get("out"))))) {
            for (String line : jobs) {
                String[] f = line.split("\t");
                switch (a[0]) {
                    case "growth" -> growth(f[0], f[1], Integer.parseInt(o.get("max-depth")),
                            Long.parseLong(o.getOrDefault("max-moves", "9000000000000")), out);
                    case "budget" -> {
                        for (String b : o.get("budgets").split(",")) budget(f[0], f[1], Long.parseLong(b), out);
                    }
                    case "static" -> {
                        Board board = new Board(f[1]);
                        EvaluatorStrategy e = evaluator();
                        e.reset(board);
                        out.println("{\"id\":\"" + f[0] + "\",\"eval\":\"" + evalName + "\",\"value\":" + e.evaluate(board)
                                + ",\"in_check\":" + board.isActiveColorInCheck() + "}");
                    }
                    default -> throw new IllegalArgumentException(a[0]);
                }
                out.flush();
            }
        }
    }

    private static void growth(String id, String fen, int maxDepth, long maxMoves, PrintWriter out) throws Exception {
        Searcher s = searcher();
        long t0 = System.nanoTime();
        Searcher.IterationListener listener = info -> {
            if (!info.completed()) return;
            out.println(row(id, "growth", 0, info.depth(), info.scoreCp(), info.pv().get(0), System.nanoTime() - t0, s));
        };
        s.iterativeDeepening(new Board(fen), maxDepth, () -> s.labMoves() >= maxMoves,
                () -> s.labMoves() >= 3 * maxMoves, listener);
        check(s);
    }

    private static void budget(String id, String fen, long budget, PrintWriter out) throws Exception {
        Searcher s = searcher();
        BooleanSupplier hard = () -> s.labMoves() >= budget;
        try { // develop answers a cut by the clock with a move that had just failed high; v0.9.0 has no such field
            field("clockExpired").set(s, hard);
        } catch (NoSuchFieldException e) {
            // nothing to set
        }
        long t0 = System.nanoTime();
        SearchResult r = s.iterativeDeepening(new Board(fen), Searcher.MAX_PLY - 1, () -> false, hard, null);
        out.println(row(id, "budget", budget, r.depthReached(), r.scoreCp(), r.bestMove(), System.nanoTime() - t0, s));
        check(s);
    }

    private static void check(Searcher s) {
        long parts = s.labMoves();
        if (!s.labJson().startsWith("\"moves\":" + parts + ",")) throw new IllegalStateException("moves do not add up");
    }

    private static String row(String id, String mode, long budget, int depth, int score, Move move, long ns, Searcher s) {
        return "{\"id\":\"" + id + "\",\"engine\":\"" + engine + "\",\"eval\":\"" + evalName + "\",\"mode\":\"" + mode
                + "\"" + (budget > 0 ? ",\"budget\":" + budget : "") + ",\"depth\":" + depth + ",\"score\":" + score
                + ",\"mate\":" + (Math.abs(score) >= Searcher.MATE_SCORE - Searcher.MAX_PLY) + ",\"move\":\""
                + (move == null ? "none" : SanConverter.toUci(move)) + "\",\"ns\":" + ns + "," + s.labJson() + "}";
    }

    private static Field field(String name) throws NoSuchFieldException {
        Field f = Searcher.class.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    private static Searcher searcher() throws Exception {
        Lab.reset();
        Searcher s = new Searcher();
        s.setTranspositionTableSizeMb(hash);
        s.setEvaluatorStrategy(evaluator());
        // What the search derives from the evaluator's type must be as with a network for every network evaluator.
        if (!evalName.equals("classical")) field("razoringForEvaluator").set(s, false);
        return s;
    }

    private static EvaluatorStrategy evaluator() {
        EvaluatorStrategy e = switch (evalName) {
            case "classical" -> new ClassicalEvaluator();
            case "emp1" -> new NnueEvaluator(net);
            case "sfnet" -> new SfNet();
            default -> throw new IllegalArgumentException(evalName);
        };
        return scale == 1 || e instanceof SfNet ? e : new Scaled(e);
    }

    /** Stockfish's network, evaluated from scratch at every call. The clamp keeps it clear of tablebase scores. */
    private static final class SfNet implements EvaluatorStrategy {
        private final long[] p = new long[12];

        @Override
        public int evaluate(Board b) {
            // Vex: a8 = 0, rank by rank down. Stockfish: a1 = 0. Reversing the bytes turns one into the other.
            p[0] = Long.reverseBytes(b.getWhitePawns());
            p[1] = Long.reverseBytes(b.getWhiteKnights());
            p[2] = Long.reverseBytes(b.getWhiteBishops());
            p[3] = Long.reverseBytes(b.getWhiteRooks());
            p[4] = Long.reverseBytes(b.getWhiteQueens());
            p[5] = Long.reverseBytes(b.getWhiteKing());
            p[6] = Long.reverseBytes(b.getBlackPawns());
            p[7] = Long.reverseBytes(b.getBlackKnights());
            p[8] = Long.reverseBytes(b.getBlackBishops());
            p[9] = Long.reverseBytes(b.getBlackRooks());
            p[10] = Long.reverseBytes(b.getBlackQueens());
            p[11] = Long.reverseBytes(b.getBlackKing());
            int v = LabSfNet.eval(p, Piece.isWhite(b.getActiveColor()) ? 1 : 0, b.getHalfmoveClock());
            return (int) Math.max(-15_000, Math.min(15_000, Math.round(v * scale)));
        }
    }

    private record Scaled(EvaluatorStrategy inner) implements EvaluatorStrategy {
        @Override
        public int evaluate(Board b) {
            return (int) Math.round(inner.evaluate(b) * scale);
        }

        @Override
        public void reset(Board b) {
            inner.reset(b);
        }

        @Override
        public void onMake(Board b, int move, int captured) {
            inner.onMake(b, move, captured);
        }

        @Override
        public void onUnmake() {
            inner.onUnmake();
        }

        @Override
        public void onMakeNull() {
            inner.onMakeNull();
        }

        @Override
        public void onUnmakeNull() {
            inner.onUnmakeNull();
        }
    }
}
