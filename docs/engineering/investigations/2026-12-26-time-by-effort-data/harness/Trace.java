import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.notation.SanConverter;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Measurement harness for the time by effort study. Needs the temporary trace fields in Searcher (trace.patch).
 * Args: input.tsv evaluator(classical|nnue) network|- callsBudget threads out.tsv
 * Input lines: id TAB fen [TAB uciMove]. With a move, the child position after it is searched (static loss).
 * Output lines: id TAB finalMove TAB finalScore TAB depth records TAB root move records (";" separated).
 */
public final class Trace {
    public static void main(String[] args) throws Exception {
        List<String> in = Files.readAllLines(Path.of(args[0]));
        boolean nnue = args[1].equals("nnue");
        NnueNetwork net = nnue ? NnueNetwork.load(Path.of(args[2])) : null;
        long budget = Long.parseLong(args[3]);
        var pool = Executors.newFixedThreadPool(Integer.parseInt(args[4]));
        List<Future<String>> jobs = new ArrayList<>();
        for (String line : in) {
            jobs.add(pool.submit(() -> one(line.split("\t"), net, budget)));
        }
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(args[5])))) {
            for (Future<String> job : jobs) {
                out.println(job.get());
                out.flush();
            }
        }
        pool.shutdown();
    }

    private static String one(String[] f, NnueNetwork net, long budget) {
        Board board = new Board(f[1]);
        if (f.length > 2) {
            for (Move m : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
                if (SanConverter.toUci(m).equals(f[2])) {
                    board.makeMove(m);
                    break;
                }
            }
        }
        Searcher s = new Searcher();
        s.setContempt(0);
        s.setTranspositionTableSizeMb(16);
        s.setPawnHashSizeMb(1);
        if (net != null) {
            s.setEvaluatorStrategy(new NnueEvaluator(net));
        }
        boolean trace = f.length == 2;
        if (trace) {
            s.traceMoves = new ArrayList<>();
            s.traceDepths = new ArrayList<>();
        }
        SearchNodeBudget b = SearchNodeBudget.unshared(budget);
        s.setNodeBudget(b);
        SearchResult r = s.iterativeDeepening(board, 100, () -> false);
        return f[0] + (f.length > 2 ? ":" + f[2] : "") + "\t"
                + (r.bestMove() == null ? "-" : SanConverter.toUci(r.bestMove())) + "\t" + r.scoreCp() + "\t"
                + (trace ? String.join(";", s.traceDepths) + "\t" + String.join(";", s.traceMoves)
                        : r.depthReached() + "\t" + b.nodesConsumed());
    }
}
