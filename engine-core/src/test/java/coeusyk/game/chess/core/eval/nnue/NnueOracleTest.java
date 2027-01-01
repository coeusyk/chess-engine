package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * PR C-2: {@link NnueOracle}'s dequantization math verified against hand-computed
 * values, per issue acceptance criteria (not just "doesn't throw").
 *
 * <p>Hand computation for {@link #matchesHandComputedScoreOnUniformWeightNetwork()}:
 * a bare-kings position has exactly 2 pieces. With every ftWeight = 5 and every
 * ftBias = 0, each perspective's accumulator is uniformly {@code 2 * 5 = 10} at every
 * of the 2 hidden dims (2 pieces each contributing weight 5, no clipping since
 * qa=127). With outputWeights all 64 and qb=64 (weight/qb = 1.0 exactly): sum =
 * 10*64 + 10*64 + 10*64 + 10*64 = 2560; outputBias=0; float32Score =
 * 2560 * 100 / (127 * 64) = 256000 / 8128 = 31.49606...; int16Score truncates the
 * same integer division to 31. absoluteError = |31.49606... - 31| = 0.49606...
 */
class NnueOracleTest {

    private static final String BARE_KINGS_FEN = "4k3/8/8/8/8/8/8/4K3 w - - 0 1";

    private static NnueNetwork uniformNetwork() {
        int hiddenWidth = 2;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth];
        java.util.Arrays.fill(ftWeights, (short) 5);
        short[] ftBiases = new short[]{0, 0};
        short[] outputWeights = new short[]{64, 64, 64, 64};
        return new NnueNetwork(hiddenWidth, ftWeights, ftBiases, outputWeights,
                0, 127, 64, 100, "oracle-test-uuid", "test-commit", 0L);
    }

    @Test
    void matchesHandComputedScoreOnUniformWeightNetwork() {
        NnueNetwork network = uniformNetwork();
        Board board = new Board(BARE_KINGS_FEN);

        NnueOracle.OracleResult result = NnueOracle.compareInt16VsFloat32(network, board);

        assertEquals(31, result.int16Score());
        assertEquals(256000.0 / 8128.0, result.float32Score(), 1e-9);
        assertEquals(Math.abs(256000.0 / 8128.0 - 31), result.absoluteError(), 1e-9);
    }

    @Test
    void int16ScoreMatchesIndependentNnueEvaluatorForSamePosition() {
        NnueNetwork network = TestNetworks.synthetic(8);
        Board board = new Board();
        NnueEvaluator evaluator = new NnueEvaluator(network);
        evaluator.reset(board);
        int directScore = evaluator.evaluate(board);

        NnueOracle.OracleResult result = NnueOracle.compareInt16VsFloat32(network, board);

        assertEquals(directScore, result.int16Score());
    }

    @Test
    void zeroWeightNetworkHasZeroDivergence() {
        int hiddenWidth = 4;
        NnueNetwork network = new NnueNetwork(hiddenWidth,
                new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth],
                new short[hiddenWidth], new short[2 * hiddenWidth],
                0, 127, 64, 100, "zero-uuid", "test-commit", 0L);

        NnueOracle.OracleResult result = NnueOracle.compareInt16VsFloat32(network, new Board());

        assertEquals(0, result.int16Score());
        assertEquals(0.0, result.float32Score(), 1e-9);
        assertEquals(0.0, result.absoluteError(), 1e-9);
    }

    @Test
    void batchAggregatesMaxAndMeanAbsoluteErrorAcrossFens() {
        NnueNetwork network = uniformNetwork();

        NnueOracle.BatchOracleResult batch = NnueOracle.compareBatch(network, List.of(BARE_KINGS_FEN, BARE_KINGS_FEN));

        assertEquals(2, batch.results().size());
        double expectedError = Math.abs(256000.0 / 8128.0 - 31);
        assertEquals(expectedError, batch.maxAbsoluteError(), 1e-9);
        assertEquals(expectedError, batch.meanAbsoluteError(), 1e-9);
    }

    /** All four heads on the same quantised weights: the integer score and the floating-point score differ by under 1 cp. */
    @Test
    void integerAndFloatScoresAgreeWithinOneCentipawnOnAllFourHeads() throws java.io.IOException {
        List<String> fens = NnueFixtureGoldenSupport.corpusFens().stream().map(fen -> fen + " 0 1").toList();
        for (NnueNetwork.Activation activation : NnueNetwork.Activation.values()) {
            for (int buckets : new int[] {1, 8}) {
                NnueNetwork network = TestNetworks.syntheticV2(256, activation, buckets);
                NnueOracle.BatchOracleResult batch = NnueOracle.compareBatch(network, fens);
                assertEquals(fens.size(), batch.results().size());
                assertTrue(batch.maxAbsoluteError() <= 1.0,
                        activation + " " + buckets + " buckets: max |float - int| = " + batch.maxAbsoluteError());
                // Not vacuous: the scores are not all zero.
                assertTrue(batch.results().stream().filter(r -> r.int16Score() != 0).count() > 100,
                        activation + " " + buckets);
            }
        }
        // Version 1 through the same path.
        NnueOracle.BatchOracleResult v1 = NnueOracle.compareBatch(TestNetworks.synthetic(256), fens);
        assertTrue(v1.maxAbsoluteError() <= 1.0, "version 1: " + v1.maxAbsoluteError());
    }

    @Test
    void theOracleAppliesTheVersion2ScoreBoundAndNotTheVersion1() {
        int width = 256;
        short[] ftBiases = new short[width];
        java.util.Arrays.fill(ftBiases, (short) 255);
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] outputWeights = new short[2 * width];
        java.util.Arrays.fill(outputWeights, 0, width, (short) 1);
        Board start = new Board();

        NnueNetwork v2 = new NnueNetwork(width, ftWeights, ftBiases, outputWeights, NnueNetwork.Activation.SCRELU, 1,
                new int[] {0}, 255, 64, 10_000, "bound-v2", "test", 0L);
        NnueOracle.OracleResult bounded = NnueOracle.compareInt16VsFloat32(v2, start);
        assertEquals(30_000, bounded.int16Score());
        assertEquals(30_000.0, bounded.float32Score(), 1e-9);

        NnueNetwork v1 = new NnueNetwork(width, ftWeights, ftBiases, outputWeights, 0, 255, 64, 10_000,
                "bound-v1", "test", 0L);
        NnueOracle.OracleResult unbounded = NnueOracle.compareInt16VsFloat32(v1, start);
        assertEquals(40_000, unbounded.int16Score());
        assertEquals(40_000.0, unbounded.float32Score(), 1e-9);
    }

    @Test
    void theOracleReadsTheBucketFromItsOwnPieceCount() {
        // Bucket b has the single bias 4080 * (b + 1) and no weights, so the oracle score of a position is 100 * (b + 1).
        int width = 4;
        int[] biases = new int[8];
        for (int b = 0; b < 8; b++) {
            biases[b] = 4080 * (b + 1);
        }
        NnueNetwork network = new NnueNetwork(width, new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width],
                new short[width], new short[8 * 2 * width], NnueNetwork.Activation.CRELU, 8, biases, 255, 64, 400,
                "oracle-buckets", "test", 0L);
        String[] fens = {"4k3/8/8/8/8/8/8/4K3 w - - 0 1", "4k3/pp6/8/8/8/8/PP6/4K3 w - - 0 1",
                "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"};
        int[] expectedBucket = {0, 1, 7};
        for (int i = 0; i < fens.length; i++) {
            assertEquals(100.0 * (expectedBucket[i] + 1), NnueOracle.compareInt16VsFloat32(network, new Board(fens[i])).float32Score(), 1e-9);
        }
    }

    @Test
    void batchOnEmptyFenListReturnsZeroAggregatesNotDivideByZero() {
        NnueNetwork network = uniformNetwork();

        NnueOracle.BatchOracleResult batch = NnueOracle.compareBatch(network, List.of());

        assertTrue(batch.results().isEmpty());
        assertEquals(0.0, batch.maxAbsoluteError());
        assertEquals(0.0, batch.meanAbsoluteError());
    }
}
