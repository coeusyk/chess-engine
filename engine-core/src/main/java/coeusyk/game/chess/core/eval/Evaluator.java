package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.bitboard.AttackTables;

public class Evaluator {

    private static final int TOTAL_PHASE = 24;

    // Pawn hash table: caches the pawn-only terms keyed by pawn Zobrist hash. Both depend on the two pawn
    // bitboards alone: PawnStructure.evaluate() (mg, eg) and the connected-pawn count difference (white minus black).
    // The connected-pawn weights stay outside the cache, they come from the evaluator's own EvalConfig.
    // Default 1 MB = 65536 entries. Configurable via UCI option PawnHashSize.
    // One entry is two adjacent longs in pawnTable, so a probe touches one cache line: [2i] the key,
    // [2i + 1] the data word (mg in bits 40..63, eg in bits 16..39, connected difference in bits 0..15, each two's
    // complement). 16 bytes per entry, so 1 MB = 65536 entries. The widths hold every value an override can produce.
    private static final int APPROX_PAWN_ENTRY_BYTES = 16;
    private static final int DEFAULT_PAWN_HASH_MB = 1;
    private int pawnTableSize;
    private int pawnTableMask;
    private long[] pawnTable;

    private static final int[] PHASE_WEIGHTS = new int[7];
    // Material values are owned by PieceSquareTables, which Board's incremental score reads as well.
    private static final int[] MG_MATERIAL = PieceSquareTables.MG_MATERIAL;
    private static final int[] EG_MATERIAL = PieceSquareTables.EG_MATERIAL;
    // HANGING_PENALTY is now read from EvalParams.HANGING_PENALTY (overrideable at startup).
    /**
     * Enable pawn-hash hit/miss statistics collection. Off by default (zero overhead);
     * enabled in NpsBenchmarkTest and similar diagnostic callers.
     */
    private boolean pawnHashStatsEnabled = false;
    private long pawnTableHits, pawnTableMisses;

    // Temporary attacker weights set during computeMobilityAndAttack(); one per side.
    // Safe: each Searcher owns its own Evaluator instance (single-threaded per search).
    private int  tempWhiteAttackWeight;
    private int  tempBlackAttackWeight;
    // D-2/D-3: bitboard of pieces (by square) that attack the exact enemy king ring.
    // Set during computeMobilityAndAttack(); consumed by hangingPenalty() via a single
    // branchless AND to suppress hanging penalty for mating-net pieces.
    private long tempWhiteKingRingAttackers;
    private long tempBlackKingRingAttackers;
    // King pressure: pieces that attack the enemy king zone, and the enemy king-ring squares they hit (summed).
    // Kept apart from the attack weight, which also decides the opposite-flank shield discount.
    private int  tempWhiteAttackers, tempWhiteRingHits;
    private int  tempBlackAttackers, tempBlackRingHits;
    // Piece attack bitboards (Knight/Bishop/Rook/Queen) accumulated during computeMobilityAndAttack().
    private long tempWhiteAttacks;
    private long tempBlackAttacks;

    // Mobility bonus per safe square (centipawns)
    private static final int[] MG_MOBILITY = new int[7];
    private static final int[] EG_MOBILITY = new int[7];
    // Baseline: subtract this many safe squares before applying bonus
    private static final int[] MOBILITY_BASELINE = new int[7];

    /**
     * Default immutable eval configuration built from the current tuned constants.
     * After a Texel tuning run, copy the new values here and commit.
     * Note: tempo is NOT included here — it is read from EvalParams.TEMPO directly at
     * evaluation time, consistent with all other overrideable EvalParams fields.
     */
    public static final EvalConfig DEFAULT_CONFIG = new EvalConfig(
        /* bishopPairMg/Eg   */ 29, 52,
        /* rook7thMg/Eg      */ 0, 32,
        /* rookOpenMg/Eg     */ 50, 0,
        /* rookSemiMg/Eg     */ 18, 19,
        /* knightOutpostMg/Eg*/ 40, 30,
        /* connectedPawnMg/Eg*/ 9, 4,
        /* backwardPawnMg/Eg */ 0, 0,
        /* rookBehindMg/Eg   */ 12, 4
    );

    private final EvalConfig config;

    // White outpost zone: ranks 4-6 for white (rows 2-4 in a8=0: bits 16-39)
    // Black outpost zone: ranks 3-5 for black (rows 3-5 in a8=0: bits 24-47)
    private static final long WHITE_OUTPOST_ZONE = 0x000000FFFFFF0000L;
    private static final long BLACK_OUTPOST_ZONE = 0x0000FFFFFF000000L;

    // Rank 7 bitboards (a8=0 convention): rank 7 = bits 8-15, rank 2 = bits 48-55
    private static final long WHITE_RANK_7 = 0x000000000000FF00L;
    private static final long BLACK_RANK_7 = 0x00FF000000000000L;
    private static final long FILE_MASK_BASE = 0x0101010101010101L;

    static {
        PHASE_WEIGHTS[Piece.Knight] = 1;
        PHASE_WEIGHTS[Piece.Bishop] = 1;
        PHASE_WEIGHTS[Piece.Rook]   = 2;
        PHASE_WEIGHTS[Piece.Queen]  = 4;

        MG_MOBILITY[Piece.Knight] = 7;
        MG_MOBILITY[Piece.Bishop] = 8;
        MG_MOBILITY[Piece.Rook]   = 7;
        MG_MOBILITY[Piece.Queen]  = 2;

        EG_MOBILITY[Piece.Knight] = 1;
        EG_MOBILITY[Piece.Bishop] = 3;
        EG_MOBILITY[Piece.Rook]   = 2;
        EG_MOBILITY[Piece.Queen]  = 6;

        MOBILITY_BASELINE[Piece.Knight] = 4;
        MOBILITY_BASELINE[Piece.Bishop] = 7;
        MOBILITY_BASELINE[Piece.Rook]   = 7;
        MOBILITY_BASELINE[Piece.Queen]  = 14;
    }

