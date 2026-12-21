package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;

/**
 * Time per {@link NnueEvaluator#networkScore} call for two or more networks on the same 64 positions, 8 per output
 * bucket. Not a JUnit test: it has a {@code main} so that it runs with plain {@code java -cp} on a machine without
 * Maven. Only {@code networkScore} is inside the clock, with the evaluators prepared ({@code reset} done) before it.
 *
 * <pre>
 * java --add-modules jdk.incubator.vector -cp engine-uci/target/engine-uci-VERSION.jar:engine-core/target/test-classes \
 *     coeusyk.game.chess.core.eval.nnue.NnueScoreBenchmark NAME=PATH.nnue NAME=PATH.nnue [...] POSITIONS.txt
 * </pre>
 * The fat jar supplies the engine classes and their logging dependency, so no Maven is needed at run time (on Windows
 * the class path separator is {@code ;}). {@code bench/nnue-corpus/score-benchmark-64.fen} is a position set that
 * satisfies the rules below.
 * {@code POSITIONS.txt} holds one FEN per line (four or six fields). It must give exactly 64 positions with 8 in each
 * of the 8 buckets of the material count, or the program refuses to run. Each network gets 10 warmup rounds and 20
 * measured rounds of 1,000,000 calls, the networks alternate within every round and the one that goes first rotates
 * from round to round. The scores of every call (warmup included) are added into a checksum per network, which is
 * printed so that the calls cannot be removed as dead code. The result is one JSON object on stdout.
 */
public final class NnueScoreBenchmark {

    static final int POSITIONS = 64;
    static final int PER_BUCKET = 8;
    static final int WARMUP_ROUNDS = 10;
    static final int MEASURED_ROUNDS = 20;
    static final int CALLS_PER_ROUND = 1_000_000;

    private NnueScoreBenchmark() {
    }

    private record Contender(String name, Path path, String sha256, NnueEvaluator[] evaluators, double[] roundNs,
                             long[] checksum) {
    }

