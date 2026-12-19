import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.file.Path;

/**
 * Prints, for each FEN on standard input, the score NnueEvaluator.evaluate gives (side to move), which is what the
 * search sees: Classical's in the endings slice E covers, the network's elsewhere.
 * Usage: java -cp ENGINE.jar EvalFens.java NETWORK.nnue < fens.txt
 */
public class EvalFens {
    public static void main(String[] args) throws Exception {
        NnueEvaluator eval = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        StringBuilder out = new StringBuilder();
        for (String line; (line = in.readLine()) != null; ) {
            if (line.isBlank()) continue;
            Board board = new Board(line);
            eval.reset(board);
            out.append(eval.evaluate(board)).append('\n');
        }
        System.out.print(out);
    }
}
