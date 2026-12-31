package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Arrays;

/**
 * NNUE evaluator: dual-perspective accumulator maintained incrementally across the
 * search tree via {@link FeatureExtractor}, scored through a shared, immutable
 * {@link NnueNetwork}.
 *
 * <p><b>Non-negotiable per-thread ownership (Phase B plan):</b> one instance per
 * {@code Searcher}, never shared across Lazy SMP helper threads. The accumulator
 * stack below is mutable per-search state; only {@link #network} is safe to share.
 *
 * <p>The accumulator stack is a preallocated pool indexed by a stack pointer — the
 * same idiom {@code Board} uses for its own {@code unmakePool}/{@code unmakeSP} — so
 * {@link #onMake}/{@link #onUnmake} allocate nothing. {@code this} implements
 * {@link FeatureExtractor.ChangeVisitor} directly (rather than an anonymous/lambda
 * visitor per call) for the same reason: zero allocation in the hot path.
 */
public final class NnueEvaluator implements EvaluatorStrategy, FeatureExtractor.ChangeVisitor {

    private static final Logger LOG = LoggerFactory.getLogger(NnueEvaluator.class);

    // Board's initial pool length. This stack starts at the search root and holds only
    // search plies, so it does not grow with the game the way Board's arrays do.
    private static final int ACCUMULATOR_POOL_SIZE = Board.UNMAKE_POOL_SIZE;

    /** The largest absolute score a version 2 network can return, well below the mate score. */
    static final int SCORE_BOUND = 30_000;

    // PR C-3 (issue #187): "~1-in-256" sampled rebuild assertion. Deterministic, not
    // RNG-driven — a fixed period gives a hard bound on how stale a desync can go
    // undetected, and avoids the test flakiness the plan's own risk review flagged
    // for a probabilistic firing rate.
    //
    // CLAUDE.md §3's no-hot-path-allocation rule has one sanctioned, scoped exception
    // here: the sampled call allocates via verifyAgainstRebuild (PR C-1's existing
    // public API — not reimplemented here to avoid duplicating it or widening its
    // frozen signature). Issue #187 explicitly asks for exactly this comparison.
    // Zero-overhead-when-disabled is what §3 actually protects for production use;
    // that's proven both structurally (every debug code path is behind `if
    // (debugMode)`, defaulting false) and empirically (NnueEvaluatorDebugModeTest's
    // debugModeDisabledNeverLogsEvenWithCorruption; bench with NnueDebug unset —
    // its default — reproduced the pre-PR node count exactly, see PR C-3's commit).
    private static final int DEBUG_ASSERTION_SAMPLE_PERIOD = 256;

    private final NnueNetwork network;
    // Scores the endings Classical has exact or specialised knowledge of (see classicalOwns). Per instance, so per
    // thread like the accumulators; it allocates only its own small pawn table, once.
    private final ClassicalEvaluator classical = new ClassicalEvaluator();
    private final int width;
    private final short[][] whiteAcc;
    private final short[][] blackAcc;
    private final boolean debugMode;
    // Set by reset, which the search calls with every new root.
    private boolean rootIsRookAndBishopAgainstRook;
    private int sp; // next-to-read index (top of stack); mirrors Board's unmakeSP convention pre-decrement
    private int onMakeCount; // only read/written when debugMode — sampling cadence for the rebuild assertion

    // Issue #216: cumulative onMake/onUnmake wall-clock cost, gated behind its own
    // flag (separate from debugMode -- a distinct concern, timing vs. correctness
    // assertions) so the nanoTime() calls add zero overhead unless a caller
    // explicitly opts in via enableAccumulatorTiming(). Monotonic for this
    // instance's lifetime; callers wanting a single search's contribution take a
    // before/after delta (see Searcher's own use of this).
    private final boolean vectorDot;
    /** The output weights widened to int for the vector kernel; null when the scalar kernel runs. */
    private final int[] outWeightsInt;
    // The output head, fixed per network and decided once here, not per call.
    private final boolean screlu;
    private final int outputBuckets;
    private final int qa;
    private final long outputScale;
    /** QA * QB for clipped ReLU, QA * QA * QB for squared: the one divisor of the final truncating division. */
    private final long scoreDivisor;
    /** Multiplies a bucket's bias so that it joins the sum at the activation's scale: 1, or QA when squared. */
    private final long biasFactor;
    /** Only format version 2 networks are bounded; a version 1 score keeps its plain narrowing cast. */
    private final boolean scoreBounded;
    private boolean accumulatorTimingEnabled;
    private long accumulatorNanos;