    /** Creates an Evaluator using the default tuned configuration. */
    public Evaluator() {
        this(DEFAULT_CONFIG);
    }

    /** Creates an Evaluator using a custom configuration (for testing only). */
    public Evaluator(EvalConfig config) {
        this.config = config;
        setPawnHashSizeMb(DEFAULT_PAWN_HASH_MB);
    }

    /**
     * Resizes the pawn hash table. Entry count is the largest power-of-two that
     * fits in {@code mb} megabytes. Clears the table and resets all stat counters.
     *
     * @param mb size in megabytes; clamped to [1, 256]
     */
    public void setPawnHashSizeMb(int mb) {
        int clampedMb = Math.max(1, Math.min(256, mb));
        long bytes = (long) clampedMb * 1024L * 1024L;
        int desiredEntries = (int) Math.min(bytes / APPROX_PAWN_ENTRY_BYTES, 1L << 24);
        int entryCount = 1;
        while (entryCount < desiredEntries) entryCount <<= 1;
        this.pawnTableSize = entryCount;
        this.pawnTableMask = entryCount - 1;
        this.pawnTable = new long[2 * entryCount];
        this.pawnTableHits = 0;
        this.pawnTableMisses = 0;
    }

    /** Enable pawn-hash statistics tracking (hits and misses). Resets counters to zero. */
    public void enablePawnHashStats() {
        this.pawnHashStatsEnabled = true;
        this.pawnTableHits = 0;
        this.pawnTableMisses = 0;
    }

    /** Returns the pawn-hash hit rate [0.0, 1.0]. Meaningful only when stats are enabled. */
    public double getPawnHashHitRate() {
        long total = pawnTableHits + pawnTableMisses;
        return total == 0 ? 0.0 : (double) pawnTableHits / total;
    }

    /** Returns raw miss count. Meaningful only when stats are enabled. */
    public long getPawnHashMisses() { return pawnTableMisses; }

    /** Returns the pawn hash table capacity (entry count). */
    public int getPawnTableSize() { return pawnTableSize; }

