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
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.BooleanSupplier;

/**
 * Replay.java of the record's data folder, with an injected clock and two variants. Args:
 * input.tsv network threads out.tsv clock|noclock plain|multipv|searchmoves
 * Output: evaluator id budget move score bound depth report nodes pvLength line.
 * "clock" sets Searcher.clockExpired to true, so that the node budget stands in for the clock (no field on develop).
 */
public final class Replay591 {
    public static void main(String[] args) throws Exception {
        List<String> in = Files.readAllLines(Path.of(args[0]));
        NnueNetwork net = NnueNetwork.load(Path.of(args[1]));
        boolean clock = args[4].equals("clock");
        String variant = args[5];
        var pool = Executors.newFixedThreadPool(Integer.parseInt(args[2]));
        List<Future<String>> jobs = new ArrayList<>();
        for (String line : in) {
            jobs.add(pool.submit(() -> one(line.split("\t"), net, clock, variant)));
        }
        try (PrintWriter out = new PrintWriter(Files.newBufferedWriter(Path.of(args[3])))) {
            for (Future<String> job : jobs) {
                out.println(job.get());
            }
        } catch (Exception failed) {
            failed.printStackTrace();
            System.exit(1);
        }
        pool.shutdown();
    }

    private static List<Move> legal(Board board) {
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor());
    }

    private static String one(String[] f, NnueNetwork net, boolean clock, String variant) throws Exception {
        Searcher s = new Searcher();
        s.setContempt(0);
        s.setTranspositionTableSizeMb(16);
        s.setPawnHashSizeMb(1);
        if (f[0].equals("nnue")) {
            s.setEvaluatorStrategy(new NnueEvaluator(net));
        }
        if (clock) {
            try {
                Field field = Searcher.class.getDeclaredField("clockExpired");
                field.setAccessible(true);
                field.set(s, (BooleanSupplier) () -> true);
            } catch (NoSuchFieldException develop) {
                // develop has no rule and no clock field
            }
        }
        List<String> allowed = new ArrayList<>();
        if (variant.equals("multipv")) {
            s.setMultiPV(3);
        } else if (variant.equals("searchmoves")) {
            List<Move> moves = legal(new Board(f[3]));
            List<Move> half = new ArrayList<>();
            for (int i = 0; i < moves.size(); i += 2) {
                half.add(moves.get(i));
                allowed.add(SanConverter.toUci(moves.get(i)));
            }
            s.setSearchMoves(half);
        }
        s.setNodeBudget(SearchNodeBudget.unshared(Long.parseLong(f[2])));
        List<IterationInfo> answers = new ArrayList<>();
        boolean[] laterLineMarked = {false};
        SearchResult r = s.iterativeDeepening(new Board(f[3]), 100, () -> false, () -> false, info -> {
            if (info.multipv() > 1) {
                laterLineMarked[0] |= bound(info);
            } else if (!info.discarded()) {
                answers.add(info);
            }
        });
        String move = r.bestMove() == null ? "-" : SanConverter.toUci(r.bestMove());
        String marked = "0";
        String report = "ok";
        int pvLength = 0;
        String pv = "-";
        if (!answers.isEmpty()) {
            IterationInfo last = answers.get(answers.size() - 1);
            marked = bound(last) ? "1" : "0";
            pvLength = last.pv().size();
            pv = String.join(" ", last.pv().stream().map(SanConverter::toUci).toList());
            report = check(f[3], move, last.pv());
        }
        if (laterLineMarked[0]) {
            report = "later-line-marked";
        } else if (variant.equals("searchmoves") && !allowed.contains(move)) {
            report = "answer-outside-searchmoves";
        }
        return String.join("\t", f[0], f[1], f[2], move, String.valueOf(r.scoreCp()), marked,
                String.valueOf(r.depthReached()), report, String.valueOf(r.nodesVisited()), String.valueOf(pvLength), pv);
    }

    private static boolean bound(IterationInfo info) {
        try {
            return (boolean) IterationInfo.class.getMethod("lowerBound").invoke(info);
        } catch (NoSuchMethodException develop) {
            return false;
        } catch (ReflectiveOperationException broken) {
            throw new IllegalStateException(broken);
        }
    }

    private static String check(String fen, String move, List<Move> pv) {
        if (pv.isEmpty() || !SanConverter.toUci(pv.get(0)).equals(move)) {
            return "line-does-not-start-with-the-answer";
        }
        Board board = new Board(fen);
        for (Move step : pv) {
            String uci = SanConverter.toUci(step);
            Move found = null;
            for (Move m : legal(board)) {
                if (SanConverter.toUci(m).equals(uci)) {
                    found = m;
                    break;
                }
            }
            if (found == null) {
                return "illegal-move-in-line";
            }
            board.makeMove(found);
        }
        return "ok";
    }
}
