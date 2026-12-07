import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TimeManager;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * The timed UCI search path over the bench corpus. "depth": fixed depth 13 under a one hour movetime, so the clock is
 * polled but never expires; prints "nodes time_ms". "overshoot": movetime 100 per position; prints elapsed minus 100.
 */
public class TimedDepth {
    public static void main(String[] args) throws Exception {
        List<String> fens = Files.readAllLines(Path.of("corpus.txt")).stream().map(String::trim)
                .filter(s -> !s.isEmpty()).toList();
        for (String fen : fens) search(fen, 10, 3_600_000L);
        if (args[0].equals("depth")) {
            long nodes = 0;
            long nanos = 0;
            for (String fen : fens) {
                long t0 = System.nanoTime();
                SearchResult result = search(fen, 13, 3_600_000L);
                nanos += System.nanoTime() - t0;
                if (result.aborted()) throw new AssertionError("aborted");
                nodes += result.nodesVisited();
            }
            System.out.println(nodes + " " + nanos / 1_000_000L);
        } else {
            double max = 0;
            double sum = 0;
            for (String fen : fens) {
                long t0 = System.nanoTime();
                search(fen, 64, 100L);
                double over = (System.nanoTime() - t0) / 1e6 - 100;
                max = Math.max(max, over);
                sum += over;
            }
            System.out.printf("overshoot_ms mean=%.2f max=%.2f searches=%d%n", sum / fens.size(), max, fens.size());
        }
    }

    private static SearchResult search(String fen, int depth, long movetimeMs) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        searcher.setContempt(0);
        Board board = new Board(fen);
        board.setSearchMode(true);
        TimeManager manager = new TimeManager();
        manager.setMoveOverheadMs(0);
        manager.configureMovetime(movetimeMs);
        return searcher.searchWithTimeManager(board, depth, manager, () -> false, null);
    }
}