    public NnueEvaluator(NnueNetwork network) {
        this(network, false);
    }

    /**
     * @param debugMode when {@code true}, enables the sampled incremental-vs-rebuild
     * assertion and stack-depth bounds check inside {@link #onMake} (PR C-3, issue
     * #187). Both are gated entirely behind this flag — zero overhead when {@code
     * false}, since the {@code if (debugMode)} checks in {@link #onMake} are the only
     * added cost and never execute their bodies.
     */
    public NnueEvaluator(NnueNetwork network, boolean debugMode) {
        this.network = network;
        this.width = network.hiddenWidth();
        this.whiteAcc = new short[ACCUMULATOR_POOL_SIZE][width];
        this.blackAcc = new short[ACCUMULATOR_POOL_SIZE][width];
        this.sp = 0;
        this.debugMode = debugMode;
        this.screlu = network.activation() == NnueNetwork.Activation.SCRELU;
        this.outputBuckets = network.outputBuckets();
        this.qa = network.qa();
        this.outputScale = network.outputScale();
        this.biasFactor = screlu ? qa : 1L;
        this.scoreDivisor = biasFactor * qa * network.qb();
        this.scoreBounded = network.formatVersion() >= 2;
        int intFactor = screlu ? qa * qa : qa; // qa <= 32767, so qa * qa fits an int
        // Short-circuit order matters: NnueAccumulatorVectorOps may only load when the vector module is present.
        this.vectorDot = VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED
                && dotFitsInt(network.outputWeights(), width, intFactor);
        this.outWeightsInt = vectorDot ? NnueAccumulatorVectorOps.widen(network.outputWeights()) : null;
    }

    @Override
    public void reset(Board board) {
        sp = 0;
        rebuild(board, Piece.White, whiteAcc[0]);
        rebuild(board, Piece.Black, blackAcc[0]);
        rootIsRookAndBishopAgainstRook = isRookAndBishopAgainstRook(board);
    }

    private void rebuild(Board board, int perspectiveColor, short[] target) {
        System.arraycopy(network.ftBiases(), 0, target, 0, width);
        short[] weights = network.ftWeights();
        FeatureExtractor.forEachPiece(board, (pieceColor, pieceType, square) -> {
            int feature = FeatureExtractor.featureIndex(perspectiveColor, pieceColor, pieceType, square);
            addFeature(target, feature, weights);
        });
    }

    @Override
    public void onMake(Board board, int move, int capturedPiece) {
        long start = accumulatorTimingEnabled ? System.nanoTime() : 0L;
        if (debugMode) {
            assertStackBounds();
        }
        int parent = sp;
        int child = sp + 1;
        sp = child;
        applyFusedMoveDelta(board, move, capturedPiece, whiteAcc[parent], whiteAcc[child],
                blackAcc[parent], blackAcc[child]);
        if (debugMode && ++onMakeCount % DEBUG_ASSERTION_SAMPLE_PERIOD == 0) {
            assertIncrementalMatchesRebuild(board);
        }
        if (accumulatorTimingEnabled) {
            accumulatorNanos += System.nanoTime() - start;
        }
    }

