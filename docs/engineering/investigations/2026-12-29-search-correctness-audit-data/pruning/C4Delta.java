package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.models.Board;

/** c4: quiescence with and without delta pruning on a window placed between the two. args: fen... */
public final class C4Delta {
    public static void main(String[] args) throws Exception {
        ClassicalEvaluator ev = new ClassicalEvaluator();
        for (String fen : args) {
            Board b = new Board(fen);
            int stand = ev.evaluate(b);
            Searcher off = new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA));
            Searcher on = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
            int full = off.quiescenceForTesting(new Board(fen), -100_000, 100_000, 0);
            for (int alpha : new int[] {stand + 1101, stand + 1150}) {
                int a = on.quiescenceForTesting(new Board(fen), alpha, alpha + 1, 0);
                int o = off.quiescenceForTesting(new Board(fen), alpha, alpha + 1, 0);
                System.out.println(fen + " standPat=" + stand + " fullQ(delta off)=" + full + " window=(" + alpha + "," + (alpha + 1)
                        + ") delta_on=" + a + " delta_off=" + o);
            }
        }
    }
}
