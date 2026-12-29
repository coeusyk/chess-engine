import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.file.Path;

/** stdin: one FEN per line. stdout: classical <tab> empyrean static score, side to move, as the search evaluates it (no search). */
public class StaticScores {
    public static void main(String[] args) throws Exception {
        NnueEvaluator net = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));
        Evaluator classical = new Evaluator();
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        StringBuilder out = new StringBuilder();
        for (String line; (line = in.readLine()) != null; ) {
            Board board = new Board(line);
            net.reset(board);
            out.append(classical.evaluate(board)).append('\t').append(net.evaluate(board)).append('\n');
        }
        System.out.print(out);
    }
}
