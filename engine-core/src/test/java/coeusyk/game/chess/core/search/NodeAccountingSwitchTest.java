package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The accounting counters are compiled in or out by {@code Board.NODE_ACCOUNTING}, a static final read once from
 * {@code -Dvex.nodeAccounting}. The surefire JVM of this module has the property on, so the default (off) behaviour
 * and the on behaviour are each checked in a child JVM that starts with exactly the property this test gives it.
 * Same search, same classes: the results of the search must not depend on the property.
 */
class NodeAccountingSwitchTest {

    /** Runs one fixed depth search and prints one line of results; started as a child JVM by the tests. */
    public static final class Probe {
        public static void main(String[] args) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            Board board = new Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
            board.setSearchMode(true);
            SearchResult r = searcher.searchDepth(board, 7);
            NodeAccounting a = searcher.nodeAccounting(r);
            System.out.println("RESULT static=" + Board.NODE_ACCOUNTING + " nodes=" + r.nodesVisited()
                    + " qnodes=" + r.quiescenceNodes() + " score=" + r.scoreCp() + " best=" + r.bestMove().pack()
                    + " ab=" + a.abEntries() + " root=" + a.rootMakes() + " abmakes=" + a.abMakes()
                    + " nullmakes=" + a.nullMakes() + " qmakes=" + a.qMakes() + " legality=" + a.legalityMakes()
                    + " rfp=" + a.rfpCuts() + " callResidual=" + a.callResidual()
                    + " entryResidual=" + a.entryResidual() + " qResidual=" + a.quiescenceResidual());
        }
    }

    private static String probe(String... jvmOptions) throws IOException, InterruptedException {
        List<String> command = new ArrayList<>();
        command.add(System.getProperty("java.home") + "/bin/java");
        command.add("--add-modules");
        command.add("jdk.incubator.vector");
        command.addAll(List.of(jvmOptions));
        command.add("-cp");
        command.add(System.getProperty("java.class.path"));
        command.add(Probe.class.getName());
        Process process = new ProcessBuilder(command).redirectErrorStream(true).start();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertTrue(process.waitFor(120, TimeUnit.SECONDS), "probe JVM did not finish");
        assertEquals(0, process.exitValue(), output);
        return output.lines().filter(line -> line.startsWith("RESULT ")).findFirst().orElseThrow(
                () -> new AssertionError(output));
    }

    private static long field(String line, String name) {
        for (String token : line.split(" ")) {
            if (token.startsWith(name + "=")) {
                return Long.parseLong(token.substring(name.length() + 1));
            }
        }
        throw new AssertionError(name + " missing in " + line);
    }

    @Test
    void defaultJvmCountsNothingAndOnJvmCountsTheSameSearch() throws Exception {
        String off = probe();
        String on = probe("-Dvex.nodeAccounting=true");

        assertTrue(off.contains("static=false"), off);
        assertTrue(on.contains("static=true"), on);

        for (String name : new String[] {"ab", "root", "abmakes", "nullmakes", "qmakes", "legality", "rfp"}) {
            assertEquals(0, field(off, name), "default JVM must leave " + name + " at zero: " + off);
            assertTrue(field(on, name) > 0, "accounting JVM must count " + name + ": " + on);
        }
        assertEquals(0, field(on, "callResidual"), on);
        assertEquals(0, field(on, "entryResidual"), on);
        assertEquals(0, field(on, "qResidual"), on);

        for (String name : new String[] {"nodes", "qnodes", "score", "best"}) {
            assertEquals(field(off, name), field(on, name), "the search must not depend on the property: " + name);
        }
    }
}
