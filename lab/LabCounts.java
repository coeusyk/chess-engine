import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

/** The five depth-8 node counts of NodeCountRegressionTest, printed instead of asserted. */
public class LabCounts {
    public static void main(String[] args) {
        String[] fens = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39",
            "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
        };
        StringBuilder out = new StringBuilder("COUNTS");
        for (String fen : fens) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            Board board = new Board(fen);
            board.setSearchMode(true);
            SearchResult r = searcher.searchDepth(board, 8);
            out.append(' ').append(r.nodesVisited()).append('/').append(r.bestMove().startSquare).append('-')
                    .append(r.bestMove().targetSquare).append('/').append(r.scoreCp());
        }
        System.out.println(out);
    }
}
