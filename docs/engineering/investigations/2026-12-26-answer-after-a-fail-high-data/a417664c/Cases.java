import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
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

/** input.tsv network threads out.tsv. Develop with a root logger: what the rule should answer at each cut. */
public final class Cases {
    public static void main(String[] args) throws Exception {
        List<String> in = Files.readAllLines(Path.of(args[0]));
        NnueNetwork net = NnueNetwork.load(Path.of(args[1]));
        var pool = Executors.newFixedThreadPool(Integer.parseInt(args[2]));
        List<Future<String>> jobs = new ArrayList<>();
        for (String line : in) {
            jobs.add(pool.submit(() -> one(line.split("\t"), net)));
        }
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(args[3])))) {
            for (Future<String> job : jobs) {
                out.println(job.get());
            }
        }
        pool.shutdown();
    }

    private static String uci(Object move) {
        return move == null ? "-" : SanConverter.toUci((Move) move);
    }

    private static String one(String[] f, NnueNetwork net) {
        Searcher s = new Searcher();
        s.setContempt(0);
        s.setTranspositionTableSizeMb(16);
        s.setPawnHashSizeMb(1);
        if (f[0].equals("nnue")) {
            s.setEvaluatorStrategy(new NnueEvaluator(net));
        }
        s.setNodeBudget(SearchNodeBudget.unshared(Long.parseLong(f[2])));
        Object[] log = Searcher.CASELOG.get();
        java.util.Arrays.fill(log, null);
        SearchResult r = s.iterativeDeepening(new Board(f[3]), 100, () -> false, () -> false, null);
        return String.join("\t", f[0], f[1], f[2], uci(r.bestMove()), String.valueOf(r.scoreCp()),
                String.valueOf(r.depthReached()), String.valueOf(r.nodesVisited()), uci(log[0]), String.valueOf(log[1]),
                uci(log[2]), uci(log[3]), String.valueOf(log[4]), String.valueOf(log[6]), String.valueOf(r.aborted()),
                String.valueOf(log[7]));
    }
}