    public int evaluate(Board board) {
        // Material + PST scores are maintained incrementally in Board; read the cached values.
        int mgScore = board.getIncMgScore();
        int egScore = board.getIncEgScore();

        long allOccupancy = board.getWhiteOccupancy() | board.getBlackOccupancy();
        long whitePawnAtk = Attacks.whitePawnAttacks(board.getWhitePawns());
        long blackPawnAtk = Attacks.blackPawnAttacks(board.getBlackPawns());

        // Compute king zones for the merged mobility + attacker-weight pass.
        int wKingSq = board.getWhiteKing() != 0L ? Long.numberOfTrailingZeros(board.getWhiteKing()) : -1;
        int bKingSq = board.getBlackKing() != 0L ? Long.numberOfTrailingZeros(board.getBlackKing()) : -1;
        long wKingZone = wKingSq >= 0 ? KingSafety.WHITE_KING_ZONE[wKingSq] : 0L;
        long bKingZone = bKingSq >= 0 ? KingSafety.BLACK_KING_ZONE[bKingSq] : 0L;
        // Exact king rings (KING_ATTACKS) for D-3 attacker bitboard accumulation.
        long wKingRingExact = wKingSq >= 0 ? AttackTables.KING_ATTACKS[wKingSq] : 0L;
        long bKingRingExact = bKingSq >= 0 ? AttackTables.KING_ATTACKS[bKingSq] : 0L;

        // Single pass over each side's pieces: computes mobility AND counts how many
        // of those pieces attack the enemy king zone — eliminating the redundant attack
        // bitboard computations that previously happened in both computeMobilityPacked
        // and KingSafety.attackerPenalty (50% of all sliding-piece magic BB lookups saved).
        long whiteMobility = computeMobilityAndAttack(board, true,  allOccupancy, blackPawnAtk, bKingZone, bKingRingExact);
        long blackMobility = computeMobilityAndAttack(board, false, allOccupancy, whitePawnAtk, wKingZone, wKingRingExact);
        long attackedByWhite = tempWhiteAttacks | whitePawnAtk | wKingRingExact;
        long attackedByBlack = tempBlackAttacks | blackPawnAtk | bKingRingExact;

        mgScore += unpackMg(whiteMobility) - unpackMg(blackMobility);
        egScore += unpackEg(whiteMobility) - unpackEg(blackMobility);

        int pawnMg, pawnEg, connDiff;
        long pawnKey = board.getPawnZobristHash();
        int pawnSlot = ((int) pawnKey & pawnTableMask) << 1;
        if (pawnTable[pawnSlot] == pawnKey) {
            if (pawnHashStatsEnabled) pawnTableHits++;
            long data = pawnTable[pawnSlot + 1];
            pawnMg   = (int) (data >> 40);
            pawnEg   = (int) (data << 24 >> 40);
            connDiff = (short) data;
        } else {
            if (pawnHashStatsEnabled) pawnTableMisses++;
            long pawnStructure = PawnStructure.evaluatePacked(board.getWhitePawns(), board.getBlackPawns());
            pawnMg = PawnStructure.unpackMg(pawnStructure);
            pawnEg = PawnStructure.unpackEg(pawnStructure);
            connDiff = connectedPawnCount(board.getWhitePawns()) - connectedPawnCount(board.getBlackPawns());
            pawnTable[pawnSlot]     = pawnKey;
            pawnTable[pawnSlot + 1] = ((long) pawnMg << 40) | (((long) pawnEg << 16) & 0xFFFFFF0000L) | (connDiff & 0xFFFFL);
        }
        mgScore += pawnMg;
        egScore += pawnEg;

        // Passed pawns blocked by an enemy piece on the stop square lose part of the cached rank bonus.
        long blockedPasser = PawnStructure.blockedPasserPacked(board.getWhitePawns(), board.getBlackPawns(),
                board.getWhiteOccupancy(), board.getBlackOccupancy());
        mgScore += (int) (blockedPasser >> 32);
        egScore += (int) blockedPasser;

        mgScore += KingSafety.evaluatePawnShieldAndFiles(board, tempWhiteAttackWeight, tempBlackAttackWeight)
                 + KingSafety.safetyTablePenalty(tempWhiteAttackWeight)
                 - KingSafety.safetyTablePenalty(tempBlackAttackWeight);
        mgScore += kingPressure(board, wKingRingExact, bKingRingExact, whitePawnAtk, blackPawnAtk,
                attackedByWhite, attackedByBlack);

        // --- Bishop pair bonus ---
        if (Long.bitCount(board.getWhiteBishops()) >= 2) {
            mgScore += config.bishopPairMg();
            egScore += config.bishopPairEg();
        }
        if (Long.bitCount(board.getBlackBishops()) >= 2) {
            mgScore -= config.bishopPairMg();
            egScore -= config.bishopPairEg();
        }

        // --- Rook on 7th rank bonus ---
        int wRook7 = Long.bitCount(board.getWhiteRooks() & WHITE_RANK_7);
        int bRook7 = Long.bitCount(board.getBlackRooks() & BLACK_RANK_7);
        mgScore += (wRook7 - bRook7) * config.rook7thMg();
        egScore += (wRook7 - bRook7) * config.rook7thEg();

        // --- Rook on open / semi-open file bonus ---
        long wRookFilePacked = rookFilePacked(board.getWhiteRooks(), board.getWhitePawns(), board.getBlackPawns());
        long bRookFilePacked = rookFilePacked(board.getBlackRooks(), board.getBlackPawns(), board.getWhitePawns());
        mgScore += (int) (wRookFilePacked >> 32) - (int) (bRookFilePacked >> 32);
        egScore += (int) wRookFilePacked - (int) bRookFilePacked;

        // --- Knight outpost bonus ---
        int wOutpost = Long.bitCount(board.getWhiteKnights() & WHITE_OUTPOST_ZONE & ~blackPawnAtk);
        int bOutpost = Long.bitCount(board.getBlackKnights() & BLACK_OUTPOST_ZONE & ~whitePawnAtk);
        mgScore += (wOutpost - bOutpost) * config.knightOutpostMg();
        egScore += (wOutpost - bOutpost) * config.knightOutpostEg();

        // --- Connected pawn bonus ---
        mgScore += connDiff * config.connectedPawnMg();
        egScore += connDiff * config.connectedPawnEg();

        // --- Backward pawn penalty ---
        if (config.backwardPawnMg() != 0 || config.backwardPawnEg() != 0) {
            int wBack = backwardPawnCount(board.getWhitePawns(), board.getBlackPawns(), true);
            int bBack = backwardPawnCount(board.getBlackPawns(), board.getWhitePawns(), false);
            mgScore -= (wBack - bBack) * config.backwardPawnMg();
            egScore -= (wBack - bBack) * config.backwardPawnEg();
        }

        // --- Rook behind passed pawn bonus ---
        long rookBehindPacked = rookBehindPasserPacked(board.getWhiteRooks(), board.getBlackRooks(),
                board.getWhitePawns(), board.getBlackPawns());
        mgScore += (int) (rookBehindPacked >> 32);
        egScore += (int) rookBehindPacked;

        int phase = computePhase(board);
        egScore += MopUp.evaluate(board, phase);
        int score = (mgScore * phase + egScore * (TOTAL_PHASE - phase)) / TOTAL_PHASE;

        // --- Piece attacked by pawn penalty: full weight in opening/MG (phase >= 5),
        //     linear taper to 0 below that threshold (~20% of TOTAL_PHASE). ---
        score += (pieceAttackedByPawnRelative(board, whitePawnAtk, blackPawnAtk, allOccupancy,
                         attackedByWhite, attackedByBlack)
                 * Math.min(TOTAL_PHASE, phase * 5)) / TOTAL_PHASE;

        // --- Tempo bonus (applied after phase interpolation) ---
        // Read from EvalParams.TEMPO directly so runtime --param-overrides are picked up.
        score += Piece.isWhite(board.getActiveColor()) ? EvalParams.TEMPO : -EvalParams.TEMPO;

        // --- Hanging piece penalty (undefended attacked non-king pieces) ---
        score += hangingPenalty(board, attackedByWhite, attackedByBlack);

        // --- King and pawn against king: exact win or draw ---
        score = Kpk.adjust(allOccupancy, board.getWhiteKing(), board.getBlackKing(), board.getWhitePawns(),
                board.getBlackPawns(), Piece.isWhite(board.getActiveColor()), score);

        return Piece.isWhite(board.getActiveColor()) ? score : -score;
    }