    /**
     * Computes fused copy-and-delta directly into {@code wDst}/{@code bDst}. Must stay in sync with
     * {@link FeatureExtractor#forEachChange} (same move-type decoding and feature-index formula).
     */
    private void applyFusedMoveDelta(Board board, int move, int capturedPiece,
                                     short[] wSrc, short[] wDst, short[] bSrc, short[] bDst) {
        short[] weights = network.ftWeights();
        int from = Move.from(move);
        int to = Move.to(move);
        int postMovePiece = board.getPiece(to);
        int moverColor = Piece.color(postMovePiece);

        if (Move.isCastling(move)) {
            boolean kingside = Move.flag(move) == Move.FLAG_CASTLING_K;
            int rookFrom = kingside ? from + 3 : from - 4;
            int rookTo = kingside ? to - 1 : to + 1;
            int wr1 = FeatureExtractor.featureIndex(Piece.White, moverColor, Piece.King, from);
            int wa1 = FeatureExtractor.featureIndex(Piece.White, moverColor, Piece.King, to);
            int wr2 = FeatureExtractor.featureIndex(Piece.White, moverColor, Piece.Rook, rookFrom);
            int wa2 = FeatureExtractor.featureIndex(Piece.White, moverColor, Piece.Rook, rookTo);
            int br1 = FeatureExtractor.featureIndex(Piece.Black, moverColor, Piece.King, from);
            int ba1 = FeatureExtractor.featureIndex(Piece.Black, moverColor, Piece.King, to);
            int br2 = FeatureExtractor.featureIndex(Piece.Black, moverColor, Piece.Rook, rookFrom);
            int ba2 = FeatureExtractor.featureIndex(Piece.Black, moverColor, Piece.Rook, rookTo);
            copySubAddSubAdd(wDst, wSrc, wr1, wa1, wr2, wa2, weights);
            copySubAddSubAdd(bDst, bSrc, br1, ba1, br2, ba2, weights);
            return;
        }

        if (Move.isEnPassant(move)) {
            int epCaptureSquare = (moverColor == Piece.White) ? to + 8 : to - 8;
            int opponentColor = (moverColor == Piece.White) ? Piece.Black : Piece.White;
            int wr1 = FeatureExtractor.featureIndex(Piece.White, moverColor, Piece.Pawn, from);
            int wa1 = FeatureExtractor.featureIndex(Piece.White, moverColor, Piece.Pawn, to);
            int wr2 = FeatureExtractor.featureIndex(Piece.White, opponentColor, Piece.Pawn, epCaptureSquare);
            int br1 = FeatureExtractor.featureIndex(Piece.Black, moverColor, Piece.Pawn, from);
            int ba1 = FeatureExtractor.featureIndex(Piece.Black, moverColor, Piece.Pawn, to);
            int br2 = FeatureExtractor.featureIndex(Piece.Black, opponentColor, Piece.Pawn, epCaptureSquare);
            copySubAddSub(wDst, wSrc, wr1, wa1, wr2, weights);
            copySubAddSub(bDst, bSrc, br1, ba1, br2, weights);
            return;
        }

        int fromPieceType = Move.isPromotion(move) ? Piece.Pawn : Piece.type(postMovePiece);
        int toPieceType = Piece.type(postMovePiece);
        int wr1 = FeatureExtractor.featureIndex(Piece.White, moverColor, fromPieceType, from);
        int wa1 = FeatureExtractor.featureIndex(Piece.White, moverColor, toPieceType, to);
        int br1 = FeatureExtractor.featureIndex(Piece.Black, moverColor, fromPieceType, from);
        int ba1 = FeatureExtractor.featureIndex(Piece.Black, moverColor, toPieceType, to);
        if (capturedPiece != Piece.None) {
            int capColor = Piece.color(capturedPiece);
            int capType = Piece.type(capturedPiece);
            int wr2 = FeatureExtractor.featureIndex(Piece.White, capColor, capType, to);
            int br2 = FeatureExtractor.featureIndex(Piece.Black, capColor, capType, to);
            copySubAddSub(wDst, wSrc, wr1, wa1, wr2, weights);
            copySubAddSub(bDst, bSrc, br1, ba1, br2, weights);
        } else {
            copySubAdd(wDst, wSrc, wr1, wa1, weights);
            copySubAdd(bDst, bSrc, br1, ba1, weights);
        }
    }

    /** Issue #216: opt-in accumulator-update timing. See {@link #accumulatorTimingEnabled}. */
    public void enableAccumulatorTiming() {
        this.accumulatorTimingEnabled = true;
    }

    /** Issue #216: cumulative onMake/onUnmake nanoseconds since construction (or since
     * {@link #enableAccumulatorTiming()} was called) -- 0 if timing was never enabled. */
    public long accumulatorUpdateNanos() {
        return accumulatorNanos;
    }

