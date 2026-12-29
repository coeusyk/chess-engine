package coeusyk.game.chess.uci.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TimeManager;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.WDLResult;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A slow, silent or missing server must not cost the engine its move. The client waits for up to 5 seconds by itself, which
 * is what these tests see when the limits of the search do not reach it. A local server stands in for the tablebase.
 */
@Timeout(30)
class OnlineSyzygyTimeLimitTest {

    private static final String KQK = "8/8/4k3/8/8/8/4K3/Q7 w - - 0 1";
    private static final String BODY = "{\"category\":\"win\",\"dtz\":5,\"moves\":[{\"uci\":\"a1a5\",\"category\":\"loss\"}]}";
    /** Far below the 5 seconds of the client and far above what a loaded machine adds. */
    private static final long SLACK_MS = 1_500;

    private HttpServer server;
    private ExecutorService threads;
    private final CountDownLatch over = new CountDownLatch(1);
    private final AtomicInteger requests = new AtomicInteger();
    private OnlineSyzygyProber silent;
    private OnlineSyzygyProber quick;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        threads = Executors.newCachedThreadPool();
        server.setExecutor(threads);
        server.createContext("/silent", exchange -> {
            requests.incrementAndGet();
            try {
                over.await(20, TimeUnit.SECONDS);
            } catch (InterruptedException ended) {
                Thread.currentThread().interrupt();
            }
            exchange.close();
        });
        server.createContext("/quick", exchange -> {
            requests.incrementAndGet();
            exchange.sendResponseHeaders(200, BODY.length());
            exchange.getResponseBody().write(BODY.getBytes(StandardCharsets.UTF_8));
            exchange.close();
        });
        server.createContext("/stall", exchange -> {
            requests.incrementAndGet();
            exchange.sendResponseHeaders(200, BODY.length());
            exchange.getResponseBody().write(BODY.getBytes(StandardCharsets.UTF_8), 0, 10);
            exchange.getResponseBody().flush();
            try {
                over.await(20, TimeUnit.SECONDS);
            } catch (InterruptedException ended) {
                Thread.currentThread().interrupt();
            }
            exchange.close();
        });
        server.start();
        String base = "http://127.0.0.1:" + server.getAddress().getPort();
        silent = new OnlineSyzygyProber(true, base + "/silent");
        quick = new OnlineSyzygyProber(true, base + "/quick");
    }

    @AfterEach
    void stopServer() {
        over.countDown();
        silent.close();
        quick.close();
        server.stop(0);
        threads.shutdownNow();
    }

    private record Answer(SearchResult result, long ms) { }

    private static Answer search(OnlineSyzygyProber prober, TimeManager clock, AtomicBoolean stop, int depth) {
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(prober);
        long start = System.nanoTime();
        SearchResult result = clock == null
                ? searcher.iterativeDeepening(new Board(KQK), depth, stop::get, stop::get, info -> { })
                : searcher.searchWithTimeManager(new Board(KQK), depth, clock, stop::get, info -> { });
        return new Answer(result, (System.nanoTime() - start) / 1_000_000);
    }

    private static TimeManager movetime(long ms) {
        TimeManager clock = new TimeManager();
        clock.configureMovetime(ms);
        return clock;
    }

    private static void assertLegal(Move move) {
        ArrayList<Move> legal = new ArrayList<>();
        new MovesGenerator(new Board(KQK), legal);
        assertTrue(legal.stream().anyMatch(m -> m.startSquare == move.startSquare && m.targetSquare == move.targetSquare),
                "a legal move of the position");
    }

    @Test
    void aSilentServerLeavesHalfOfAFixedMoveTimeForTheSearch() {
        Answer answer = search(silent, movetime(600), new AtomicBoolean(), 64);
        assertEquals(1, requests.get());
        assertTrue(answer.ms < 600 + SLACK_MS, "took " + answer.ms + " ms");
        assertLegal(answer.result.bestMove());
        assertTrue(answer.result.depthReached() >= 1, "the search still completes a depth");
    }

    @Test
    void aSilentServerDoesNotCostMoreThanTheMoveOnAClock() {
        TimeManager clock = new TimeManager();
        clock.configureClock(new Board(KQK).getActiveColor(), 40_000, 40_000, 0, 0);
        Answer answer = search(silent, clock, new AtomicBoolean(), 64);
        assertEquals(1, requests.get());
        assertTrue(answer.ms < clock.getHardLimitMs() + SLACK_MS, "took " + answer.ms + " ms");
        assertLegal(answer.result.bestMove());
        assertTrue(answer.result.depthReached() >= 1);
    }

    @Test
    void stopEndsTheWaitWithoutAClock() throws Exception {
        AtomicBoolean stop = new AtomicBoolean();
        ExecutorService engine = Executors.newSingleThreadExecutor();
        try {
            var answer = engine.submit(() -> search(silent, null, stop, 8));
            while (requests.get() == 0) {
                Thread.sleep(5);
            }
            long asked = System.nanoTime();
            stop.set(true);
            assertLegal(answer.get(20, TimeUnit.SECONDS).result.bestMove());
            assertTrue((System.nanoTime() - asked) / 1_000_000 < SLACK_MS, "stop has to end the wait");
        } finally {
            engine.shutdownNow();
        }
    }

    @Test
    void aPonderHitPutsTheWaitOnTheClock() throws Exception {
        TimeManager clock = movetime(200);
        clock.configurePonder();
        ExecutorService engine = Executors.newSingleThreadExecutor();
        try {
            var answer = engine.submit(() -> search(silent, clock, new AtomicBoolean(), 64));
            while (requests.get() == 0) {
                Thread.sleep(5);
            }
            long hit = System.nanoTime();
            clock.configurePonderHit(hit);
            assertLegal(answer.get(20, TimeUnit.SECONDS).result.bestMove());
            assertTrue((System.nanoTime() - hit) / 1_000_000 < 200 + SLACK_MS, "the limit runs from the hit");
        } finally {
            engine.shutdownNow();
        }
    }

    @Test
    void withoutTimeNoRequestIsMade() {
        TimeManager lastSeconds = new TimeManager();
        lastSeconds.configureClock(new Board(KQK).getActiveColor(), 2_000, 2_000, 0, 0);
        for (TimeManager clock : new TimeManager[] {movetime(1), movetime(100), lastSeconds}) {
            assertLegal(search(silent, clock, new AtomicBoolean(), 64).result.bestMove());
            assertEquals(0, requests.get());
        }
    }

    @Test
    void anAnswerInTimeIsPlayed() {
        Answer answer = search(quick, movetime(4_000), new AtomicBoolean(), 2);
        assertEquals(1, requests.get());
        assertEquals("a5", square(answer.result.bestMove().targetSquare));
    }

    @Test
    void aStallInTheMiddleOfAnAnswerIsGivenUpToo() {
        String stall = "http://127.0.0.1:" + server.getAddress().getPort() + "/stall";
        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, stall)) {
            Answer answer = search(prober, movetime(600), new AtomicBoolean(), 64);
            assertEquals(1, requests.get());
            assertTrue(answer.ms < 600 + SLACK_MS, "took " + answer.ms + " ms");
            assertTrue(answer.result.depthReached() >= 1);
        }
    }

    @Test
    void aCachedAnswerNeedsNoTime() {
        DTZResult first = quick.probeDTZ(new Board(KQK));
        assertEquals(WDLResult.WDL.WIN, first.wdl());
        assertEquals(first, quick.probeDTZ(new Board(KQK), () -> true));
        assertEquals(1, requests.get());
    }

    @Test
    void aRequestThatWasGivenUpIsNotTakenForAnOutage() {
        long start = System.nanoTime();
        assertFalse(silent.probeDTZ(new Board(KQK), () -> requests.get() > 0).valid());
        assertTrue((System.nanoTime() - start) / 1_000_000 < SLACK_MS);
        assertFalse(silent.probeDTZ(new Board(KQK), () -> requests.get() > 1).valid());
        assertEquals(2, requests.get(), "the position is asked for again");
    }

    @Test
    void aServerThatIsNotThereLeavesTheMoveToTheSearch() throws IOException {
        int closed;
        try (ServerSocket socket = new ServerSocket(0, 1, InetAddress.getLoopbackAddress())) {
            closed = socket.getLocalPort();
        }
        try (OnlineSyzygyProber gone = new OnlineSyzygyProber(true, "http://127.0.0.1:" + closed, Duration.ofSeconds(30))) {
            Answer answer = search(gone, movetime(600), new AtomicBoolean(), 64);
            assertTrue(answer.ms < 600 + SLACK_MS, "took " + answer.ms + " ms");
            assertTrue(answer.result.depthReached() >= 1);
        }
    }

    @Test
    void aMateSearchAsksNobody() {
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(silent);
        searcher.setMateLimit(1);
        assertLegal(searcher.iterativeDeepening(new Board(KQK), 2).bestMove());
        assertEquals(0, requests.get());
    }

    private static String square(int index) {
        return "" + (char) ('a' + index % 8) + (char) ('8' - index / 8);
    }
}
