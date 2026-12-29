package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.models.Board;

/** c4: quiescence of one position on a given window, delta pruning on and off. args: alpha beta fen */
public final class C4Win {
    public static void main(String[] args) throws Exception {
        int alpha = Integer.parseInt(args[0]), beta = Integer.parseInt(args[1]);
        String fen = args[2];
        Searcher off = new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA));
        Searcher on = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
        System.out.println(fen + " static=" + new ClassicalEvaluator().evaluate(new Board(fen)) + " window=(" + alpha + "," + beta + ") delta_on="
                + on.quiescenceForTesting(new Board(fen), alpha, beta, 0) + " delta_off=" + off.quiescenceForTesting(new Board(fen), alpha, beta, 0)
                + " full_window_delta_on=" + on.quiescenceForTesting(new Board(fen), -100000, 100000, 0));
    }
}
