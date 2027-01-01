import java.nio.file.*;
import nl.s22k.chess.*;
import nl.s22k.chess.engine.*;
import nl.s22k.chess.search.*;

/** Fixed depth over a FEN file with chess22k's own search, 16 MB table, cleared per position. */
public class C22kBench {
    public static void main(String[] args) throws Exception {
        boolean acct = args.length > 2 && args[2].equals("acct");
        int depth = Integer.parseInt(args[1]);
        UciOut.noOutput = true;
        TTUtil.setSizeMB(16);
        ChessBoard cb = ChessBoardInstances.get(0);
        ThreadData threadData = ThreadData.getInstance(0);
        int i = 0;
        long total = 0;
        for (String fen : Files.readAllLines(Path.of(args[0]))) {
            i++;
            ChessBoardUtil.setFen(fen, cb);
            TTUtil.halfMoveCounter = cb.moveCounter;
            TTUtil.init(false);
            TTUtil.clearValues();
            threadData.clearCaches();
            threadData.clearHistoryHeuristics();
            Statistics.reset();
            TimeUtil.reset();
            TimeUtil.start();
            MainEngine.maxDepth = depth;
            Object a = null;
            if (acct) Class.forName("nl.s22k.chess.Acct").getMethod("reset").invoke(null);
            SearchUtil.start(cb);
            long nodes = ChessBoardUtil.calculateTotalMoveCount();
            total += nodes;
            String extra = acct ? (String) Class.forName("nl.s22k.chess.Acct").getMethod("line").invoke(null) : "";
            System.out.println("ACCT " + i + " nodes=" + nodes + " best=" + threadData.getBestMove() + " score=" + threadData.bestScore + extra);
        }
        System.out.println("TOTAL nodes=" + total);
    }
}
