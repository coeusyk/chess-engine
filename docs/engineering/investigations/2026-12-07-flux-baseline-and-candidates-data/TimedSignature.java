import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TimeManager;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;

/**
 * Per position signature of the timed search path: fixed depth 13 under a one hour movetime, a fresh Searcher and a
 * 16 MB table per position. ReleaseComparisonHarness calls searchDepth, which never builds the clock supplier.
 * Output (TSV): index move score nodes qnodes tt_hits pv
 */
public class TimedSignature {
    public static void main(String[] args) throws Exception {
        List<String> fens = Files.readAllLines(Path.of("corpus.txt")).stream().map(String::trim)
                .filter(s -> !s.isEmpty()).toList();
        System.out.println("index\tmove\tscore\tnodes\tqnodes\ttt_hits\tpv");
        for (int i = 0; i < fens.size(); i++) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            searcher.setContempt(0);
            Board board = new Board(fens.get(i));
            board.setSearchMode(true);
            TimeManager manager = new TimeManager();
            manager.setMoveOverheadMs(0);
            manager.configureMovetime(3_600_000L);
            SearchResult r = searcher.searchWithTimeManager(board, 13, manager, () -> false, null);
            if (r.aborted() || r.depthReached() != 13) throw new AssertionError("Incomplete search at " + i);
            System.out.println(i + "\t" + uci(r.bestMove()) + "\t" + r.scoreCp() + "\t" + r.nodesVisited() + "\t"
                    + r.quiescenceNodes() + "\t" + r.ttHits() + "\t"
                    + r.principalVariation().stream().map(TimedSignature::uci).collect(Collectors.joining(" ")));
        }
    }

    private static String uci(Move move) {
        String suffix = move.reaction != null && move.reaction.startsWith("promote-") ? move.reaction.substring(8) : "";
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8) + suffix;
    }
}
