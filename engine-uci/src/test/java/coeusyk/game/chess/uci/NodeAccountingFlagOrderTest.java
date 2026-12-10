package coeusyk.game.chess.uci;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * {@code --bench-node-accounting} has to set {@code vex.nodeAccounting} before the board class is first used, because
 * the counters are compiled in or out by a static final of it. The surefire JVM of this module has the property on
 * already, so the ordering is checked in child JVMs that start without it and run {@code UciApplication.main}.
 */
class NodeAccountingFlagOrderTest {

    private static final int DEPTH = 3;

    private static String bench(String... extraArgs) throws IOException, InterruptedException {
        List<String> command = new ArrayList<>();
        command.add(System.getProperty("java.home") + "/bin/java");
        command.add("--add-modules");
        command.add("jdk.incubator.vector");
        command.add("-cp");
        command.add(System.getProperty("java.class.path"));
        command.add(UciApplication.class.getName());
        command.add("--bench-raw");
        command.add(Integer.toString(DEPTH));
        command.addAll(List.of(extraArgs));
        Process process = new ProcessBuilder(command).redirectErrorStream(true).start();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertTrue(process.waitFor(300, TimeUnit.SECONDS), "bench JVM did not finish");
        assertEquals(0, process.exitValue(), output);
        return output;
    }

    private static List<String> deterministicLines(String output) {
        return output.lines()
                .filter(line -> line.startsWith("Bench   :") || line.matches("\\s+\\d+/\\d+\\s+nodes=.*")
                        || line.startsWith("Nodes searched:"))
                .toList();
    }

    @Test
    void flagTurnsTheCountersOnInAFreshJvmAndDefaultOutputIsUnchanged() throws Exception {
        String plain = bench();
        String flagged = bench("--bench-node-accounting");

        assertFalse(plain.contains("Node-accounting"), "default output has no accounting line");
        assertEquals(deterministicLines(plain), deterministicLines(flagged),
                "bench header, per position node lines and node total are the same with the flag");
        assertEquals(33, deterministicLines(plain).size(), "header, 31 positions and the total");

        Matcher counters = Pattern.compile("(?m)^Node-accounting: nodes=(\\d+) \\| qnodes=(\\d+) \\| ab-entries=(\\d+)"
                + " \\| root-makes=(\\d+) \\| ab-makes=(\\d+)").matcher(flagged);
        assertTrue(counters.find(), flagged);
        assertTrue(Long.parseLong(counters.group(3)) > 0, "the flag must switch the counters on: " + flagged);
        assertTrue(Long.parseLong(counters.group(4)) > 0, flagged);
        assertTrue(Long.parseLong(counters.group(5)) > 0, flagged);
        assertTrue(flagged.contains("entry-residual=0 | q-residual=0 | call-residual=0"), flagged);
        assertFalse(flagged.contains("Node-accounting: disabled"), flagged);
    }
}
