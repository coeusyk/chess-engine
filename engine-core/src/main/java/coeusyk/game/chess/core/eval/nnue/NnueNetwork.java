package coeusyk.game.chess.core.eval.nnue;

import java.io.BufferedInputStream;
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

/**
 * Immutable NNUE network weights: (768 -&gt; hiddenWidth) x2 -&gt; 1, feature-transformer
 * weights shared between the two perspectives (PRD §3 Network Specification).
 * Safe to share by reference across every {@code NnueEvaluator} instance/thread —
 * nothing here is mutated after {@link #load}.
 *
 * <p>Binary format (big-endian, this engine's own versioned layout — the contract
 * a future Python exporter must produce):
 * <pre>
 * u8[4]  magic = "VNUE"
 * i32    formatVersion
 * i32    architectureId
 * i32    featureSetId
 * i32    hiddenWidth
 * i32    quantVersion
 * i32    qa, qb, outputScale
 * utf    networkUuid           (DataOutput#writeUTF-compatible)
 * utf    trainerCommit
 * i64    createdAtEpochSeconds
 * i16[FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth]  ftWeights (row-major per feature)
 * i16[hiddenWidth]                                              ftBiases
 * i16[2 * hiddenWidth]                                          outputWeights (perspective-major: "us" then "them")
 * i32                                                            outputBias
 * </pre>
 *
 * <p>Format version 2 (same endianness and string encoding) adds the output head: an activation and a number of
 * material-count output buckets. Two fields follow {@code outputScale}, and the output layer is stored per bucket:
 * <pre>
 * i32    formatVersion = 2
 * ...    as version 1 up to and including outputScale
 * i32    activation            (0 clipped ReLU, 1 squared clipped ReLU)
 * i32    outputBuckets         (1 or 8)
 * utf    networkUuid, utf trainerCommit, i64 createdAtEpochSeconds
 * i16[FEATURES_PER_PERSPECTIVE * hiddenWidth]                   ftWeights
 * i16[hiddenWidth]                                              ftBiases
 * i16[outputBuckets * 2 * hiddenWidth]                          outputWeights, bucket by bucket, each bucket
 *                                                               "us" half first, then "them"
 * i32[outputBuckets]                                            outputBias, one per bucket
 * </pre>
 * A version 2 file must have {@code quantVersion} 1, {@code qa} 255, {@code qb} 64, {@code hiddenWidth} 1 to 4,096 and
 * {@code outputScale} 1 to 10,000. Those limits keep every intermediate of the output formula inside {@code long}.
 * A version 1 file is read as clipped ReLU with one bucket, with the same checks as before, and its scores are
 * unchanged. The bucket is {@code (pieces - 2) / 4}, kings counted, limited to the last bucket (see
 * {@link #outputBucket}). The trainer's exporter still writes version 1 only.
 */
public final class NnueNetwork {

    /** The activation applied to each accumulator element before the output weights. */
    public enum Activation { CRELU, SCRELU }

    private static final byte[] MAGIC = {'V', 'N', 'U', 'E'};
    private static final int FORMAT_VERSION = 1;
    private static final int FORMAT_VERSION_2 = 2;
    private static final int V2_QA = 255;
    private static final int V2_QB = 64;
    private static final int V2_MAX_OUTPUT_SCALE = 10_000;
    // This build implements exactly one network topology and one feature set
    // (plain 768 dual-perspective, see FeatureExtractor). No forward-compat
    // logic — a file declaring any other id is rejected outright, not
    // best-effort interpreted.
    private static final int SUPPORTED_ARCHITECTURE_ID = 1;
    private static final int SUPPORTED_FEATURE_SET_ID = 1;
    // Sane upper bound on hiddenWidth, checked before any large array is allocated —
    // a .nnue path is user-supplied input to the UCI process (PRD §4), so a corrupt
    // or hostile header must be rejected before it can force a huge allocation.
    private static final int MAX_HIDDEN_WIDTH = 4096;
    private static final int MAX_QA = Short.MAX_VALUE;
    // A legal position has at most 32 pieces (FeatureExtractor's own buffer), hence at most
    // 32 active features per perspective. Must match the trainer's MAX_ACTIVE_FEATURES.
    static final int MAX_ACTIVE_FEATURES = 32;

    private final int hiddenWidth;
    private final short[] ftWeights;
    private final short[] ftBiases;
    private final short[] outputWeights;
    private final int[] outputBiases;
    private final Activation activation;
    private final int outputBuckets;
    private final int formatVersion;
    private final int qa;
    private final int qb;
    private final int outputScale;
    private final String networkUuid;
    private final String trainerCommit;
    private final long createdAtEpochSeconds;

