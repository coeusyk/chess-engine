package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.eval.nnue.FeatureExtractor;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.*;

/**
 * Issue #206: evaluator selection in the benchmark path. Verifies BenchRunner's
 * new run(depth, evaluatorFactory, label) overload actually switches evaluators
 * and reports the #216 instrumentation, without requiring a real .nnue file or
 * native-Windows execution (this test runs anywhere the module's tests run;
 * the actual native-Windows NPS-gate measurement is a separate, manual step).
 */
class BenchRunnerTest {

    private static final int DEPTH = 4; // fast enough for a unit test

    @Test
    void defaultRunUsesClassicalEvaluatorAndReportsZeroAccumulatorTime() {
        String output = captureStdout(() -> new BenchRunner().run(DEPTH));

        assertTrue(output.contains("evaluator Classical"));
        assertTrue(output.contains("Accumulator-update time: 0.0%"));
        assertFalse(output.contains("Search-only:"));
    }

    @Test
    void optInTimingReportsWeightedSearchRateBesideLegacyTiming() {
        String output = captureStdout(() -> {
            try {
                UciApplication.main(new String[] {"--bench-raw", Integer.toString(DEPTH), "--bench-timing"});
            } catch (Exception e) {
                throw new AssertionError(e);
            }
        });
        assertTrue(output.contains("instrumentation off"));
        assertTrue(output.contains("Time  : "));
        assertTrue(output.contains("NPS   : "));
        var timing = Pattern.compile("(?m)^Search-only: (\\d+) ns \\| nodes=(\\d+) \\| qnodes=(\\d+)"
            + " \\| reached-depth=(\\d+)\\.\\.(\\d+) \\| nps=(\\d+)$").matcher(output);
        assertTrue(timing.find(), output);
        long elapsed = Long.parseLong(timing.group(1));
        long nodes = Long.parseLong(timing.group(2));
        assertTrue(elapsed > 0);
        assertEquals(totalNodes(output), nodes);
        assertTrue(Long.parseLong(timing.group(3)) > 0);
        assertTrue(Integer.parseInt(timing.group(4)) <= Integer.parseInt(timing.group(5)));
        assertEquals(DEPTH, Integer.parseInt(timing.group(5)));
        assertEquals(nodes * 1_000_000_000L / elapsed, Long.parseLong(timing.group(6)));
    }

    /**
     * Phase 16 P16-2: {@code instrumentationEnabled} must be behavior-neutral for a
     * Classical-evaluator run -- the flag only gates a nanoTime() pair around
     * evaluate() (see Searcher#evaluate), never a search decision. Total node count
     * across the suite is the search-determinism signal; if it ever diverges
     * between the two runs, instrumentation has stopped being an observation-only
     * probe and P16-2's "instrumented vs. production" distinction breaks.
     */
    @Test
    void instrumentationFlagDoesNotChangeNodeCounts() {
        String withInstrumentation = captureStdout(
            () -> new BenchRunner().run(DEPTH, null, "Classical", true));
        String withoutInstrumentation = captureStdout(
            () -> new BenchRunner().run(DEPTH, null, "Classical", false));

        assertTrue(withInstrumentation.contains("instrumentation on"));
        assertTrue(withoutInstrumentation.contains("instrumentation off"));
        assertEquals(totalNodes(withInstrumentation), totalNodes(withoutInstrumentation),
            "instrumentation must not change search node counts");
    }

    /**
     * The reporting argument of {@code BenchRunner.run} only adds the summary lines: without it the output has no such
     * line, and with it the per position node lines and the node total are the same as without. That argument is
     * output only. Whether the counters run at all is decided by {@code Board.NODE_ACCOUNTING} (the surefire JVM of
     * this module has it on), and the flag ordering is tested in {@link NodeAccountingFlagOrderTest}.
     */
    @Test
    void nodeAccountingReportArgumentOnlyAddsOutputLines() {
        String plain = captureStdout(() -> new BenchRunner().run(DEPTH, null, "Classical", false, false, false));
        String withAccounting = captureStdout(() -> new BenchRunner().run(DEPTH, null, "Classical", false, false, true));

        assertFalse(plain.contains("Node-accounting"));
        assertTrue(withAccounting.contains("Node-accounting: nodes="));
        assertEquals(totalNodes(plain), totalNodes(withAccounting));
        assertEquals(positionLines(plain), positionLines(withAccounting));

        var summary = Pattern.compile("(?m)^Node-accounting: nodes=(\\d+) \\| qnodes=(\\d+) \\| ab-entries=(\\d+)")
            .matcher(withAccounting);
        assertTrue(summary.find(), withAccounting);
        assertEquals(totalNodes(plain), Long.parseLong(summary.group(1)));
        assertTrue(Long.parseLong(summary.group(2)) > 0);
        assertTrue(withAccounting.contains("entry-residual=0 | q-residual=0 | call-residual=0"), withAccounting);

        var makes = Pattern.compile("root-makes=(\\d+) \\| ab-makes=(\\d+) \\| singular-makes=(\\d+) \\| null-makes=\\d+ \\| q-makes=(\\d+)")
            .matcher(withAccounting);
        assertTrue(makes.find(), withAccounting);
        long moves = Long.parseLong(makes.group(1)) + Long.parseLong(makes.group(2)) + Long.parseLong(makes.group(3))
            + Long.parseLong(makes.group(4));
        assertTrue(withAccounting.contains("Node-accounting-moves: moves=" + moves + " |"), withAccounting);
    }

    private static java.util.List<String> positionLines(String benchOutput) {
        return benchOutput.lines().filter(line -> line.matches("\\s+\\d+/\\d+\\s+nodes=.*")).toList();
    }

    private static long totalNodes(String benchOutput) {
        for (String line : benchOutput.split("\n")) {
            if (line.startsWith("Nodes searched: ")) {
                return Long.parseLong(line.substring("Nodes searched: ".length()).trim());
            }
        }
        throw new AssertionError("bench output missing 'Nodes searched:' line");
    }

    @Test
    void nnueEvaluatorFactoryIsUsedAndAccumulatorTimeIsReported() {
        NnueNetwork network = syntheticNetwork(8);
        String output = captureStdout(() ->
            new BenchRunner().run(DEPTH, () -> new NnueEvaluator(network), "NNUE (test)"));

        assertTrue(output.contains("evaluator NNUE (test)"));
        assertFalse(output.contains("Accumulator-update time: 0.0%"),
            "a real NNUE evaluator should register non-zero accumulator-update time");
    }

    /** Tiny deterministic synthetic network -- engine-core's own TestNetworks is
     * test-scoped and not visible cross-module, so this mirrors it locally. */
    private static NnueNetwork syntheticNetwork(int hiddenWidth) {
        return new NnueNetwork(
            hiddenWidth,
            new short[FeatureExtractor.FEATURES_PER_PERSPECTIVE * hiddenWidth],
            new short[hiddenWidth],
            new short[2 * hiddenWidth],
            0, 127, 64, 400, "bench-test-uuid", "bench-test-commit", 0L);
    }

    private static String captureStdout(Runnable action) {
        PrintStream original = System.out;
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(buffer, true, StandardCharsets.UTF_8));
            action.run();
        } finally {
            System.setOut(original);
        }
        return buffer.toString(StandardCharsets.UTF_8);
    }
}
