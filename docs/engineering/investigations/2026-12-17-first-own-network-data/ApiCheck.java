import coeusyk.game.chess.core.models.*;
import coeusyk.game.chess.core.search.*;
import java.nio.file.*;
import java.util.*;

/** Mover-relative score that the search itself returns at a node limit, for every stride-th FEN. Arguments: fens nodes stride. */
public class ApiCheck {
    public static void main(String[] a) throws Exception {
        List<String> fens = Files.readAllLines(Path.of(a[0]));
        for (int i = 0; i < fens.size(); i += Integer.parseInt(a[2])) {
            TranspositionTable tt = new TranspositionTable(16);
            Searcher s = new Searcher();
            s.setSharedTranspositionTable(tt);
            System.out.println(i + "\t" + s.searchNodes(new Board(fens.get(i)), Long.parseLong(a[1])).scoreCp());
        }
    }
}
