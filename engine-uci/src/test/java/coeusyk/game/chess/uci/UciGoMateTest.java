package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.book.PolyglotKey;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.uci.UciApplicationIntegrationTest.UciHarness;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.io.DataOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * {@code go mate N}: the search runs until a mate for the side to move within N moves is scored by a completed
 * iteration, or until stop or another given limit. The positions come from {@code tactical/mate_2_3_50.epd}.
 */
class UciGoMateTest {
    private static final Duration LONG = Duration.ofSeconds(30);
    private static final String MATE_IN_ONE = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1";

    private static final Pattern INFO = Pattern.compile("^info depth (\\d+) .* score (cp|mate) (-?\\d+) ");

    private UciHarness harness;

    @AfterEach
    void cleanup() throws Exception {
        if (harness != null) harness.close();
    }

    /** The score of an info line as "mate k" or "cp x", or null when the line is not a scored info line. */
    private static Matcher info(String line) {
        Matcher m = INFO.matcher(line);
        return m.find() ? m : null;
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1 | 1
            2brrb2/8/p7/7Q/1p1kpPp1/1P1pN1K1/3P4/8 w - - 0 1 | 2
            2N2B2/2N1r3/8/3nQ2R/1k6/8/2B5/R3K3 w Q - 0 1 | 2
            1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1 | 3
            1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1 | 3
            2brrb2/8/p7/7Q/1p1kpPp1/1P1pN1K1/3P4/8 w - - 0 1 | 3
            """)
    void goMateAnswersOnceTheMateIsProvenWithoutStop(String fen, int n) throws Exception {
        harness = UciHarness.start();
        harness.send("position fen " + fen);
        harness.send("go mate " + n);

        assertNotNull(harness.awaitLine(l -> l.startsWith("bestmove "), LONG), "go mate " + n + " did not answer by itself");
        harness.barrier();
        assertEquals(1, harness.bestmoveCount());

        // The last scored line is the proof: a mate for the side to move in at most n moves.
        Matcher last = null;
        for (String line : harness.history()) {
            Matcher m = info(line);
            if (m != null) last = m;
        }
        assertNotNull(last, "no scored info line");
        assertEquals("mate", last.group(2), "the last score was not a mate: " + harness.history());
        int k = Integer.parseInt(last.group(3));
        assertTrue(k >= 1 && k <= n, "the answer was not a mate in " + n + " or less: score mate " + k);
    }

    /** Only a longer mate exists: finding it must not end the search, and nothing may claim the shorter one. */
    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1 | 2
            1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1 | 2
            """)
    void goMateKeepsSearchingWhenOnlyALongerMateExists(String fen, int n) throws Exception {
        harness = UciHarness.start();
        harness.send("position fen " + fen);
        harness.send("go mate " + n);

        String first = harness.awaitLine(l -> {
            Matcher m = info(l);
            return m != null && m.group(2).equals("mate") && Integer.parseInt(m.group(3)) > n;
        }, LONG);
        assertNotNull(first, "the longer mate was never found");
        int foundAt = Integer.parseInt(info(first).group(1));
        assertNotNull(harness.awaitLine(l -> l.startsWith("info depth " + (foundAt + 2) + " "), LONG),
                "the search ended when the longer mate was found");
        harness.barrier();
        assertEquals(0, harness.bestmoveCount(), "bestmove published before stop with no mate in " + n);

        harness.send("stop");
        assertNotNull(harness.awaitLine(l -> l.startsWith("bestmove "), LONG));
        harness.barrier();
        assertEquals(1, harness.bestmoveCount());
        for (String line : harness.history()) {
            Matcher m = info(line);
            assertFalse(m != null && m.group(2).equals("mate") && Integer.parseInt(m.group(3)) >= 1
                    && Integer.parseInt(m.group(3)) <= n, "a mate in " + n + " was claimed: " + line);
        }
    }

    /**
     * A mate in 2 is no proof for {@code go mate 1}. The depths after it are bounded by the mate distance, so the search
     * reaches the last depth, and the best move is still held until stop.
     */
    @Test
    void goMateHoldsTheBestMoveAfterTheLastDepth() throws Exception {
        harness = UciHarness.start();
        harness.send("position fen 7k/8/5K2/8/8/8/8/R7 w - - 0 1");
        harness.send("go mate 1");

        assertNotNull(harness.awaitLine(l -> l.startsWith("info depth 127 "), LONG), "the last depth was not reached");
        harness.barrier();
        assertEquals(0, harness.bestmoveCount(), "bestmove published before stop with no mate in 1");

        harness.send("stop");
        assertNotNull(harness.awaitLine(l -> l.startsWith("bestmove "), LONG));
        harness.barrier();
        assertEquals(1, harness.bestmoveCount());
    }

    /** A book move proves no mate, so go mate N searches even where the book has an answer. */
    @Test
    void goMateIgnoresTheOpeningBook(@TempDir Path tempDir) throws Exception {
        Path book = tempDir.resolve("book.bin");
        try (DataOutputStream out = new DataOutputStream(Files.newOutputStream(book))) {
            out.writeLong(PolyglotKey.compute(new Board()));
            out.writeShort((12 << 6) | 28); // e2e4
            out.writeShort(1);
            out.writeInt(0);
        }
        harness = UciHarness.startWithDiagnostics();
        harness.send("setoption name BookFile value " + book);
        harness.send("setoption name OwnBook value true");
        harness.send("position startpos");

        // Control: the book answers an ordinary go.
        harness.send("go depth 1");
        assertNotNull(harness.awaitDiagnostic(l -> l.contains("event=bestmove source=book"), LONG));

        harness.send("go mate 3");
        assertNotNull(harness.awaitLine(l -> l.startsWith("info depth 3 "), LONG), "go mate 3 did not search");
        harness.send("stop");
        assertNotNull(harness.awaitDiagnostic(l -> l.contains("event=bestmove source=main-result"), LONG));
        harness.barrier();
        assertEquals(2, harness.bestmoveCount());
    }

    @Test
    void goMateWithNoMateRunsPastDepthFourUntilStop() throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send("go mate 3");
        assertNotNull(harness.awaitLine(l -> l.startsWith("info depth 6 "), LONG), "go mate ended at the default depth");
        harness.barrier();
        assertEquals(0, harness.bestmoveCount());
        harness.sendBatch("stop", "stop");
        assertNotNull(harness.awaitLine(l -> l.startsWith("bestmove "), LONG));
        harness.barrier();
        assertEquals(1, harness.bestmoveCount());
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            go mate 5 depth 3
            go mate 5 nodes 20000
            go mate 5 movetime 100
            go mate 5 wtime 400 btime 400
            """)
    void goMateEndsAtAnotherGivenLimit(String go) throws Exception {
        harness = UciHarness.start();
        harness.send("position startpos");
        harness.send(go);
        assertNotNull(harness.awaitLine(l -> l.startsWith("bestmove "), LONG), go + " did not end by itself");
        harness.barrier();
        assertEquals(1, harness.bestmoveCount());
    }

    @ParameterizedTest
    @CsvSource({"go mate", "go mate 0", "go mate x"})
    void goMateWithoutAUsableCountSetsNoMateLimit(String go) throws Exception {
        harness = UciHarness.start();
        harness.send("position fen " + MATE_IN_ONE);
        harness.send(go);
        // No mate limit: the unchanged depth 4 default still answers.
        String line = harness.awaitLine(l -> l.startsWith("bestmove "), LONG);
        assertNotNull(line);
        assertTrue(line.startsWith("bestmove a1a8"), line);
    }
}
