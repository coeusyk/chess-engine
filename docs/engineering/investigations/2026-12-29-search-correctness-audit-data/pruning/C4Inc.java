package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** c4: every evaluate() call of a real search is compared with a fresh evaluator on a board rebuilt from FEN. */
public final class C4Inc {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        NnueNetwork net = args[1].equals("nnue")
                ? NnueNetwork.load(Path.of("@WORK@/wt/c4/networks/empyrean-1/empyrean-1.nnue")) : null;
        int depth = Integer.parseInt(args[2]);
        long[] c = new long[2];
        long t0 = System.nanoTime();
        int positions = 0;
        EvaluatorStrategy fresh = net == null ? new ClassicalEvaluator() : new NnueEvaluator(net);
        for (int i = 0; i < lines.size(); i += 4) {
            if (System.nanoTime() - t0 > 45_000_000_000L) break;
            String fen = lines.get(i).split("\t")[1];
            EvaluatorStrategy inner = net == null ? new ClassicalEvaluator() : new NnueEvaluator(net);
            Searcher s = new Searcher();
            s.setEvaluatorStrategy(new EvaluatorStrategy() {
                @Override public int evaluate(Board b) {
                    int v = inner.evaluate(b);
                    Board copy = new Board(b.toFen());
                    fresh.reset(copy);
                    int w = fresh.evaluate(copy);
                    c[0]++;
                    if (v != w && c[1]++ < 3) System.out.println("MISMATCH " + v + " fresh " + w + " " + b.toFen());
                    return v;
                }
                @Override public void reset(Board b) { inner.reset(b); }
                @Override public void onMake(Board b, int m, int cap) { inner.onMake(b, m, cap); }
                @Override public void onUnmake() { inner.onUnmake(); }
                @Override public void onMakeNull() { inner.onMakeNull(); }
                @Override public void onUnmakeNull() { inner.onUnmakeNull(); }
            });
            s.searchDepth(new Board(fen), depth);
            positions++;
        }
        System.out.println("eval=" + args[1] + " depth=" + depth + " positions=" + positions + " evaluations=" + c[0] + " mismatches=" + c[1]);
    }
}
