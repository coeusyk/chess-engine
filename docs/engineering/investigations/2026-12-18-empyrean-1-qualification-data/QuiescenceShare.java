import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Main-search and quiescence nodes of a node-limited NNUE search, counted by the engine itself. Run with
 * -Dvex.nodeAccounting=true, or the quiescence counter stays at zero. One fresh Searcher per position.
 *
 * Usage: java -Dvex.nodeAccounting=true --add-modules jdk.incubator.vector -cp ENGINE.jar QuiescenceShare.java
 *        NETWORK.nnue NODES FENS.txt   (FENS.txt: one "id<TAB>fen" per line)
 */
public class QuiescenceShare {
    public static void main(String[] args) throws Exception {
        if (!Boolean.getBoolean("vex.nodeAccounting")) throw new IllegalStateException("set -Dvex.nodeAccounting=true");
        NnueNetwork network = NnueNetwork.load(Path.of(args[0]));
        long nodes = Long.parseLong(args[1]);
        for (String line : Files.readAllLines(Path.of(args[2]))) {
            if (line.isBlank()) continue;
            String[] f = line.split("\t");
            Searcher searcher = new Searcher();
            searcher.setEvaluatorStrategy(new NnueEvaluator(network));
            long start = System.nanoTime();
            SearchResult r = searcher.searchNodes(new Board(f[1]), nodes);
            long main = r.nodesVisited(), q = r.quiescenceNodes();
            System.out.printf("%s depth %d score %d main %d quiescence %d ratio %.1f seconds %.1f%n", f[0], r.depthReached(),
                    r.scoreCp(), main, q, main == 0 ? 0.0 : (double) q / main, (System.nanoTime() - start) / 1e9);
        }
    }
}
