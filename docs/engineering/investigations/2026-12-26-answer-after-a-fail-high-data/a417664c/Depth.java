import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.notation.SanConverter;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.nio.file.Files;
import java.nio.file.Path;

/** input.tsv network: tag, evaluator, fen, depth. A completed search to that depth. */
public final class Depth {
    public static void main(String[] args) throws Exception {
        NnueNetwork net = NnueNetwork.load(Path.of(args[1]));
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            String[] f = line.split("\t");
            Searcher s = new Searcher();
            s.setContempt(0);
            s.setTranspositionTableSizeMb(16);
            s.setPawnHashSizeMb(1);
            if (f[1].equals("nnue")) {
                s.setEvaluatorStrategy(new NnueEvaluator(net));
            }
            SearchResult r = s.searchDepth(new Board(f[2]), Integer.parseInt(f[3]));
            System.out.println(f[0] + " depth " + f[3] + " " + SanConverter.toUci(r.bestMove()) + " " + r.scoreCp());
        }
    }
}
