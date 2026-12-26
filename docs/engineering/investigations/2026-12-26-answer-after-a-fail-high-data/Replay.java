import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.notation.SanConverter;
import coeusyk.game.chess.core.search.IterationInfo;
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
 * Cuts the production search at a node budget with the settings of the study's harness (fail-high-answer/src/Trace2),
 * against whichever build is on the class path. Args: input.tsv network threads out.tsv
 * Input "evaluator TAB id TAB budget TAB fen". Output "evaluator TAB id TAB budget TAB move TAB score TAB bound TAB
 * depthReached TAB report TAB nodes": bound is 1 when the last answer line is marked a lower bound (0 on develop, which
 * has no such mark), report is "ok" or what is wrong with that line (another first move than the answer, or an illegal
 * move in it).
 */
public final class Replay {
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
                out.flush();
            }
        } catch (Exception failed) {
            failed.printStackTrace();
            System.exit(1); // the pool's threads would otherwise keep a failed run alive
        }
        pool.shutdown();
    }

    private static String one(String[] f, NnueNetwork net) throws Exception {
        Searcher s = new Searcher();
        s.setContempt(0);
        s.setTranspositionTableSizeMb(16);
        s.setPawnHashSizeMb(1);
        if (f[0].equals("nnue")) {
            s.setEvaluatorStrategy(new NnueEvaluator(net));
        }
        s.setNodeBudget(SearchNodeBudget.unshared(Long.parseLong(f[2])));
        List<IterationInfo> answers = new ArrayList<>();
        SearchResult r = s.iterativeDeepening(new Board(f[3]), 100, () -> false, () -> false, info -> {
            if (!info.discarded()) {
                answers.add(info);
            }
        });
        String move = r.bestMove() == null ? "-" : SanConverter.toUci(r.bestMove());
        String bound = "0";
        String report = "ok";
        if (!answers.isEmpty()) {
            IterationInfo last = answers.get(answers.size() - 1);
            try {
                bound = (boolean) IterationInfo.class.getMethod("lowerBound").invoke(last) ? "1" : "0";
            } catch (NoSuchMethodException develop) {
                bound = "0";
            }
            report = check(f[3], move, last.pv());
        }
        return String.join("\t", f[0], f[1], f[2], move, String.valueOf(r.scoreCp()), bound,
                String.valueOf(r.depthReached()), report, String.valueOf(r.nodesVisited()));
    }

    private static String check(String fen, String move, List<Move> pv) {
        if (pv.isEmpty() || !SanConverter.toUci(pv.get(0)).equals(move)) {
            return "line-does-not-start-with-the-answer";
        }
        Board board = new Board(fen);
        for (Move step : pv) {
            String uci = SanConverter.toUci(step);
            Move legal = null;
            for (Move m : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
                if (SanConverter.toUci(m).equals(uci)) {
                    legal = m;
                    break;
                }
            }
            if (legal == null) {
                return "illegal-move-in-line";
            }
            board.makeMove(legal);
        }
        return "ok";
    }
}