    /**
     * Debug-only stack-depth bounds check — the Phase C plan's "stack-depth==ply
     * invariant", reinterpreted as a self-contained check rather than the literal
     * {@code sp == Board.unmakeSP}: {@code Board.unmakeSP} is private (frozen API,
     * ADR-004), and isn't even a true invariant against {@link #sp} since {@code
     * Board.makeNullMove}/{@code unmakeNullMove} never touch it while {@link
     * #onMakeNull}/{@link #onUnmakeNull} do move {@link #sp}. Warns on the same
     * failure mode (unbalanced onMake/onUnmake calls) without widening Board's API
     * — advisory only: an actual overflow still throws {@link
     * ArrayIndexOutOfBoundsException} when indexing {@code whiteAcc}/{@code blackAcc} (this
     * check runs first purely so that crash is preceded by a clear diagnostic
     * instead of a bare stack trace, not to prevent it). Runs every debug-mode
     * {@link #onMake} call (O(1), no allocation) rather than only on the sampled
     * calls below — only {@link #verifyAgainstRebuild} allocates.
     */
    private void assertStackBounds() {
        if (sp < 0 || sp + 1 >= ACCUMULATOR_POOL_SIZE) {
            LOG.warn("NNUE accumulator stack pointer out of bounds before onMake: sp={} (pool size {})",
                    sp, ACCUMULATOR_POOL_SIZE);
        }
    }

    /**
     * Debug-only, periodic (every {@link #DEBUG_ASSERTION_SAMPLE_PERIOD}th {@link
     * #onMake} call, not every call — {@link #verifyAgainstRebuild} allocates scratch
     * arrays and per-perspective visitor lambdas): compares the live incrementally-
     * maintained accumulator against a from-scratch rebuild (PR C-1), per issue
     * #187. Never throws — a debug assertion that crashes the live search it's
     * diagnosing is hostile to the diagnosis workflow it exists to support;
     * divergence is logged instead. A real, sustained desync logs once per sample
     * for the rest of the search rather than once — acceptable for a debug-only
     * tool that exists to surface exactly that.
     */
    private void assertIncrementalMatchesRebuild(Board board) {
        RebuildDiff diff = verifyAgainstRebuild(board);
        if (!diff.matches()) {
            LOG.warn("NNUE accumulator desync detected: perspective={} index={} delta={}",
                    diff.perspectiveColor(), diff.firstDivergingIndex(), diff.delta());
        }
    }

    @Override
    public void onUnmake() {
        long start = accumulatorTimingEnabled ? System.nanoTime() : 0L;
        sp--;
        if (accumulatorTimingEnabled) {
            accumulatorNanos += System.nanoTime() - start;
        }
    }

    @Override
    public void onMakeNull() {
        // No feature-value delta (PRD §4: accumulators are unchanged on a null move),
        // but still push a frame so ply indexing stays aligned with search depth —
        // the same discipline onMake follows.
        System.arraycopy(whiteAcc[sp], 0, whiteAcc[sp + 1], 0, width);
        System.arraycopy(blackAcc[sp], 0, blackAcc[sp + 1], 0, width);
        sp++;
    }

    @Override
    public void onUnmakeNull() {
        sp--;
    }

    /** {@link FeatureExtractor.ChangeVisitor} — called by {@link #onMake} via {@code this}, not a per-call allocation. */
    @Override
    public void remove(int pieceColor, int pieceType, int square) {
        short[] weights = network.ftWeights();
        subtractFeature(whiteAcc[sp], FeatureExtractor.featureIndex(Piece.White, pieceColor, pieceType, square), weights);
        subtractFeature(blackAcc[sp], FeatureExtractor.featureIndex(Piece.Black, pieceColor, pieceType, square), weights);
    }

    @Override
    public void add(int pieceColor, int pieceType, int square) {
        short[] weights = network.ftWeights();
        addFeature(whiteAcc[sp], FeatureExtractor.featureIndex(Piece.White, pieceColor, pieceType, square), weights);
        addFeature(blackAcc[sp], FeatureExtractor.featureIndex(Piece.Black, pieceColor, pieceType, square), weights);
    }

