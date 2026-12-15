package coeusyk.game.chess.core.eval;

public final class PawnStructure {

    private PawnStructure() {}

    private static final long NOT_A_FILE = ~0x0101010101010101L;
    private static final long NOT_H_FILE = ~0x8080808080808080L;

    private static final long[] WHITE_PASSED_MASKS = new long[64];
    private static final long[] BLACK_PASSED_MASKS = new long[64];

    static {
        for (int sq = 0; sq < 64; sq++) {
            int file = sq % 8;
            int row = sq / 8;

            long wMask = 0L;
            for (int r = 0; r < row; r++) {
                for (int f = Math.max(0, file - 1); f <= Math.min(7, file + 1); f++) {
                    wMask |= 1L << (r * 8 + f);
                }
            }
            WHITE_PASSED_MASKS[sq] = wMask;

            long bMask = 0L;
            for (int r = row + 1; r < 8; r++) {
                for (int f = Math.max(0, file - 1); f <= Math.min(7, file + 1); f++) {
                    bMask |= 1L << (r * 8 + f);
                }
            }
            BLACK_PASSED_MASKS[sq] = bMask;
        }
    }

    /** Packs a middlegame and an endgame score into one long: mg in the high 32 bits, eg in the low 32 bits. */
    private static long pack(int mg, int eg) {
        return (((long) mg) << 32) | (eg & 0xffffffffL);
    }

    static int unpackMg(long packed) {
        return (int) (packed >> 32);
    }

    static int unpackEg(long packed) {
        return (int) packed;
    }

    /** Pawn-structure score [mg, eg] as an array. Allocates; for tests and {@code explainEval}, not the search path. */
    public static int[] evaluate(long whitePawns, long blackPawns) {
        long packed = evaluatePacked(whitePawns, blackPawns);
        return new int[]{unpackMg(packed), unpackEg(packed)};
    }

    /**
     * Pawn-structure score (white minus black) packed as in {@link #pack}: unpack with {@link #unpackMg} and
     * {@link #unpackEg}. Allocation-free, used on the pawn-hash miss path.
     */
    static long evaluatePacked(long whitePawns, long blackPawns) {
        int mg = 0, eg = 0;

        long wp = passedPawnScores(whitePawns, blackPawns, true);
        long bp = passedPawnScores(blackPawns, whitePawns, false);
        mg += unpackMg(wp) - unpackMg(bp);
        eg += unpackEg(wp) - unpackEg(bp);

        int wi = isolatedCount(whitePawns);
        int bi = isolatedCount(blackPawns);
        mg -= (wi - bi) * EvalParams.ISOLATED_MG;
        eg -= (wi - bi) * EvalParams.ISOLATED_EG;

        int wd = doubledCount(whitePawns);
        int bd = doubledCount(blackPawns);
        mg -= (wd - bd) * EvalParams.DOUBLED_MG;
        eg -= (wd - bd) * EvalParams.DOUBLED_EG;

        return pack(mg, eg);
    }

    private static long passedPawnScores(long friendly, long enemy, boolean white) {
        int mg = 0, eg = 0;
        long[] masks = white ? WHITE_PASSED_MASKS : BLACK_PASSED_MASKS;
        long temp = friendly;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            if ((enemy & masks[sq]) == 0) {
                int row = sq / 8;
                int idx = white ? (7 - row) : row;
                mg += EvalParams.PASSED_PAWN_RANK_BONUS_MG[idx];
                eg += EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx];
            }
            temp &= temp - 1;
        }
        return pack(mg, eg);
    }

    /**
     * Returns the net passed-pawn score [mg, eg] = white minus black.
     * Exposed as a public method so {@link Evaluator#explainEval()} can report
     * the passed-pawn contribution as a separate line from the overall pawn-structure total.
     */
    public static int[] passedPawnResult(long whitePawns, long blackPawns) {
        long wp = passedPawnScores(whitePawns, blackPawns, true);
        long bp = passedPawnScores(blackPawns, whitePawns, false);
        return new int[]{unpackMg(wp) - unpackMg(bp), unpackEg(wp) - unpackEg(bp)};
    }

    /**
     * Blockade correction, white minus black, packed as mg in the upper 32 bits and eg in the lower 32
     * bits (no allocation). A passed pawn whose stop square holds an enemy piece keeps only part of its
     * rank bonus: the correction removes {@code bonus >> 1} of the {@link #passedPawnResult} contribution
     * of every such pawn. It depends on piece placement, so it cannot live in the pawn hash and is added
     * by the caller after the cached pawn-structure score.
     */
    public static long blockedPasserPacked(long whitePawns, long blackPawns, long whiteOcc, long blackOcc) {
        int mg = 0, eg = 0;
        // White pawn on sq has its stop square at sq-8; black occupancy shifted up by one row lines up with the pawns.
        long t = whitePawns & (blackOcc << 8);
        while (t != 0) {
            int sq = Long.numberOfTrailingZeros(t);
            if ((blackPawns & WHITE_PASSED_MASKS[sq]) == 0) {
                int idx = 7 - sq / 8;
                mg -= EvalParams.PASSED_PAWN_RANK_BONUS_MG[idx] >> 1;
                eg -= EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx] >> 1;
            }
            t &= t - 1;
        }
        t = blackPawns & (whiteOcc >>> 8);
        while (t != 0) {
            int sq = Long.numberOfTrailingZeros(t);
            if ((whitePawns & BLACK_PASSED_MASKS[sq]) == 0) {
                int idx = sq / 8;
                mg += EvalParams.PASSED_PAWN_RANK_BONUS_MG[idx] >> 1;
                eg += EvalParams.PASSED_PAWN_RANK_BONUS_EG[idx] >> 1;
            }
            t &= t - 1;
        }
        return ((long) mg << 32) | (eg & 0xFFFFFFFFL);
    }

    private static int isolatedCount(long pawns) {
        long fill = pawns;
        fill |= fill << 8;
        fill |= fill << 16;
        fill |= fill << 32;
        fill |= fill >>> 8;
        fill |= fill >>> 16;
        fill |= fill >>> 32;
        long adjacent = ((fill & NOT_A_FILE) >>> 1) | ((fill & NOT_H_FILE) << 1);
        return Long.bitCount(pawns & ~adjacent);
    }

    private static int doubledCount(long pawns) {
        long fill = pawns;
        fill |= fill << 8;
        fill |= fill << 16;
        fill |= fill << 32;
        fill |= fill >>> 8;
        fill |= fill >>> 16;
        fill |= fill >>> 32;
        return Long.bitCount(pawns) - Long.bitCount(fill & 0xFFL);
    }
}
