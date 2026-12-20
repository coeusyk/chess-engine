import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.eval.MopUp;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Static scores from White's point of view: the network's own score, Classical's full score, and Classical's mop-up
 * term as it enters Classical's score (the raw term times (24 - phase) / 24, the endgame weight of the phase
 * interpolation). Input lines are id, label, FEN, tab-separated. Nothing is searched.
 *
 * Usage: java -cp ENGINE.jar EndingScores.java NETWORK.nnue positions.tsv > scores.tsv
 */
public class EndingScores {
    public static void main(String[] args) throws Exception {
        NnueEvaluator net = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));
        Evaluator classical = new Evaluator();
        System.out.println("id\tnet\tclassical\tmopup_raw\tmopup_weighted\tphase");
        for (String line : Files.readAllLines(Path.of(args[1]))) {
            String[] f = line.split("\t");
            Board board = new Board(f[2]);
            net.reset(board);
            int phase = Math.min(24, Long.bitCount(board.getWhiteKnights() | board.getBlackKnights())
                    + Long.bitCount(board.getWhiteBishops() | board.getBlackBishops())
                    + 2 * Long.bitCount(board.getWhiteRooks() | board.getBlackRooks())
                    + 4 * Long.bitCount(board.getWhiteQueens() | board.getBlackQueens()));
            int raw = MopUp.evaluate(board, phase);
            int sign = f[2].split(" ")[1].equals("w") ? 1 : -1;   // evaluate() is from the side to move
            System.out.println(f[0] + "\t" + sign * net.evaluate(board) + "\t" + sign * classical.evaluate(board)
                    + "\t" + raw + "\t" + raw * (24 - phase) / 24 + "\t" + phase);
        }
    }
}