    /**
     * The network's score, except where exact or specialised endgame knowledge decides the position: there Classical's
     * evaluation, which carries that knowledge, is the score (see {@link #classicalOwns}). One evaluator per position,
     * never a blend. The accumulators are still kept up to date by onMake and onUnmake, and are simply not read here.
     *
     * <p>Rook and bishop against rook is Classical's as well when the root of the search is in it: Classical finds the
     * moves that hold the draw more often there. A search that only captures into it keeps the network's score. Classical
     * calls the drawn ending lost for the lone rook, and next to the network's scores that made it refuse saving captures.
     */
    @Override
    public int evaluate(Board board) {
        return isScoredByClassical(board) ? classical.evaluate(board) : networkScore(board);
    }

    private boolean isScoredByClassical(Board board) {
        return classicalOwns(board) || rootIsRookAndBishopAgainstRook && isRookAndBishopAgainstRook(board);
    }

    /** Five pieces: two kings, a rook on each side and one bishop. As a root it changes the evaluator, so scores kept from other roots do not fit. */
    public static boolean isRookAndBishopAgainstRook(Board board) {
        return Long.bitCount(board.getAllOccupancy()) == 5
                && Long.bitCount(board.getWhiteRooks()) == 1 && Long.bitCount(board.getBlackRooks()) == 1
                && Long.bitCount(board.getWhiteBishops() | board.getBlackBishops()) == 1;
    }

    /**
     * King and pawn against king, which Classical scores with its exact table, or no pawns and one side with only its
     * king, which Classical scores with its mop-up term (it drives the bare king to the edge, where the network has no
     * such gradient). Classical's scores here are bounded by its own tests: a won pawn ending lies above a draw and
     * below every queen ending, so the bound holds across the promotion as well. The set is closed under every move:
     * a capture or a promotion from it stays in it, so a search that starts inside these endings is Classical's search.
     * A search of a game that has just entered one can still differ, through what the transposition table and the
     * history tables kept from the searches before.
     */
    public static boolean classicalOwns(Board board) {
        long pawns = board.getWhitePawns() | board.getBlackPawns();
        if (pawns != 0) {
            return Long.bitCount(pawns) == 1 && Long.bitCount(board.getAllOccupancy()) == 3;
        }
        return board.getWhiteOccupancy() == board.getWhiteKing() || board.getBlackOccupancy() == board.getBlackKing();
    }

    /** The network's own score for the side to move, read from the accumulators. */
    int networkScore(Board board) {
        boolean whiteToMove = Piece.isWhite(board.getActiveColor());
        short[] us = whiteToMove ? whiteAcc[sp] : blackAcc[sp];
        short[] them = whiteToMove ? blackAcc[sp] : whiteAcc[sp];
        int bucket = outputBucketOf(board);
        int offset = bucket * 2 * width;

        long sum;
        if (screlu) {
            sum = vectorDot
                    ? NnueAccumulatorVectorOps.dotScrelu(us, them, outWeightsInt, offset, qa)
                    : dotScreluScalar(us, them, network.outputWeights(), offset, qa);
        } else {
            sum = vectorDot
                    ? NnueAccumulatorVectorOps.dotCrelu(us, them, outWeightsInt, offset, qa)
                    : dotCreluScalar(us, them, network.outputWeights(), offset, qa);
        }
        sum += network.outputBias(bucket) * biasFactor;
        long score = sum * outputScale / scoreDivisor;
        if (!scoreBounded) {
            return (int) score;
        }
        return (int) Math.max(-SCORE_BOUND, Math.min(SCORE_BOUND, score));
    }

    /** The output bucket of the board's current piece count. A pure function of the position, so no state to maintain. */
    private int outputBucketOf(Board board) {
        return outputBuckets == 1 ? 0 : NnueNetwork.outputBucket(Long.bitCount(board.getAllOccupancy()), outputBuckets);
    }

    /**
     * The clipped-ReLU output dot product with {@code long} products, over the bucket whose weights start at
     * {@code offset}. The reference the vector kernel must equal.
     */
    static long dotCreluScalar(short[] us, short[] them, short[] outWeights, int offset, int qa) {
        int width = us.length;
        long sum = 0;
        for (int i = 0; i < width; i++) {
            sum += clamp(us[i], qa) * (long) outWeights[offset + i];
            sum += clamp(them[i], qa) * (long) outWeights[offset + width + i];
        }
        return sum;
    }

