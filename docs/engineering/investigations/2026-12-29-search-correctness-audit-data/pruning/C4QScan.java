package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * c4: for every position and every queen capture that can be recaptured, quiesce the child on a null window just below
 * the root static eval (the question "does this queen capture really win something?"). args: tsv classical|nnue
 */
public final class C4QScan {
    static int offq(Searcher s, EvaluatorStrategy e, String fen, int alpha) {
        Board b = new Board(fen);
        e.reset(b);
        return s.quiescenceForTesting(b, alpha, alpha + 1, 0);
    }

    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        NnueNetwork net = args[1].equals("nnue")
                ? NnueNetwork.load(Path.of("@WORK@/wt/c4/networks/empyrean-1/empyrean-1.nnue")) : null;
        long t0 = System.nanoTime();
        int tested = 0, falseLow = 0, positions = 0;
        long sumGap = 0;
        for (String line : lines) {
            if (System.nanoTime() - t0 > 30_000_000_000L) break;
            Board root = new Board(line.split("\t")[1]);
            positions++;
            Searcher off = new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA));
            Searcher on = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
            EvaluatorStrategy evOff = net == null ? new ClassicalEvaluator() : new NnueEvaluator(net);
            EvaluatorStrategy evOn = net == null ? new ClassicalEvaluator() : new NnueEvaluator(net);
            off.setEvaluatorStrategy(evOff);
            on.setEvaluatorStrategy(evOn);
            int[] ms = new int[256];
            int n = coeusyk.game.chess.core.movegen.MovesGenerator.generate(root, ms);
            for (int i = 0; i < n; i++) {
                Board child = new Board(line.split("\t")[1]);
                long theirQueens = child.getActiveColor() == coeusyk.game.chess.core.models.Piece.White ? child.getBlackQueens() : child.getWhiteQueens();
                if ((theirQueens & (1L << coeusyk.game.chess.core.models.Move.to(ms[i]))) == 0) continue;
                child.makeMove(ms[i]);
                Board c2 = new Board(child.toFen());
                Board c1 = new Board(child.toFen());
                evOn.reset(c1);
                int full = on.quiescenceForTesting(c1, -100_000, 100_000, 0);
                evOn.reset(c2);
                // window just below the true value of the node: it must fail high
                if (Math.abs(full) > 5000) continue;
                int alpha = full - 100;
                int a = on.quiescenceForTesting(c2, alpha, alpha + 1, 0);
                tested++;
                if (a <= alpha) {
                    falseLow++;
                    sumGap += full - a;
                    if (falseLow <= 3) System.out.println("  e.g. child " + child.toFen() + " window (" + alpha + "," + (alpha + 1)
                            + ") returns " + a + " full window " + full + " delta_off " + offq(off, evOff, child.toFen(), alpha));
                }
            }
        }
        System.out.println("eval=" + args[1] + " positions=" + positions + " queenCaptureChildren=" + tested + " falseFailLow=" + falseLow
                + " meanShortfall=" + (falseLow == 0 ? 0 : sumGap / falseLow));
    }
}
