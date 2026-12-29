package coeusyk.game.chess.uci;

import coeusyk.game.chess.uci.UciApplicationIntegrationTest.UciHarness;
import coeusyk.game.chess.uci.syzygy.OnlineSyzygyProber;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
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
    void theTablesAreOpenedWithOneLineAndRankTheRootWithTwoThreads() throws Exception {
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

    /**
     * No committed table has a cursed win, so a KRvKP table is written here: every position with Black to move is a
     * blessed loss. Under the rule only Rxh5, which leaves that table for a real win, is kept.
     */
    @Test
    void theFiftyMoveRuleOptionReachesTheRanking(@TempDir Path folder) throws Exception {
        for (String file : new String[] {"KPvK.rtbw", "KRvK.rtbw"}) {
            Files.copy(Path.of(TABLES, file), folder.resolve(file));
        }
        // Magic number, "has pawns", the piece order of the four pawn files, then one constant value per half table.
        ByteBuffer table = ByteBuffer.allocate(80).order(ByteOrder.LITTLE_ENDIAN).putInt(0x5d23e871).put((byte) 3);
        for (int pawnFile = 0; pawnFile < 4; pawnFile++) {
            table.put((byte) 0);
            for (int piece : new int[] {9, 6, 4, 14}) table.put((byte) (piece | piece << 4));
        }
        table.position(table.position() + table.position() % 2);
        for (int half = 0; half < 8; half++) table.put((byte) 0x80).put((byte) 1);
        Files.write(folder.resolve("KRvKP.rtbw"), table.array());

        harness.send("setoption name SyzygyPath value " + folder.toAbsolutePath());
        harness.send("setoption name MultiPV value 4");
        harness.send("position fen 7k/8/8/7p/8/8/8/4K2R w - - 0 1");
        harness.send("go depth 2");
        assertEquals("h1h5", bestmove());
        assertEquals(0, fourthLines());

        harness.send("setoption name Syzygy50MoveRule value false");
        harness.send("go depth 2");
        bestmove();
        assertTrue(fourthLines() > 0, "a cursed win is a win without the rule");
    }

    @Test
    void aMissingPathAFolderWithoutTablesAndAnEmptyValueCloseThem(@TempDir Path noTables) throws Exception {
        harness.send("setoption name MultiPV value 4");
        harness.send(ONE_WIN);
        for (String closing : new String[] {" value " + Path.of("no-such-folder").toAbsolutePath(),
                " value " + noTables.toAbsolutePath(), " value <empty>", " value"}) {
            long before = fourthLines();
            harness.send("setoption name SyzygyPath value " + TABLES);
            harness.send("setoption name SyzygyPath" + closing);
            harness.send("go depth 4");
            bestmove();
            assertTrue(fourthLines() > before, "no table ranks the root after" + closing);
        }
        String none = "info string no Syzygy tables found";
        assertEquals(List.of(FOUND, none, FOUND, none, FOUND, FOUND), syzygyLines());
    }

    /**
     * In process, so that the online prober can be pointed at a server of this test and never at the real one: the app
     * keeps the prober it has and builds one with the real address only when it has none.
     */
    @Test
    void theLocalTablesAnswerBeforeTheOnlineOnesWhichAreAskedAgainAfterAnEmptyPath() throws Exception {
        AtomicInteger asked = new AtomicInteger();
        HttpServer server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.createContext("/standard", exchange -> {
            asked.incrementAndGet();
            exchange.sendResponseHeaders(404, -1);
            exchange.close();
        });
        server.start();
        try {
            Constructor<OnlineSyzygyProber> online =
                    OnlineSyzygyProber.class.getDeclaredConstructor(boolean.class, String.class);
            online.setAccessible(true);
            UciApplication app = new UciApplication();
            field("onlineSyzygyProber").set(app,
                    online.newInstance(true, "http://127.0.0.1:" + server.getAddress().getPort() + "/standard"));
            call(app, "handleSetOption", "setoption name SyzygyOnline value true");
            call(app, "handleSetOption", "setoption name SyzygyPath value " + TABLES);
            searchInProcess(app);
            assertEquals(0, asked.get(), "the local tables answer");
            call(app, "handleSetOption", "setoption name SyzygyPath value <empty>");
            searchInProcess(app);
            assertTrue(asked.get() > 0, "the online prober is asked again");
        } finally {
            server.stop(0);
        }
    }

    private static void searchInProcess(UciApplication app) throws Exception {
        call(app, "handlePosition", ONE_WIN);
        Method go = UciApplication.class.getDeclaredMethod("handleGo", String.class, long.class);
        go.setAccessible(true);
        go.invoke(app, "go depth 3", System.nanoTime());
        Thread search = (Thread) field("searchThread").get(app);
        search.join(LONG.toMillis());
        assertFalse(search.isAlive());
    }

    private static void call(UciApplication app, String name, String line) throws Exception {
        Method method = UciApplication.class.getDeclaredMethod(name, String.class);
        method.setAccessible(true);
        method.invoke(app, line);
    }

    private static Field field(String name) throws NoSuchFieldException {
        Field field = UciApplication.class.getDeclaredField(name);
        field.setAccessible(true);
        return field;
    }

    private long fourthLines() {
        return harness.history().stream().filter(l -> l.contains(" multipv 4 ")).count();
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
