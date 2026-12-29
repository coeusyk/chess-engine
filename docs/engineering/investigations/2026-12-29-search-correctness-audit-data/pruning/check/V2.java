package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

/** Independent reference: exact fixed-depth alpha-beta over the engine's evaluator, no selectivity but the Q SEE filter. */
public class V2 {
    static int nm(Board b, int depth, int a, int beta) {
        if (b.isRepetitionDraw()) return 0;
        if (depth == 0) return V1.ref(b, a, beta, 0);
        int[] m = new int[256];
        int n = MovesGenerator.generate(b, m);
        if (n == 0) return b.isActiveColorInCheck() ? -1_000_000 : 0;
        int best = -2_000_000;
        for (int i = 0; i < n; i++) {
            b.makeMove(m[i]);
            int s = -nm(b, depth - 1, -beta, -a);
            b.unmakeMove();
            if (s > best) best = s;
            if (s > a) a = s;
            if (a >= beta) break;
        }
        return best;
    }
    static String uci(int m) {
        String s = sq(Move.from(m)) + sq(Move.to(m));
        return s;
    }
    static String sq(int i) { return "" + (char) ('a' + i % 8) + (8 - i / 8); }

    public static void main(String[] args) {
        V1.useSee = true;
        String fen = args[0];
        int maxD = Integer.parseInt(args[1]);
        for (int d = 1; d <= maxD; d++) {
            Board b = new Board(fen);
            int[] m = new int[256];
            int n = MovesGenerator.generate(b, m);
            java.util.List<int[]> res = new java.util.ArrayList<>();
            for (int i = 0; i < n; i++) {
                b.makeMove(m[i]);
                int s = -nm(b, d - 1, -500_000, 500_000);
                b.unmakeMove();
                res.add(new int[] {m[i], s});
            }
            res.sort((x, y) -> y[1] - x[1]);
            StringBuilder sb = new StringBuilder("depth " + d + ":");
            for (int i = 0; i < Math.min(5, res.size()); i++) sb.append(" ").append(uci(res.get(i)[0])).append("=").append(res.get(i)[1]);
            for (String want : args.length > 2 ? args[2].split(",") : new String[0])
                for (int[] r : res) if (uci(r[0]).equals(want)) sb.append(" | ").append(want).append("=").append(r[1]);
            System.out.println(sb);
        }
    }
}
