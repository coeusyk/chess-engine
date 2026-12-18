import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.nio.file.Path;

/**
 * Static scores of the network and of Classical for each FEN given, from the side to move and from White's view.
 *
 * Usage: java -cp ENGINE.jar LeafScores.java NETWORK.nnue FEN...
 */
public class LeafScores {
    public static void main(String[] args) throws Exception {
        NnueEvaluator net = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));
        Evaluator classical = new Evaluator();
        for (int i = 1; i < args.length; i++) {
            Board board = new Board(args[i]);
            boolean white = Piece.isWhite(board.getActiveColor());
            net.reset(board);
            int n = net.evaluate(board), c = classical.evaluate(board);
            System.out.printf("%-40s network %+5d (White %+5d)  Classical %+5d (White %+5d)%n", args[i], n,
                    white ? n : -n, c, white ? c : -c);
        }
    }
}
