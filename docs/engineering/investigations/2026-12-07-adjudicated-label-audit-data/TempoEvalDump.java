import coeusyk.game.chess.core.eval.EvalParams;
import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.io.BufferedWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Static evaluation of each FEN with the production TEMPO and with TEMPO 30, white point of view, one row per input
 * line in the input order, two tab separated integers per row after a header line (the format a0_label_audit.py reads).
 * Usage: java -cp engine-uci-0.7.0.jar TempoEvalDump.java fens.txt evals.tsv. No search, one thread. A fresh Evaluator is
 * built per variant so the pawn hash cannot carry one variant's scores into the other.
 */
public class TempoEvalDump {
    public static void main(String[] args) throws Exception {
        List<String> fens = Files.readAllLines(Path.of(args[0]));
        int production = EvalParams.TEMPO;
        int[][] table = new int[2][fens.size()];
        int[] variants = {production, 30};
        for (int v = 0; v < variants.length; v++) {
            EvalParams.TEMPO = variants[v];
            Evaluator evaluator = new Evaluator();
            for (int i = 0; i < fens.size(); i++) {
                Board board = new Board(fens.get(i));
                int stm = evaluator.evaluate(board);
                table[v][i] = Piece.isWhite(board.getActiveColor()) ? stm : -stm;
            }
        }
        EvalParams.TEMPO = production;
        try (BufferedWriter out = Files.newBufferedWriter(Path.of(args[1]))) {
            out.write("tempo_" + production + "\ttempo_30\n");
            for (int i = 0; i < fens.size(); i++) {
                out.write(table[0][i] + "\t" + table[1][i] + "\n");
            }
        }
    }
}