    /** A format version 1 network: clipped ReLU, one output bucket. */
    public NnueNetwork(int hiddenWidth, short[] ftWeights, short[] ftBiases, short[] outputWeights,
                        int outputBias, int qa, int qb, int outputScale,
                        String networkUuid, String trainerCommit, long createdAtEpochSeconds) {
        this(1, hiddenWidth, ftWeights, ftBiases, outputWeights, Activation.CRELU, 1, new int[] {outputBias},
                qa, qb, outputScale, networkUuid, trainerCommit, createdAtEpochSeconds);
    }

    /**
     * A format version 2 network. {@code outputWeights} holds {@code outputBuckets} blocks of {@code 2 * hiddenWidth},
     * bucket by bucket, the mover's half first; {@code outputBiases} has one entry per bucket.
     */
    public NnueNetwork(int hiddenWidth, short[] ftWeights, short[] ftBiases, short[] outputWeights,
                        Activation activation, int outputBuckets, int[] outputBiases, int qa, int qb, int outputScale,
                        String networkUuid, String trainerCommit, long createdAtEpochSeconds) {
        this(FORMAT_VERSION_2, hiddenWidth, ftWeights, ftBiases, outputWeights, activation, outputBuckets,
                outputBiases, qa, qb, outputScale, networkUuid, trainerCommit, createdAtEpochSeconds);
    }

    private NnueNetwork(int formatVersion, int hiddenWidth, short[] ftWeights, short[] ftBiases,
                        short[] outputWeights, Activation activation, int outputBuckets, int[] outputBiases,
                        int qa, int qb, int outputScale,
                        String networkUuid, String trainerCommit, long createdAtEpochSeconds) {
        if (outputBuckets < 1) {
            throw new IllegalArgumentException("outputBuckets " + outputBuckets + " < 1");
        }
        if (outputBiases.length != outputBuckets) {
            throw new IllegalArgumentException("outputBiases length " + outputBiases.length + " != " + outputBuckets);
        }
        int expectedFtWeights = FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth;
        if (ftWeights.length != expectedFtWeights) {
            throw new IllegalArgumentException(
                    "ftWeights length " + ftWeights.length + " != " + expectedFtWeights);
        }
        if (ftBiases.length != hiddenWidth) {
            throw new IllegalArgumentException("ftBiases length " + ftBiases.length + " != " + hiddenWidth);
        }
        if (outputWeights.length != (long) outputBuckets * 2 * hiddenWidth) {
            throw new IllegalArgumentException("outputWeights length " + outputWeights.length + " != "
                    + (long) outputBuckets * 2 * hiddenWidth);
        }
        this.hiddenWidth = hiddenWidth;
        this.ftWeights = ftWeights;
        this.ftBiases = ftBiases;
        this.outputWeights = outputWeights;
        this.outputBiases = outputBiases;
        this.activation = activation;
        this.outputBuckets = outputBuckets;
        this.formatVersion = formatVersion;
        this.qa = qa;
        this.qb = qb;
        this.outputScale = outputScale;
        this.networkUuid = networkUuid;
        this.trainerCommit = trainerCommit;
        this.createdAtEpochSeconds = createdAtEpochSeconds;
    }

    public static NnueNetwork load(Path path) throws IOException {
        long fileSize = Files.size(path);
        try (InputStream in = new BufferedInputStream(Files.newInputStream(path))) {
            return load(in, fileSize);
        }
    }

    public static NnueNetwork load(InputStream rawIn) throws IOException {
        return load(rawIn, null);
    }

    /** Loads a network from the complete bytes of its file, with the same length check as the {@link Path} entry point. */
    public static NnueNetwork load(byte[] fileBytes) throws IOException {
        return load(new ByteArrayInputStream(fileBytes), (long) fileBytes.length);
    }

