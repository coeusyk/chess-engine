package coeusyk.game.chess.core.eval.nnue;

import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.ShortVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

/**
 * Issue #218 Stage 1: {@code jdk.incubator.vector} implementation of the accumulator's
 * elementwise update loops. Deliberately isolated in its own class, never referenced from
 * {@link NnueEvaluator} unless {@link VectorCapabilities#AVAILABLE} is {@code true} — this
 * class's bytecode references {@code ShortVector}/{@code VectorSpecies} directly in method
 * signatures, so (unlike {@link VectorCapabilities}) it is *not* safe to load on a JVM without
 * the module. It must only ever be reached through {@code NnueEvaluator}'s {@code
 * VectorCapabilities.AVAILABLE}-gated dispatch, which by construction only takes this branch
 * when the module already resolved successfully.
 *
 * <p>Semantics: {@link #addFeature}/{@link #subtractFeature} are elementwise {@code short}
 * add/subtract over a contiguous slice — no cross-lane interaction, so a vectorized result is
 * bit-identical to the scalar loop by construction (integral {@code ADD}/{@code SUB} wrap
 * identically to Java's {@code (short)(a + b)} narrowing, per the Vector API spec). Handles any
 * {@code width} via a scalar remainder loop after the vectorized bulk, even though the current
 * production width (256) divides evenly by every common lane width.
 */
final class NnueAccumulatorVectorOps {

    private static final VectorSpecies<Short> SPECIES = ShortVector.SPECIES_PREFERRED;
    /** Same register size as {@link #SPECIES}, so a short vector widens into two of these. */
    private static final VectorSpecies<Integer> INT_SPECIES = VectorSpecies.of(int.class, SPECIES.vectorShape());
    /**
     * The output-layer kernel loads {@code short}s at half the preferred width, so that one widening fills exactly
     * {@link #INT_SPECIES}. Only the standard 128, 256 and 512-bit shapes have such a half; any other shape (64 bits,
     * or a non-standard SVE length reported as the max shape) has none, and then {@link #DOT_SUPPORTED} is false and
     * the scalar kernel runs.
     */
    private static final VectorSpecies<Short> HALF_SPECIES = switch (SPECIES.vectorShape()) {
        case S_128_BIT -> ShortVector.SPECIES_64;
        case S_256_BIT -> ShortVector.SPECIES_128;
        case S_512_BIT -> ShortVector.SPECIES_256;
        default -> null;
    };
    static final boolean DOT_SUPPORTED = HALF_SPECIES != null && HALF_SPECIES.length() == INT_SPECIES.length();

    private NnueAccumulatorVectorOps() {
    }

    static void addFeature(short[] acc, int feature, short[] weights) {
        int width = acc.length;
        int base = feature * width;
        int bound = SPECIES.loopBound(width);
        int i = 0;
        for (; i < bound; i += SPECIES.length()) {
            ShortVector accVec = ShortVector.fromArray(SPECIES, acc, i);
            ShortVector weightVec = ShortVector.fromArray(SPECIES, weights, base + i);
            accVec.add(weightVec).intoArray(acc, i);
        }
        for (; i < width; i++) {
            acc[i] = (short) (acc[i] + weights[base + i]);
        }
    }

    static void subtractFeature(short[] acc, int feature, short[] weights) {
        int width = acc.length;
        int base = feature * width;
        int bound = SPECIES.loopBound(width);
        int i = 0;
        for (; i < bound; i += SPECIES.length()) {
            ShortVector accVec = ShortVector.fromArray(SPECIES, acc, i);
            ShortVector weightVec = ShortVector.fromArray(SPECIES, weights, base + i);
            accVec.sub(weightVec).intoArray(acc, i);
        }
        for (; i < width; i++) {
            acc[i] = (short) (acc[i] - weights[base + i]);
        }
    }

    /** Fused copy + subtract + add: single read of {@code src} and single write of {@code dst} (quiet moves). */
    static void copySubAdd(short[] dst, short[] src, int remF, int addF, short[] weights) {
        int width = src.length;
        int remBase = remF * width;
        int addBase = addF * width;
        int bound = SPECIES.loopBound(width);
        int i = 0;
        for (; i < bound; i += SPECIES.length()) {
            ShortVector v = ShortVector.fromArray(SPECIES, src, i)
                    .sub(ShortVector.fromArray(SPECIES, weights, remBase + i))
                    .add(ShortVector.fromArray(SPECIES, weights, addBase + i));
            v.intoArray(dst, i);
        }
        for (; i < width; i++) {
            dst[i] = (short) (src[i] - weights[remBase + i] + weights[addBase + i]);
        }
    }

    /** Fused copy + sub + add + sub: single read of {@code src} and single write of {@code dst} (captures, EP). */
    static void copySubAddSub(short[] dst, short[] src, int remF1, int addF, int remF2, short[] weights) {
        int width = src.length;
        int r1Base = remF1 * width;
        int aBase = addF * width;
        int r2Base = remF2 * width;
        int bound = SPECIES.loopBound(width);
        int i = 0;
        for (; i < bound; i += SPECIES.length()) {
            ShortVector v = ShortVector.fromArray(SPECIES, src, i)
                    .sub(ShortVector.fromArray(SPECIES, weights, r1Base + i))
                    .add(ShortVector.fromArray(SPECIES, weights, aBase + i))
                    .sub(ShortVector.fromArray(SPECIES, weights, r2Base + i));
            v.intoArray(dst, i);
        }
        for (; i < width; i++) {
            dst[i] = (short) (src[i] - weights[r1Base + i] + weights[aBase + i] - weights[r2Base + i]);
        }
    }

