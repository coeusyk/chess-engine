import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import java.lang.reflect.Method;
import java.util.function.BooleanSupplier;

/** Calls the private alphaBeta and quiescence on a stalemated node. */
public class NodeProbe {
    public static void main(String[] args) throws Exception {
        Method ab = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class, int.class,
                BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        ab.setAccessible(true);
        for (String fen : args) {
            Board b = new Board(fen);
            for (int depth = 1; depth <= 8; depth++) {
                for (int[] w : new int[][] {{-1, 0}, {0, 1}, {99, 100}, {-101, -100}, {-30000, 30000}}) {
                    Searcher s = new Searcher();
                    Board bb = new Board(fen);
                    bb.setSearchMode(true);
                    Object r = ab.invoke(s, bb, depth, 3, w[0], w[1], (BooleanSupplier) () -> false, false, 0, 0, false);
                    System.out.println("stalemate=" + bb.isStalemate() + " depth=" + depth + " window=(" + w[0] + "," + w[1] + ") -> " + r);
                }
            }
        }
    }
}
