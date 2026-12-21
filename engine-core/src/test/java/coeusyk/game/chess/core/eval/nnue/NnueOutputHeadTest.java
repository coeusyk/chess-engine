package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.EnumSource;

import java.io.IOException;
import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The output head of a format version 2 network (activation, material-count buckets, score bound), checked against
 * {@link NnueReferenceScore}, which shares no head arithmetic with {@link NnueEvaluator}, and against hand-computed
 * values. Version 1 behavior is pinned where this change could move it.
 */
class NnueOutputHeadTest {

    private static final String START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

    /** One position per bucket, 2, 6, 10, 14, 18, 22, 26 and 32 pieces (the tests read networkScore, so bare kings are fine). */
    private static final String[] FEN_PER_BUCKET = {
            "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
            "4k3/pp6/8/8/8/8/PP6/4K3 w - - 0 1",
            "4k3/pppp4/8/8/8/8/PPPP4/4K3 w - - 0 1",
            "4k3/pppppp2/8/8/8/8/PPPPPP2/4K3 w - - 0 1",
            "r3k2r/pppppp2/8/8/8/8/PPPPPP2/R3K2R w - - 0 1",
            "rn2k1nr/pppppp2/8/8/8/8/PPPPPP2/RN2K1NR w - - 0 1",
            "rnb1kbnr/pppppp2/8/8/8/8/PPPPPP2/RNB1KBNR w - - 0 1",
            START};

    /**
     * Every accumulator element sits exactly at QA for every position: zero feature weights and bias QA. The score then
     * depends on the output layer alone, which makes hand-computed expectations possible.
     */
    private static NnueNetwork saturated(NnueNetwork.Activation activation, int buckets, short[] outputWeights,
                                         int[] outputBiases, int outputScale, boolean version2) {
        int width = 256;
        short[] ftBiases = new short[width];
        Arrays.fill(ftBiases, (short) 255);
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        if (!version2) {
            return new NnueNetwork(width, ftWeights, ftBiases, outputWeights, outputBiases[0], 255, 64, outputScale,
                    "saturated", "test", 0L);
        }
        return new NnueNetwork(width, ftWeights, ftBiases, outputWeights, activation, buckets, outputBiases, 255, 64,
                outputScale, "saturated", "test", 0L);
    }

    /** The mover's half of the one bucket carries {@code count} weights of 1, the rest is zero. */
    private static short[] onesInTheMoversHalf(int count) {
        short[] weights = new short[2 * 256];
        Arrays.fill(weights, 0, count, (short) 1);
        return weights;
    }

    private static int score(NnueNetwork network, String fen) {
        NnueEvaluator evaluator = new NnueEvaluator(network);
        Board board = new Board(fen);
        evaluator.reset(board);
        return evaluator.networkScore(board);
    }

    // ---- Version 1 must not move -----------------------------------------------------------------------

    @Test
    void v2WithEqualBucketsEqualsV1OnTheEmpyreanIWeights() throws IOException {
        NnueNetwork v1 = NnueNetwork.load(RepoPaths.repoRoot().resolve("networks/empyrean-1/empyrean-1.nnue"));
        assertEquals(NnueNetwork.Activation.CRELU, v1.activation());
        assertEquals(1, v1.outputBuckets());
        int block = 2 * v1.hiddenWidth();
        short[] eightBlocks = new short[8 * block];
        int[] biases = new int[8];
        for (int b = 0; b < 8; b++) {
            System.arraycopy(v1.outputWeights(), 0, eightBlocks, b * block, block);
            biases[b] = v1.outputBias();
        }
        NnueNetwork v2 = new NnueNetwork(v1.hiddenWidth(), v1.ftWeights(), v1.ftBiases(), eightBlocks,
                NnueNetwork.Activation.CRELU, 8, biases, v1.qa(), v1.qb(), v1.outputScale(),
                v1.networkUuid(), v1.trainerCommit(), v1.createdAtEpochSeconds());
        NnueEvaluator evaluator1 = new NnueEvaluator(v1);
        NnueEvaluator evaluator2 = new NnueEvaluator(v2);

        int checked = 0;
        int outside = 0;
        for (String fen : NnueFixtureGoldenSupport.corpusFens()) {
            Board board = NnueCorpusCategories.toBoard(fen);
            evaluator1.reset(board);
            evaluator2.reset(board);
            int s1 = evaluator1.networkScore(board);
            assertEquals(s1, evaluator2.networkScore(board), fen);
            assertEquals(s1, NnueReferenceScore.score(v1, board), "independent reference, " + fen);
            if (Math.abs(s1) > NnueEvaluator.SCORE_BOUND) {
                outside++;
            }
            checked++;
        }
        assertTrue(checked > 300, "the corpus must be the whole corpus, got " + checked);
        assertEquals(0, outside, "the equality above is only claimed for scores inside the version 2 bound");
    }

