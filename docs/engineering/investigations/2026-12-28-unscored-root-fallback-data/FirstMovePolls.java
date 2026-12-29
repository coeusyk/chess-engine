import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;

import java.io.BufferedReader;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.BooleanSupplier;

/**
 * Counts, per position, the calls of the hard stop that a depth 1 search of develop makes before its first root move is
 * scored, and the calls until depth 1 is complete. A new Searcher and a new 1 MB table for every position, so the table
 * is cold. No clock is read and nothing is timed.
 *
 * java -cp engine-uci.jar:. --add-modules jdk.incubator.vector FirstMovePolls NETWORK positions.tsv OUT.tsv
 */
public final class FirstMovePolls {

    /** Never stops. Notes the root loop's second call, which is the first one after the first root move was scored. */
    static final class Count implements BooleanSupplier {
        static final StackWalker WALKER = StackWalker.getInstance();
        final Board board;
        final long rootKey;
        long polls;
        long second;
        boolean childSeen;

        Count(Board board) {
            this.board = board;
            this.rootKey = board.getZobristHash();
        }

        @Override
        public boolean getAsBoolean() {
            polls++;
            if (second == 0) {
                if (board.getZobristHash() != rootKey) {
                    childSeen = true;
                } else if (childSeen && WALKER.walk(f -> f.skip(1).findFirst().map(StackWalker.StackFrame::getMethodName)
                        .orElse("")).equals("searchRoot")) {
                    second = polls;
                }
            }
            return false;
        }
    }

    private static String count(String fen, NnueNetwork network) {
        Board parsed = new Board(fen);
        parsed.setSearchMode(true);
        Board board = parsed.snapshotForSearch().newBoard();
        board.setSearchMode(true);
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(new TranspositionTable(1));
        if (network != null) {
            searcher.setEvaluatorStrategy(new NnueEvaluator(network));
        }
        Count count = new Count(board);
        searcher.iterativeDeepening(board, 1, 1, () -> false, count, null);
        if (count.second == 0) {
            throw new IllegalStateException("no second root poll: " + fen);
        }
        // Calls made before the second root move is looked at: an expiry seen at any of them leaves no scored move.
        return (count.second - 1) + "\t" + count.polls;
    }

    public static void main(String[] args) throws Exception {
        NnueNetwork network = NnueNetwork.load(Path.of(args[0]));
        try (BufferedReader in = Files.newBufferedReader(Path.of(args[1])); PrintWriter out = new PrintWriter(args[2])) {
            out.println("sets\tgame\tply\tmove_number\tclock_ms\terror_ms\tfirst_classical\tdepth1_classical"
                    + "\tfirst_nnue\tdepth1_nnue");
            String line;
            while ((line = in.readLine()) != null) {
                String[] f = line.split("\t");
                out.println(f[0] + "\t" + f[1] + "\t" + f[2] + "\t" + f[3] + "\t" + f[4] + "\t" + f[5] + "\t"
                        + count(f[6], null) + "\t" + count(f[6], network));
            }
        }
    }
}
