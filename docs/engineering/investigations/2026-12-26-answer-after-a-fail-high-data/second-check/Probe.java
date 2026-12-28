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
import java.util.stream.Collectors;

/**
 * Probes on the public search API of the jar on the class path. Args: mode input network out [calls]
 *
 * <p>grade: "id TAB fen TAB move TAB evaluator", each move alone (searchmoves) from an empty table with {@code calls}.
 * Out: id, move, score, depth, calls used.
 *
 * <p>state: "id TAB fen TAB budget TAB followFen TAB unused TAB evaluator". One Searcher searches fen cut at
 * budget, then followFen to a completed depth 9: what the first search left behind decides the second. Out: id, both
 * answers. (A first run cut the second search at 100,000 calls; the rule then acted in it too: state-budget-*.tsv.)
 */
public final class Probe {
    static NnueNetwork net;

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        net = NnueNetwork.load(Path.of(args[2]));
        long calls = args.length > 4 ? Long.parseLong(args[4]) : 0;
        var pool = Executors.newFixedThreadPool(4);
        List<Future<String>> jobs = new ArrayList<>();
        for (String line : Files.readAllLines(Path.of(args[1]))) {
            String[] f = line.split("\t");
            jobs.add(pool.submit(() -> mode.equals("grade") ? grade(f, calls) : state(f)));
        }
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(args[3])))) {
            for (Future<String> job : jobs) {
                out.println(job.get());
            }
        }
        pool.shutdown();
    }

    static Searcher searcher(String evaluator) {
        Searcher s = new Searcher();
        s.setContempt(0);
        s.setTranspositionTableSizeMb(16);
        s.setPawnHashSizeMb(1);
        if (evaluator.equals("nnue")) {
            s.setEvaluatorStrategy(new NnueEvaluator(net));
        }
        return s;
    }

    static SearchResult search(Searcher s, String fen, long budget) {
        s.setNodeBudget(SearchNodeBudget.unshared(budget));
        return s.iterativeDeepening(new Board(fen), 100, () -> false);
    }

    static String text(SearchResult r) {
        return SanConverter.toUci(r.bestMove()) + "\t" + r.scoreCp() + "\t" + r.depthReached() + "\t" + r.nodesVisited()
                + "\t" + r.principalVariation().stream().map(SanConverter::toUci).collect(Collectors.joining(" "));
    }

    static String grade(String[] f, long calls) {
        Searcher s = searcher(f[3]);
        for (Move m : new MovesGenerator(new Board(f[1])).getActiveMoves(new Board(f[1]).getActiveColor())) {
            if (SanConverter.toUci(m).equals(f[2])) {
                s.setSearchMoves(List.of(m));
                SearchResult r = search(s, f[1], calls);
                return f[0] + "\t" + f[2] + "\t" + r.scoreCp() + "\t" + r.depthReached() + "\t" + calls;
            }
        }
        throw new IllegalStateException(f[0] + ": no legal move " + f[2]);
    }

    static String state(String[] f) {
        Searcher s = searcher(f[5]);
        SearchResult first = search(s, f[1], Long.parseLong(f[2]));
        // A completed fixed depth never reaches the rule, so a difference here can only come from state left behind.
        s.setNodeBudget(null);
        SearchResult second = s.iterativeDeepening(new Board(f[3]), 9, () -> false);
        return f[0] + "\t" + f[2] + "\t" + text(first) + "\t|\t" + text(second);
    }
}
