package coeusyk.game.chess.core.eval.nnue;

import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Issue #218 Stage 1: direct scalar-vs-vector equivalence — calls {@link
 * NnueAccumulatorVectorOps} and {@link NnueEvaluator}'s scalar fallback ({@code
 * addFeatureScalar}/{@code subtractFeatureScalar}) side by side, independent of which path
 * {@link VectorCapabilities#AVAILABLE} happens to select in the running environment. This is
 * a stronger check than relying on the regression suite alone (which only exercises whichever
 * path {@code AVAILABLE} resolves to here) — it proves both paths agree, not just that
 * whichever one runs produces expected results.
 *
 * <p>Requires {@link VectorCapabilities#AVAILABLE} to run the vector side at all; skipped
 * (not failed) if the module didn't resolve, since there would be nothing to compare against.
 */
class NnueAccumulatorVectorOpsEquivalenceTest {

    private static final int[] WIDTHS = {8, 16, 31, 32, 33, 64, 128, 200, 256, 512};
    private static final int TRIALS_PER_WIDTH = 20;
    private static final long SEED = 20260719L;

    @Test
    void vectorAddFeatureMatchesScalarAcrossWidths() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE,
                "jdk.incubator.vector not available in this environment -- nothing to compare");
        Random random = new Random(SEED);
        for (int width : WIDTHS) {
            for (int trial = 0; trial < TRIALS_PER_WIDTH; trial++) {
                short[] weights = randomShorts(random, width * 4, 4000);
                for (int feature = 0; feature < 4; feature++) {
                    short[] scalarAcc = randomShorts(random, width, 15000);
                    short[] vectorAcc = scalarAcc.clone();

                    NnueEvaluator.addFeatureScalar(scalarAcc, feature, weights);
                    NnueAccumulatorVectorOps.addFeature(vectorAcc, feature, weights);

                    assertArrayEquals(scalarAcc, vectorAcc,
                            "width=" + width + " feature=" + feature + " trial=" + trial);
                }
            }
        }
    }

    @Test
    void vectorSubtractFeatureMatchesScalarAcrossWidths() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE,
                "jdk.incubator.vector not available in this environment -- nothing to compare");
        Random random = new Random(SEED + 1);
        for (int width : WIDTHS) {
            for (int trial = 0; trial < TRIALS_PER_WIDTH; trial++) {
                short[] weights = randomShorts(random, width * 4, 4000);
                for (int feature = 0; feature < 4; feature++) {
                    short[] scalarAcc = randomShorts(random, width, 15000);
                    short[] vectorAcc = scalarAcc.clone();

                    NnueEvaluator.subtractFeatureScalar(scalarAcc, feature, weights);
                    NnueAccumulatorVectorOps.subtractFeature(vectorAcc, feature, weights);

                    assertArrayEquals(scalarAcc, vectorAcc,
                            "width=" + width + " feature=" + feature + " trial=" + trial);
                }
            }
        }
    }

    @Test
    void overflowBoundaryValuesAgreeBetweenScalarAndVector() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE,
                "jdk.incubator.vector not available in this environment -- nothing to compare");
        int width = 256;
        short[] weights = new short[width * 4];
        java.util.Arrays.fill(weights, Short.MAX_VALUE);
        short[] scalarAcc = new short[width];
        java.util.Arrays.fill(scalarAcc, Short.MAX_VALUE);
        short[] vectorAcc = scalarAcc.clone();

        NnueEvaluator.addFeatureScalar(scalarAcc, 0, weights);
        NnueAccumulatorVectorOps.addFeature(vectorAcc, 0, weights);

        assertArrayEquals(scalarAcc, vectorAcc, "MAX_VALUE + MAX_VALUE must wrap identically");
        assertTrue(scalarAcc[0] < 0, "sanity: this case is expected to wrap negative");
    }

    @Test
    void fusedCopyDeltaMatchesUnfusedScalarAcrossWidthsAndOverflow() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE,
                "jdk.incubator.vector not available in this environment -- nothing to compare");
        Random random = new Random(20261220L);
        for (int width : WIDTHS) {
            for (int trial = 0; trial < TRIALS_PER_WIDTH; trial++) {
                short[] weights = randomShorts(random, width * 4, 32767);
                short[] src = randomShorts(random, width, 32767);

                // 2-feature (quiet)
                short[] ref2 = src.clone();
                NnueEvaluator.subtractFeatureScalar(ref2, 0, weights);
                NnueEvaluator.addFeatureScalar(ref2, 1, weights);
                short[] sc2 = new short[width];
                short[] vec2 = new short[width];
                NnueEvaluator.copySubAddScalar(sc2, src, 0, 1, weights);
                NnueAccumulatorVectorOps.copySubAdd(vec2, src, 0, 1, weights);
                assertArrayEquals(ref2, sc2, "copySubAddScalar width=" + width);
                assertArrayEquals(ref2, vec2, "copySubAdd vector width=" + width);

                // 3-feature (capture / EP)
                short[] ref3 = src.clone();
                NnueEvaluator.subtractFeatureScalar(ref3, 0, weights);
                NnueEvaluator.addFeatureScalar(ref3, 1, weights);
                NnueEvaluator.subtractFeatureScalar(ref3, 2, weights);
                short[] sc3 = new short[width];
                short[] vec3 = new short[width];
                NnueEvaluator.copySubAddSubScalar(sc3, src, 0, 1, 2, weights);
                NnueAccumulatorVectorOps.copySubAddSub(vec3, src, 0, 1, 2, weights);
                assertArrayEquals(ref3, sc3, "copySubAddSubScalar width=" + width);
                assertArrayEquals(ref3, vec3, "copySubAddSub vector width=" + width);

                // 4-feature (castling)
                short[] ref4 = src.clone();
                NnueEvaluator.subtractFeatureScalar(ref4, 0, weights);
                NnueEvaluator.addFeatureScalar(ref4, 1, weights);
                NnueEvaluator.subtractFeatureScalar(ref4, 2, weights);
                NnueEvaluator.addFeatureScalar(ref4, 3, weights);
                short[] sc4 = new short[width];
                short[] vec4 = new short[width];
                NnueEvaluator.copySubAddSubAddScalar(sc4, src, 0, 1, 2, 3, weights);
                NnueAccumulatorVectorOps.copySubAddSubAdd(vec4, src, 0, 1, 2, 3, weights);
                assertArrayEquals(ref4, sc4, "copySubAddSubAddScalar width=" + width);
                assertArrayEquals(ref4, vec4, "copySubAddSubAdd vector width=" + width);
            }
        }
    }

    @Test
    void fusedCopyDeltaMatchesAtMinAndMaxShortBoundaries() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE,
                "jdk.incubator.vector not available in this environment -- nothing to compare");
        int width = 256;
        short[] weights = new short[width * 4];
        short[] src = new short[width];
        for (int i = 0; i < width; i++) {
            src[i] = (i % 2 == 0) ? Short.MIN_VALUE : Short.MAX_VALUE;
            weights[i] = (i % 2 == 0) ? Short.MAX_VALUE : Short.MIN_VALUE;
            weights[width + i] = Short.MIN_VALUE;
            weights[2 * width + i] = Short.MAX_VALUE;
            weights[3 * width + i] = Short.MIN_VALUE;
        }
        short[] ref4 = src.clone();
        NnueEvaluator.subtractFeatureScalar(ref4, 0, weights);
        NnueEvaluator.addFeatureScalar(ref4, 1, weights);
        NnueEvaluator.subtractFeatureScalar(ref4, 2, weights);
        NnueEvaluator.addFeatureScalar(ref4, 3, weights);
        short[] sc4 = new short[width];
        short[] vec4 = new short[width];
        NnueEvaluator.copySubAddSubAddScalar(sc4, src, 0, 1, 2, 3, weights);
        NnueAccumulatorVectorOps.copySubAddSubAdd(vec4, src, 0, 1, 2, 3, weights);
        assertArrayEquals(ref4, sc4);
        assertArrayEquals(ref4, vec4);
    }

    private static short[] randomShorts(Random random, int count, int bound) {
        short[] values = new short[count];
        for (int i = 0; i < count; i++) {
            values[i] = (short) (random.nextInt(2 * bound + 1) - bound);
        }
        return values;
    }

    // ---- Output dot product with clipped ReLU (#272) ------------------------------------------------

    private static short[] weightsFittingInt(Random random, int width, int qa) {
        // Keep qa * sum(|w|) under Integer.MAX_VALUE so the int-lane path is the one that must match.
        int limit = (int) Math.min(32767, Integer.MAX_VALUE / ((long) qa * 2 * width + 1));
        return randomShorts(random, 2 * width, Math.max(1, limit));
    }

    @Test
    void vectorDotCreluMatchesScalarAcrossWidthsAndQa() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED,
                "vector output layer not used on this JVM");
        Random random = new Random(272L);
        for (int width : WIDTHS) {
            for (int qa : new int[] {127, 255, 1016}) {
                for (int trial = 0; trial < TRIALS_PER_WIDTH; trial++) {
                    short[] us = randomShorts(random, width, 32767);
                    short[] them = randomShorts(random, width, 32767);
                    short[] weights = weightsFittingInt(random, width, qa);
                    assertTrue(NnueEvaluator.dotFitsInt(weights, width, qa), "test weights must satisfy the guard");
                    assertEquals(NnueEvaluator.dotCreluScalar(us, them, weights, 0, qa),
                            NnueAccumulatorVectorOps.dotCrelu(us, them, NnueAccumulatorVectorOps.widen(weights), 0, qa),
                            "width=" + width + " qa=" + qa + " trial=" + trial);
                }
            }
        }
    }

    @Test
    void vectorDotCreluAgreesOnTheShortBoundaryValues() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED,
                "vector output layer not used on this JVM");
        int width = 256;
        int qa = 255;
        short[] weights = new short[2 * width];
        for (int i = 0; i < weights.length; i++) {
            weights[i] = (short) (i % 2 == 0 ? 4000 : -4000);
        }
        assertTrue(NnueEvaluator.dotFitsInt(weights, width, qa));
        for (short value : new short[] {Short.MIN_VALUE, -1, 0, 1, (short) qa, (short) (qa + 1), Short.MAX_VALUE}) {
            short[] us = new short[width];
            short[] them = new short[width];
            java.util.Arrays.fill(us, value);
            java.util.Arrays.fill(them, (short) -value);
            assertEquals(NnueEvaluator.dotCreluScalar(us, them, weights, 0, qa),
                    NnueAccumulatorVectorOps.dotCrelu(us, them, NnueAccumulatorVectorOps.widen(weights), 0, qa),
                    "value=" + value);
        }
    }

    @Test
    void theIntLanePathIsOnlyAllowedWhenTheProductsCannotOverflow() {
        // The rule is per half: one perspective of one bucket is summed in int lanes, so the bound applies to each
        // block of `width` weights, not to the whole array.
        short[] small = new short[512];
        java.util.Arrays.fill(small, (short) 20);
        assertTrue(NnueEvaluator.dotFitsInt(small, 256, 127));
        assertTrue(NnueEvaluator.dotFitsInt(small, 256, 1016));

        // One half of 256 weights of 32767: 32767 * 127 * 256 = 1.07e9 fits, and 32767 * 256 * 256 = 2,147,418,112 is
        // the last factor that fits (257 gives 2,155,806,464).
        short[] justFits = new short[512];
        java.util.Arrays.fill(justFits, Short.MAX_VALUE);
        assertTrue(NnueEvaluator.dotFitsInt(justFits, 256, 127));
        assertTrue(NnueEvaluator.dotFitsInt(justFits, 256, 256), "2,147,418,112 is the last factor that fits");
        assertFalse(NnueEvaluator.dotFitsInt(justFits, 256, 257), "32767 * 257 * 256 = 2,155,806,464 overflows an int");
        // 516 weights of 32767 per half at QA 127: 2,147,287,044 fits, and 517 per half (2,151,448,453) does not,
        // although in the 516 case the two halves together are twice the int range.
        short[] fits516 = new short[2 * 516];
        java.util.Arrays.fill(fits516, Short.MAX_VALUE);
        assertTrue(NnueEvaluator.dotFitsInt(fits516, 516, 127), "each half fits, which is what the kernel needs");
        short[] huge = new short[2 * 517];
        java.util.Arrays.fill(huge, Short.MAX_VALUE);
        assertFalse(NnueEvaluator.dotFitsInt(huge, 517, 127), "32767 * 127 * 517 does not fit in an int");
        // One oversized half among small ones decides: the "them" half of the second bucket here.
        short[] oneBadHalf = new short[4 * 256];
        java.util.Arrays.fill(oneBadHalf, (short) 1);
        java.util.Arrays.fill(oneBadHalf, 3 * 256, 4 * 256, Short.MAX_VALUE);
        assertTrue(NnueEvaluator.dotFitsInt(oneBadHalf, 256, 127));
        assertFalse(NnueEvaluator.dotFitsInt(oneBadHalf, 256, 300));
        // The squared factor for QA 255 is 65,025: a half with sum(|w|) 33,025 fits, and 33,026 does not.
        short[] edge = new short[256];
        java.util.Arrays.fill(edge, 0, 255, (short) 129);
        edge[255] = 130;
        assertTrue(NnueEvaluator.dotFitsInt(edge, 256, 255 * 255));
        edge[255] = 131;
        assertFalse(NnueEvaluator.dotFitsInt(edge, 256, 255 * 255));
        // Extreme magnitudes at width 256 with the largest QA still decide correctly: the scalar long path is used.
        short[] us = new short[256];
        short[] them = new short[256];
        java.util.Arrays.fill(us, Short.MAX_VALUE);
        java.util.Arrays.fill(them, Short.MAX_VALUE);
        long expected = 127L * Short.MAX_VALUE * 512;
        assertEquals(expected, NnueEvaluator.dotCreluScalar(us, them, justFits, 0, 127));
    }

    // ---- Guard rejection, fallback and the QA 1016 fixture (#265) -----------------------------------

    /** Accumulators summed by hand from the network's own weights, side to move first. Independent of NnueEvaluator. */
    private static short[][] accumulators(NnueNetwork network, coeusyk.game.chess.core.models.Board board) {
        int width = network.hiddenWidth();
        int us = board.getActiveColor();
        int them = coeusyk.game.chess.core.models.Piece.isWhite(us)
                ? coeusyk.game.chess.core.models.Piece.Black : coeusyk.game.chess.core.models.Piece.White;
        short[][] result = new short[2][];
        for (int perspective = 0; perspective < 2; perspective++) {
            short[] acc = network.ftBiases().clone();
            for (int feature : FeatureExtractor.activeFeatureIndices(board, perspective == 0 ? us : them)) {
                for (int j = 0; j < width; j++) {
                    acc[j] = (short) (acc[j] + network.ftWeights()[feature * width + j]);
                }
            }
            result[perspective] = acc;
        }
        return result;
    }

    @Test
    void guardRejectsAnOutputLayerThatExceedsInt32AndEvaluationFallsBackToTheScalarResult() throws java.io.IOException {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED,
                "vector output layer not used on this JVM");
        // Wide enough that each perspective's half of the sum overflows an int on its own: the kernel sums the two
        // halves separately, so at width 64 (64 * 1016 * 32767 fits) it would be exact and the control below vacuous.
        int width = 128;
        int qa = 1016;
        Random random = new Random(1016L);
        short[] ftWeights = randomShorts(random, FeatureExtractor.FEATURES_PER_PERSPECTIVE * width, 160);
        short[] ftBiases = new short[width];
        java.util.Arrays.fill(ftBiases, (short) 800);
        short[] outputWeights = new short[2 * width];
        java.util.Arrays.fill(outputWeights, Short.MAX_VALUE);
        NnueNetwork network = new NnueNetwork(width, ftWeights, ftBiases, outputWeights, 0, qa, 128, 400,
                "overflow-uuid", "commit", 0L);

        assertFalse(NnueEvaluator.dotFitsInt(outputWeights, width, qa),
                "qa * sum|w| of one half = " + (long) qa * width * Short.MAX_VALUE + " must exceed Integer.MAX_VALUE");

        NnueEvaluator evaluator = new NnueEvaluator(network);
        int beyondInt32 = 0;
        int vectorWouldDiffer = 0;
        for (String fen : NnueFixtureGoldenSupport.corpusFens().subList(0, 50)) {
            coeusyk.game.chess.core.models.Board board = NnueCorpusCategories.toBoard(fen);
            short[][] acc = accumulators(network, board);
            long reference = NnueEvaluator.dotCreluScalar(acc[0], acc[1], outputWeights, 0, qa);
            if (Math.abs(reference) > Integer.MAX_VALUE) {
                beyondInt32++;
            }
            // Negative control: the int-lane kernel really is wrong on this network, so equality below is not vacuous.
            if (NnueAccumulatorVectorOps.dotCrelu(acc[0], acc[1], NnueAccumulatorVectorOps.widen(outputWeights), 0, qa)
                    != reference) {
                vectorWouldDiffer++;
            }
            evaluator.reset(board);
            assertEquals((int) (reference * 400 / ((long) qa * 128)), evaluator.evaluate(board), fen);
        }
        assertTrue(beyondInt32 > 0, "no position produced a raw sum outside int32");
        assertTrue(vectorWouldDiffer > 0, "the int-lane kernel never disagreed, so the fallback was not exercised");
    }

    @Test
    void vectorDotMatchesScalarOnEveryQa1016FixtureCorpusPosition() throws java.io.IOException {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE,
                "jdk.incubator.vector not available");
        NnueNetwork network = NnueNetwork.load(NnueFixtureGoldenSupport.fixturePath(
                NnueFixtureGoldenSupport.FIXTURES.get(2)));
        assertEquals(1016, network.qa());
        assertTrue(NnueEvaluator.dotFitsInt(network.outputWeights(), network.hiddenWidth(), network.qa()),
                "the fixture is expected to take the vector path");
        java.util.List<String> fens = NnueFixtureGoldenSupport.corpusFens();
        assertEquals(393, fens.size());
        for (String fen : fens) {
            short[][] acc = accumulators(network, NnueCorpusCategories.toBoard(fen));
            assertEquals(NnueEvaluator.dotCreluScalar(acc[0], acc[1], network.outputWeights(), 0, network.qa()),
                    NnueAccumulatorVectorOps.dotCrelu(acc[0], acc[1],
                            NnueAccumulatorVectorOps.widen(network.outputWeights()), 0, network.qa()), fen);
        }
    }

    // ---- Squared clipped ReLU and bucket offsets (VNUE v2) -----------------------------------------------------

    /** Activations of one kind: below 0, at 0, exactly QA, above QA, or anywhere in the short range. */
    private static short[] activations(Random random, int width, String kind) {
        short[] values = new short[width];
        for (int i = 0; i < width; i++) {
            values[i] = switch (kind) {
                case "below0" -> (short) -(1 + random.nextInt(32768));
                case "zero" -> 0;
                case "atQa" -> 255;
                case "aboveQa" -> (short) (256 + random.nextInt(32767 - 255));
                default -> (short) (random.nextInt(65536) - 32768);
            };
        }
        return values;
    }

    @Test
    void vectorDotScreluAndCreluMatchScalarAcrossWidthsOffsetsAndActivations() {
        org.junit.jupiter.api.Assumptions.assumeTrue(VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED,
                "vector output layer not used on this JVM");
        Random random = new Random(563L);
        int qa = 255;
        for (int width : new int[] {8, 250, 256, 384, 512}) {
            // Weights from -127 to 127, narrowed at the widest widths so that every half still fits the squared int bound.
            int bound = Math.min(127, 33_025 / width);
            for (int offsetBucket : new int[] {0, 7}) {
                int offset = offsetBucket * 2 * width;
                for (String kind : new String[] {"below0", "zero", "atQa", "aboveQa", "mixed"}) {
                    for (int trial = 0; trial < 5; trial++) {
                        short[] us = activations(random, width, kind);
                        short[] them = activations(random, width, trial % 2 == 0 ? kind : "mixed");
                        short[] weights = randomShorts(random, 8 * 2 * width, bound);
                        int[] widened = NnueAccumulatorVectorOps.widen(weights);
                        String where = "width=" + width + " offset=" + offset + " kind=" + kind + " trial=" + trial;
                        assertTrue(NnueEvaluator.dotFitsInt(weights, width, qa * qa), where);
                        assertEquals(NnueEvaluator.dotScreluScalar(us, them, weights, offset, qa),
                                NnueAccumulatorVectorOps.dotScrelu(us, them, widened, offset, qa), "screlu " + where);
                        assertEquals(NnueEvaluator.dotCreluScalar(us, them, weights, offset, qa),
                                NnueAccumulatorVectorOps.dotCrelu(us, them, widened, offset, qa), "crelu " + where);
                    }
                }
            }
        }
    }

    @Test
    void screluScalarKernelIsTheSquaredLongSum() {
        // Hand values: us = {-5, 0, 3, 255, 300}, them = {1, 2, 255, 256, -1}, qa 255, weights in order.
        short[] us = {-5, 0, 3, 255, 300};
        short[] them = {1, 2, 255, 256, -1};
        short[] weights = {1, 2, 3, 4, 5, 10, 20, 30, 40, 50};
        // us: 0*1 + 0*2 + 9*3 + 65025*4 + 65025*5 = 27 + 260100 + 325125 = 585252
        // them: 1*10 + 4*20 + 65025*30 + 65025*40 + 0*50 = 10 + 80 + 1950750 + 2601000 = 4551840
        assertEquals(585_252L + 4_551_840L, NnueEvaluator.dotScreluScalar(us, them, weights, 0, 255));
        // The same numbers placed behind a 10-weight block of other values.
        short[] shifted = new short[20];
        System.arraycopy(weights, 0, shifted, 10, 10);
        java.util.Arrays.fill(shifted, 0, 10, (short) 99);
        assertEquals(585_252L + 4_551_840L, NnueEvaluator.dotScreluScalar(us, them, shifted, 10, 255));
    }
}
