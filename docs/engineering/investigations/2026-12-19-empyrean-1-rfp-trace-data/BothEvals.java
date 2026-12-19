import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.file.Path;

/**
 * Prints, for each FEN on standard input, Classical's static evaluation and the network path's static evaluation
 * (both from the side to move, before any correction history), separated by a tab.
 * Usage: java -cp ENGINE.jar BothEvals.java NETWORK.nnue < fens.txt
 */
public class BothEvals {
    public static void main(String[] args) throws Exception {
        NnueEvaluator net = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));
        ClassicalEvaluator classical = new ClassicalEvaluator();
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        StringBuilder out = new StringBuilder();
        for (String line; (line = in.readLine()) != null; ) {
            if (line.isBlank()) continue;
            Board board = new Board(line);
            net.reset(board);
            out.append(classical.evaluate(board)).append('\t').append(net.evaluate(board)).append('\n');
        }
        System.out.print(out);
    }
}