    /** The squared clipped-ReLU counterpart of {@link #dotCreluScalar}: {@code clamp(a, 0, qa)^2 * w}, in {@code long}. */
    static long dotScreluScalar(short[] us, short[] them, short[] outWeights, int offset, int qa) {
        int width = us.length;
        long sum = 0;
        for (int i = 0; i < width; i++) {
            long a = clamp(us[i], qa);
            long b = clamp(them[i], qa);
            sum += a * a * outWeights[offset + i];
            sum += b * b * outWeights[offset + width + i];
        }
        return sum;
    }

    /**
     * True when {@code factor * sum(|w|)} fits in an int for every half (one perspective of one bucket, {@code width}
     * weights) of {@code outWeights}. The factor is QA for clipped ReLU and QA * QA for squared. That bounds every
     * partial sum of the products of one half, which the vector kernel sums in int lanes, so the int result is exact.
     * Checked once per network, not per evaluation (#272).
     */
    static boolean dotFitsInt(short[] outWeights, int width, int factor) {
        for (int start = 0; start < outWeights.length; start += width) {
            long absSum = 0;
            for (int i = start; i < start + width; i++) {
                absSum += Math.abs((long) outWeights[i]);
            }
            if ((long) factor * absSum > Integer.MAX_VALUE) {
                return false;
            }
        }
        return true;
    }

    private static int clamp(short value, int qa) {
        if (value < 0) {
            return 0;
        }
        return Math.min(value, qa);
    }

    /**
     * Issue #218 Stage 1: dispatches to {@link NnueAccumulatorVectorOps} when {@link
     * VectorCapabilities#AVAILABLE}, else the scalar loop below. {@link
     * NnueAccumulatorVectorOps} is only ever referenced from this branch, which is only taken
     * when the incubator module already resolved successfully (see that class's own javadoc for
     * why it — unlike {@link VectorCapabilities} — is not safe to load unconditionally).
     */
    private static void addFeature(short[] acc, int feature, short[] weights) {
        if (VectorCapabilities.AVAILABLE) {
            NnueAccumulatorVectorOps.addFeature(acc, feature, weights);
        } else {
            addFeatureScalar(acc, feature, weights);
        }
    }

    private static void subtractFeature(short[] acc, int feature, short[] weights) {
        if (VectorCapabilities.AVAILABLE) {
            NnueAccumulatorVectorOps.subtractFeature(acc, feature, weights);
        } else {
            subtractFeatureScalar(acc, feature, weights);
        }
    }

    private static void copySubAdd(short[] dst, short[] src, int remF, int addF, short[] weights) {
        if (VectorCapabilities.AVAILABLE) {
            NnueAccumulatorVectorOps.copySubAdd(dst, src, remF, addF, weights);
        } else {
            copySubAddScalar(dst, src, remF, addF, weights);
        }
    }

    private static void copySubAddSub(short[] dst, short[] src, int remF1, int addF, int remF2, short[] weights) {
        if (VectorCapabilities.AVAILABLE) {
            NnueAccumulatorVectorOps.copySubAddSub(dst, src, remF1, addF, remF2, weights);
        } else {
            copySubAddSubScalar(dst, src, remF1, addF, remF2, weights);
        }
    }

    private static void copySubAddSubAdd(short[] dst, short[] src, int remF1, int addF1, int remF2, int addF2,
                                         short[] weights) {
        if (VectorCapabilities.AVAILABLE) {
            NnueAccumulatorVectorOps.copySubAddSubAdd(dst, src, remF1, addF1, remF2, addF2, weights);
        } else {
            copySubAddSubAddScalar(dst, src, remF1, addF1, remF2, addF2, weights);
        }
    }

    static void copySubAddScalar(short[] dst, short[] src, int remF, int addF, short[] weights) {
        int width = src.length;
        int remBase = remF * width;
        int addBase = addF * width;
        for (int i = 0; i < width; i++) {
            dst[i] = (short) (src[i] - weights[remBase + i] + weights[addBase + i]);
        }
    }

    static void copySubAddSubScalar(short[] dst, short[] src, int remF1, int addF, int remF2, short[] weights) {
        int width = src.length;
        int r1Base = remF1 * width;
        int aBase = addF * width;
        int r2Base = remF2 * width;
        for (int i = 0; i < width; i++) {
            dst[i] = (short) (src[i] - weights[r1Base + i] + weights[aBase + i] - weights[r2Base + i]);
        }
    }