    /**
     * @param knownTotalBytes the exact file size, when known (the {@link Path} entry
     *                        point), so the body's declared length can be checked
     *                        against it before the (potentially large) weight arrays
     *                        are allocated; {@code null} for the generic
     *                        {@link InputStream} entry point, which has no length to
     *                        check against (used by tests with in-memory streams).
     */
    private static NnueNetwork load(InputStream rawIn, Long knownTotalBytes) throws IOException {
        CountingInputStream counting = new CountingInputStream(rawIn);
        DataInputStream in = new DataInputStream(counting);
        byte[] magic = new byte[4];
        in.readFully(magic);
        if (magic[0] != MAGIC[0] || magic[1] != MAGIC[1] || magic[2] != MAGIC[2] || magic[3] != MAGIC[3]) {
            throw new IOException("not a .nnue file (bad magic bytes)");
        }
        int formatVersion = in.readInt();
        if (formatVersion != FORMAT_VERSION && formatVersion != FORMAT_VERSION_2) {
            throw new IOException("unsupported .nnue format version " + formatVersion
                    + " (this build reads versions " + FORMAT_VERSION + " and " + FORMAT_VERSION_2 + ")");
        }
        boolean v2 = formatVersion == FORMAT_VERSION_2;
        int architectureId = in.readInt();
        if (architectureId != SUPPORTED_ARCHITECTURE_ID) {
            throw new IOException("unsupported architectureId " + architectureId
                    + " (this build only supports architectureId " + SUPPORTED_ARCHITECTURE_ID + ")");
        }
        int featureSetId = in.readInt();
        if (featureSetId != SUPPORTED_FEATURE_SET_ID) {
            throw new IOException("unsupported featureSetId " + featureSetId
                    + " (this build only supports featureSetId " + SUPPORTED_FEATURE_SET_ID + ")");
        }
        int hiddenWidth = in.readInt();
        if (hiddenWidth <= 0 || hiddenWidth > MAX_HIDDEN_WIDTH) {
            throw new IOException("hiddenWidth " + hiddenWidth + " out of range (1.." + MAX_HIDDEN_WIDTH + ")");
        }
        int quantVersion = in.readInt(); // version 1 ignores it (reserved); version 2 requires 1
        if (v2 && quantVersion != 1) {
            throw new IOException("quantVersion " + quantVersion + " is not supported in format version 2 (only 1)");
        }
        int qa = in.readInt();
        if (qa <= 0 || qa > MAX_QA) {
            throw new IOException("qa " + qa + " out of range (1.." + MAX_QA + ")");
        }
        if (v2 && qa != V2_QA) {
            throw new IOException("qa " + qa + " is not supported in format version 2 (only " + V2_QA + ")");
        }
        int qb = in.readInt();
        if (qb <= 0) {
            throw new IOException("qb " + qb + " out of range (must be positive)");
        }
        if (v2 && qb != V2_QB) {
            throw new IOException("qb " + qb + " is not supported in format version 2 (only " + V2_QB + ")");
        }
        int outputScale = in.readInt();
        Activation activation = Activation.CRELU;
        int outputBuckets = 1;
        if (v2) {
            if (outputScale < 1 || outputScale > V2_MAX_OUTPUT_SCALE) {
                throw new IOException("outputScale " + outputScale + " out of range in format version 2 (1.."
                        + V2_MAX_OUTPUT_SCALE + ")");
            }
            int activationCode = in.readInt();
            if (activationCode != 0 && activationCode != 1) {
                throw new IOException("unknown activation " + activationCode + " (0 is clipped ReLU, 1 is squared)");
            }
            activation = activationCode == 0 ? Activation.CRELU : Activation.SCRELU;
            outputBuckets = in.readInt();
            if (outputBuckets != 1 && outputBuckets != 8) {
                throw new IOException("outputBuckets " + outputBuckets + " is not supported (1 or 8)");
            }
        }
        String networkUuid = in.readUTF();
        String trainerCommit = in.readUTF();
        long createdAtEpochSeconds = in.readLong();

        if (knownTotalBytes != null) {
            long expectedBodyBytes = 2L * FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth // ftWeights
                    + 2L * hiddenWidth                                                              // ftBiases
                    + 2L * outputBuckets * 2 * hiddenWidth                                          // outputWeights
                    + 4L * outputBuckets;                                                           // outputBias
            long expectedTotal = counting.bytesRead() + expectedBodyBytes;
            if (knownTotalBytes != expectedTotal) {
                throw new IOException("file size " + knownTotalBytes + " does not match expected size "
                        + expectedTotal + " for hiddenWidth=" + hiddenWidth + " (truncated, oversized, or corrupt)");
            }
        }

        short[] ftWeights = readShorts(in, FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth);
        short[] ftBiases = readShorts(in, hiddenWidth);
        short[] outputWeights = readShorts(in, outputBuckets * 2 * hiddenWidth);
        int[] outputBiases = new int[outputBuckets];
        for (int b = 0; b < outputBuckets; b++) {
            outputBiases[b] = in.readInt();
        }

        validateAccumulatorBounds(hiddenWidth, ftWeights, ftBiases);

        return new NnueNetwork(formatVersion, hiddenWidth, ftWeights, ftBiases, outputWeights, activation,
                outputBuckets, outputBiases, qa, qb, outputScale, networkUuid, trainerCommit,
                createdAtEpochSeconds);
    }

