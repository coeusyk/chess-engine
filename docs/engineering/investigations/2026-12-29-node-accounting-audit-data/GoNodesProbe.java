import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.NodeAccounting;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

/** Fixed node budget (the SearchNodeBudget of 'go nodes N') with the engine's node accounting. -Dvex.nodeAccounting=true */
public class GoNodesProbe {
    public static void main(String[] args) {
        String[] fens = {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"};
        for (String fen : fens) {
            for (long limit : new long[] {1_000, 100_000}) {
                Searcher s = new Searcher();
                s.setTranspositionTableSizeMb(16);
                Board b = new Board(fen);
                b.setSearchMode(true);
                SearchResult r = s.searchNodes(b, limit);
                NodeAccounting a = s.nodeAccounting(r);
                System.out.printf("limit=%d reportedNodes=%d qnodes=%d abEntries=%d abEntries+qnodes=%d movesMade=%d depth=%d%n",
                        limit, a.nodesVisited(), a.quiescenceNodes(), a.abEntries(),
                        a.abEntries() + a.quiescenceNodes(), a.allSearchMakes() - a.nullMakes(), r.depthReached());
            }
        }
    }
}
