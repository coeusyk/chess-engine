package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import java.io.*;

/** reads "id fen" lines, prints SEE of every legal capture */
public class V3 {
    static String sq(int i) { return "" + (char) ('a' + i % 8) + (8 - i / 8); }
    public static void main(String[] args) throws IOException {
        StaticExchangeEvaluator see = new StaticExchangeEvaluator();
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        String line;
        while ((line = in.readLine()) != null) {
            String[] p = line.split(" ", 2);
            Board b = new Board(p[1]);
            int[] m = new int[256];
            int n = MovesGenerator.generate(b, m);
            for (int i = 0; i < n; i++) {
                if (!Move.isEnPassant(m[i]) && b.getPiece(Move.to(m[i])) == Piece.None) continue;
                String u = sq(Move.from(m[i])) + sq(Move.to(m[i]));
                if (Move.flag(m[i]) >= 0) System.out.println(p[0] + " " + u + " " + Move.flag(m[i]) + " " + see.evaluate(b, m[i]));
            }
        }
    }
}
