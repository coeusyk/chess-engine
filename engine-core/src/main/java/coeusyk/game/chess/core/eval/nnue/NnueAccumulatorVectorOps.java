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

    /**
     * Output layer: {@code sum(clamp(us[i], 0, qa) * w[i]) + sum(clamp(them[i], 0, qa) * w[width + i])},
     * exactly equal to {@link NnueEvaluator#dotCreluScalar}, with {@code outWeights} the output weights widened by
     * {@link #widen}. Each perspective is summed in {@code int} lanes, so the caller must have checked
     * {@link NnueEvaluator#dotFitsInt}: when {@code qa * sum(|w|)} fits in an int, no lane or partial sum can
     * overflow, and the result is the same integer the {@code long} loop gives (#272).
     *
     * <p>One small method per perspective, half-width activations widened once and weights already in {@code int}:
     * the form that, of the kernels screened on 2026-12-19, allocated least before C2 compiles it at an unchanged
     * steady-state speed (docs/engineering/investigations/2026-12-19-empyrean-1-output-layer.md, V8).
     */
    static int dotScratchLength() {
        return INT_SPECIES.length();
    }

    static long dotCrelu(short[] us, short[] them, int[] outWeights, int qa) {
        return dotCrelu(us, them, outWeights, qa, new int[INT_SPECIES.length()]);
    }

    static long dotCrelu(short[] us, short[] them, int[] outWeights, int qa, int[] scratch) {
        int width = us.length;
        int bound = HALF_SPECIES.loopBound(width);
        ShortVector zero = ShortVector.zero(HALF_SPECIES);
        ShortVector top = ShortVector.broadcast(HALF_SPECIES, (short) qa);
        IntVector sum = IntVector.zero(INT_SPECIES);
        int i = 0;
        for (; i < bound; i += HALF_SPECIES.length()) {
            IntVector aUs = (IntVector) ShortVector.fromArray(HALF_SPECIES, us, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, INT_SPECIES, 0);
            IntVector aThem = (IntVector) ShortVector.fromArray(HALF_SPECIES, them, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, INT_SPECIES, 0);
            sum = aUs.mul(IntVector.fromArray(INT_SPECIES, outWeights, i)).add(sum);
            sum = aThem.mul(IntVector.fromArray(INT_SPECIES, outWeights, width + i)).add(sum);
        }
        // Write lanes into caller-owned scratch and sum in scalar registers to avoid
        // JDK 21 Int512Vector.reduceLanesTemplate overhead (5.3% self in native d16 JFR).
        sum.intoArray(scratch, 0);
        int result = 0;
        for (int k = 0; k < scratch.length; k++) {
            result += scratch[k];
        }
        for (; i < width; i++) {
            result += clampScalar(us[i], qa) * outWeights[i];
            result += clampScalar(them[i], qa) * outWeights[width + i];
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