    /**
     * Rejects weights/biases whose feature-transformer accumulator could leave the signed
     * int16 range for some position (issue #264). {@code NnueEvaluator} accumulates in
     * {@code short} without saturation, so an out-of-range sum would wrap silently into a
     * garbage evaluation. For each hidden neuron the worst case over at most
     * {@link #MAX_ACTIVE_FEATURES} simultaneously active features is
     * {@code bias + (sum of the 32 largest positive weights)} on the high side and
     * {@code bias + (sum of the 32 most negative weights)} on the low side; both must stay
     * inside [-32768, 32767]. This ignores which feature sets can actually co-occur, so it is
     * conservative, but it is never stricter than the trainer's own check
     * ({@code bias + 32 * max|w|}): any net the Python quantizer accepts loads here.
     * Runs once at load time; nothing here is on the search path.
     */
    private static void validateAccumulatorBounds(int hiddenWidth, short[] ftWeights, short[] ftBiases)
            throws IOException {
        int features = FeatureExtractor.FEATURES_PER_PERSPECTIVE;
        int[] column = new int[features];
        for (int j = 0; j < hiddenWidth; j++) {
            for (int f = 0; f < features; f++) {
                column[f] = ftWeights[f * hiddenWidth + j];
            }
            Arrays.sort(column);
            long positive = 0;
            long negative = 0;
            for (int k = 0; k < MAX_ACTIVE_FEATURES; k++) {
                positive += Math.max(0, column[features - 1 - k]);
                negative += Math.min(0, column[k]);
            }
            long worstHigh = ftBiases[j] + positive;
            long worstLow = ftBiases[j] + negative;
            if (worstHigh > Short.MAX_VALUE) {
                throw new IOException("accumulator overflow risk at hidden neuron " + j + ": bias "
                        + ftBiases[j] + " plus the " + MAX_ACTIVE_FEATURES + " largest feature weights reaches "
                        + worstHigh + ", above the int16 maximum " + Short.MAX_VALUE
                        + " (network was not exported with clipped feature-transformer weights)");
            }
            if (worstLow < Short.MIN_VALUE) {
                throw new IOException("accumulator overflow risk at hidden neuron " + j + ": bias "
                        + ftBiases[j] + " plus the " + MAX_ACTIVE_FEATURES + " most negative feature weights reaches "
                        + worstLow + ", below the int16 minimum " + Short.MIN_VALUE
                        + " (network was not exported with clipped feature-transformer weights)");
            }
        }
    }

    private static short[] readShorts(DataInputStream in, int count) throws IOException {
        short[] values = new short[count];
        for (int i = 0; i < count; i++) {
            values[i] = in.readShort();
        }
        return values;
    }

    /** Tracks bytes consumed so the header's declared size can be checked before allocating the body arrays. */
    private static final class CountingInputStream extends FilterInputStream {
        private long count = 0;

        CountingInputStream(InputStream in) {
            super(in);
        }

        @Override
        public int read() throws IOException {
            int b = super.read();
            if (b != -1) {
                count++;
            }
            return b;
        }

        @Override
        public int read(byte[] b, int off, int len) throws IOException {
            int n = super.read(b, off, len);
            if (n > 0) {
                count += n;
            }
            return n;
        }

        long bytesRead() {
            return count;
        }
    }

    public int hiddenWidth() {
        return hiddenWidth;
    }

    /** Row-major: feature {@code f}'s weights occupy {@code [f*hiddenWidth, (f+1)*hiddenWidth)}. */
    short[] ftWeights() {
        return ftWeights;
    }

    short[] ftBiases() {
        return ftBiases;
    }

    /**
     * Bucket by bucket, each bucket {@code 2 * hiddenWidth} long: {@code [0, hiddenWidth)} for "us" (the mover),
     * {@code [hiddenWidth, 2*hiddenWidth)} for "them", offset by {@code bucket * 2 * hiddenWidth}.
     */
    short[] outputWeights() {
        return outputWeights;
    }

    /** The bias of a one-bucket network (bucket 0). */
    int outputBias() {
        return outputBiases[0];
    }

    int outputBias(int bucket) {
        return outputBiases[bucket];
    }

    public Activation activation() {
        return activation;
    }

    public int outputBuckets() {
        return outputBuckets;
    }

    /** The format version this network follows: 1 (clipped ReLU, one bucket, unbounded score) or 2. */
    int formatVersion() {
        return formatVersion;
    }

    /**
     * The material-count output bucket: {@code (pieces - 2) / 4}, kings counted, limited to {@code [0, buckets - 1]}.
     * A FEN set through UCI can hold more than 32 pieces, so the result is capped rather than trusted.
     */
    static int outputBucket(int pieces, int buckets) {
        return Math.max(0, Math.min((pieces - 2) / 4, buckets - 1));
    }

    int qa() {
        return qa;
    }

    int qb() {
        return qb;
    }

    int outputScale() {
        return outputScale;
    }

    public String networkUuid() {
        return networkUuid;
    }

    public String trainerCommit() {
        return trainerCommit;
    }

    public long createdAtEpochSeconds() {
        return createdAtEpochSeconds;
    }
}
