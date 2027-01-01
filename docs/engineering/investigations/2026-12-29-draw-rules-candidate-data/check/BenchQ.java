import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.lang.reflect.Field;
import java.nio.file.Path;

/** Quiescence nodes, move and score of every bench position, which --bench does not print. Argument: depth. */
public class BenchQ {
    public static void main(String[] args) throws Exception {
        Field field = Class.forName("coeusyk.game.chess.uci.BenchRunner").getDeclaredField("BENCH_FENS");
        field.setAccessible(true);
        String[] fens = (String[]) field.get(null);
        NnueNetwork net = NnueNetwork.load(Path.of("networks", "empyrean-1", "empyrean-1.nnue"));
        for (String evaluator : new String[]{"classical", "nnue"}) {
            for (int i = 0; i < fens.length; i++) {
                Searcher searcher = new Searcher();
                searcher.setTranspositionTableSizeMb(16);
                searcher.setEvaluatorStrategy(evaluator.equals("nnue") ? new NnueEvaluator(net) : new ClassicalEvaluator());
                Board board = new Board(fens[i]);
                board.setSearchMode(true);
                SearchResult r = searcher.searchDepth(board, Integer.parseInt(args[0]));
                System.out.println(evaluator + " " + (i + 1) + " nodes=" + r.nodesVisited() + " qnodes=" + r.quiescenceNodes()
                        + " score=" + r.scoreCp() + " move=" + r.bestMove().startSquare + "-" + r.bestMove().targetSquare
                        + " " + fens[i]);
            }
        }
    }
}
