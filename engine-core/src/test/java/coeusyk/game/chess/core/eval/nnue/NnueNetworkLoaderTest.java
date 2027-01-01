package coeusyk.game.chess.core.eval.nnue;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Round-trips {@link NnueNetwork}'s documented binary format through a hand-written encoder. */
class NnueNetworkLoaderTest {

    @Test
    void loadReconstructsEveryFieldFromAWrittenFile() throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int i = 0; i < ftWeights.length; i++) {
            ftWeights[i] = (short) (i % 37 - 18);
        }
        short[] ftBiases = {1, -2, 3, -4};
        short[] outputWeights = {5, -6, 7, -8, 9, -10, 11, -12};
        int outputBias = 123;

        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, outputBias,
                111, 222, 400, "uuid-1", "commit-1", 1720000000L);

        NnueNetwork loaded = NnueNetwork.load(new ByteArrayInputStream(bytes));

        assertEquals(width, loaded.hiddenWidth());
        assertArrayEquals(ftWeights, loaded.ftWeights());
        assertArrayEquals(ftBiases, loaded.ftBiases());
        assertArrayEquals(outputWeights, loaded.outputWeights());
        assertEquals(outputBias, loaded.outputBias());
        assertEquals(111, loaded.qa());
        assertEquals(222, loaded.qb());
        assertEquals(400, loaded.outputScale());
        assertEquals("uuid-1", loaded.networkUuid());
        assertEquals("commit-1", loaded.trainerCommit());
        assertEquals(1720000000L, loaded.createdAtEpochSeconds());
    }

    // Issue #203 (E-3): every other round-trip test in this class uses width 4 --
    // too small to catch an off-by-one or indexing bug that only manifests at the
    // real candidate net's actual scale (hidden_width=256, PRD Section 4 Network
    // Specification). The real .nnue trainer/scripts/train_candidate_net.py produces
    // is gitignored, never committed (architecture doc Section 9: manifests only,
    // never weight binaries except the tiny CI net), so this exercises the loader at
    // that real scale with synthetic weights instead.
    @Test
    void loadRoundTripsAtRealCandidateNetworkScale() throws IOException {
        int width = 256;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int i = 0; i < ftWeights.length; i++) {
            ftWeights[i] = (short) (i % 2041 - 1020);   // within the qa=127 weight clip (issue #264)
        }
        short[] ftBiases = new short[width];
        for (int i = 0; i < ftBiases.length; i++) {
            ftBiases[i] = (short) (i % 255 - 127);      // within the qa=127 bias clip
        }
        short[] outputWeights = new short[2 * width];
        for (int i = 0; i < outputWeights.length; i++) {
            outputWeights[i] = (short) (i % 65536 - 32768);
        }
        int outputBias = 12345;

        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, outputBias,
                127, 64, 400, "real-scale-uuid", "commit-1", 1720000000L);

        NnueNetwork loaded = NnueNetwork.load(new ByteArrayInputStream(bytes));

        assertEquals(width, loaded.hiddenWidth());
        assertArrayEquals(ftWeights, loaded.ftWeights());
        assertArrayEquals(ftBiases, loaded.ftBiases());
        assertArrayEquals(outputWeights, loaded.outputWeights());
        assertEquals(outputBias, loaded.outputBias());
        assertEquals(127, loaded.qa());
        assertEquals(64, loaded.qb());
    }

    @Test
    void loadRejectsBadMagicBytes() {
        byte[] bytes = {'X', 'X', 'X', 'X'};
        assertThrows(IOException.class, () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
    }

    @Test
    void loadRejectsUnsupportedArchitectureId() throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(1); // formatVersion
        out.writeInt(99); // architectureId — unsupported

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes.toByteArray())));
        assertTrue(thrown.getMessage().contains("architectureId"));
    }

    @Test
    void loadRejectsUnsupportedFeatureSetId() throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(1); // formatVersion
        out.writeInt(1); // architectureId
        out.writeInt(99); // featureSetId — unsupported

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes.toByteArray())));
        assertTrue(thrown.getMessage().contains("featureSetId"));
    }

    @Test
    void loadRejectsOversizedHiddenWidthBeforeAllocatingAnything() throws IOException {
        // A corrupt/hostile header claiming an enormous hiddenWidth must be rejected
        // right after reading that field — never let it drive a huge allocation.
        // No body bytes follow; if the width check didn't run first, this would throw
        // an unrelated EOFException from readShorts instead.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(100_000_000); // hiddenWidth — nonsense
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeUTF("uuid");
        out.writeUTF("commit");
        out.writeLong(0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes.toByteArray())));
        assertTrue(thrown.getMessage().contains("hiddenWidth"));
    }

    @Test
    void loadRejectsZeroHiddenWidth() throws IOException {
        // Boundary case for the same `hiddenWidth <= 0` guard exercised above at the
        // oversized end — zero is the other edge of "<= 0" and wasn't separately covered.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(0); // hiddenWidth — zero, not just "very large"
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeUTF("uuid");
        out.writeUTF("commit");
        out.writeLong(0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes.toByteArray())));
        assertTrue(thrown.getMessage().contains("hiddenWidth"));
    }

    @Test
    void loadRejectsCorruptUtfString() throws IOException {
        // A 3-byte modified-UTF-8 lead (0xE0) whose continuation bytes don't match the
        // required 10xxxxxx pattern (0x00, 0x00) is malformed per DataInput.readUTF's
        // spec — confirmed empirically to throw UTFDataFormatException, unlike an
        // unpaired surrogate byte sequence, which Java's readUTF accepts without error.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(4); // hiddenWidth
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeInt(1);
        out.writeShort(3);
        out.write(0xE0);
        out.write(0x00);
        out.write(0x00);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes.toByteArray())));
        assertTrue(thrown instanceof java.io.UTFDataFormatException,
                "expected UTFDataFormatException for a corrupt UTF string, got " + thrown.getClass());
    }

    // Issue #191, fixed: qa/qb previously loaded with no validation at all (unlike every
    // other header field in this class) — a zero or negative value would load successfully
    // and only fail later, at evaluation time, with an ArithmeticException (divide by
    // zero) or silently wrong output. Four boundary cases below, mirroring the
    // zero/oversized-hiddenWidth pair already covered above.

    @Test
    void loadRejectsZeroQa() throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] ftBiases = new short[width];
        short[] outputWeights = new short[2 * width];
        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                0, 64, 400, "uuid", "commit", 0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("qa"));
    }

    @Test
    void loadRejectsNegativeQa() throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] ftBiases = new short[width];
        short[] outputWeights = new short[2 * width];
        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                -127, 64, 400, "uuid", "commit", 0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("qa"));
    }

    @ParameterizedTest
    @ValueSource(ints = {32768, 65536, Integer.MAX_VALUE})
    void loadRejectsQaAboveShortMax(int badQa) throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] ftBiases = new short[width];
        short[] outputWeights = new short[2 * width];
        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                badQa, 64, 400, "uuid", "commit", 0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("qa"));
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 64, 127, 128, 255, 256, 512, 32767})
    void loadAcceptsSupportedQaValuesAndSafeAccumulation(int qa) throws IOException {
        int width = 2;
        short weightClip = (short) ((Short.MAX_VALUE - qa) / 32);
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int f = 0; f < 32; f++) {
            ftWeights[f * width] = weightClip;
            ftWeights[f * width + 1] = (short) -weightClip;
        }
        short[] ftBiases = {(short) qa, (short) -qa};
        short[] outputWeights = new short[2 * width];
        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                qa, 64, 400, "uuid", "commit", 0L);

        NnueNetwork loaded = NnueNetwork.load(new ByteArrayInputStream(bytes));
        assertEquals(qa, loaded.qa());

        short posAcc = loaded.ftBiases()[0];
        short negAcc = loaded.ftBiases()[1];
        for (int f = 0; f < 32; f++) {
            posAcc = (short) (posAcc + loaded.ftWeights()[f * width]);
            negAcc = (short) (negAcc + loaded.ftWeights()[f * width + 1]);
        }
        assertTrue(posAcc >= 0, "positive accumulation wrapped negative for qa=" + qa + ": " + posAcc);
        assertTrue(negAcc <= 0, "negative accumulation wrapped positive for qa=" + qa + ": " + negAcc);
    }

    @Test
    void loadRejectsZeroQb() throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] ftBiases = new short[width];
        short[] outputWeights = new short[2 * width];
        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                127, 0, 400, "uuid", "commit", 0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("qb"));
    }

    @Test
    void loadRejectsNegativeQb() throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] ftBiases = new short[width];
        short[] outputWeights = new short[2 * width];
        byte[] bytes = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                127, -64, 400, "uuid", "commit", 0L);

        IOException thrown = assertThrows(IOException.class,
                () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("qb"));
    }

    @Test
    void loadRejectsTruncatedFile(@TempDir Path tempDir) throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        short[] ftBiases = new short[width];
        short[] outputWeights = new short[2 * width];
        byte[] fullFile = writeNetwork(width, ftWeights, ftBiases, outputWeights, 0,
                1, 1, 1, "uuid", "commit", 0L);

        Path truncated = tempDir.resolve("truncated.nnue");
        // Chop off the last 10 bytes — the file no longer matches its own declared width.
        byte[] shortBytes = new byte[fullFile.length - 10];
        System.arraycopy(fullFile, 0, shortBytes, 0, shortBytes.length);
        Files.write(truncated, shortBytes);

        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(truncated));
        assertTrue(thrown.getMessage().contains("does not match expected size"));
        // The byte-array entry point applies the same check to a file read whole.
        IOException fromBytes = assertThrows(IOException.class, () -> NnueNetwork.load(shortBytes));
        assertTrue(fromBytes.getMessage().contains("does not match expected size"), fromBytes.getMessage());
    }

    // ---- Issue #264: load-time int16 accumulator bound (<= 32 active features) ----

    /** Width-2 network where neuron 0 carries {@code weight} on {@code count} features and {@code bias}. */
    private static byte[] netWithNeuron0(int count, short weight, short bias) throws IOException {
        int width = 2;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int f = 0; f < count; f++) {
            ftWeights[f * width] = weight;
        }
        short[] ftBiases = {bias, 0};
        return writeNetwork(width, ftWeights, ftBiases, new short[2 * width], 0, 127, 64, 400, "u", "c", 0L);
    }

    private static void assertRejectedAsOverflow(byte[] bytes, String direction) {
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("accumulator overflow risk"), thrown.getMessage());
        assertTrue(thrown.getMessage().contains("hidden neuron 0"), thrown.getMessage());
        assertTrue(thrown.getMessage().contains(direction), thrown.getMessage());
    }

    @Test
    void loadAcceptsExactPositiveInt16Boundary() throws IOException {
        // 767 + 32 * 1000 == 32767 exactly.
        NnueNetwork.load(new ByteArrayInputStream(netWithNeuron0(32, (short) 1000, (short) 767)));
    }

    @Test
    void loadRejectsOneAbovePositiveInt16Boundary() throws IOException {
        // 768 + 32 * 1000 == 32768.
        assertRejectedAsOverflow(netWithNeuron0(32, (short) 1000, (short) 768), "above the int16 maximum");
    }

    @Test
    void loadAcceptsExactNegativeInt16Boundary() throws IOException {
        // -768 + 32 * -1000 == -32768, representable, so not an overflow.
        NnueNetwork.load(new ByteArrayInputStream(netWithNeuron0(32, (short) -1000, (short) -768)));
    }

    @Test
    void loadRejectsOneBelowNegativeInt16Boundary() throws IOException {
        // -769 + 32 * -1000 == -32769.
        assertRejectedAsOverflow(netWithNeuron0(32, (short) -1000, (short) -769), "below the int16 minimum");
    }

    @Test
    void loadOnlyCountsThirtyTwoFeaturesNotEveryLargeWeight() throws IOException {
        // 40 large weights exist but at most 32 features can be active, so only 32 count.
        NnueNetwork.load(new ByteArrayInputStream(netWithNeuron0(40, (short) 1000, (short) 767)));
        // The 33rd weight being large does not rescue a net whose 32 largest already overflow.
        assertRejectedAsOverflow(netWithNeuron0(40, (short) 1000, (short) 768), "above the int16 maximum");
    }

    @Test
    void loadIgnoresOppositeSignWeightsWhenBoundingEachDirection() throws IOException {
        // Negative weights cannot reduce the worst positive sum (fewer features may be active).
        int width = 2;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int f = 0; f < 32; f++) {
            ftWeights[f * width] = 1000;
        }
        for (int f = 32; f < 64; f++) {
            ftWeights[f * width] = -3000;
        }
        byte[] bytes = writeNetwork(width, ftWeights, new short[] {768, 0}, new short[2 * width], 0,
                127, 64, 400, "u", "c", 0L);
        assertRejectedAsOverflow(bytes, "above the int16 maximum");
    }

    @Test
    void loadChecksEveryHiddenNeuronNotJustTheFirst() throws IOException {
        int width = 3;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int f = 0; f < 32; f++) {
            ftWeights[f * width + 2] = 1000;
        }
        byte[] bytes = writeNetwork(width, ftWeights, new short[] {0, 0, 768}, new short[2 * width], 0,
                127, 64, 400, "u", "c", 0L);
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("hidden neuron 2"), thrown.getMessage());
    }

    @Test
    void loadRejectsExternallyGeneratedNetWithUnclippedExtremeWeights() throws IOException {
        // What an exporter that skipped weight clipping would produce: full-range int16 everywhere.
        int width = 2;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        java.util.Arrays.fill(ftWeights, Short.MAX_VALUE);
        byte[] high = writeNetwork(width, ftWeights, new short[] {Short.MAX_VALUE, 0}, new short[2 * width], 0,
                127, 64, 400, "u", "c", 0L);
        assertRejectedAsOverflow(high, "above the int16 maximum");

        java.util.Arrays.fill(ftWeights, Short.MIN_VALUE);
        byte[] low = writeNetwork(width, ftWeights, new short[] {Short.MIN_VALUE, 0}, new short[2 * width], 0,
                127, 64, 400, "u", "c", 0L);
        assertRejectedAsOverflow(low, "below the int16 minimum");
    }

    @Test
    void loadRejectsOverflowOnFileEntryPointToo(@TempDir Path tempDir) throws IOException {
        Path file = tempDir.resolve("unsafe.nnue");
        Files.write(file, netWithNeuron0(32, (short) 1000, (short) 768));
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(file));
        assertTrue(thrown.getMessage().contains("accumulator overflow risk"), thrown.getMessage());
    }

    @Test
    void loadStillAcceptsTheProductionQaClipEnvelope() throws IOException {
        // qa=127 production contract: bias clip 127, weight clip floor((32767-127)/32) == 1020.
        NnueNetwork.load(new ByteArrayInputStream(netWithNeuron0(32, (short) 1020, (short) 127)));
        NnueNetwork.load(new ByteArrayInputStream(netWithNeuron0(32, (short) -1020, (short) -127)));
    }

    @Test
    void committedSupportedFixtureSatisfiesTheAccumulatorBound() throws IOException {
        Path current = Path.of("").toAbsolutePath();
        while (current != null && !Files.exists(current.resolve("engine-core/src/test/resources/nnue/d6-export-fixture.nnue"))) {
            current = current.getParent();
        }
        assertTrue(current != null, "committed fixture not found from the working directory");
        NnueNetwork loaded = NnueNetwork.load(current.resolve("engine-core/src/test/resources/nnue/d6-export-fixture.nnue"));
        assertTrue(loaded.hiddenWidth() > 0);
    }

    /**
     * Scalar coverage only (develop has no vector dot kernel or guard): an output layer whose
     * {@code qa * sum(|w|)} exceeds the int32 range must still evaluate exactly, because the scalar loop
     * sums {@code long} products. The weights are asserted to exceed the bound, and the test asserts that
     * real positions produced a raw sum outside int32, so it cannot pass vacuously.
     */
    @Test
    void scalarEvaluationIsExactWhenTheOutputSumExceedsInt32() throws IOException {
        int width = 64;
        int qa = 1016;
        int qb = 128;
        int outputScale = 400;
        java.util.Random random = new java.util.Random(1016L);
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int i = 0; i < ftWeights.length; i++) {
            ftWeights[i] = (short) (random.nextInt(321) - 160);
        }
        short[] ftBiases = new short[width];
        java.util.Arrays.fill(ftBiases, (short) 800);
        short[] outputWeights = new short[2 * width];
        java.util.Arrays.fill(outputWeights, (short) 32767);

        long absSum = 0;
        for (short w : outputWeights) {
            absSum += Math.abs((long) w);
        }
        assertTrue((long) qa * absSum > Integer.MAX_VALUE,
                "the fixture must exceed the int32 bound, qa * sum|w| = " + (long) qa * absSum);

        NnueNetwork network = NnueNetwork.load(new ByteArrayInputStream(writeNetwork(width, ftWeights, ftBiases,
                outputWeights, 0, qa, qb, outputScale, "overflow-uuid", "commit", 0L)));
        NnueEvaluator evaluator = new NnueEvaluator(network);

        int beyondInt32 = 0;
        java.util.List<String> fens = NnueFixtureGoldenSupport.corpusFens().subList(0, 50);
        for (String fen : fens) {
            coeusyk.game.chess.core.models.Board board = NnueCorpusCategories.toBoard(fen);
            evaluator.reset(board);
            boolean whiteToMove = coeusyk.game.chess.core.models.Piece.isWhite(board.getActiveColor());
            long sum = 0;
            int usColor = board.getActiveColor();
            int themColor = whiteToMove ? coeusyk.game.chess.core.models.Piece.Black : coeusyk.game.chess.core.models.Piece.White;
            for (int perspective = 0; perspective < 2; perspective++) {
                int color = perspective == 0 ? usColor : themColor;
                // Independent of NnueEvaluator: sum the active feature rows into an int16 accumulator by hand.
                short[] acc = ftBiases.clone();
                for (int feature : FeatureExtractor.activeFeatureIndices(board, color)) {
                    for (int j = 0; j < width; j++) {
                        acc[j] = (short) (acc[j] + ftWeights[feature * width + j]);
                    }
                }
                int weightBase = perspective == 0 ? 0 : width;
                for (int j = 0; j < width; j++) {
                    long activation = Math.max(0, Math.min(acc[j], qa));
                    sum += activation * outputWeights[weightBase + j];
                }
            }
            if (Math.abs(sum) > Integer.MAX_VALUE) {
                beyondInt32++;
            }
            int expected = (int) (sum * outputScale / ((long) qa * qb));
            assertEquals(expected, evaluator.evaluate(board), "scalar evaluate differs from the long reference for " + fen);
        }
        assertTrue(beyondInt32 > 0, "no position produced a raw output sum outside int32, the test proved nothing");
    }

    /**
     * An accumulator at the loader's own worst-case limit at qa 1016 must load and must not wrap: every
     * feature weight is the largest the production clip allows and the bias is 1023, so a start position
     * (32 active features) sits at {@code bias + 32 * weight} = 32767 exactly, the int16 maximum, and then
     * clamps to qa.
     */
    @Test
    void evaluateAtTheLoaderBoundEdgeDoesNotWrap() throws IOException {
        int width = 8;
        int qa = 1016;
        short weightClip = (short) ((Short.MAX_VALUE - qa) / 32);   // 992
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        java.util.Arrays.fill(ftWeights, weightClip);
        short[] ftBiases = new short[width];
        short bias = (short) (Short.MAX_VALUE - 32 * weightClip);   // 1023
        java.util.Arrays.fill(ftBiases, bias);
        short[] outputWeights = new short[2 * width];
        java.util.Arrays.fill(outputWeights, 0, width, (short) 1);
        java.util.Arrays.fill(outputWeights, width, 2 * width, (short) 2);
        int outputBias = 500;

        NnueNetwork network = NnueNetwork.load(new ByteArrayInputStream(writeNetwork(width, ftWeights, ftBiases,
                outputWeights, outputBias, qa, 128, 400, "edge-uuid", "commit", 0L)));
        NnueEvaluator evaluator = new NnueEvaluator(network);
        coeusyk.game.chess.core.models.Board board = new coeusyk.game.chess.core.models.Board();
        evaluator.reset(board);

        assertEquals(1023, bias);
        assertEquals(Short.MAX_VALUE, bias + 32 * weightClip, "the edge case must sit exactly on the int16 maximum");
        // Raw accumulators first: all 32 start-position pieces fire, so every neuron must reach exactly 32767.
        for (int color : new int[] {coeusyk.game.chess.core.models.Piece.White, coeusyk.game.chess.core.models.Piece.Black}) {
            for (short value : evaluator.currentAccumulator(color)) {
                assertEquals(Short.MAX_VALUE, value, "accumulator wrapped or did not reach 32767");
            }
        }
        // Every neuron clamps to qa on both sides: us weights 1, them weights 2.
        long sum = (long) qa * width * 1 + (long) qa * width * 2 + outputBias;
        assertEquals((int) (sum * 400 / ((long) qa * 128)), evaluator.evaluate(board));
    }

    // ---- Format version 2: activation and output buckets ----------------------------------------------

    private static final int CRELU = 0;
    private static final int SCRELU = 1;

    /** Version 2 header and body with every header field free, so a test can corrupt exactly one of them. */
    private static byte[] writeV2(int version, int width, int quantVersion, int qa, int qb, int outputScale,
                                  int activation, int buckets, short[] outputWeights, int[] outputBiases)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(version);
        out.writeInt(1); // architectureId
        out.writeInt(1); // featureSetId
        out.writeInt(width);
        out.writeInt(quantVersion);
        out.writeInt(qa);
        out.writeInt(qb);
        out.writeInt(outputScale);
        out.writeInt(activation);
        out.writeInt(buckets);
        out.writeUTF("v2-uuid");
        out.writeUTF("v2-commit");
        out.writeLong(1720000000L);
        int ftCount = FeatureExtractor.FEATURES_PER_PERSPECTIVE * Math.max(width, 0);
        for (int i = 0; i < ftCount; i++) {
            out.writeShort(i % 11 - 5);
        }
        for (int i = 0; i < Math.max(width, 0); i++) {
            out.writeShort(i % 3);
        }
        for (short w : outputWeights) {
            out.writeShort(w);
        }
        for (int b : outputBiases) {
            out.writeInt(b);
        }
        return bytes.toByteArray();
    }

    /** A well-formed version 2 file at width 4 with the given activation code and bucket count. */
    private static byte[] validV2(int activation, int buckets) throws IOException {
        return writeV2(2, 4, 1, 255, 64, 400, activation, buckets, distinctOutputWeights(4, buckets), distinctBiases(buckets));
    }

    /** One distinct value per slot, so that any reordering of the buckets or halves changes the array. */
    private static short[] distinctOutputWeights(int width, int buckets) {
        short[] weights = new short[buckets * 2 * width];
        for (int i = 0; i < weights.length; i++) {
            weights[i] = (short) (i * 7 - 200);
        }
        return weights;
    }

    private static int[] distinctBiases(int buckets) {
        int[] biases = new int[buckets];
        for (int b = 0; b < buckets; b++) {
            biases[b] = 1000 + 17 * b - (b % 2) * 5000;
        }
        return biases;
    }

    @Test
    void loadV1GivesCreluAndOneBucket() throws IOException {
        NnueNetwork loaded = NnueNetwork.load(netWithNeuron0(1, (short) 3, (short) 1));

        assertEquals(NnueNetwork.Activation.CRELU, loaded.activation());
        assertEquals(1, loaded.outputBuckets());
        assertEquals(0, loaded.outputBias());
        assertEquals(0, loaded.outputBias(0));
        assertEquals(1, loaded.formatVersion());
        assertEquals(127, loaded.qa());
        assertEquals(64, loaded.qb());
        assertEquals(400, loaded.outputScale());
    }

    @ParameterizedTest
    @CsvSource({"0,1", "0,8", "1,1", "1,8"})
    void loadV2ReconstructsEveryField(int activation, int buckets) throws IOException {
        int width = 4;
        short[] outputWeights = distinctOutputWeights(width, buckets);
        int[] biases = distinctBiases(buckets);
        byte[] bytes = writeV2(2, width, 1, 255, 64, 444, activation, buckets, outputWeights, biases);

        NnueNetwork loaded = NnueNetwork.load(new ByteArrayInputStream(bytes));

        assertEquals(2, loaded.formatVersion());
        assertEquals(activation == CRELU ? NnueNetwork.Activation.CRELU : NnueNetwork.Activation.SCRELU,
                loaded.activation());
        assertEquals(buckets, loaded.outputBuckets());
        assertEquals(width, loaded.hiddenWidth());
        assertEquals(255, loaded.qa());
        assertEquals(64, loaded.qb());
        assertEquals(444, loaded.outputScale());
        assertEquals("v2-uuid", loaded.networkUuid());
        assertEquals("v2-commit", loaded.trainerCommit());
        assertEquals(1720000000L, loaded.createdAtEpochSeconds());
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int i = 0; i < ftWeights.length; i++) {
            ftWeights[i] = (short) (i % 11 - 5);
        }
        assertArrayEquals(ftWeights, loaded.ftWeights(), "feature weights");
        assertArrayEquals(new short[] {0, 1, 2, 0}, loaded.ftBiases(), "feature biases");
        assertArrayEquals(outputWeights, loaded.outputWeights(), "output weights are laid out bucket by bucket");
        for (int b = 0; b < buckets; b++) {
            assertEquals(biases[b], loaded.outputBias(b), "bias of bucket " + b);
        }
        assertEquals(biases[0], loaded.outputBias());
        // The same file through the byte[] entry point applies the length check as well and gives the same network.
        assertArrayEquals(outputWeights, NnueNetwork.load(bytes).outputWeights());
    }

    @ParameterizedTest
    @ValueSource(ints = {-1, 2, 7, Integer.MIN_VALUE})
    void loadV2RejectsUnknownActivation(int activation) throws IOException {
        byte[] bytes = writeV2(2, 4, 1, 255, 64, 400, activation, 1, distinctOutputWeights(4, 1), distinctBiases(1));
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(bytes));
        assertTrue(thrown.getMessage().contains("activation"), thrown.getMessage());
        assertTrue(thrown.getMessage().contains(Integer.toString(activation)), thrown.getMessage());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, 2, 7, 9, -8, 1_000_000_000})
    void loadV2RejectsBucketCountsOtherThanOneAndEight(int buckets) throws IOException {
        // No body of the declared size can exist for these counts, so a loader that allocated from the count first
        // would fail on memory or on a short read instead of naming the value.
        byte[] bytes = writeV2(2, 4, 1, 255, 64, 400, CRELU, buckets, new short[8], new int[1]);
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("outputBuckets"), thrown.getMessage());
        assertTrue(thrown.getMessage().contains(Integer.toString(buckets)), thrown.getMessage());
    }

    @Test
    void loadV2RejectsUnsupportedArithmetic() throws IOException {
        short[] w1 = distinctOutputWeights(4, 1);
        int[] b1 = distinctBiases(1);
        assertV2Rejected(writeV2(2, 4, 1, 254, 64, 400, CRELU, 1, w1, b1), "qa", "254");
        assertV2Rejected(writeV2(2, 4, 1, 256, 64, 400, CRELU, 1, w1, b1), "qa", "256");
        assertV2Rejected(writeV2(2, 4, 1, 255, 63, 400, CRELU, 1, w1, b1), "qb", "63");
        assertV2Rejected(writeV2(2, 4, 1, 255, 128, 400, CRELU, 1, w1, b1), "qb", "128");
        assertV2Rejected(writeV2(2, 4, 1, 255, 64, 0, CRELU, 1, w1, b1), "outputScale", "0");
        assertV2Rejected(writeV2(2, 4, 1, 255, 64, -1, CRELU, 1, w1, b1), "outputScale", "-1");
        assertV2Rejected(writeV2(2, 4, 1, 255, 64, 10_001, CRELU, 1, w1, b1), "outputScale", "10001");
        assertV2Rejected(writeV2(2, 0, 1, 255, 64, 400, CRELU, 1, new short[0], b1), "hiddenWidth", "0");
        assertV2Rejected(writeV2(2, 4097, 1, 255, 64, 400, CRELU, 1, new short[8194], b1), "hiddenWidth", "4097");
        assertV2Rejected(writeV2(2, 4, 2, 255, 64, 400, CRELU, 1, w1, b1), "quantVersion", "2");
        assertV2Rejected(writeV2(2, 4, 0, 255, 64, 400, CRELU, 1, w1, b1), "quantVersion", "0");
    }

    private static void assertV2Rejected(byte[] bytes, String field, String value) {
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains(field), thrown.getMessage());
        assertTrue(thrown.getMessage().contains(value), thrown.getMessage());
    }

    @Test
    void loadV2AcceptsTheLimitsOfItsArithmetic() throws IOException {
        for (int scale : new int[] {1, 10_000}) {
            NnueNetwork loaded = NnueNetwork.load(writeV2(2, 4, 1, 255, 64, scale, SCRELU, 8,
                    distinctOutputWeights(4, 8), distinctBiases(8)));
            assertEquals(scale, loaded.outputScale());
        }
        int width = 4096;
        NnueNetwork widest = NnueNetwork.load(writeV2(2, width, 1, 255, 64, 10_000, SCRELU, 8,
                distinctOutputWeights(width, 8), distinctBiases(8)));
        assertEquals(width, widest.hiddenWidth());
        assertEquals(8 * 2 * width, widest.outputWeights().length);
    }

    @Test
    void loadV1StillAcceptsWhatItAcceptedBeforeVersion2() throws IOException {
        int width = 4;
        short[] ftWeights = new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * width];
        for (int[] arithmetic : new int[][] {{254, 64, 400}, {256, 64, 400}, {255, 63, 400}, {255, 128, 400},
                {255, 64, 0}, {255, 64, -1}, {255, 64, 10_001}}) {
            NnueNetwork loaded = NnueNetwork.load(writeNetwork(width, ftWeights, new short[width], new short[2 * width],
                    5, arithmetic[0], arithmetic[1], arithmetic[2], "u", "c", 0L));
            assertEquals(arithmetic[0], loaded.qa());
            assertEquals(arithmetic[1], loaded.qb());
            assertEquals(arithmetic[2], loaded.outputScale());
            assertEquals(NnueNetwork.Activation.CRELU, loaded.activation());
        }
    }

    @Test
    void loadV2RejectsTruncatedAndOversizedFiles() throws IOException {
        for (int buckets : new int[] {1, 8}) {
            byte[] full = validV2(SCRELU, buckets);
            NnueNetwork.load(full); // control: the untouched file is accepted
            byte[] shorter = java.util.Arrays.copyOf(full, full.length - 1);
            byte[] longer = java.util.Arrays.copyOf(full, full.length + 1);
            for (byte[] bad : new byte[][] {shorter, longer}) {
                IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(bad));
                assertTrue(thrown.getMessage().contains("does not match expected size"), thrown.getMessage());
            }
        }
    }

    @Test
    void loadV2RejectsTruncatedAndOversizedFilesOnTheFileEntryPointToo(@TempDir Path tempDir) throws IOException {
        byte[] full = validV2(CRELU, 8);
        Path shorter = Files.write(tempDir.resolve("shorter.nnue"), java.util.Arrays.copyOf(full, full.length - 1));
        Path longer = Files.write(tempDir.resolve("longer.nnue"), java.util.Arrays.copyOf(full, full.length + 1));
        assertThrows(IOException.class, () -> NnueNetwork.load(shorter));
        assertThrows(IOException.class, () -> NnueNetwork.load(longer));
        assertEquals(8, NnueNetwork.load(Files.write(tempDir.resolve("exact.nnue"), full)).outputBuckets());
    }

    @Test
    void loadV2AppliesTheAccumulatorBound() throws IOException {
        // Same worst case as the version 1 test: bias 768 plus 32 weights of 1000 reaches 32768.
        int width = 2;
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        for (int field : new int[] {2, 1, 1, width, 1, 255, 64, 400, CRELU, 1}) {
            out.writeInt(field);
        }
        out.writeUTF("u");
        out.writeUTF("c");
        out.writeLong(0L);
        for (int f = 0; f < FeatureExtractor.FEATURES_PER_PERSPECTIVE; f++) {
            for (int j = 0; j < width; j++) {
                out.writeShort(f < 32 && j == 0 ? 1000 : 0);
            }
        }
        out.writeShort(768);
        out.writeShort(0);
        for (int i = 0; i < 2 * width; i++) {
            out.writeShort(0);
        }
        out.writeInt(0);
        assertRejectedAsOverflow(bytes.toByteArray(), "above the int16 maximum");
    }

    @ParameterizedTest
    @ValueSource(ints = {0, 3, -1, Integer.MAX_VALUE})
    void loadRejectsVersionsOtherThanOneAndTwo(int version) throws IOException {
        byte[] bytes = writeV2(version, 4, 1, 255, 64, 400, CRELU, 1, distinctOutputWeights(4, 1), distinctBiases(1));
        IOException thrown = assertThrows(IOException.class, () -> NnueNetwork.load(new ByteArrayInputStream(bytes)));
        assertTrue(thrown.getMessage().contains("format version " + version), thrown.getMessage());
        assertTrue(thrown.getMessage().contains("1 and 2"), "the message names the versions this build reads: " + thrown.getMessage());
    }

    @Test
    void outputBucketFollowsTheTable() {
        int[][] table = {{2, 0}, {5, 0}, {6, 1}, {9, 1}, {10, 2}, {13, 2}, {14, 3}, {17, 3}, {18, 4}, {21, 4},
                {22, 5}, {25, 5}, {26, 6}, {29, 6}, {30, 7}, {32, 7}};
        for (int[] row : table) {
            assertEquals(row[1], NnueNetwork.outputBucket(row[0], 8), "pieces " + row[0]);
            assertEquals(0, NnueNetwork.outputBucket(row[0], 1), "one bucket always gives 0, pieces " + row[0]);
        }
    }

    @Test
    void outputBucketStaysInRangeForPositionsOutsideTheLegalPieceCounts() {
        // A FEN set through UCI can hold more than 32 pieces, and a test position can hold fewer than 2.
        assertEquals(0, NnueNetwork.outputBucket(1, 8));
        assertEquals(0, NnueNetwork.outputBucket(0, 8));
        assertEquals(7, NnueNetwork.outputBucket(33, 8));
        assertEquals(7, NnueNetwork.outputBucket(40, 8));
        assertEquals(7, NnueNetwork.outputBucket(64, 8));
        assertEquals(0, NnueNetwork.outputBucket(40, 1));
        assertEquals(0, NnueNetwork.outputBucket(1, 1));
    }

    private static byte[] writeNetwork(int width, short[] ftWeights, short[] ftBiases, short[] outputWeights,
                                        int outputBias, int qa, int qb, int outputScale,
                                        String uuid, String commit, long createdAt) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeBytes("VNUE");
        out.writeInt(1); // formatVersion
        out.writeInt(1); // architectureId
        out.writeInt(1); // featureSetId
        out.writeInt(width);
        out.writeInt(1); // quantVersion
        out.writeInt(qa);
        out.writeInt(qb);
        out.writeInt(outputScale);
        out.writeUTF(uuid);
        out.writeUTF(commit);
        out.writeLong(createdAt);
        for (short w : ftWeights) {
            out.writeShort(w);
        }
        for (short b : ftBiases) {
            out.writeShort(b);
        }
        for (short w : outputWeights) {
            out.writeShort(w);
        }
        out.writeInt(outputBias);
        return bytes.toByteArray();
    }
}
