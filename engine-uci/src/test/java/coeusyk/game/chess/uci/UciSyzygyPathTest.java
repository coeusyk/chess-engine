package coeusyk.game.chess.uci;

import coeusyk.game.chess.uci.UciApplicationIntegrationTest.UciHarness;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.nio.file.Path;
import java.time.Duration;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The SyzygyPath option over UCI, with the small tables that engine-core's tests use. */
class UciSyzygyPathTest {
    private static final Duration LONG = Duration.ofSeconds(30);
    private static final String TABLES =
            Path.of("..", "engine-core", "src", "test", "resources", "syzygy").toAbsolutePath().toString();
    private static final String FOUND = "info string Syzygy tables found: 6 WDL, 6 DTZ, up to 4 pieces";
    // White wins with Kd4 only.
    private static final String ONE_WIN = "position fen 8/8/3k4/8/2K5/5P2/8/8 w - - 0 1";

    private UciHarness harness;

    @BeforeEach
    void start() throws Exception {
        harness = UciHarness.start();
        harness.send("setoption name OwnBook value false");
    }

    @AfterEach
    void cleanup() throws Exception {
        if (harness != null) harness.close();
    }

    private String bestmove() throws InterruptedException {
        String line = harness.awaitLine(l -> l.startsWith("bestmove "), LONG);
        assertNotNull(line);
        return line.split(" ")[1];
    }

    private List<String> syzygyLines() {
        return harness.history().stream().filter(l -> l.startsWith("info string") && l.contains("Syzygy")).toList();
    }

    @Test
    void theTablesAreOpenedWithOneLineAndRankTheRootForEveryThread() throws Exception {
        harness.send("setoption name SyzygyPath value " + TABLES);
        harness.barrier();
        assertEquals(List.of(FOUND), syzygyLines());

        harness.send("setoption name Threads value 2");
        harness.send("setoption name MultiPV value 4");
        harness.send(ONE_WIN);
        harness.send("go depth 8");
        assertEquals("c4d4", bestmove());
        // One move keeps the win, so there is one line however many were asked for.
        assertTrue(harness.history().stream().noneMatch(l -> l.contains(" multipv 2 ")));
    }

    @Test
    void aFolderWithoutTablesAndAnEmptyValueCloseThem() throws Exception {
        harness.send("setoption name SyzygyPath value " + TABLES);
        harness.send("setoption name SyzygyPath value " + Path.of("no-such-folder").toAbsolutePath());
        harness.barrier();
        assertEquals(List.of(FOUND, "info string no Syzygy tables found"), syzygyLines());

        for (String empty : new String[] {"setoption name SyzygyPath value <empty>",
                "setoption name SyzygyPath value"}) {
            harness.send(empty);
        }
        harness.send("setoption name MultiPV value 4");
        harness.send(ONE_WIN);
        harness.send("go depth 4");
        bestmove();
        assertTrue(harness.history().stream().anyMatch(l -> l.contains(" multipv 4 ")), "no table ranks the root");
        assertEquals(2, syzygyLines().size());
    }

    @Test
    void aChangeWaitsForARunningSearchAndTheEngineCanQuitWithTablesOpen() throws Exception {
        harness.send("setoption name SyzygyPath value " + TABLES);
        harness.send("position fen 4k3/3p4/8/8/8/8/2PP4/4K3 w - - 0 1");
        harness.send("go infinite");
        assertNotNull(harness.awaitLine(l -> l.startsWith("info depth "), LONG));
        harness.send("setoption name Syzygy50MoveRule value false");
        bestmove();
        harness.barrier();

        harness.send("go infinite");
        harness.send("setoption name SyzygyPath value " + TABLES);
        bestmove();
        harness.barrier();
        assertEquals(List.of(FOUND, FOUND), syzygyLines());

        harness.send("position fen 7k/8/6K1/8/8/8/1R6/8 w - - 0 1");
        harness.send("go mate 1");
        assertEquals("b2b8", bestmove());

        harness.send("go infinite");
        harness.send("quit");
        assertTrue(harness.awaitExit(LONG));
    }
}
