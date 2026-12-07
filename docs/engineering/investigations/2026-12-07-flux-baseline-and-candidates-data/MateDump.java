import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Every position of the mate suite as TacticalSuiteTest searches it (one Searcher for all, depth 8), printing what the
 * test only prints for misses. Usage: MateDump mate_2_3_50.epd out.tsv
 * Output (TSV): position from-to score nodes qnodes
 */
public class MateDump {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0])).stream().map(String::strip)
                .filter(s -> !s.isEmpty() && !s.startsWith("#")).toList();
        Searcher searcher = new Searcher(true);
        StringBuilder out = new StringBuilder("position\tmove\tscore\tnodes\tqnodes\n");
        for (int i = 0; i < lines.size(); i++) {
            String[] t = lines.get(i).split("\\s+");
            Board board = new Board(String.join(" ", t[0], t[1], t[2], t[3], "0", "1"));
            SearchResult r = searcher.iterativeDeepening(board, 8, () -> false, () -> false, null);
            Move m = r.bestMove();
            out.append(i + 1).append('\t').append(m.startSquare).append('-').append(m.targetSquare).append('\t')
                    .append(r.scoreCp()).append('\t').append(r.nodesVisited()).append('\t').append(r.quiescenceNodes())
                    .append('\n');
        }
        Files.writeString(Path.of(args[1]), out.toString());
    }
}