    /**
     * Returns a human-readable breakdown of every evaluation term for the given position.
     * Each line is independent; the caller (UCI handler) prefixes them with "info string ".
     * Values are white-positive centipawns unless noted; the final line is side-to-move relative.
     */
    public String explainEval(Board board) {
        int mgMat = board.getIncMgScore();
        int egMat = board.getIncEgScore();

        long allOcc       = board.getWhiteOccupancy() | board.getBlackOccupancy();
        long whitePawnAtk = Attacks.whitePawnAttacks(board.getWhitePawns());
        long blackPawnAtk = Attacks.blackPawnAttacks(board.getBlackPawns());

        int wKingSq = board.getWhiteKing() != 0L ? Long.numberOfTrailingZeros(board.getWhiteKing()) : -1;
        int bKingSq = board.getBlackKing() != 0L ? Long.numberOfTrailingZeros(board.getBlackKing()) : -1;
        long wKingZone    = wKingSq >= 0 ? KingSafety.WHITE_KING_ZONE[wKingSq] : 0L;
        long bKingZone    = bKingSq >= 0 ? KingSafety.BLACK_KING_ZONE[bKingSq] : 0L;
        long wKingRing    = wKingSq >= 0 ? AttackTables.KING_ATTACKS[wKingSq]  : 0L;
        long bKingRing    = bKingSq >= 0 ? AttackTables.KING_ATTACKS[bKingSq]  : 0L;

        long whiteMob = computeMobilityAndAttack(board, true,  allOcc, blackPawnAtk, bKingZone, bKingRing);
        long blackMob = computeMobilityAndAttack(board, false, allOcc, whitePawnAtk, wKingZone, wKingRing);
        long attackedByWhite = tempWhiteAttacks | whitePawnAtk | wKingRing;
        long attackedByBlack = tempBlackAttacks | blackPawnAtk | bKingRing;
        int mobMg = unpackMg(whiteMob) - unpackMg(blackMob);
        int mobEg = unpackEg(whiteMob) - unpackEg(blackMob);

        int[] ps = PawnStructure.evaluate(board.getWhitePawns(), board.getBlackPawns());
        int pawnMg = ps[0], pawnEg = ps[1];
        int[] pp = PawnStructure.passedPawnResult(board.getWhitePawns(), board.getBlackPawns());

        int kingSafetyMg = KingSafety.evaluatePawnShieldAndFiles(board, tempWhiteAttackWeight, tempBlackAttackWeight)
                         + KingSafety.safetyTablePenalty(tempWhiteAttackWeight)
                         - KingSafety.safetyTablePenalty(tempBlackAttackWeight);
        int pressureMg = kingPressure(board, wKingRing, bKingRing, whitePawnAtk, blackPawnAtk,
                attackedByWhite, attackedByBlack);

        EvalConfig cfg = this.config;
        int bpMg = 0, bpEg = 0;
        if (Long.bitCount(board.getWhiteBishops()) >= 2) { bpMg += cfg.bishopPairMg(); bpEg += cfg.bishopPairEg(); }
        if (Long.bitCount(board.getBlackBishops()) >= 2) { bpMg -= cfg.bishopPairMg(); bpEg -= cfg.bishopPairEg(); }

        int wRook7 = Long.bitCount(board.getWhiteRooks() & WHITE_RANK_7);
        int bRook7 = Long.bitCount(board.getBlackRooks() & BLACK_RANK_7);
        int r7Mg = (wRook7 - bRook7) * cfg.rook7thMg();
        int r7Eg = (wRook7 - bRook7) * cfg.rook7thEg();

        long wRookFile = rookFilePacked(board.getWhiteRooks(), board.getWhitePawns(), board.getBlackPawns());
        long bRookFile = rookFilePacked(board.getBlackRooks(), board.getBlackPawns(), board.getWhitePawns());
        int rfMg = (int)(wRookFile >> 32) - (int)(bRookFile >> 32);
        int rfEg = (int) wRookFile        - (int) bRookFile;

        int wOut = Long.bitCount(board.getWhiteKnights() & WHITE_OUTPOST_ZONE & ~blackPawnAtk);
        int bOut = Long.bitCount(board.getBlackKnights() & BLACK_OUTPOST_ZONE & ~whitePawnAtk);
        int outMg = (wOut - bOut) * cfg.knightOutpostMg();
        int outEg = (wOut - bOut) * cfg.knightOutpostEg();

        int wConn = connectedPawnCount(board.getWhitePawns());
        int bConn = connectedPawnCount(board.getBlackPawns());
        int cpMg = (wConn - bConn) * cfg.connectedPawnMg();
        int cpEg = (wConn - bConn) * cfg.connectedPawnEg();

        int backMg = 0, backEg = 0;
        if (cfg.backwardPawnMg() != 0 || cfg.backwardPawnEg() != 0) {
            int wBack = backwardPawnCount(board.getWhitePawns(), board.getBlackPawns(), true);
            int bBack = backwardPawnCount(board.getBlackPawns(), board.getWhitePawns(), false);
            backMg = -(wBack - bBack) * cfg.backwardPawnMg();
            backEg = -(wBack - bBack) * cfg.backwardPawnEg();
        }

        long rookBehind = rookBehindPasserPacked(board.getWhiteRooks(), board.getBlackRooks(),
                board.getWhitePawns(), board.getBlackPawns());
        int rbMg = (int)(rookBehind >> 32);
        int rbEg = (int) rookBehind;

        long blockedPasser = PawnStructure.blockedPasserPacked(board.getWhitePawns(), board.getBlackPawns(),
                board.getWhiteOccupancy(), board.getBlackOccupancy());
        int blkMg = (int) (blockedPasser >> 32);
        int blkEg = (int) blockedPasser;

        int totalMg = mgMat + mobMg + pawnMg + blkMg + kingSafetyMg + pressureMg + bpMg + r7Mg + rfMg + outMg + cpMg + backMg + rbMg;
        int totalEg = egMat + mobEg + pawnEg + blkEg + bpEg + r7Eg + rfEg + outEg + cpEg + backEg + rbEg;

        int phase = computePhase(board);
        int mopUp = MopUp.evaluate(board, phase);
        int interpolated = (totalMg * phase + (totalEg + mopUp) * (TOTAL_PHASE - phase)) / TOTAL_PHASE;

        int papTaper = Math.min(TOTAL_PHASE, phase * 5);
        int pap = (pieceAttackedByPawnRelative(board, whitePawnAtk, blackPawnAtk, allOcc,
                attackedByWhite, attackedByBlack) * papTaper) / TOTAL_PHASE;

        int tempo = Piece.isWhite(board.getActiveColor()) ? EvalParams.TEMPO : -EvalParams.TEMPO;
        int hanging = hangingPenalty(board, attackedByWhite, attackedByBlack);

        int terms = interpolated + pap + tempo + hanging;
        int rawScore = Kpk.adjust(allOcc, board.getWhiteKing(), board.getBlackKing(), board.getWhitePawns(),
                board.getBlackPawns(), Piece.isWhite(board.getActiveColor()), terms);
        int finalScore = Piece.isWhite(board.getActiveColor()) ? rawScore : -rawScore;

        String fmt = "  %-18s mg=%+5d  eg=%+5d";
        String fmtFlat = "  %-18s %+d cp";
        StringBuilder sb = new StringBuilder();
        sb.append("--- eval breakdown (white positive, cp) ---\n");
        sb.append(String.format(fmt, "material+PST",    mgMat,       egMat)).append('\n');
        sb.append(String.format(fmt, "mobility",        mobMg,       mobEg)).append('\n');
        sb.append(String.format(fmt, "pawn structure",  pawnMg,      pawnEg)).append('\n');
        sb.append(String.format(fmt, "  passed pawns",  pp[0],       pp[1])).append('\n');
        sb.append(String.format(fmt, "  blocked passers", blkMg,        blkEg)).append('\n');
        sb.append(String.format(fmt, "king safety",     kingSafetyMg, 0)).append('\n');
        sb.append(String.format(fmt, "king pressure",   pressureMg,  0)).append('\n');
        sb.append(String.format(fmt, "bishop pair",     bpMg,        bpEg)).append('\n');
        sb.append(String.format(fmt, "rook on 7th",     r7Mg,        r7Eg)).append('\n');
        sb.append(String.format(fmt, "rook on file",    rfMg,        rfEg)).append('\n');
        sb.append(String.format(fmt, "knight outpost",  outMg,       outEg)).append('\n');
        sb.append(String.format(fmt, "connected pawns", cpMg,        cpEg)).append('\n');
        sb.append(String.format(fmt, "backward pawns",  backMg,      backEg)).append('\n');
        sb.append(String.format(fmt, "rook/passer",     rbMg,        rbEg)).append('\n');
        sb.append(String.format("  %-18s mg=%+5d  eg=%+5d  phase=%d/%d\n",
                "totals", totalMg, totalEg, phase, TOTAL_PHASE));
        sb.append(String.format(fmtFlat, "interpolated", interpolated)).append('\n');
        sb.append(String.format(fmtFlat, "pawn-atk taper", pap)).append('\n');
        sb.append(String.format(fmtFlat, "tempo", tempo)).append('\n');
        sb.append(String.format(fmtFlat, "hanging", hanging)).append('\n');
        sb.append(String.format(fmtFlat, "KPK table", rawScore - terms)).append('\n');
        sb.append(String.format("  %-18s %+d cp  (side-to-move relative)", "final", finalScore));
        return sb.toString();
    }

