import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Slice B3, verification: for every sampled reverse futility cut, a search of the cut's position without reverse futility
 * (run with -Dvex.off=rfp), to the cut's remaining depth, by the same evaluator. The engine API has no root window, so
 * this is a full-window iterative deepening to that depth (the plan's fallback to the window beta - 1, beta). The cut is
 * false when the score is below the cut's beta. Run with -Ddiag.sample.p=1e-9 so that the search counts any reverse
 * futility cut it makes: the count must be zero.
 *
 * Usage: java --add-modules jdk.incubator.vector -Dvex.off=rfp -Ddiag.sample.p=1e-9 -cp DIAG.jar B3Verify.java
 *        classical|NETWORK.nnue SAMPLES.tsv SHARD NSHARDS NODE_LIMIT OUT.tsv
 * SAMPLES.tsv: the samples file of B3Sample (evaluator, set, index, fen, depth, alpha, beta, static evaluation, margin, cut).
 * OUT.tsv: the sample line, then score, depth reached, nodes, complete (1 when the depth was reached inside the limit),
 * reverse futility cuts made (must be 0).
 */
public class B3Verify {
    public static void main(String[] args) throws Exception {
        boolean classical = "classical".equals(args[0]);
        NnueNetwork network = classical ? null : NnueNetwork.load(Path.of(args[0]));
        List<String> lines = Files.readAllLines(Path.of(args[1]));
        int shard = Integer.parseInt(args[2]), shards = Integer.parseInt(args[3]);
        long limit = Long.parseLong(args[4]);
        try (PrintWriter out = new PrintWriter(args[5])) {
            for (int i = 0; i < lines.size(); i++) {
                if (i % shards != shard || lines.get(i).isBlank()) continue;
                String[] f = lines.get(i).split("\t");
                int depth = Integer.parseInt(f[4]);
                Searcher s = new Searcher();
                s.setSharedTranspositionTable(new TranspositionTable(8));
                s.setPawnHashSizeMb(1);
                s.setContempt(0);
                if (network != null) s.setEvaluatorStrategy(new NnueEvaluator(network, false));
                SearchNodeBudget budget = SearchNodeBudget.unshared(limit);
                s.setNodeBudget(budget);
                Searcher.diagSampleReset(0);
                SearchResult r = s.iterativeDeepening(new Board(f[3]), depth, budget::isExhausted, budget::isExhausted, x -> { });
                boolean complete = r.depthReached() >= depth && !budget.isExhausted();
                out.println(lines.get(i) + "\t" + r.scoreCp() + "\t" + r.depthReached() + "\t" + budget.nodesConsumed() + "\t"
                        + (complete ? 1 : 0) + "\t" + Searcher.diagCuts());
            }
        }
    }
}
