import coeusyk.game.chess.core.eval.Kpk;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.nio.file.Path;

/**
 * Is exact KPK knowledge compatible with a network's score scale? Every legal king, white pawn and king position, both
 * sides to move, scored by the branch's NNUE evaluator (network plus KPK). Black pawns are the colour mirror, and the
 * evaluator is colour symmetric (NnueColorFlipSymmetryTest).
 *
 * Usage: java -cp ENGINE.jar KpkScale.java NETWORK.nnue
 */
public class KpkScale {
    public static void main(String[] args) throws Exception {
        NnueEvaluator eval = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));
        long wins = 0, draws = 0, nonPositiveWins = 0, promotions = 0, keepPawnBetter = 0, terminal = 0;
        int minWin = Integer.MAX_VALUE, maxAbs = 0, maxWin = Integer.MIN_VALUE, minKqk = Integer.MAX_VALUE;
        for (int p = 8; p < 56; p++) {                    // a7..h2 in the engine's a8 = 0 numbering
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    if (wk == p || bk == p || wk == bk || adjacent(wk, bk)) continue;
                    for (boolean whiteToMove : new boolean[]{true, false}) {
                        if (whiteToMove && pawnAttacks(p, bk)) continue;   // Black would have left its king in check
                        Board board = new Board(fen(wk, bk, p, 'P', whiteToMove));
                        eval.reset(board);
                        int s = eval.evaluate(board);
                        int white = whiteToMove ? s : -s;
                        maxAbs = Math.max(maxAbs, Math.abs(s));
                        boolean win = Kpk.adjust(board.getAllOccupancy(), board.getWhiteKing(), board.getBlackKing(),
                                board.getWhitePawns(), board.getBlackPawns(), whiteToMove, 0) != 0;
                        if (!win) {
                            draws++;
                            continue;
                        }
                        wins++;
                        minWin = Math.min(minWin, white);
                        maxWin = Math.max(maxWin, white);
                        if (white <= 0) nonPositiveWins++;
                        // A pawn on the seventh with White to move, the queening square free and the new queen not
                        // simply captured: the score after promotion against the score before. A promotion that
                        // mates or stalemates at once is left out, because the search scores it as mate or draw.
                        int q = p - 8;
                        if (whiteToMove && p < 16 && q != wk && q != bk && !(adjacent(bk, q) && !adjacent(wk, q))) {
                            Board after = new Board(fen(wk, bk, q, 'Q', false));
                            if (new MovesGenerator(after).getActiveMoves(after.getActiveColor()).isEmpty()) {
                                terminal++;
                                continue;
                            }
                            eval.reset(after);
                            int kqk = -eval.evaluate(after);
                            minKqk = Math.min(minKqk, kqk);
                            promotions++;
                            if (kqk < white) keepPawnBetter++;
                        }
                    }
                }
            }
        }
        System.out.printf("won %d drawn %d; won scored <= 0 for the strong side: %d; won min %d max %d (White's view)%n",
                wins, draws, nonPositiveWins, minWin, maxWin);
        System.out.printf("promotions checked %d (%d more mate or stalemate at once and are left out); score after"
                + " promotion below before: %d; lowest after promotion %d%n", promotions, terminal, keepPawnBetter, minKqk);
        System.out.printf("largest |score| %d (mate range starts at %d)%n", maxAbs, 100_000 - 2 * 128);
    }

    static boolean adjacent(int a, int b) {
        return Math.abs(a / 8 - b / 8) <= 1 && Math.abs(a % 8 - b % 8) <= 1;
    }

    /** A white pawn on p (a8 = 0) attacks the squares one rank up (lower index) and one file aside. */
    static boolean pawnAttacks(int p, int sq) {
        return sq / 8 == p / 8 - 1 && Math.abs(sq % 8 - p % 8) == 1;
    }

    static String fen(int wk, int bk, int x, char piece, boolean whiteToMove) {
        char[] b = new char[64];
        java.util.Arrays.fill(b, '1');
        b[wk] = 'K';
        b[bk] = 'k';
        b[x] = piece;
        StringBuilder s = new StringBuilder();
        for (int r = 0; r < 8; r++) {
            int empty = 0;
            for (int f = 0; f < 8; f++) {
                char c = b[r * 8 + f];
                if (c == '1') { empty++; continue; }
                if (empty > 0) { s.append(empty); empty = 0; }
                s.append(c);
            }
            if (empty > 0) s.append(empty);
            if (r < 7) s.append('/');
        }
        return s + (whiteToMove ? " w - - 0 1" : " b - - 0 1");
    }
}
