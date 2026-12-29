package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.models.Board;

/** c4: null window quiescence around a queen trade, delta pruning on and off. args: fen... */
public final class C4Trade {
    public static void main(String[] args) throws Exception {
        ClassicalEvaluator ev = new ClassicalEvaluator();
        for (String fen : args) {
            Board b = new Board(fen);
            int s = ev.evaluate(b);
            Searcher off = new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA));
            Searcher on = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
            int full = off.quiescenceForTesting(new Board(fen), -100_000, 100_000, 0);
            int a = on.quiescenceForTesting(new Board(fen), s, s + 1, 0);
            int o = off.quiescenceForTesting(new Board(fen), s, s + 1, 0);
            int aFull = on.quiescenceForTesting(new Board(fen), -100_000, 100_000, 0);
            System.out.println(fen + "\n  standPat=" + s + " fullWindow delta_off=" + full + " delta_on=" + aFull
                    + " nullWindow(" + s + "," + (s + 1) + ") delta_on=" + a + " delta_off=" + o);
        }
    }
}
