import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import java.nio.file.Files;
import java.nio.file.Path;

// Counts hard-stop polls over the bench corpus at depth 13: the same search as searchDepth, with a counting supplier.
public class PollCount {
    public static void main(String[] args) throws Exception {
        long[] polls = {0};
        long nodes = 0;
        long qnodes = 0;
        for (String fen : Files.readAllLines(Path.of("corpus.txt"))) {
            if (fen.isBlank()) continue;
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            searcher.setContempt(0);
            Board board = new Board(fen.trim());
            board.setSearchMode(true);
            var result = searcher.iterativeDeepening(board, 13, () -> { polls[0]++; return false; });
            nodes += result.nodesVisited();
            qnodes += result.quiescenceNodes();
        }
        System.out.println("polls=" + polls[0] + " nodes=" + nodes + " qnodes=" + qnodes);
    }
}
