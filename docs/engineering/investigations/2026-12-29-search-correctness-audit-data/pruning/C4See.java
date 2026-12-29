package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

/** c4: SEE of every legal capture of a position. */
public final class C4See {
    public static void main(String[] args) {
        for (String fen : args) {
            Board b = new Board(fen);
            int[] moves = new int[256];
            int n = MovesGenerator.generate(b, moves);
            StaticExchangeEvaluator see = new StaticExchangeEvaluator();
            StringBuilder sb = new StringBuilder(fen + " :");
            for (int i = 0; i < n; i++) {
                int m = moves[i];
                if (Move.isEnPassant(m) || b.getPiece(Move.to(m)) != 0) {
                    sb.append(' ').append(C4Mirror.sq(Move.from(m))).append(C4Mirror.sq(Move.to(m))).append('=').append(see.evaluate(b, m));
                }
            }
            System.out.println(sb);
        }
    }
}
