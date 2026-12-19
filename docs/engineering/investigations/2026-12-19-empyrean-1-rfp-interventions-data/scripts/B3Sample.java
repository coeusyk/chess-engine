import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Slice B3, sampling: a node-limited single-thread search of every position of a shard, set up as MateProbe sets it up
 * (a fresh Searcher and table per position, contempt 0, pawn hash 1 MB, the node budget as the only stop). The
 * instrumented build records each reverse futility cut with probability -Ddiag.sample.p, from a generator seeded
 * 20261219 and keyed on the position (the set and the index), so a sample depends only on the position and the search. Recording
 * changes no search decision (checked by comparing the per-position results of a run with p = 0 and one with p > 0).
 *
 * Usage: java --add-modules jdk.incubator.vector -Ddiag.sample.p=P -cp DIAG.jar B3Sample.java
 *        classical|NETWORK.nnue NODES POSITIONS.tsv SHARD NSHARDS SAMPLES_OUT RESULTS_OUT
 * POSITIONS.tsv: set, index, fen (tab separated, with a header line). A position belongs to shard (line number mod NSHARDS).
 * SAMPLES_OUT: evaluator, set, index, fen, depth, alpha, beta, static evaluation, margin, cut number.
 * RESULTS_OUT: set, index, best move, score, depth reached, nodes, samples kept, reverse futility cuts seen (counted
 * only while p is above zero).
 */
public class B3Sample {
    public static void main(String[] args) throws Exception {
        boolean classical = "classical".equals(args[0]);
        NnueNetwork network = classical ? null : NnueNetwork.load(Path.of(args[0]));
        String evaluator = classical ? "classical" : "network";
        long nodes = Long.parseLong(args[1]);
        List<String> lines = Files.readAllLines(Path.of(args[2]));
        int shard = Integer.parseInt(args[3]), shards = Integer.parseInt(args[4]);
        try (PrintWriter samples = new PrintWriter(args[5]); PrintWriter results = new PrintWriter(args[6])) {
            for (int line = 1; line < lines.size(); line++) {
                if (line % shards != shard || lines.get(line).isBlank()) continue;
                String[] f = lines.get(line).split("\t");
                Searcher s = new Searcher();
                s.setSharedTranspositionTable(new TranspositionTable(16));
                s.setPawnHashSizeMb(1);
                s.setContempt(0);
                if (network != null) s.setEvaluatorStrategy(new NnueEvaluator(network, false));
                SearchNodeBudget budget = SearchNodeBudget.unshared(nodes);
                s.setNodeBudget(budget);
                Searcher.diagSampleReset(("par".equals(f[0]) ? 100_000L : 0L) + Long.parseLong(f[1]));
                SearchResult r = s.iterativeDeepening(new Board(f[2]), 127, budget::isExhausted, budget::isExhausted, i -> { });
                for (String rec : Searcher.SAMPLES) {
                    samples.println(evaluator + "\t" + f[0] + "\t" + f[1] + "\t" + rec);
                }
                results.println(f[0] + "\t" + f[1] + "\t" + (r.bestMove() == null ? "-" : uci(r.bestMove())) + "\t" + r.scoreCp()
                        + "\t" + r.depthReached() + "\t" + budget.nodesConsumed() + "\t" + Searcher.SAMPLES.size()
                        + "\t" + Searcher.diagCuts());
            }
        }
    }

    /** As UciApplication.moveToUci. Square 0 is a8. */
    static String uci(Move m) {
        String s = sq(m.startSquare) + sq(m.targetSquare);
        return m.reaction != null && m.reaction.startsWith("promote-") ? s + m.reaction.charAt(8) : s;
    }

    static String sq(int square) {
        return "" + (char) ('a' + square % 8) + (8 - square / 8);
    }
}
