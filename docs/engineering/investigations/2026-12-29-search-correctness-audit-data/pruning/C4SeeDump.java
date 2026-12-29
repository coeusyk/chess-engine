package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.nio.file.Files;
import java.nio.file.Path;

/** c4: SEE of every legal capture or promotion for every FEN in a file (one FEN per line). */
public final class C4SeeDump {
    public static void main(String[] args) throws Exception {
        StaticExchangeEvaluator see = new StaticExchangeEvaluator();
        for (String fen : Files.readAllLines(Path.of(args[0]))) {
            Board b = new Board(fen);
            int[] moves = new int[256];
            int n = MovesGenerator.generate(b, moves);
            StringBuilder sb = new StringBuilder(fen).append('\t');
            for (int i = 0; i < n; i++) {
                int m = moves[i];
                if (Move.isEnPassant(m) || b.getPiece(Move.to(m)) != 0) {
                    String u = C4Mirror.sq(Move.from(m)) + C4Mirror.sq(Move.to(m));
                    if (Move.isPromotion(m)) u += "qrbn".charAt(Move.flag(m) - Move.FLAG_PROMO_Q);
                    String v;
                    try {
                        v = String.valueOf(see.evaluate(b, m));
                    } catch (RuntimeException e) {
                        v = "ERR";
                    }
                    sb.append(u).append('=').append(v).append(' ');
                }
            }
            System.out.println(sb);
        }
    }
}
