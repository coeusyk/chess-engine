import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import java.lang.reflect.Method;
import java.util.function.BooleanSupplier;

/** Calls the private quiescence on a stalemated node. */
public class QProbe {
    public static void main(String[] args) throws Exception {
        Method q = Searcher.class.getDeclaredMethod("quiescence", Board.class, int.class, int.class, int.class, int.class, BooleanSupplier.class);
        q.setAccessible(true);
        for (String fen : args) {
            for (int[] w : new int[][] {{-30000, 30000}, {-101, -100}, {-501, -500}, {0, 1}}) {
                Board b = new Board(fen);
                b.setSearchMode(true);
                Object r = q.invoke(new Searcher(), b, w[0], w[1], 3, 0, (BooleanSupplier) () -> false);
                System.out.println(fen + " pieces=" + Long.bitCount(b.getAllOccupancy()) + " stalemate=" + b.isStalemate() + " window=(" + w[0] + "," + w[1] + ") -> " + r);
            }
        }
    }
}
