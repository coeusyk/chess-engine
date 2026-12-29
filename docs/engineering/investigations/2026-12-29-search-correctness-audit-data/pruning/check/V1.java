package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;

/** Independent reference: plain fail-soft alpha-beta quiescence, no delta pruning, optional SEE filter. */
public class V1 {
    static final Evaluator EV = new Evaluator();
    static final StaticExchangeEvaluator SEE = new StaticExchangeEvaluator();
    static boolean useSee;

    static boolean isCap(Board b, int m) { return Move.isEnPassant(m) || b.getPiece(Move.to(m)) != Piece.None; }

    static int ref(Board b, int a, int beta, int qPly) {
        boolean inCheck = b.isActiveColorInCheck();
        if (qPly > 0 && b.isRepetitionDraw()) return 0;
        if (qPly >= (inCheck ? 9 : 6)) return EV.evaluate(b);
        int[] moves = new int[256];
        int n; int best;
        if (inCheck) {
            n = MovesGenerator.generate(b, moves);
            if (n == 0) return -1_000_000;
            best = -1_000_000;
        } else {
            best = EV.evaluate(b);
            if (best >= beta) return best;
            if (best > a) a = best;
            int s1 = MovesGenerator.generateNonPawnCaptures(b, moves);
            n = MovesGenerator.appendPawnCaptures(b, moves, s1);
        }
        for (int i = 0; i < n; i++) {
            int m = moves[i];
            if (!inCheck && useSee && isCap(b, m) && SEE.evaluate(b, m) < 0) continue;
            b.makeMove(m);
            int s = -ref(b, -beta, -a, qPly + 1);
            b.unmakeMove();
            if (s > best) best = s;
            if (s > a) a = s;
            if (a >= beta) break;
        }
        return best;
    }

    public static void main(String[] args) {
        String[] fens = args.length > 0 ? args : new String[] {
            // King's Indian exchange line after 8.Qxd8: Black recaptures with Rxd8
            "rnbQ1rk1/ppp2pbp/5np1/4p3/2P1P3/2N2N2/PP2BPPP/R1B1K2R b KQ - 0 8",
            // Minimal: rook recaptures an undefended queen
            "6k1/5ppp/8/8/8/8/3q1PPP/3R2K1 w - - 0 1",
        };
        for (String fen : fens) {
            Board b = new Board(fen);
            int sp = EV.evaluate(b);
            useSee = false; int noSee = ref(b, -100000, 100000, 0);
            useSee = true; int see = ref(b, -100000, 100000, 0);
            System.out.println(fen);
            System.out.println("  standPat=" + sp + " refFull(noSEE)=" + noSee + " refFull(SEE)=" + see);
            // alpha values below the true value: a sound search must return > alpha
            for (int below : new int[] {1, 25, 50, 100, 150}) {
                int alpha = see - below;
                int got = new Searcher().quiescenceForTesting(new Board(fen), alpha, alpha + 1, 0);
                System.out.println("  alpha=" + alpha + " (true value " + see + ")  production returned " + got
                        + (got <= alpha ? "  <-- FALSE FAIL LOW" : ""));
            }
        }
    }
}
