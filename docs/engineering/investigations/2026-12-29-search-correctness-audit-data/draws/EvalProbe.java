import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import java.lang.reflect.Method;
import java.util.function.BooleanSupplier;

/** Static evaluation and quiescence value of positions, through the Searcher. */
public class EvalProbe {
    public static void main(String[] args) throws Exception {
        Method q = Searcher.class.getDeclaredMethod("quiescence", Board.class, int.class, int.class, int.class, int.class, BooleanSupplier.class);
        q.setAccessible(true);
        Method ev = Searcher.class.getDeclaredMethod("evaluate", Board.class);
        ev.setAccessible(true);
        for (String fen : args) {
            Board b = new Board(fen);
            b.setSearchMode(true);
            Searcher s = new Searcher();
            System.out.println(fen + " insufficient=" + b.isInsufficientMaterial() + " eval=" + ev.invoke(s, b)
                    + " q=" + q.invoke(s, b, -30000, 30000, 3, 0, (BooleanSupplier) () -> false));
        }
    }
}
