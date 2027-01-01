package coeusyk.game.chess.uci.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.WDLResult;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTimeoutPreemptively;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Local HTTP server stands in for the tablebase, so nothing here touches the network. */
class OnlineSyzygyProberTest {
    private static final String KQK = "8/8/4k3/8/8/8/4K3/Q7 w - - 0 1";
    private static final String KQK_LATER = "8/8/4k3/8/8/8/4K3/Q7 w - - 0 12";
    private static final String KRK = "8/8/4k3/8/8/8/4K3/R7 w - - 0 1";
    private static final String BODY = "{\"category\":\"win\",\"dtz\":5,\"moves\":[{\"uci\":\"a1a5\",\"category\":\"loss\"}]}";

    private HttpServer server;
    private final AtomicInteger redirects = new AtomicInteger();
    private final AtomicInteger answers = new AtomicInteger();
    private String endpoint;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 0);
        server.createContext("/standard", exchange -> {
            redirects.incrementAndGet();
            exchange.getResponseHeaders().add("Location", "/final?" + exchange.getRequestURI().getRawQuery());
            exchange.sendResponseHeaders(301, -1);
            exchange.close();
        });
        server.createContext("/final", exchange -> {
            answers.incrementAndGet();
            respond(exchange);
        });
        server.start();
        endpoint = "http://127.0.0.1:" + server.getAddress().getPort() + "/standard";
    }

    @AfterEach
    void stopServer() {
        server.stop(0);
    }

    private static void respond(HttpExchange exchange) throws IOException {
        respond(exchange, BODY);
    }

    private static void respond(HttpExchange exchange, String json) throws IOException {
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(200, body.length);
        exchange.getResponseBody().write(body);
        exchange.close();
    }

    @Test
    void defaultEndpointIsHttps() {
        assertTrue(OnlineSyzygyProber.DEFAULT_ENDPOINT.startsWith("https://tablebase.lichess.ovh/"));
    }

    @Test
    void followsRedirectsInsteadOfReturningInvalid() {
        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, endpoint)) {
            assertEquals(WDLResult.win(), prober.probeWDL(new Board(KQK)));
            assertEquals(1, redirects.get());
            assertEquals(1, answers.get());
        }
    }

    @Test
    void oneProberReusesItsCacheAcrossProbesAndMoveNumbers() {
        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, endpoint)) {
            prober.probeWDL(new Board(KQK));
            DTZResult dtz = prober.probeDTZ(new Board(KQK_LATER));
            assertTrue(dtz.valid());
            assertEquals("a1a5", dtz.bestMoveUci());
            assertEquals(1, answers.get(), "the same position must not be fetched twice");
        }
    }

    @Test
    void theCacheKeepsAnswersForDifferentHalfmoveClocksApart() {
        AtomicInteger hits = new AtomicInteger();
        server.createContext("/clock", exchange -> {
            hits.incrementAndGet();
            String clock = exchange.getRequestURI().getQuery().split("_")[4];
            respond(exchange, "0".equals(clock) ? BODY : "{\"category\":\"cursed-win\",\"dtz\":5,\"moves\":[]}");
        });
        String clockEndpoint = "http://127.0.0.1:" + server.getAddress().getPort() + "/clock";

        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, clockEndpoint)) {
            assertEquals(WDLResult.win(), prober.probeWDL(new Board(KQK)));
            assertEquals(WDLResult.draw(), prober.probeWDL(new Board("8/8/4k3/8/8/8/4K3/Q7 w - - 99 80")));
            assertEquals(2, hits.get());
        }
    }

    @Test
    void anAnswerWithoutAKnownCategoryIsInvalid() {
        // lichess has no result for a position with castling rights: "unknown", with the moves still listed.
        server.createContext("/unknown", exchange -> respond(exchange,
                "{\"category\":\"unknown\",\"dtz\":null,\"moves\":[{\"uci\":\"a1a7\",\"category\":\"unknown\"}]}"));
        String unknown = "http://127.0.0.1:" + server.getAddress().getPort() + "/unknown";

        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, unknown)) {
            Board castling = new Board("r3k3/r7/8/8/8/8/8/Q3K3 w q - 0 1");
            assertEquals(DTZResult.INVALID, prober.probeDTZ(castling));
            assertEquals(WDLResult.INVALID, prober.probeWDL(castling));
        }
    }

    @Test
    void closeStopsRequestsAndProbesAnswerInvalid() {
        OnlineSyzygyProber prober = new OnlineSyzygyProber(true, endpoint);
        prober.close();
        assertEquals(WDLResult.INVALID, prober.probeWDL(new Board(KRK)));
        assertEquals(0, redirects.get());
    }

    @Test
    void aFailedLookupIsNotRetriedOnEveryRootProbeButExpires() throws Exception {
        AtomicInteger hits = new AtomicInteger();
        server.createContext("/down", exchange -> {
            hits.incrementAndGet();
            exchange.sendResponseHeaders(503, -1);
            exchange.close();
        });
        String down = "http://127.0.0.1:" + server.getAddress().getPort() + "/down";

        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, down, Duration.ofMillis(300))) {
            for (int depth = 1; depth <= 5; depth++) {
                assertEquals(DTZResult.INVALID, prober.probeDTZ(new Board(KQK)), "depth " + depth);
            }
            assertEquals(1, hits.get(), "one failure must cover the iterations that follow it");
            Thread.sleep(400);
            prober.probeDTZ(new Board(KQK));
            assertEquals(2, hits.get(), "the failure memory must expire");
        }
    }

    @Test
    void aServerThatStallsInTheMiddleOfAnAnswerDoesNotHoldTheSearch() {
        CountDownLatch over = new CountDownLatch(1);
        server.createContext("/stall", exchange -> {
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
        String stall = "http://127.0.0.1:" + server.getAddress().getPort() + "/stall";
        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, stall, Duration.ofSeconds(30), Duration.ofMillis(300))) {
            DTZResult answer = assertTimeoutPreemptively(Duration.ofSeconds(10), () -> prober.probeDTZ(new Board(KQK)));
            assertEquals(DTZResult.INVALID, answer);
        } finally {
            over.countDown();
        }
    }

    @Test
    void asksTheSearchToProbeAtTheRootOnly() {
        try (OnlineSyzygyProber prober = new OnlineSyzygyProber(true, endpoint)) {
            assertFalse(prober.allowsInteriorProbing());
        }
    }
}
