package coeusyk.game.chess.core.search;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.eval.Evaluator;
public class V4 {
    public static void main(String[] a) {
        String fen = a[0];
        V1.useSee = true;
        System.out.println("standPat=" + new Evaluator().evaluate(new Board(fen)) + " refFull=" + V1.ref(new Board(fen), -100000, 100000, 0)
            + " prod(-307,-306)=" + new Searcher().quiescenceForTesting(new Board(fen), -307, -306, 0));
        String k = "r3k3/8/8/8/8/8/PPPP4/4K3 w - - 0 1";
        int sp = new Evaluator().evaluate(new Board(k));
        System.out.println("control test position: standPat=" + sp + " narrow(alpha=sp+1101)=" + new Searcher().quiescenceForTesting(new Board(k), sp + 1101, 10000, 0));
    }
}
