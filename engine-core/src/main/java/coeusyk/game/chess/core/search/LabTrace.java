package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.notation.SanConverter;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;

/**
 * Lab only, never merged. Runs positions at a node limit, one fresh searcher per position and variant, and follows a
 * known solution line through the search. A variant is a comma free list of switches joined by '+', each of which
 * turns one rule off at the nodes of that line only.
 *
 * <p>Input rows: id TAB fen TAB kind TAB solution moves (UCI, space separated, or -) TAB line (UCI moves or -).
 * Arguments: rows classical|net.nnue budget variants(comma separated) index count out.jsonl
 */
public final class LabTrace {

    public static void main(String[] args) throws Exception {
        List<String> rows = Files.readAllLines(Path.of(args[0]));
        NnueNetwork network = args[1].equals("classical") ? null : NnueNetwork.load(Path.of(args[1]));
        // "dN" is a fixed depth N without a node limit (the price), a number is a node limit.
        boolean fixedDepth = args[2].startsWith("d");
        int maxDepth = fixedDepth ? Integer.parseInt(args[2].substring(1)) : 100;
        long budget = fixedDepth ? Long.MAX_VALUE : Long.parseLong(args[2]);
        String[] variants = args[3].split(",");
        int index = Integer.parseInt(args[4]);
        int count = Integer.parseInt(args[5]);
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(args[6])))) {
            for (int r = index; r < rows.size(); r += count) {
                String[] f = rows.get(r).split("\t");
                for (String variant : variants) {
                    out.println(run(f, network, budget, maxDepth, variant));
                    out.flush();
                }
            }
        }
    }

    private static String run(String[] f, NnueNetwork network, long budget, int maxDepth, String variant) {
        Board board = new Board(f[1]);
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(64);
        searcher.setPawnHashSizeMb(1);
        if (network != null) {
            searcher.setEvaluatorStrategy(new NnueEvaluator(network, false));
        }
        SearchNodeBudget nodes = SearchNodeBudget.unshared(budget);
        searcher.setNodeBudget(nodes);
        // Class wide variants act on the whole tree and are not traced.
        searcher.labRfp = List.of("base", "rfpoff", "orfp", "krfp").indexOf(variant);
        boolean classWide = searcher.labRfp > 0;
        searcher.labRfp = Math.max(0, searcher.labRfp);
        LabProbe probe = null;
        if (!f[4].equals("-") && !classWide) {
            probe = new LabProbe(f[1], f[4].split(" "));
            for (String s : variant.split("\\+")) {
                probe.set(s);
            }
            probe.record = variant.equals("base");
            searcher.lab = probe;
        }
        boolean mate = f[2].equals("mate");
        StringBuilder iterations = new StringBuilder();
        SearchResult result = searcher.iterativeDeepening(board, maxDepth, nodes::isExhausted, nodes::isExhausted, info -> {
            if (info.completed()) {
                if (iterations.length() > 0) iterations.append(',');
                iterations.append('[').append(info.depth()).append(',').append(info.scoreCp()).append(",\"")
                        .append(info.pv().isEmpty() ? "-" : SanConverter.toUci(info.pv().get(0))).append("\",")
                        .append(nodes.nodesConsumed()).append(",\"");
                for (int i = 0; i < info.pv().size(); i++) {
                    if (i > 0) iterations.append(' ');
                    iterations.append(SanConverter.toUci(info.pv().get(i)));
                }
                iterations.append("\"]");
            }
        });
        String best = result.bestMove() == null ? "-" : SanConverter.toUci(result.bestMove());
        return "{\"id\":\"" + f[0] + "\",\"fen\":\"" + f[1] + "\",\"kind\":\"" + f[2] + "\",\"bm\":\"" + f[3]
                + "\",\"line\":\"" + f[4] + "\",\"variant\":\"" + variant + "\",\"mate\":" + mate + ",\"best\":\""
                + best + "\",\"score\":" + result.scoreCp() + ",\"entries\":" + nodes.nodesConsumed()
                + ",\"iters\":[" + iterations + "]"
                + (probe != null && probe.record ? ",\"trace\":" + probe.json() : "") + "}";
    }

    /** UCI move to the packed move of the generator, or an exception when it is not legal. */
    static int parse(Board board, String uci) {
        int[] moves = new int[256];
        int n = MovesGenerator.generate(board, moves);
        for (int i = 0; i < n; i++) {
            int m = moves[i];
            if (SanConverter.toUci(new Move(Move.from(m), Move.to(m), Move.reactionOf(m))).equals(uci)) {
                return m;
            }
        }
        throw new IllegalArgumentException("illegal line move " + uci);
    }
}

