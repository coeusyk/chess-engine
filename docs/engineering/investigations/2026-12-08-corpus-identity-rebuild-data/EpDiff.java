import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;

/** Differential check of tools/position_identity.py against the engine: each line is "fen4 TAB python verdict". */
public class EpDiff {
    public static void main(String[] args) throws Exception {
        int rows = 0, legalMismatch = 0, hashMismatch = 0, javaCapturable = 0, pyCapturable = 0;
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            String[] parts = line.split("\t");
            String fen4 = parts[0];
            boolean py = parts[1].equals("1");
            String[] f = fen4.split(" ");
            Board board = new Board(fen4 + " 0 1");
            boolean legal = false;
            ArrayList<Move> moves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
            for (Move m : moves) {
                if ("en-passant".equals(m.reaction)) {
                    legal = true;
                    break;
                }
            }
            Board plain = new Board(f[0] + " " + f[1] + " " + f[2] + " - 0 1");
            boolean viaHash = board.getZobristHash() != plain.getZobristHash();
            rows++;
            if (legal) javaCapturable++;
            if (py) pyCapturable++;
            if (legal != py) {
                legalMismatch++;
                System.out.println("MOVEGEN MISMATCH " + fen4 + " java=" + legal + " py=" + py);
            }
            if (viaHash != py) {
                hashMismatch++;
                System.out.println("HASH MISMATCH " + fen4 + " hash=" + viaHash + " py=" + py);
            }
        }
        System.out.println("rows=" + rows + " java_legal_ep=" + javaCapturable + " python_capturable=" + pyCapturable
                + " movegen_mismatches=" + legalMismatch + " hash_mismatches=" + hashMismatch);
    }
}