    @Test
    void aVersion1NetworkIsNotBounded() {
        NnueNetwork v1 = saturated(null, 1, onesInTheMoversHalf(256), new int[] {0}, 10_000, false);
        assertEquals(40_000, score(v1, START), "255 * 256 * 10,000 / (255 * 64), and no bound");
        short[] negative = new short[2 * 256];
        Arrays.fill(negative, 0, 256, (short) -1);
        assertEquals(-40_000, score(saturated(null, 1, negative, new int[] {0}, 10_000, false), START));
    }

    @Test
    void version1ExplainOutputIsUnchanged() {
        // Output of the version 1 code before format version 2 existed, for this network and position.
        int width = 2;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        Arrays.fill(ftWeights, (short) 5);
        NnueNetwork network = new NnueNetwork(width, ftWeights, new short[width], new short[] {64, 64, 64, 64},
                0, 127, 64, 100, "explain-v1", "test", 0L);
        NnueEvaluator evaluator = new NnueEvaluator(network);
        Board board = new Board(START);
        evaluator.reset(board);

        String expected = "--- nnue eval breakdown ---\n"
                + "  pre-activation us    min=160 max=160 clipped=2/2\n"
                + "  pre-activation them  min=160 max=160 clipped=2/2\n"
                + "  output contribution  us=16256 them=16256 bias=0 qa=127 qb=64 outputScale=100\n"
                + "  int16 score           +400 cp\n"
                + "  float32 oracle score  +400.0000 cp  delta=0.0000";
        assertEquals(expected, evaluator.explainEval(board));
    }

    // ---- Version 2 head against the independent reference ------------------------------------------------

    @ParameterizedTest
    @EnumSource(NnueNetwork.Activation.class)
    void version2HeadsMatchTheIndependentReferenceOnTheWholeCorpus(NnueNetwork.Activation activation) throws IOException {
        for (int buckets : new int[] {1, 8}) {
            NnueNetwork network = TestNetworks.syntheticV2(256, activation, buckets);
            assertTrue(NnueEvaluator.dotFitsInt(network.outputWeights(), 256,
                    activation == NnueNetwork.Activation.SCRELU ? 255 * 255 : 255), "this network is meant for the vector path");
            NnueEvaluator evaluator = new NnueEvaluator(network);
            int distinctScores = 0;
            int previous = Integer.MIN_VALUE;
            for (String fen : NnueFixtureGoldenSupport.corpusFens()) {
                Board board = NnueCorpusCategories.toBoard(fen);
                evaluator.reset(board);
                int actual = evaluator.networkScore(board);
                assertEquals(NnueReferenceScore.score(network, board), actual,
                        activation + " " + buckets + " buckets " + fen);
                distinctScores += actual != previous ? 1 : 0;
                previous = actual;
            }
            assertTrue(distinctScores > 100, "the scores must vary, or the comparison proves nothing");
        }
    }

    @Test
    void version1SyntheticNetworkStillMatchesTheReference() throws IOException {
        NnueNetwork network = TestNetworks.synthetic(256);
        NnueEvaluator evaluator = new NnueEvaluator(network);
        for (String fen : NnueFixtureGoldenSupport.corpusFens()) {
            Board board = NnueCorpusCategories.toBoard(fen);
            evaluator.reset(board);
            assertEquals(NnueReferenceScore.score(network, board), evaluator.networkScore(board), fen);
        }
    }

    @Test
    void theBucketsReallyChangeTheScore() {
        NnueNetwork network = TestNetworks.syntheticV2(256, NnueNetwork.Activation.SCRELU, 8);
        // Same weights read through one bucket only: the 8-bucket score on a 32-piece position equals the
        // bucket-7 slice and differs from the slice that a 2-piece position selects.
        java.util.Set<Integer> scores = new java.util.HashSet<>();
        for (String fen : FEN_PER_BUCKET) {
            scores.add(score(network, fen));
        }
        assertTrue(scores.size() >= 6, "eight buckets of distinct weights must give mostly distinct scores: " + scores);
    }

