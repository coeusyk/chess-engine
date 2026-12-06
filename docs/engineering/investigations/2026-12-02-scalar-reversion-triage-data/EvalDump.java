import coeusyk.game.chess.core.eval.EvalParams;
import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Static evaluation of each FEN under parameter variants of one compiled jar, white point of view, tab separated.
 * Usage: java -cp jar EvalDump.java fens.txt out.tsv. The A values are candidate A's (develop 9fd9266) scalars, the
 * D values are whatever the jar carries. Each variant reverts a named group of D scalars to A's.
 */
public class EvalDump {
    static final int[] D_MG = EvalParams.PASSED_PAWN_RANK_BONUS_MG.clone();
    static final int[] D_EG = EvalParams.PASSED_PAWN_RANK_BONUS_EG.clone();
    static final int D_SHIELD = EvalParams.SHIELD_RANK2, D_HALF = EvalParams.HALF_OPEN_FILE_PENALTY,
            D_AN = EvalParams.ATK_WEIGHT_KNIGHT, D_AB = EvalParams.ATK_WEIGHT_BISHOP, D_AR = EvalParams.ATK_WEIGHT_ROOK,
            D_AQ = EvalParams.ATK_WEIGHT_QUEEN, D_HANG = EvalParams.HANGING_PENALTY,
            D_PATK = EvalParams.PIECE_ATTACKED_BY_PAWN_MG, D_TEMPO = EvalParams.TEMPO;
    static final int[] A_MG = {0, 8, 4, 0, 8, 10, 52, 0};
    static final int[] A_EG = {0, 5, 11, 32, 59, 129, 129, 0};

    static void setD() {
        EvalParams.SHIELD_RANK2 = D_SHIELD; EvalParams.HALF_OPEN_FILE_PENALTY = D_HALF;
        EvalParams.ATK_WEIGHT_KNIGHT = D_AN; EvalParams.ATK_WEIGHT_BISHOP = D_AB; EvalParams.ATK_WEIGHT_ROOK = D_AR;
        EvalParams.ATK_WEIGHT_QUEEN = D_AQ; EvalParams.HANGING_PENALTY = D_HANG;
        EvalParams.PIECE_ATTACKED_BY_PAWN_MG = D_PATK; EvalParams.TEMPO = D_TEMPO;
        System.arraycopy(D_MG, 0, EvalParams.PASSED_PAWN_RANK_BONUS_MG, 0, 8);
        System.arraycopy(D_EG, 0, EvalParams.PASSED_PAWN_RANK_BONUS_EG, 0, 8);
    }

    static void revert(String group) {
        switch (group) {
            case "SHIELD_RANK2": EvalParams.SHIELD_RANK2 = 12; break;
            case "HALF_OPEN": EvalParams.HALF_OPEN_FILE_PENALTY = 13; break;
            case "ATK_KNIGHT": EvalParams.ATK_WEIGHT_KNIGHT = 6; break;
            case "ATK_BISHOP": EvalParams.ATK_WEIGHT_BISHOP = 2; break;
            case "ATK_ROOK": EvalParams.ATK_WEIGHT_ROOK = 12; break;
            case "ATK_QUEEN": EvalParams.ATK_WEIGHT_QUEEN = 0; break;
            case "HANGING": EvalParams.HANGING_PENALTY = 40; break;
            case "PATK": EvalParams.PIECE_ATTACKED_BY_PAWN_MG = -20; break;
            case "TEMPO": EvalParams.TEMPO = 17; break;
            case "PASSED_MG": System.arraycopy(A_MG, 0, EvalParams.PASSED_PAWN_RANK_BONUS_MG, 0, 8); break;
            case "PASSED_EG": System.arraycopy(A_EG, 0, EvalParams.PASSED_PAWN_RANK_BONUS_EG, 0, 8); break;
            default: throw new IllegalArgumentException(group);
        }
    }

    public static void main(String[] args) throws Exception {
        Map<String, String[]> variants = new LinkedHashMap<>();
        variants.put("D", new String[]{});
        variants.put("A", new String[]{"SHIELD_RANK2", "HALF_OPEN", "ATK_KNIGHT", "ATK_BISHOP", "ATK_ROOK", "ATK_QUEEN",
                "HANGING", "PATK", "TEMPO", "PASSED_MG", "PASSED_EG"});
        variants.put("D_rev3", new String[]{"TEMPO", "HANGING", "PATK"});
        for (String g : new String[]{"SHIELD_RANK2", "HALF_OPEN", "ATK_KNIGHT", "ATK_BISHOP", "ATK_ROOK", "ATK_QUEEN",
                "HANGING", "PATK", "TEMPO", "PASSED_MG", "PASSED_EG"}) {
            variants.put("D_rev_" + g, new String[]{g});
        }
        List<String> fens = Files.readAllLines(Path.of(args[0]));
        try (BufferedWriter out = Files.newBufferedWriter(Path.of(args[1]))) {
            out.write("fen\t" + String.join("\t", variants.keySet()) + "\n");
            // One board per FEN, evaluated under every variant in turn, so the row order matches the input.
            List<int[]> rows = new ArrayList<>();
            int vi = 0;
            int[][] table = new int[variants.size()][fens.size()];
            for (Map.Entry<String, String[]> e : variants.entrySet()) {
                setD();
                for (String g : e.getValue()) revert(g);
                Evaluator evaluator = new Evaluator(); // fresh caches: the pawn hash must not carry another variant's scores
                for (int i = 0; i < fens.size(); i++) {
                    Board board = new Board(fens.get(i));
                    int stm = evaluator.evaluate(board);
                    table[vi][i] = Piece.isWhite(board.getActiveColor()) ? stm : -stm;
                }
                vi++;
            }
            setD();
            for (int i = 0; i < fens.size(); i++) {
                StringBuilder sb = new StringBuilder(fens.get(i));
                for (int v = 0; v < variants.size(); v++) sb.append('\t').append(table[v][i]);
                out.write(sb.append('\n').toString());
            }
        }
    }
}