        /**
         * Relative piece-attacked-by-pawn term (white-positive):
         * {@code (whiteCount - blackCount) * PIECE_ATTACKED_BY_PAWN_MG}.
         *
         * <p>Each count is the number of minor pieces/rooks attacked by enemy pawns with
         * at most one safe retreat square. The parameter is a signed score per such piece
         * (negative is a penalty), the same way the tuner applies it.
         */
        private int pieceAttackedByPawnRelative(Board board, long whitePawnAtk, long blackPawnAtk,
                            long allOcc, long attackedByWhite, long attackedByBlack) {
        int whiteCount = countPiecesAtkByPawnWithFewRetreats(
                board.getWhiteKnights(), board.getWhiteBishops(), board.getWhiteRooks(),
                blackPawnAtk, allOcc, board.getWhiteOccupancy(), attackedByBlack);
        int blackCount = countPiecesAtkByPawnWithFewRetreats(
                board.getBlackKnights(), board.getBlackBishops(), board.getBlackRooks(),
                whitePawnAtk, allOcc, board.getBlackOccupancy(), attackedByWhite);

        return (whiteCount - blackCount) * EvalParams.PIECE_ATTACKED_BY_PAWN_MG;
    }

    /**
     * Counts knights, bishops, and rooks in {@code knights|bishops|rooks} that are
     * simultaneously attacked by an enemy pawn ({@code enemyPawnAtk}) and have at most
     * one safe retreat square.  A safe retreat is any square the piece can legally reach
     * that is not occupied by a friendly piece and not controlled by the enemy.
     */
    private static int countPiecesAtkByPawnWithFewRetreats(long knights, long bishops, long rooks,
                                                            long enemyPawnAtk, long allOcc,
                                                            long friendly, long enemyAtk) {
        int count = 0;
        long temp = knights & enemyPawnAtk;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            long safe = Attacks.knightAttacks(sq) & ~friendly & ~enemyAtk;
            if (Long.bitCount(safe) <= 1) count++;
            temp &= temp - 1;
        }
        temp = bishops & enemyPawnAtk;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            long safe = Attacks.bishopAttacks(sq, allOcc) & ~friendly & ~enemyAtk;
            if (Long.bitCount(safe) <= 1) count++;
            temp &= temp - 1;
        }
        temp = rooks & enemyPawnAtk;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            long safe = Attacks.rookAttacks(sq, allOcc) & ~friendly & ~enemyAtk;
            if (Long.bitCount(safe) <= 1) count++;
            temp &= temp - 1;
        }
        return count;
    }

    /**
     * Penalty for non-king pieces that are attacked and not defended (bitboard form).
     * Uses pre-accumulated attack bitboards from {@code computeMobilityAndAttack()}
     * combined with pawn and king attacks, avoiding redundant {@code Board.recomputeAttackedSquares()}.
     * Returns a white-positive score: negative if white has hanging pieces, positive if black does.
     *
     * <p>Suppression rule (Issue #138): do not apply the penalty to an undefended piece that
     * is attacking a square in the enemy king ring (squares adjacent to the enemy king) when
     * the enemy king has ≤1 safe escape square. Such pieces are typically part of a mating net
     * (e.g. a knight on g4 covering h2 as part of a forced mate sequence).
     */
    private int hangingPenalty(Board board, long attackedByWhite, long attackedByBlack) {
        long whiteNonKing = board.getWhiteOccupancy() & ~board.getWhiteKing();
        long blackNonKing = board.getBlackOccupancy() & ~board.getBlackKing();
        long whiteHanging = whiteNonKing & attackedByBlack & ~attackedByWhite;
        long blackHanging = blackNonKing & attackedByWhite & ~attackedByBlack;

        // Suppress penalty for white pieces that are attacking a trapped black king.
        long bKingBb = board.getBlackKing();
        if (bKingBb != 0L && whiteHanging != 0L) {
            int  bKingSq   = Long.numberOfTrailingZeros(bKingBb);
            long bKingRing = AttackTables.KING_ATTACKS[bKingSq];
            int  bEscapes  = Long.bitCount(bKingRing
                    & ~board.getBlackOccupancy() & ~attackedByWhite);
            if (bEscapes <= 1) {
                // D-2/D-3: suppress hanging penalty for pieces that actively attack
                // the trapped king ring, using the precomputed attacker bitboard
                // from computeMobilityAndAttack().  Single branchless AND replaces
                // the former per-piece while-loop.
                whiteHanging &= ~tempWhiteKingRingAttackers;
            }
        }

        // Suppress penalty for black pieces that are attacking a trapped white king.
        long wKingBb = board.getWhiteKing();
        if (wKingBb != 0L && blackHanging != 0L) {
            int  wKingSq   = Long.numberOfTrailingZeros(wKingBb);
            long wKingRing = AttackTables.KING_ATTACKS[wKingSq];
            int  wEscapes  = Long.bitCount(wKingRing
                    & ~board.getWhiteOccupancy() & ~attackedByBlack);
            if (wEscapes <= 1) {
                // D-2/D-3: symmetric suppression for black (see white block above)
                blackHanging &= ~tempBlackKingRingAttackers;
            }
        }

        return (Long.bitCount(blackHanging) - Long.bitCount(whiteHanging)) * EvalParams.HANGING_PENALTY;
    }

    /**
     * Returns a 2-element array: [0] = white packed MG/EG, [1] = black packed MG/EG.
     * Each element packs MG score in the upper 32 bits and EG score in the lower 32 bits.
     * @deprecated Inlined in evaluate() to eliminate heap allocation. Kept only for test helpers.
     */
    private long rookFilePacked(long rooks, long friendlyPawns, long enemyPawns) {
        int mg = 0, eg = 0;
        long temp = rooks;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            int file = sq % 8;
            long fileMask = FILE_MASK_BASE << file;
            if ((friendlyPawns & fileMask) == 0) {
                if ((enemyPawns & fileMask) == 0) {
                    mg += config.rookOpenFileMg();
                    eg += config.rookOpenFileEg();
                } else {
                    mg += config.rookSemiOpenFileMg();
                    eg += config.rookSemiOpenFileEg();
                }
            }
            temp &= temp - 1;
        }
        return ((long) mg << 32) | (eg & 0xFFFFFFFFL);
    }

    /**
     * Single-pass: computes piece mobility for {@code white} AND counts how many of those
     * pieces attack {@code enemyKingZone} (for the king-safety attacker-weight penalty).
     *
     * <p>This replaces the old separate {@code computeMobilityPacked} + {@code KingSafety.attackerPenalty}
     * pair.  Previously each piece's attack bitboard was computed twice per {@code evaluate()} call —
     * once for mobility, once for king safety.  The merged loop computes it once and reuses it
     * for both purposes, eliminating ~50% of all sliding-piece magic bitboard lookups.
     *
     * <p>Side effect: stores the accumulated attacker weight in {@code tempWhiteAttackWeight}
     * (when {@code white=true}) or {@code tempBlackAttackWeight} (when {@code white=false}).
     */
    private long computeMobilityAndAttack(Board board, boolean white, long allOccupancy,
                                          long enemyPawnAttacks, long enemyKingZone,
                                          long enemyKingRing) {
        long friendly = white ? board.getWhiteOccupancy() : board.getBlackOccupancy();
        long safeMask = ~friendly & ~enemyPawnAttacks;
        int mgMob = 0, egMob = 0, atkWeight = 0, attackers = 0, ringHits = 0;
        long kingRingAttackers = 0L;
        long pieceAttacks = 0L;

        // Knights
        long pieces = white ? board.getWhiteKnights() : board.getBlackKnights();
        while (pieces != 0) {
            int sq = Long.numberOfTrailingZeros(pieces);
            long attacks = Attacks.knightAttacks(sq);
            pieceAttacks |= attacks;
            int delta = Long.bitCount(attacks & safeMask) - MOBILITY_BASELINE[Piece.Knight];
            mgMob += delta * MG_MOBILITY[Piece.Knight];
            egMob += delta * EG_MOBILITY[Piece.Knight];
            if ((attacks & enemyKingZone) != 0) {
                atkWeight += EvalParams.ATK_WEIGHT_KNIGHT;
                attackers++;
            }
            long ring = attacks & enemyKingRing;
            if (ring != 0L) {
                kingRingAttackers |= (1L << sq);
                ringHits += Long.bitCount(ring);
            }
            pieces &= pieces - 1;
        }

        // Bishops
        pieces = white ? board.getWhiteBishops() : board.getBlackBishops();
        while (pieces != 0) {
            int sq = Long.numberOfTrailingZeros(pieces);
            long attacks = Attacks.bishopAttacks(sq, allOccupancy);
            pieceAttacks |= attacks;
            int delta = Long.bitCount(attacks & safeMask) - MOBILITY_BASELINE[Piece.Bishop];
            mgMob += delta * MG_MOBILITY[Piece.Bishop];
            egMob += delta * EG_MOBILITY[Piece.Bishop];
            if ((attacks & enemyKingZone) != 0) {
                atkWeight += EvalParams.ATK_WEIGHT_BISHOP;
                attackers++;
            }
            long ring = attacks & enemyKingRing;
            if (ring != 0L) {
                kingRingAttackers |= (1L << sq);
                ringHits += Long.bitCount(ring);
            }
            pieces &= pieces - 1;
        }

        // Rooks
        pieces = white ? board.getWhiteRooks() : board.getBlackRooks();
        while (pieces != 0) {
            int sq = Long.numberOfTrailingZeros(pieces);
            long attacks = Attacks.rookAttacks(sq, allOccupancy);
            pieceAttacks |= attacks;
            int delta = Long.bitCount(attacks & safeMask) - MOBILITY_BASELINE[Piece.Rook];
            mgMob += delta * MG_MOBILITY[Piece.Rook];
            egMob += delta * EG_MOBILITY[Piece.Rook];
            if ((attacks & enemyKingZone) != 0) {
                atkWeight += EvalParams.ATK_WEIGHT_ROOK;
                attackers++;
            }
            long ring = attacks & enemyKingRing;
            if (ring != 0L) {
                kingRingAttackers |= (1L << sq);
                ringHits += Long.bitCount(ring);
            }
            pieces &= pieces - 1;
        }

        // Queens
        pieces = white ? board.getWhiteQueens() : board.getBlackQueens();
        while (pieces != 0) {
            int sq = Long.numberOfTrailingZeros(pieces);
            long attacks = Attacks.queenAttacks(sq, allOccupancy);
            pieceAttacks |= attacks;
            int delta = Long.bitCount(attacks & safeMask) - MOBILITY_BASELINE[Piece.Queen];
            mgMob += delta * MG_MOBILITY[Piece.Queen];
            egMob += delta * EG_MOBILITY[Piece.Queen];
            if ((attacks & enemyKingZone) != 0) {
                atkWeight += EvalParams.ATK_WEIGHT_QUEEN;
                attackers++;
            }
            long ring = attacks & enemyKingRing;
            if (ring != 0L) {
                kingRingAttackers |= (1L << sq);
                ringHits += Long.bitCount(ring);
            }
            pieces &= pieces - 1;
        }

        if (white) {
            tempWhiteAttackWeight      = atkWeight;
            tempWhiteKingRingAttackers = kingRingAttackers;
            tempWhiteAttackers         = attackers;
            tempWhiteRingHits          = ringHits;
            tempWhiteAttacks           = pieceAttacks;
        } else {
            tempBlackAttackWeight      = atkWeight;
            tempBlackKingRingAttackers = kingRingAttackers;
            tempBlackAttackers         = attackers;
            tempBlackRingHits          = ringHits;
            tempBlackAttacks           = pieceAttacks;
        }
        return packMobility(mgMob, egMob);
    }

    /** {@link KingSafety#pressure} of both sides, white minus black. Needs the counters of computeMobilityAndAttack(). */
    private int kingPressure(Board board, long wKingRing, long bKingRing, long whitePawnAtk, long blackPawnAtk,
                             long attackedByWhite, long attackedByBlack) {
        int weakAtBlack = Long.bitCount(bKingRing & attackedByWhite & ~(tempBlackAttacks | blackPawnAtk));
        int weakAtWhite = Long.bitCount(wKingRing & attackedByBlack & ~(tempWhiteAttacks | whitePawnAtk));
        return KingSafety.pressure(tempWhiteAttackers, board.getWhiteQueens() != 0L, tempWhiteRingHits, weakAtBlack)
             - KingSafety.pressure(tempBlackAttackers, board.getBlackQueens() != 0L, tempBlackRingHits, weakAtWhite);
    }

    private static long packMobility(int mg, int eg) {
        return (((long) mg) << 32) | (eg & 0xffffffffL);
    }

    private static int unpackMg(long packed) {
        return (int) (packed >> 32);
    }

    private static int unpackEg(long packed) {
        return (int) packed;
    }

    int computePhase(Board board) {
        int phase = 0;
        phase += Long.bitCount(board.getWhiteKnights() | board.getBlackKnights()) * PHASE_WEIGHTS[Piece.Knight];
        phase += Long.bitCount(board.getWhiteBishops() | board.getBlackBishops()) * PHASE_WEIGHTS[Piece.Bishop];
        phase += Long.bitCount(board.getWhiteRooks()   | board.getBlackRooks())   * PHASE_WEIGHTS[Piece.Rook];
        phase += Long.bitCount(board.getWhiteQueens()   | board.getBlackQueens())  * PHASE_WEIGHTS[Piece.Queen];
        return Math.min(phase, TOTAL_PHASE);
    }

    public static int mgMaterialValue(int pieceType) {
        return MG_MATERIAL[pieceType];
    }

    public static int egMaterialValue(int pieceType) {
        return EG_MATERIAL[pieceType];
    }

    private static final long NOT_A_FILE = ~0x0101010101010101L;
    private static final long NOT_H_FILE = ~0x8080808080808080L;

    /** Count pawns that have a friendly neighbor on an adjacent file (same row ± 1 row). */
    private static int connectedPawnCount(long pawns) {
        // A pawn is connected if it attacks a friendly pawn, or a friendly pawn attacks it
        long attacks = ((pawns & NOT_A_FILE) >>> 1) | ((pawns & NOT_H_FILE) << 1);
        // Also count supporters one rank behind/ahead (diagonal support), all four diagonals.
        // Issue #213: the two >>>7/<<9 terms were previously duplicated as <<7/>>>9 with the
        // wrong file mask, which silently dropped the up-right/down-right diagonal entirely
        // and produced file-wraparound noise instead -- breaking eval color-symmetry for any
        // position where that noise didn't cancel out between the two colors.
        attacks |= ((pawns & NOT_A_FILE) >>> 9) | ((pawns & NOT_H_FILE) >>> 7)
                 | ((pawns & NOT_A_FILE) << 7)  | ((pawns & NOT_H_FILE) << 9);
        return Long.bitCount(pawns & attacks);
    }

    /**
     * Count backward pawns: a pawn is backward if it cannot safely advance (the stop square
     * is attacked by an enemy pawn) and has no supporting pawn on an adjacent file at the
     * same rank or behind it.  Isolated pawns (no adjacent-file neighbours at all) are
     * excluded because they already receive the isolated-pawn penalty.
     */
    private static int backwardPawnCount(long friendly, long enemy, boolean white) {
        long enemyAtk = white ? Attacks.blackPawnAttacks(enemy) : Attacks.whitePawnAttacks(enemy);
        long temp = friendly;
        int count = 0;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            int file = sq % 8;
            long adjFiles = 0L;
            if (file > 0) adjFiles |= FILE_MASK_BASE << (file - 1);
            if (file < 7) adjFiles |= FILE_MASK_BASE << (file + 1);
            long adjFriendly = friendly & adjFiles;
            // Isolated pawns are already penalised separately; do not double-count.
            if (adjFriendly != 0L) {
                if (white) {
                    // Support: adjacent-file pawn at same rank or behind (row >= current row).
                    long support = adjFriendly & (-1L << ((sq / 8) * 8));
                    int stopSq = sq - 8;
                    if (stopSq >= 0 && support == 0L && (enemyAtk & (1L << stopSq)) != 0) count++;
                } else {
                    // Support: adjacent-file pawn at same rank or behind (row <= current row).
                    long support = adjFriendly & (-1L >>> ((7 - sq / 8) * 8));
                    int stopSq = sq + 8;
                    if (stopSq < 64 && support == 0L && (enemyAtk & (1L << stopSq)) != 0) count++;
                }
            }
            temp &= temp - 1;
        }
        return count;
    }

    /**
     * Score rook-behind-passed-pawn bonus. Returns net score (white - black) packed as
     * mg in the upper 32 bits and eg in the lower 32 bits; avoids int[] heap allocation.
     */
    private long rookBehindPasserPacked(long whiteRooks, long blackRooks,
                                        long whitePawns, long blackPawns) {
        int mg = 0, eg = 0;
        // White rooks behind white passers
        long temp = whiteRooks;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            long fileMask = FILE_MASK_BASE << (sq % 8);
            // Passed white pawn: on same file, ahead of rook (lower row in a8=0 = higher rank)
            long passedOnFile = whitePawns & fileMask & ((1L << sq) - 1);
            while (passedOnFile != 0) {
                int psq = Long.numberOfTrailingZeros(passedOnFile);
                // Check if this pawn is actually passed (no enemy pawn blocking ahead)
                if ((blackPawns & fileMask & ((1L << psq) - 1)) == 0) {
                    mg += config.rookBehindPasserMg();
                    eg += config.rookBehindPasserEg();
                }
                passedOnFile &= passedOnFile - 1;
            }
            temp &= temp - 1;
        }
        // Black rooks behind black passers (black advances toward higher rows in a8=0)
        temp = blackRooks;
        while (temp != 0) {
            int sq = Long.numberOfTrailingZeros(temp);
            long fileMask = FILE_MASK_BASE << (sq % 8);
            long passedOnFile = blackPawns & fileMask & ~((1L << sq) - 1) & ~(1L << sq);
            while (passedOnFile != 0) {
                int psq = Long.numberOfTrailingZeros(passedOnFile);
                if ((whitePawns & fileMask & ~((1L << psq) - 1) & ~(1L << psq)) == 0) {
                    mg -= config.rookBehindPasserMg();
                    eg -= config.rookBehindPasserEg();
                }
                passedOnFile &= passedOnFile - 1;
            }
            temp &= temp - 1;
        }
        return ((long) mg << 32) | (eg & 0xFFFFFFFFL);
    }
}