    // ---- Exact arithmetic ----------------------------------------------------------------------------------

    @ParameterizedTest
    @EnumSource(NnueNetwork.Activation.class)
    void theBiasJoinsAtTheActivationScaleInEveryBucket(NnueNetwork.Activation activation) {
        // Zero feature weights and biases: every activation is 0, so the score is the bias alone. A bias of
        // 4080 * (b + 1) is 100 * (b + 1) cp at scale 400 for both heads (4080 = 16320 / 4, 16320 = 255 * 64).
        int width = 8;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        int[] biases = new int[8];
        for (int b = 0; b < 8; b++) {
            biases[b] = 4080 * (b + 1);
        }
        NnueNetwork network = new NnueNetwork(width, ftWeights, new short[width], new short[8 * 2 * width], activation,
                8, biases, 255, 64, 400, "bias", "test", 0L);
        for (int b = 0; b < 8; b++) {
            assertEquals(100 * (b + 1), score(network, FEN_PER_BUCKET[b]), activation + " bucket " + b);
        }
    }

    @ParameterizedTest
    @EnumSource(NnueNetwork.Activation.class)
    void theScoreTruncatesTowardZeroInOneDivision(NnueNetwork.Activation activation) {
        // score = bias * 400 / 16320 for both heads (the squared head scales bias and divisor by 255 together).
        int width = 8;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int[] row : new int[][] {{-61, -1}, {-20, 0}, {20, 0}, {61, 1}, {-82, -2}, {82, 2}}) {
            NnueNetwork network = new NnueNetwork(width, ftWeights, new short[width], new short[2 * width], activation, 1,
                    new int[] {row[0]}, 255, 64, 400, "trunc", "test", 0L);
            assertEquals(row[1], score(network, START), activation + " bias " + row[0]);
        }
    }

    @ParameterizedTest
    @CsvSource({"CRELU,41", "SCRELU,10404"})
    void qaIsNotDividedOutBeforeTheScale(NnueNetwork.Activation activation, short weight) {
        // One activation of 1, so the sum is the weight. CReLU: 41 * 400 / (255 * 64) = 1.005. Squared:
        // 10,404 * 400 / (255^2 * 64) = 1. Dividing the sum by 255 first gives 0 and 40, and then a score of 0.
        int width = 8;
        short[] ftBiases = new short[width];
        ftBiases[0] = 1;
        for (int sign : new int[] {1, -1}) {
            short[] weights = new short[2 * width];
            weights[0] = (short) (sign * weight);
            NnueNetwork network = new NnueNetwork(width, new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width],
                    ftBiases, weights, activation, 1, new int[] {0}, 255, 64, 400, "order", "test", 0L);
            assertEquals(sign, score(network, START));
        }
    }

    @Test
    void screluIsExactAtTheIntLimit() {
        // 255 weights of 129 and one of 130 sum to 33,025, and 255^2 * 33,025 = 2,147,450,625 is the largest value
        // that fits an int here. These are legal i16 weights above the training clip of 127.
        short[] weights = new short[2 * 256];
        Arrays.fill(weights, 0, 255, (short) 129);
        weights[255] = 130;
        short[] allAtQa = new short[256];
        Arrays.fill(allAtQa, (short) 255);
        short[] zero = new short[256];
        assertTrue(NnueEvaluator.dotFitsInt(weights, 256, 255 * 255));
        assertEquals(2_147_450_625L, NnueEvaluator.dotScreluScalar(allAtQa, zero, weights, 0, 255));
        if (VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED) {
            assertEquals(2_147_450_625L,
                    NnueAccumulatorVectorOps.dotScrelu(allAtQa, zero, NnueAccumulatorVectorOps.widen(weights), 0, 255));
        }
        // 2,147,450,625 / (255 * 255 * 64) at scale 1 is 516 cp, and the head of the evaluator agrees.
        NnueNetwork network = saturated(NnueNetwork.Activation.SCRELU, 1, weights, new int[] {0}, 1, true);
        assertEquals(516, score(network, START));
        assertEquals(516, NnueReferenceScore.score(network, new Board(START)));
    }

    @Test
    void screluOneAboveTheIntLimitTakesTheScalarPathAndStaysExact() {
        // The last weight 131 makes the half sum 33,026: 255^2 * 33,026 = 2,147,515,650 does not fit an int.
        short[] weights = new short[2 * 256];
        Arrays.fill(weights, 0, 255, (short) 129);
        weights[255] = 131;
        short[] allAtQa = new short[256];
        Arrays.fill(allAtQa, (short) 255);
        short[] zero = new short[256];
        assertFalse(NnueEvaluator.dotFitsInt(weights, 256, 255 * 255));
        assertEquals(2_147_515_650L, NnueEvaluator.dotScreluScalar(allAtQa, zero, weights, 0, 255));
        if (VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED) {
            // Negative control: the int kernel really wraps here, so the evaluator result below is not vacuous.
            assertNotEquals(2_147_515_650L,
                    NnueAccumulatorVectorOps.dotScrelu(allAtQa, zero, NnueAccumulatorVectorOps.widen(weights), 0, 255));
        }
        NnueNetwork network = saturated(NnueNetwork.Activation.SCRELU, 1, weights, new int[] {0}, 1, true);
        assertEquals(516, score(network, START), "a wrapped int sum would give -516");
    }

    @Test
    void screluInTheLastBucketUsesThatBucketsWeights() {
        // The same limit weights in bucket 7 of an 8 bucket network: the offset 7 * 2 * 256 must be applied.
        short[] weights = new short[8 * 2 * 256];
        Arrays.fill(weights, 7 * 512, 7 * 512 + 255, (short) 129);
        weights[7 * 512 + 255] = 130;
        NnueNetwork network = saturated(NnueNetwork.Activation.SCRELU, 8, weights, new int[8], 1, true);
        assertEquals(516, score(network, START), "32 pieces select bucket 7");
        assertEquals(0, score(network, FEN_PER_BUCKET[6]), "26 pieces select bucket 6, which has no weights");
    }

    @Test
    void aWeightsNetworkAboveTheIntLimitGivesTheLongReferenceOnTheScalarPath() throws IOException {
        // Large random weights: each half sums far beyond an int, so the evaluator must take the scalar loop.
        NnueNetwork base = TestNetworks.syntheticV2(256, NnueNetwork.Activation.SCRELU, 8);
        java.util.Random random = new java.util.Random(563L);
        short[] weights = new short[8 * 2 * 256];
        for (int i = 0; i < weights.length; i++) {
            weights[i] = (short) (random.nextInt(65535) - 32767);
        }
        NnueNetwork network = new NnueNetwork(256, base.ftWeights(), base.ftBiases(), weights,
                NnueNetwork.Activation.SCRELU, 8, new int[8], 255, 64, 1, "big", "test", 0L);
        assertFalse(NnueEvaluator.dotFitsInt(weights, 256, 255 * 255));
        NnueEvaluator evaluator = new NnueEvaluator(network);

        int unclamped = 0;
        for (String fen : NnueFixtureGoldenSupport.corpusFens().subList(0, 100)) {
            Board board = NnueCorpusCategories.toBoard(fen);
            evaluator.reset(board);
            int actual = evaluator.networkScore(board);
            assertEquals(NnueReferenceScore.score(network, board), actual, fen);
            if (actual != 0 && Math.abs(actual) < NnueEvaluator.SCORE_BOUND) {
                unclamped++;
            }
        }
        assertTrue(unclamped > 50, "most scores must lie inside the bound or the test proves little: " + unclamped);
    }

    @Test
    void theVectorAndTheScalarPathAgreeOnAVersion2Network() throws IOException {
        Assumptions.assumeTrue(VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED,
                "vector output layer not used on this JVM");
        for (NnueNetwork.Activation activation : NnueNetwork.Activation.values()) {
            NnueNetwork network = TestNetworks.syntheticV2(256, activation, 8);
            NnueEvaluator evaluator = new NnueEvaluator(network); // vector path: the weights are small
            for (String fen : NnueFixtureGoldenSupport.corpusFens().subList(0, 100)) {
                Board board = NnueCorpusCategories.toBoard(fen);
                evaluator.reset(board);
                assertEquals(NnueReferenceScore.score(network, board), evaluator.networkScore(board), fen);
            }
        }
    }

    // ---- The score bound ------------------------------------------------------------------------------------

    @ParameterizedTest
    @EnumSource(NnueNetwork.Activation.class)
    void v2ScoreIsBounded(NnueNetwork.Activation activation) {
        // Every activation at QA and n weights of 1 give n * 10,000 / 64 cp for both heads (CReLU:
        // 255 * n * 10,000 / (255 * 64), squared: 255^2 * n * 10,000 / (255^2 * 64)), so 256 weights give 40,000.
        NnueNetwork high = saturated(activation, 1, onesInTheMoversHalf(256), new int[] {0}, 10_000, true);
        assertEquals(30_000, score(high, START), "a head that would give 40,000 returns the bound");
        short[] negative = new short[2 * 256];
        Arrays.fill(negative, 0, 256, (short) -1);
        assertEquals(-30_000, score(saturated(activation, 1, negative, new int[] {0}, 10_000, true), START));
        // A score of 300,000 in the same way, and exactly on the bound and one step inside it.
        short[] big = new short[2 * 256];
        Arrays.fill(big, 0, 256, (short) 8);
        assertEquals(30_000, score(saturated(activation, 1, big, new int[] {0}, 10_000, true), START));
        assertEquals(30_000, score(saturated(activation, 1, onesInTheMoversHalf(192), new int[] {0}, 10_000, true), START));
        assertEquals(29_843, score(saturated(activation, 1, onesInTheMoversHalf(191), new int[] {0}, 10_000, true), START));
        // 512 weights of 32,767 give 2,621,360,000, which changes sign when it is narrowed to int before the bound.
        short[] largest = new short[2 * 256];
        Arrays.fill(largest, Short.MAX_VALUE);
        assertEquals(30_000, score(saturated(activation, 1, largest, new int[] {0}, 10_000, true), START));
        Arrays.fill(largest, (short) -Short.MAX_VALUE);
        assertEquals(-30_000, score(saturated(activation, 1, largest, new int[] {0}, 10_000, true), START));
    }

    // ---- The debug breakdown ---------------------------------------------------------------------------------

    @Test
    void version2ExplainNamesTheHeadAndKeepsTheScoreLineFormat() {
        NnueNetwork network = TestNetworks.syntheticV2(256, NnueNetwork.Activation.SCRELU, 8);
        NnueEvaluator evaluator = new NnueEvaluator(network);
        for (int bucket = 0; bucket < 8; bucket++) {
            Board board = new Board(FEN_PER_BUCKET[bucket]);
            evaluator.reset(board);
            String text = evaluator.explainEval(board);
            int pieces = 2 + 4 * bucket;
            assertTrue(text.contains("  output head           activation=SCRELU pieces=" + (bucket == 7 ? 32 : pieces)
                    + " bucket=" + bucket + " of 8\n"), text);
            assertTrue(text.contains("bias=" + network.outputBias(bucket) + " qa=255 qb=64 outputScale=400"), text);
            // External parity scripts parse this line, so its format must not change.
            java.util.regex.Matcher matcher = java.util.regex.Pattern
                    .compile("(?m)^  int16 score {11}([+-]\\d+) cp$").matcher(text);
            assertTrue(matcher.find(), text);
            assertEquals(evaluator.networkScore(board), Integer.parseInt(matcher.group(1).replace("+", "")), text);
        }
    }

    @Test
    void version2ExplainContributionsAreTheSquaredSumsOfTheSelectedBucket() {
        // Saturated accumulators, bucket 7 weights of 1 in the mover's half: the squared contribution is 255^2 * 256.
        short[] weights = new short[8 * 2 * 256];
        Arrays.fill(weights, 7 * 512, 7 * 512 + 256, (short) 1);
        NnueNetwork network = saturated(NnueNetwork.Activation.SCRELU, 8, weights, new int[] {0, 0, 0, 0, 0, 0, 0, 77}, 400, true);
        NnueEvaluator evaluator = new NnueEvaluator(network);
        Board board = new Board(START);
        evaluator.reset(board);
        String text = evaluator.explainEval(board);
        assertTrue(text.contains("us=" + 255 * 255 * 256 + " them=0 bias=77 qa=255 qb=64 outputScale=400"), text);
    }

    @Test
    void theEvaluatorReadsTheBucketFromTheBoardItIsGiven() {
        // evaluate() and networkScore() take the bucket from the board at call time, so one evaluator serves
        // positions of different piece counts after reset.
        NnueNetwork network = TestNetworks.syntheticV2(256, NnueNetwork.Activation.CRELU, 8);
        NnueEvaluator evaluator = new NnueEvaluator(network);
        List<String> fens = List.of(FEN_PER_BUCKET);
        for (int round = 0; round < 2; round++) {
            for (String fen : fens) {
                Board board = new Board(fen);
                evaluator.reset(board);
                assertEquals(NnueReferenceScore.score(network, board), evaluator.networkScore(board), fen);
            }
        }
    }
}