    static void copySubAddSubAddScalar(short[] dst, short[] src, int remF1, int addF1, int remF2, int addF2,
                                       short[] weights) {
        int width = src.length;
        int r1Base = remF1 * width;
        int a1Base = addF1 * width;
        int r2Base = remF2 * width;
        int a2Base = addF2 * width;
        for (int i = 0; i < width; i++) {
            dst[i] = (short) (src[i] - weights[r1Base + i] + weights[a1Base + i]
                    - weights[r2Base + i] + weights[a2Base + i]);
        }
    }

    /** Scalar fallback — also the reference implementation {@link NnueAccumulatorVectorOps} must match exactly. */
    static void addFeatureScalar(short[] acc, int feature, short[] weights) {
        int base = feature * acc.length;
        for (int i = 0; i < acc.length; i++) {
            acc[i] = (short) (acc[i] + weights[base + i]);
        }
    }

    /** Scalar fallback — also the reference implementation {@link NnueAccumulatorVectorOps} must match exactly. */
    static void subtractFeatureScalar(short[] acc, int feature, short[] weights) {
        int base = feature * acc.length;
        for (int i = 0; i < acc.length; i++) {
            acc[i] = (short) (acc[i] - weights[base + i]);
        }
    }

    /** Test/debug hook: exposes the current top-of-stack accumulator for the fuzz test's rebuild comparison. */
    short[] currentAccumulator(int perspectiveColor) {
        return perspectiveColor == Piece.White ? whiteAcc[sp] : blackAcc[sp];
    }

    /**
     * Debug tool: dumps both perspectives' current-ply accumulator values in a stable,
     * diffable text format. {@code sp} doubles as the ply index — there is no separate
     * ply counter in this class. Read-only — never mutates {@link #whiteAcc}/{@link #blackAcc}.
     */
    public String dumpAccumulators() {
        return "sp=" + sp
                + "\nwhite=" + Arrays.toString(whiteAcc[sp])
                + "\nblack=" + Arrays.toString(blackAcc[sp]);
    }

    /**
     * Debug tool: lists every active feature index (both perspectives) for {@code
     * board}'s current pieces, via {@link FeatureExtractor#activeFeatureIndices} —
     * the PRD's own "active feature dump" tool, not reimplemented here. Same
     * white=/black= shape as {@link #dumpAccumulators}. Root-position-only, like
     * {@link #dumpAccumulators} — takes {@code board} fresh rather than reading
     * live search state.
     */
    public String dumpActiveFeatures(Board board) {
        return "active features:"
                + "\nwhite=" + Arrays.toString(FeatureExtractor.activeFeatureIndices(board, Piece.White))
                + "\nblack=" + Arrays.toString(FeatureExtractor.activeFeatureIndices(board, Piece.Black));
    }

