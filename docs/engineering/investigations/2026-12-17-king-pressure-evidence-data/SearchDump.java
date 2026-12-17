import coeusyk.game.chess.core.models.*;
import coeusyk.game.chess.core.search.*;
import java.nio.file.*;
import java.util.*;

/** Fresh fixed-depth search of every stride-th FEN. Writes index, white score at each finished depth asked for, nodes.
 *  Arguments: fens out stride limit depth[,depth...]. Pruning switches come from -Dvex.off. */
public class SearchDump {
    public static void main(String[] a) throws Exception {
        for (int i = 5; i < a.length; i++) {
            String[] kv = a[i].split("=");
            coeusyk.game.chess.core.eval.EvalParams.class.getField(kv[0]).setInt(null, Integer.parseInt(kv[1]));
        }
        List<String> fens =Files.readAllLines(Path.of(a[0]));
        int stride = Integer.parseInt(a[2]), limit = Integer.parseInt(a[3]);
        int[] depths = Arrays.stream(a[4].split(",")).mapToInt(Integer::parseInt).toArray();
        StringBuilder out = new StringBuilder();
        TranspositionTable tt = new TranspositionTable(16);
        int done = 0;
        for (int i = 0; i < fens.size() && done < limit; i += stride, done++) {
            String fen = fens.get(i);
            int sign = fen.split(" ")[1].equals("w") ? 1 : -1;
            out.append(i);
            for (int d : depths) {
                tt.clear();
                Searcher s = new Searcher();
                s.setSharedTranspositionTable(tt);
                SearchResult r = s.searchDepth(new Board(fen), d);
                out.append('\t').append(sign * r.scoreCp()).append('\t').append(r.nodesVisited() + r.quiescenceNodes());
            }
            out.append('\n');
        }
        Files.writeString(Path.of(a[1]), out);
    }
}