    public static void main(String[] args) throws IOException, NoSuchAlgorithmException {
        List<String[]> networkArgs = new ArrayList<>();
        String positionsFile = null;
        for (String arg : args) {
            int eq = arg.indexOf('=');
            if (eq > 0) {
                networkArgs.add(new String[] {arg.substring(0, eq), arg.substring(eq + 1)});
            } else if (positionsFile == null) {
                positionsFile = arg;
            } else {
                throw new IllegalArgumentException("more than one positions file: " + positionsFile + " and " + arg);
            }
        }
        if (networkArgs.size() < 2 || positionsFile == null) {
            throw new IllegalArgumentException("usage: NnueScoreBenchmark NAME=PATH.nnue NAME=PATH.nnue [...] POSITIONS.txt");
        }

        Board[] boards = readPositions(Path.of(positionsFile));
        List<Contender> contenders = new ArrayList<>();
        for (String[] spec : networkArgs) {
            Path path = Path.of(spec[1]);
            byte[] bytes = Files.readAllBytes(path);
            NnueNetwork network = NnueNetwork.load(bytes);
            NnueEvaluator[] evaluators = new NnueEvaluator[POSITIONS];
            for (int i = 0; i < POSITIONS; i++) {
                evaluators[i] = new NnueEvaluator(network);
                evaluators[i].reset(boards[i]); // before any clock starts
            }
            contenders.add(new Contender(spec[0], path,
                    HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)),
                    evaluators, new double[MEASURED_ROUNDS], new long[1]));
        }

        int n = contenders.size();
        for (int round = 0; round < WARMUP_ROUNDS + MEASURED_ROUNDS; round++) {
            for (int j = 0; j < n; j++) {
                Contender c = contenders.get((round + j) % n); // the first one rotates
                long start = System.nanoTime();
                long sum = scoreRound(c.evaluators(), boards);
                long elapsed = System.nanoTime() - start;
                c.checksum()[0] += sum;
                if (round >= WARMUP_ROUNDS) {
                    c.roundNs()[round - WARMUP_ROUNDS] = (double) elapsed / CALLS_PER_ROUND;
                }
            }
        }
        System.out.println(toJson(contenders));
    }

    /** The timed work: {@code CALLS_PER_ROUND} calls over the 64 positions in turn. Allocation free. */
    private static long scoreRound(NnueEvaluator[] evaluators, Board[] boards) {
        long sum = 0;
        for (int i = 0; i < CALLS_PER_ROUND; i++) {
            int k = i & (POSITIONS - 1);
            sum += evaluators[k].networkScore(boards[k]);
        }
        return sum;
    }

    /** Exactly 64 positions, 8 in each bucket of the material count, else an exception. */
    static Board[] readPositions(Path file) throws IOException {
        List<Board> boards = new ArrayList<>();
        int[] perBucket = new int[8];
        for (String line : Files.readAllLines(file)) {
            String fen = line.trim();
            if (fen.isEmpty() || fen.startsWith("#")) {
                continue;
            }
            if (fen.split("\\s+").length == 4) {
                fen += " 0 1";
            }
            Board board = new Board(fen);
            perBucket[NnueNetwork.outputBucket(Long.bitCount(board.getAllOccupancy()), 8)]++;
            boards.add(board);
        }
        if (boards.size() != POSITIONS) {
            throw new IllegalArgumentException("expected exactly " + POSITIONS + " positions, found " + boards.size());
        }
        for (int b = 0; b < 8; b++) {
            if (perBucket[b] != PER_BUCKET) {
                throw new IllegalArgumentException("expected " + PER_BUCKET + " positions in bucket " + b
                        + ", found " + perBucket[b] + " (counts " + Arrays.toString(perBucket) + ")");
            }
        }
        return boards.toArray(new Board[0]);
    }

    private static double median(double[] values) {
        double[] sorted = values.clone();
        Arrays.sort(sorted);
        int mid = sorted.length / 2;
        return sorted.length % 2 == 1 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2.0;
    }

    private static String toJson(List<Contender> contenders) {
        StringBuilder sb = new StringBuilder();
        sb.append("{\"benchmark\":\"networkScore\",\"positions\":").append(POSITIONS)
                .append(",\"positionsPerBucket\":").append(PER_BUCKET)
                .append(",\"warmupRounds\":").append(WARMUP_ROUNDS)
                .append(",\"measuredRounds\":").append(MEASURED_ROUNDS)
                .append(",\"callsPerRound\":").append(CALLS_PER_ROUND)
                .append(",\"java\":\"").append(System.getProperty("java.version")).append('"')
                .append(",\"vector\":{\"available\":").append(VectorCapabilities.AVAILABLE)
                .append(",\"preferredShortLanes\":").append(VectorCapabilities.PREFERRED_SHORT_LANES)
                .append(",\"dotSupported\":").append(dotSupported()).append('}')
                .append(",\"networks\":[");
        for (int i = 0; i < contenders.size(); i++) {
            Contender c = contenders.get(i);
            if (i > 0) {
                sb.append(',');
            }
            sb.append("{\"name\":\"").append(c.name()).append('"')
                    .append(",\"sha256\":\"").append(c.sha256()).append('"')
                    .append(",\"checksum\":").append(c.checksum()[0])
                    .append(",\"medianNsPerCall\":").append(String.format(Locale.ROOT, "%.4f", median(c.roundNs())))
                    .append(",\"roundNsPerCall\":[");
            for (int r = 0; r < c.roundNs().length; r++) {
                if (r > 0) {
                    sb.append(',');
                }
                sb.append(String.format(Locale.ROOT, "%.4f", c.roundNs()[r]));
            }
            sb.append("]}");
        }
        return sb.append("]}").toString();
    }

    /** Whether the vector output-layer kernel is in use at all on this JVM, read without loading the vector class otherwise. */
    private static boolean dotSupported() {
        return VectorCapabilities.AVAILABLE && NnueAccumulatorVectorOps.DOT_SUPPORTED;
    }
}