    /**
     * Debug tool: reports pre-activation ranges, clip counts, output-layer parameters,
     * the int16 score, and (via {@link NnueOracle}) the float32 oracle score and its
     * delta from the int16 score. Same name/shape as the classical
     * {@code Evaluator.explainEval(Board)} precedent. Read-only.
     */
    public String explainEval(Board board) {
        boolean whiteToMove = Piece.isWhite(board.getActiveColor());
        short[] us = whiteToMove ? whiteAcc[sp] : blackAcc[sp];
        short[] them = whiteToMove ? blackAcc[sp] : whiteAcc[sp];
        int qa = network.qa();

        RangeAndClipCount usRange = rangeAndClipCount(us, qa);
        RangeAndClipCount themRange = rangeAndClipCount(them, qa);

        short[] outWeights = network.outputWeights();
        int bucket = outputBucketOf(board);
        int offset = bucket * 2 * width;
        long usContribution = 0;
        long themContribution = 0;
        for (int i = 0; i < width; i++) {
            long a = clamp(us[i], qa);
            long b = clamp(them[i], qa);
            if (screlu) {
                a *= a;
                b *= b;
            }
            usContribution += a * outWeights[offset + i];
            themContribution += b * outWeights[offset + width + i];
        }

        int int16Score = networkScore(board);
        boolean classicalScored = isScoredByClassical(board);
        NnueOracle.OracleResult oracle = NnueOracle.compareInt16VsFloat32(network, board);

        StringBuilder sb = new StringBuilder();
        sb.append("--- nnue eval breakdown ---\n");
        sb.append(String.format("  pre-activation us    min=%d max=%d clipped=%d/%d\n",
                usRange.min(), usRange.max(), usRange.clipped(), width));
        sb.append(String.format("  pre-activation them  min=%d max=%d clipped=%d/%d\n",
                themRange.min(), themRange.max(), themRange.clipped(), width));
        sb.append(String.format("  output contribution  us=%d them=%d bias=%d qa=%d qb=%d outputScale=%d\n",
                usContribution, themContribution, network.outputBias(bucket), qa, network.qb(), network.outputScale()));
        if (network.formatVersion() >= 2) {
            sb.append(String.format("  output head           activation=%s pieces=%d bucket=%d of %d\n",
                    network.activation(), Long.bitCount(board.getAllOccupancy()), bucket, outputBuckets));
        }
        sb.append(String.format("  int16 score           %+d cp\n", int16Score));
        if (classicalScored) {
            sb.append(String.format("  search uses Classical %+d cp (exact-knowledge ending)\n", classical.evaluate(board)));
        }
        sb.append(String.format("  float32 oracle score  %+.4f cp  delta=%.4f",
                oracle.float32Score(), oracle.absoluteError()));
        return sb.toString();
    }

    private record RangeAndClipCount(int min, int max, int clipped) {
    }

    private static RangeAndClipCount rangeAndClipCount(short[] acc, int qa) {
        int min = Integer.MAX_VALUE;
        int max = Integer.MIN_VALUE;
        int clipped = 0;
        for (short value : acc) {
            min = Math.min(min, value);
            max = Math.max(max, value);
            if (value < 0 || value > qa) {
                clipped++;
            }
        }
        return new RangeAndClipCount(min, max, clipped);
    }

    /**
     * Debug tool: rebuilds both perspectives from scratch into scratch arrays and compares
     * against the live top-of-stack accumulator, reporting the first diverging index (or
     * {@link RebuildDiff#NONE}). Never mutates {@link #whiteAcc}/{@link #blackAcc} — the
     * rebuild target is local, discarded after comparison.
     */
    public RebuildDiff verifyAgainstRebuild(Board board) {
        short[] whiteRebuilt = new short[width];
        short[] blackRebuilt = new short[width];
        rebuild(board, Piece.White, whiteRebuilt);
        rebuild(board, Piece.Black, blackRebuilt);

        RebuildDiff whiteDiff = firstDivergence(Piece.White, whiteAcc[sp], whiteRebuilt);
        if (!whiteDiff.matches()) {
            return whiteDiff;
        }
        return firstDivergence(Piece.Black, blackAcc[sp], blackRebuilt);
    }

    private static RebuildDiff firstDivergence(int perspectiveColor, short[] live, short[] rebuilt) {
        for (int i = 0; i < live.length; i++) {
            if (live[i] != rebuilt[i]) {
                return new RebuildDiff(perspectiveColor, i, live[i] - rebuilt[i]);
            }
        }
        return RebuildDiff.NONE;
    }

    /** Test/debug hook: perturbs one live accumulator index to exercise {@link #verifyAgainstRebuild}. */
    void corruptForTest(int perspectiveColor, int firstDivergingIndex, short delta) {
        short[] acc = perspectiveColor == Piece.White ? whiteAcc[sp] : blackAcc[sp];
        acc[firstDivergingIndex] += delta;
    }

    /**
     * Result of {@link #verifyAgainstRebuild}: the first index where the live accumulator
     * diverges from a from-scratch rebuild, or {@link #NONE} if they match exactly.
     * {@code delta} is {@code live - rebuilt} at {@code firstDivergingIndex}.
     */
    public record RebuildDiff(int perspectiveColor, int firstDivergingIndex, int delta) {
        public static final RebuildDiff NONE = new RebuildDiff(-1, -1, 0);

        public boolean matches() {
            return firstDivergingIndex == -1;
        }
    }
}
