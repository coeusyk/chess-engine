package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;

/** c4: fixed depth search, production and delta off. args: maxDepth fen... */
public final class C4Off {
    public static void main(String[] args) throws Exception {
        for (int i = 1; i < args.length; i++) {
            System.out.println(args[i]);
            for (int d = 1; d <= Integer.parseInt(args[0]); d++) {
                SearchResult a = C4Scan.mk(false).searchDepth(new Board(args[i]), d);
                SearchResult o = C4Scan.mk(true).searchDepth(new Board(args[i]), d);
                System.out.println("  d=" + d + " production " + C4Mirror.uci(a.bestMove(), false) + " " + a.scoreCp() + " ["
                        + C4Mirror.line(a.principalVariation(), false) + "]   q_delta off " + C4Mirror.uci(o.bestMove(), false) + " "
                        + o.scoreCp() + " [" + C4Mirror.line(o.principalVariation(), false) + "]");
            }
        }
    }
}
