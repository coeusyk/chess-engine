package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.uci.UciApplicationIntegrationTest.UciHarness;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Integration tests for issue #268 fixed-node search ({@code go nodes}), combined limits involving
 * {@code nodes}, Lazy SMP shared budgets, single-thread reproducibility, and fast-limit legal fallbacks.
 */
class UciFixedNodeSearchTest {
    private static final Duration TIMEOUT = Duration.ofSeconds(15);
    private static final String START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    private static final String ENDGAME_KPK = "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1";

    private UciHarness harness;

    @AfterEach
    void cleanup() throws Exception {
        if (harness != null) {
            harness.close();
        }
    }

    private static boolean isLegalMoveLine(String fen, String bestmoveLine) {
        if (bestmoveLine == null || !bestmoveLine.startsWith("bestmove ")) {
            return false;
        }
        String moveToken = bestmoveLine.substring("bestmove ".length()).split("\\s+")[0];
        if ("0000".equals(moveToken)) {
            return false;
        }
        Board board = new Board(fen);
        List<Move> legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        return legal.stream().anyMatch(m -> uci(m).equals(moveToken));
    }

    private static String uci(Move m) {
        String s = sq(m.startSquare) + sq(m.targetSquare);
        if (m.reaction != null && m.reaction.startsWith("promote-")) {
            s += m.reaction.charAt(8);
        }
        return s;
    }

    private static String sq(int square) {
        return "" + (char) ('a' + square % 8) + (char) ('8' - square / 8);
    }

    private static long parseNodesFromInfoLine(String line) {
        String[] parts = line.split("\\s+");
        for (int i = 0; i < parts.length - 1; i++) {
            if ("nodes".equals(parts[i])) {
                return Long.parseLong(parts[i + 1]);
            }
        }
        throw new AssertionError("No nodes field in info line: " + line);
    }

    @Test
    void goNodesSearchesPastDepthFourAndBoundsReportedNodes() throws Exception {
        harness = UciHarness.start();
        harness.send("position fen " + ENDGAME_KPK);
        harness.send("go nodes 8000");

        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(ENDGAME_KPK, bestmove));

        List<String> infos = harness.history().stream().filter(l -> l.startsWith("info depth ")).toList();
        assertFalseEmpty(infos);
        int maxDepthSeen = infos.stream()
                .mapToInt(l -> Integer.parseInt(l.split("\\s+")[2]))
                .max()
                .orElse(0);
        assertTrue(maxDepthSeen >= 5, "Expected go nodes 8000 on KPK to search past depth 4, saw " + maxDepthSeen);
        long lastNodes = lastReportedNodes();
        assertTrue(lastNodes <= 8000L, "Reported nodes (" + lastNodes + ") must not exceed limit 8000");
    }

    @Test
    void goDepthCombinedWithNodesRespectsBothLimits() throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send("go depth 2 nodes 50000");

        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(START, bestmove));
        List<String> infos = harness.history().stream().filter(l -> l.startsWith("info depth ")).toList();
        int maxDepthSeen = infos.stream()
                .mapToInt(l -> Integer.parseInt(l.split("\\s+")[2]))
                .max()
                .orElse(0);
        assertEquals(2, maxDepthSeen, "go depth 2 nodes 50000 must stop at depth 2");
    }

    @Test
    void goNodesOneEmitsLegalBestmoveWithoutZeroZeroZeroZero() throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send("go nodes 1");

        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(START, bestmove), "Expected legal fallback move for go nodes 1, got " + bestmove);
    }

    @Test
    void goPonderWithNodesHoldsBestmoveUntilStop() throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send("go ponder nodes 150");
        harness.barrier();
        assertEquals(0, harness.bestmoveCount(), "go ponder nodes 150 must hold bestmove until stop or ponderhit");

        harness.send("stop");
        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(START, bestmove));
    }

    @Test
    void goNodesWithLazySmpSharesBudgetAndDrainsCleanly() throws Exception {
        Assumptions.assumeTrue(Runtime.getRuntime().availableProcessors() >= 2);
        harness = UciHarness.startWithDiagnostics();
        harness.send("setoption name Threads value 2");
        harness.send("position startpos");
        harness.send("go nodes 2500");

        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(START, bestmove));
        String drained = harness.awaitDiagnostic(l -> l.contains("event=drained"), TIMEOUT);
        assertNotNull(drained);
        assertTrue(drained.contains("helper_pending=0"), "Expected all helpers drained: " + drained);
        harness.barrier();
    }

    @Test
    void goPonderWithNodesAndPonderHitTransitionsCleanly() throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send("go ponder wtime 60000 btime 60000 nodes 120");
        harness.barrier();
        assertEquals(0, harness.bestmoveCount(), "go ponder must hold bestmove until ponderhit");

        harness.send("ponderhit");
        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(START, bestmove));
    }

    @Test
    void goMovetimeCombinedWithNodesRespectsNodeLimit() throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send("go movetime 30000 nodes 300");

        String bestmove = harness.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
        assertNotNull(bestmove);
        assertTrue(isLegalMoveLine(START, bestmove));
        long lastNodes = lastReportedNodes();
        assertTrue(lastNodes <= 300L, "Reported nodes (" + lastNodes + ") must not exceed limit 300");
    }

    @Test
    void singleThreadGoNodesIsReproducibleAcrossFreshRuns() throws Exception {
        String firstMove;
        List<String> firstInfos;
        try (UciHarness runOne = UciHarness.start()) {
            runOne.send("position startpos");
            runOne.send("go nodes 500");
            firstMove = runOne.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
            firstInfos = runOne.history().stream().filter(UciFixedNodeSearchTest::reportsNodes).toList();
        }
        String secondMove;
        List<String> secondInfos;
        try (UciHarness runTwo = UciHarness.start()) {
            runTwo.send("position startpos");
            runTwo.send("go nodes 500");
            secondMove = runTwo.awaitLine(l -> l.startsWith("bestmove "), TIMEOUT);
            secondInfos = runTwo.history().stream().filter(UciFixedNodeSearchTest::reportsNodes).toList();
        }

        assertNotNull(firstMove);
        assertEquals(firstMove, secondMove);
        assertEquals(stripTiming(firstInfos), stripTiming(secondInfos));
    }

    /** A discarded iteration reports its totals without a depth, so the final count can be on a line of either form. */
    private static boolean reportsNodes(String line) {
        return line.startsWith("info ") && line.contains(" nodes ");
    }

    private long lastReportedNodes() {
        return parseNodesFromInfoLine(harness.history().stream().filter(UciFixedNodeSearchTest::reportsNodes)
                .reduce((first, second) -> second).orElseThrow());
    }

    private static List<String> stripTiming(List<String> infos) {
        return infos.stream()
                .map(l -> l.replaceAll(" nps \\d+ time \\d+", ""))
                .toList();
    }

    private static void assertFalseEmpty(List<String> infos) {
        assertTrue(!infos.isEmpty(), "Expected at least one info depth line");
    }
}
