package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;

/**
 * Conservative endgame scaling (#403, Track A item 1): a handful of well-known drawn or nearly drawn material
 * configurations whose static score is multiplied by a factor below one, so that the extra material is no longer
 * scored as a win. The #262 adjudication audit found 5 of 6 false resignations in endings of this kind (K+N+N v K,
 * K+B+B v K+B, K+R+B v K+R, and bishop endings with opposite-coloured bishops), scored at 4 to 7 pawns.
 *
 * <p>Every case is an exact piece-count predicate with no queens, and the factors are fixed constants (no tunable
 * parameter). A position that matches no case is not touched. Wins that look similar are left alone on purpose:
 * K+B+N v K, K+B+B v K, K+R+B v K, K+B+B v K+N, K+N+N v K+P and an opposite-coloured bishop ending with two or more
 * extra pawns (two far-apart passers can win) all return {@link #NONE}. The legally dead configurations of
 * {@code Board.isInsufficientMaterial()} score exactly 0 ({@link #DEAD_DRAW}). B+P v P, the fifth audited case, is not scaled either: a bishop up with pawns
 * is usually a real win, and only pawn-structure knowledge (a rook pawn and the wrong-coloured bishop, a blockade)
 * separates the drawn cases, which a material predicate cannot do. K+R+N v K+R is the same theoretical draw as
 * K+R+B v K+R but is not in the audit, so it is left out until it is.
 *
 * <p>The predicates are symmetric in the two colours, so the scaled score stays colour symmetric. The factor is a
 * numerator over {@link #NONE} (64) and is applied with integer division, which truncates toward zero and so
 * treats a score and its negation alike. No allocation: bit counts and masks only.
 */
public final class EndgameScale {

    private EndgameScale() {}

    /** The denominator, and the factor of a position that is not scaled. */
    public static final int NONE = 64;

    /**
     * Largest game phase at which any case can match (K+R+B v K+R is 1 + 2 + 2 = 5), so callers can skip the check
     * on every other position.
     */
    public static final int MAX_PHASE = 5;

    /** K+N+N v K: a tablebase draw, only a helpmate by the defender. 1/16, so the score stays small but not zero. */
    static final int KNN_V_K = 4;

    /** K+B+B v K+B: a draw in nearly every position, with rare long wins. 1/8. */
    static final int KBB_V_KB = 8;

    /** K+R+B v K+R: a draw in theory, with practical chances for the stronger side. 1/4. */
    static final int KRB_V_KR = 16;

    /**
     * Opposite-coloured bishops, one each, no other pieces, and the pawn counts differ by at most one. Drawn or
     * nearly so with a pawn in hand because the defending bishop guards the squares the attacker cannot. 3/8.
     */
    static final int OPPOSITE_BISHOPS = 24;

    /**
     * Pawn count difference above which opposite-coloured bishops are no longer scaled. Two extra pawns can be two
     * far-apart passers, which the defending bishop cannot hold, so only a difference of at most one is scaled.
     */
    private static final int OPPOSITE_BISHOPS_MAX_PAWN_DIFF = 1;

    /**
     * Legally dead material, exactly the configurations {@code Board.isInsufficientMaterial()} reports: K v K, K+N v K,
     * K+B v K and K+B v K+B with bishops on the same colour. The score is 0. Search already returns 0 for these at an
     * interior node, but quiescence stands pat on the static score, so without this a trade into a dead ending (a
     * rook for a rook leaving K+B v K) looked better than the scaled ending it came from.
     */
    static final int DEAD_DRAW = 0;

    /** Squares of the light colour in the engine's square numbering (a8 = 0, a8 is light). */
    private static final long LIGHT_SQUARES = 0xAA55AA55AA55AA55L;

    /** The factor for {@code board}, {@link #NONE} when no case matches. */
    public static int factor(Board board) {
        return factor(board.getWhitePawns(), board.getBlackPawns(),
                board.getWhiteKnights(), board.getBlackKnights(),
                board.getWhiteBishops(), board.getBlackBishops(),
                board.getWhiteRooks(), board.getBlackRooks(),
                board.getWhiteQueens(), board.getBlackQueens());
    }

    /** The factor for a position given as piece bitboards (also used by the tuner), {@link #NONE} when no case matches. */
    public static int factor(long wp, long bp, long wn, long bn, long wb, long bb,
                             long wr, long br, long wq, long bq) {
        if ((wq | bq) != 0L) {
            return NONE;
        }
        int wB = Long.bitCount(wb);
        int bB = Long.bitCount(bb);
        if ((wp | bp | wr | br) == 0L && isDeadDraw(wn, bn, wb, bb)) {
            return DEAD_DRAW;
        }
        if (wp == 0L && bp == 0L) {
            int f = pawnless(Long.bitCount(wn), wB, Long.bitCount(wr), Long.bitCount(bn), bB, Long.bitCount(br));
            if (f == NONE) {
                f = pawnless(Long.bitCount(bn), bB, Long.bitCount(br), Long.bitCount(wn), wB, Long.bitCount(wr));
            }
            if (f != NONE) {
                return f;
            }
        }
        if ((wn | bn | wr | br) == 0L && wB == 1 && bB == 1
                && ((wb & LIGHT_SQUARES) != 0L) != ((bb & LIGHT_SQUARES) != 0L)
                && Math.abs(Long.bitCount(wp) - Long.bitCount(bp)) <= OPPOSITE_BISHOPS_MAX_PAWN_DIFF) {
            return OPPOSITE_BISHOPS;
        }
        return NONE;
    }

    /** Same test as {@code Board.isInsufficientMaterial()}, for a position with only kings and minor pieces. */
    private static boolean isDeadDraw(long wn, long bn, long wb, long bb) {
        int wMinors = Long.bitCount(wn | wb);
        int bMinors = Long.bitCount(bn | bb);
        if (wMinors + bMinors <= 1) {
            return true;
        }
        return wMinors == 1 && bMinors == 1 && wn == 0L && bn == 0L
                && ((wb & LIGHT_SQUARES) != 0L) == ((bb & LIGHT_SQUARES) != 0L);
    }

    /** Pawnless cases, with the stronger side first. Piece counts must match exactly. */
    private static int pawnless(int sN, int sB, int sR, int wN, int wB, int wR) {
        if (sN == 2 && sB == 0 && sR == 0 && wN == 0 && wB == 0 && wR == 0) return KNN_V_K;
        if (sN == 0 && sB == 2 && sR == 0 && wN == 0 && wB == 1 && wR == 0) return KBB_V_KB;
        if (sN == 0 && sB == 1 && sR == 1 && wN == 0 && wB == 0 && wR == 1) return KRB_V_KR;
        return NONE;
    }

    /** {@code score} scaled by {@code factor}/{@link #NONE}, truncating toward zero. */
    public static int apply(int score, int factor) {
        return factor == NONE ? score : score * factor / NONE;
    }
}