/** Follows one line. Position k is the one after k line moves. It only reads the search unless a switch is set. */
final class LabProbe {
    static final int HORIZON = 1, TT = 2, RFP = 3, RAZOR = 4, NULL = 5, LMP = 6, FUT = 7, LOSING = 8, OTHER_CUT = 9,
            SEARCHED = 10;

    boolean noLmr, noPrune, noNull, noRfp, noRazor, noTt, orderFirst, record;

    private final long[] hash;
    private final int[] line;
    private int iteration = -1;

    // Per position of the current iteration: the deepest remaining depth of a visit and how that visit ended, and the
    // deepest visit that searched the line move.
    private final int[] depth, outcome, score, alpha, beta, searchedDepth, reduction, moveIndex, searchedScore;
    private final StringBuilder json = new StringBuilder("[");

    LabProbe(String fen, String[] uci) {
        int n = Math.min(uci.length, 24);
        hash = new long[n];
        line = new int[n];
        Board board = new Board(fen);
        for (int k = 0; k < n; k++) {
            hash[k] = board.getZobristHash();
            line[k] = LabTrace.parse(board, uci[k]);
            board.makeMove(line[k]);
        }
        depth = new int[n];
        outcome = new int[n];
        score = new int[n];
        alpha = new int[n];
        beta = new int[n];
        searchedDepth = new int[n];
        reduction = new int[n];
        moveIndex = new int[n];
        searchedScore = new int[n];
        clear();
    }

    void set(String name) {
        switch (name) {
            case "base" -> { }
            case "lmr" -> noLmr = true;
            case "prune" -> noPrune = true;
            case "null" -> noNull = true;
            case "rfp" -> noRfp = true;
            case "razor" -> noRazor = true;
            case "tt" -> noTt = true;
            case "order" -> orderFirst = true;
            default -> throw new IllegalArgumentException("unknown switch " + name);
        }
    }

    private void clear() {
        Arrays.fill(depth, -1);
        Arrays.fill(outcome, 0);
        Arrays.fill(searchedDepth, -1);
        Arrays.fill(reduction, 0);
        Arrays.fill(moveIndex, -1);
    }

    int indexOf(long zobrist) {
        for (int k = 0; k < hash.length; k++) {
            if (hash[k] == zobrist) return k;
        }
        return -1;
    }

    int move(int k) {
        return line[k];
    }

    void iteration(int d) {
        if (d != iteration) {
            flush();
            iteration = d;
        }
    }

    void note(int k, int d, int how, int value, int a, int b) {
        if (d >= depth[k]) {
            depth[k] = d;
            outcome[k] = how;
            score[k] = value;
            alpha[k] = a;
            beta[k] = b;
        }
    }

    void searched(int k, int d, int red, int index, int value, int a, int b) {
        if (d >= searchedDepth[k]) {
            searchedDepth[k] = d;
            reduction[k] = red;
            moveIndex[k] = index;
            searchedScore[k] = value;
        }
        note(k, d, SEARCHED, value, a, b);
    }

    void toFront(int[] moves, int[] scores, int count, int move) {
        for (int i = 1; i < count; i++) {
            if (moves[i] == move) {
                int s = scores[i];
                System.arraycopy(moves, 0, moves, 1, i);
                System.arraycopy(scores, 0, scores, 1, i);
                moves[0] = move;
                scores[0] = s;
                return;
            }
        }
    }

    /** Row per position: depth, outcome, score, alpha, beta, searchedDepth, reduction, moveIndex, searchedScore. */
    private void flush() {
        if (iteration < 0 || !record) {
            clear();
            return;
        }
        if (json.length() > 1) json.append(',');
        json.append('[').append(iteration).append(",[");
        for (int k = 0; k < hash.length; k++) {
            if (k > 0) json.append(',');
            json.append('[').append(depth[k]).append(',').append(outcome[k]).append(',').append(score[k]).append(',')
                    .append(alpha[k]).append(',').append(beta[k]).append(',').append(searchedDepth[k]).append(',')
                    .append(reduction[k]).append(',').append(moveIndex[k]).append(',').append(searchedScore[k])
                    .append(']');
        }
        json.append("]]");
        clear();
    }

    String json() {
        flush();
        iteration = -1;
        return json + "]";
    }
}