    /** Fused copy + sub + add + sub + add: single pass for castling. */
    static void copySubAddSubAdd(short[] dst, short[] src, int remF1, int addF1, int remF2, int addF2, short[] weights) {
        int width = src.length;
        int r1Base = remF1 * width;
        int a1Base = addF1 * width;
        int r2Base = remF2 * width;
        int a2Base = addF2 * width;
        int bound = SPECIES.loopBound(width);
        int i = 0;
        for (; i < bound; i += SPECIES.length()) {
            ShortVector v = ShortVector.fromArray(SPECIES, src, i)
                    .sub(ShortVector.fromArray(SPECIES, weights, r1Base + i))
                    .add(ShortVector.fromArray(SPECIES, weights, a1Base + i))
                    .sub(ShortVector.fromArray(SPECIES, weights, r2Base + i))
                    .add(ShortVector.fromArray(SPECIES, weights, a2Base + i));
            v.intoArray(dst, i);
        }
        for (; i < width; i++) {
            dst[i] = (short) (src[i] - weights[r1Base + i] + weights[a1Base + i]
                    - weights[r2Base + i] + weights[a2Base + i]);
        }
    }

    /**
     * Output layer: {@code sum(clamp(us[i], 0, qa) * w[offset + i]) + sum(clamp(them[i], 0, qa) * w[offset + width + i])},
     * exactly equal to {@link NnueEvaluator#dotCreluScalar}. {@code offset} is the start of the selected bucket's
     * weights, and {@code outWeights} are the output weights widened by {@link #widen}. Each perspective is summed in
     * {@code int} lanes, so the caller must have checked {@link NnueEvaluator#dotFitsInt}: when {@code qa * sum(|w|)}
     * of each half fits in an int, no lane or partial sum can overflow, and the result is the same integer the
     * {@code long} loop gives (#272).
     *
     * <p>One small method per perspective, half-width activations widened once and weights already in {@code int}:
     * the form that, of the kernels screened on 2026-12-19, allocated least before C2 compiles it at an unchanged
     * steady-state speed (docs/engineering/investigations/2026-12-19-empyrean-1-output-layer.md, V8).
     */
    static long dotCrelu(short[] us, short[] them, int[] outWeights, int offset, int qa) {
        return (long) dotHalf(us, outWeights, offset, qa) + dotHalf(them, outWeights, offset + us.length, qa);
    }

    /**
     * The squared counterpart: {@code sum(clamp(a, 0, qa)^2 * w)} over both perspectives, equal to {@link
     * NnueEvaluator#dotScreluScalar}. {@code offset} is the start of the bucket's weights. The caller must have
     * checked {@link NnueEvaluator#dotFitsInt} with the factor {@code qa * qa}.
     */
    static long dotScrelu(short[] us, short[] them, int[] outWeights, int offset, int qa) {
        return (long) dotHalfSquared(us, outWeights, offset, qa)
                + dotHalfSquared(them, outWeights, offset + us.length, qa);
    }

    private static int dotHalfSquared(short[] acc, int[] outWeights, int offset, int qa) {
        int width = acc.length;
        int bound = HALF_SPECIES.loopBound(width);
        ShortVector zero = ShortVector.zero(HALF_SPECIES);
        ShortVector top = ShortVector.broadcast(HALF_SPECIES, (short) qa);
        IntVector sum = IntVector.zero(INT_SPECIES);
        int i = 0;
        for (; i < bound; i += HALF_SPECIES.length()) {
            IntVector a = (IntVector) ShortVector.fromArray(HALF_SPECIES, acc, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, INT_SPECIES, 0);
            sum = a.mul(a).mul(IntVector.fromArray(INT_SPECIES, outWeights, offset + i)).add(sum);
        }
        int result = sum.reduceLanes(VectorOperators.ADD);
        for (; i < width; i++) {
            int a = clampScalar(acc[i], qa);
            result += a * a * outWeights[offset + i];
        }
        return result;
    }

    private static int dotHalf(short[] acc, int[] outWeights, int offset, int qa) {
        int width = acc.length;
        int bound = HALF_SPECIES.loopBound(width);
        ShortVector zero = ShortVector.zero(HALF_SPECIES);
        ShortVector top = ShortVector.broadcast(HALF_SPECIES, (short) qa);
        IntVector sum = IntVector.zero(INT_SPECIES);
        int i = 0;
        for (; i < bound; i += HALF_SPECIES.length()) {
            IntVector activation = (IntVector) ShortVector.fromArray(HALF_SPECIES, acc, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, INT_SPECIES, 0);
            sum = activation.mul(IntVector.fromArray(INT_SPECIES, outWeights, offset + i)).add(sum);
        }
        int result = sum.reduceLanes(VectorOperators.ADD);
        for (; i < width; i++) {
            result += clampScalar(acc[i], qa) * outWeights[offset + i];
        }
        return result;
    }

    /** The output weights as {@code int}, made once per evaluator so that the kernel loads them without widening. */
    static int[] widen(short[] weights) {
        int[] widened = new int[weights.length];
        for (int i = 0; i < weights.length; i++) {
            widened[i] = weights[i];
        }
        return widened;
    }

    private static int clampScalar(short value, int qa) {
        return value < 0 ? 0 : Math.min(value, qa);
    }
}
