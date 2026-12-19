import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Static scores of Classical and the network on the same positions, both from the side to move, as the search sees
 * them. Prints "set<TAB>index<TAB>pieces<TAB>classical<TAB>network" per position. Positions in check are skipped,
 * since the search never uses a static score there.
 *
 * Usage: java --add-modules jdk.incubator.vector -cp ENGINE.jar StaticScale.java NETWORK.nnue SET FENS [SET FENS ...]
 *        (FENS: one FEN per line, or "id<TAB>FEN")
 */
public class StaticScale {
    public static void main(String[] args) throws Exception {
        NnueNetwork network = NnueNetwork.load(Path.of(args[0]));
        ClassicalEvaluator classical = new ClassicalEvaluator();
        NnueEvaluator nnue = new NnueEvaluator(network, false);
        for (int a = 1; a + 1 < args.length; a += 2) {
            int i = 0;
            for (String line : Files.readAllLines(Path.of(args[a + 1]))) {
                if (line.isBlank()) continue;
                String fen = line.contains("\t") ? line.split("\t")[1] : line;
                Board board = new Board(fen);
                i++;
                if (board.isActiveColorInCheck()) continue;
                nnue.reset(board);
                System.out.printf("%s\t%d\t%d\t%d\t%d%n", args[a], i, Long.bitCount(board.getAllOccupancy()),
                        classical.evaluate(board), nnue.evaluate(board));
            }
        }
    }
}
