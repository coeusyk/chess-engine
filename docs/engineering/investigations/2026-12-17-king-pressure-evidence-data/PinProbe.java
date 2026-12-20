import coeusyk.game.chess.core.models.*;
import coeusyk.game.chess.core.search.*;
import java.nio.file.*;
import java.util.regex.*;

/** Move, score and nodes of the five NodeCountRegressionTest positions at depths 8, 10, 12 and 14. Argument: that test's source. */
public class PinProbe {
    public static void main(String[] a) throws Exception {
        String src = Files.readString(Path.of(a[0]));
        Matcher m = Pattern.compile("\"([^\"]+/[^\"]+ [wb] [^\"]+)\"").matcher(src.substring(src.indexOf("FENS"), src.indexOf("EXPECTED_NODES")));
        while (m.find()) for (int d : new int[]{8, 10, 12, 14}) {
            Searcher s = new Searcher(); s.setTranspositionTableSizeMb(16);
            Board b = new Board(m.group(1)); b.setSearchMode(true);
            SearchResult r = s.searchDepth(b, d); Move v = r.bestMove();
            System.out.printf("PIN %s d%d %c%d%c%d %d nodes %d%n", m.group(1), d, 'a' + v.startSquare % 8, 8 - v.startSquare / 8, 'a' + v.targetSquare % 8, 8 - v.targetSquare / 8, r.scoreCp(), r.nodesVisited());
        }
    }
}
