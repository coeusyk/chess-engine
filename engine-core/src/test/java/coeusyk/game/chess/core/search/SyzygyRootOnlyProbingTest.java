package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.WDLResult;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** A blocking prober is consulted at the root only; the root answer still decides the move. */
class SyzygyRootOnlyProbingTest {
    private static final String KQK = "8/8/4k3/8/8/8/4K3/Q7 w - - 0 1";

    private static final class CountingProber implements SyzygyProber {
        final AtomicInteger wdlCalls = new AtomicInteger();
        final AtomicInteger dtzCalls = new AtomicInteger();
        final boolean interior;
        final DTZResult rootAnswer;

        CountingProber(boolean interior, DTZResult rootAnswer) {
            this.interior = interior;
            this.rootAnswer = rootAnswer;
        }

        @Override public WDLResult probeWDL(Board board) { wdlCalls.incrementAndGet(); return WDLResult.INVALID; }
        @Override public DTZResult probeDTZ(Board board) { dtzCalls.incrementAndGet(); return rootAnswer; }
        @Override public boolean isAvailable() { return true; }
        @Override public boolean allowsInteriorProbing() { return interior; }
    }

    private static SearchResult search(CountingProber prober) {
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(prober);
        return searcher.iterativeDeepening(new Board(KQK), 4);
    }

    @Test
    void aBlockingProberIsNeverCalledBelowTheRoot() {
        CountingProber prober = new CountingProber(false, DTZResult.INVALID);
        assertNotNull(search(prober).bestMove());
        assertEquals(0, prober.wdlCalls.get(), "no interior probe may reach a blocking prober");
        assertTrue(prober.dtzCalls.get() >= 1, "the root is still probed");
    }

    @Test
    void anInteriorSafeProberStillGetsInteriorProbes() {
        CountingProber prober = new CountingProber(true, DTZResult.INVALID);
        search(prober);
        assertTrue(prober.wdlCalls.get() > 0, "default behaviour for local tablebases is unchanged");
    }

    @Test
    void theRootProbeStillChoosesTheMoveAndScoresIt() {
        // a1a5: queen from square 56 to square 24.
        CountingProber prober = new CountingProber(false, new DTZResult("a1a5", 3, WDLResult.WDL.WIN, true));
        SearchResult result = search(prober);
        assertEquals(56, result.bestMove().startSquare);
        assertEquals(24, result.bestMove().targetSquare);
        assertTrue(result.scoreCp() > 0, "a tablebase win is reported as a winning score");
        assertEquals(0, prober.wdlCalls.get());
    }

    @Test
    void aMateSearchIsNotAnsweredByTheRootProbe() {
        // b2b8 mates. The table's move wins too, but a flat tablebase score never proves a mate.
        CountingProber prober = new CountingProber(false, new DTZResult("b2b1", 3, WDLResult.WDL.WIN, true));
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(prober);
        searcher.setMateLimit(1);
        SearchResult result = searcher.iterativeDeepening(new Board("7k/8/6K1/8/8/8/1R6/8 w - - 0 1"), 4);
        assertTrue(searcher.isMateWithinLimit(result.scoreCp()), "score " + result.scoreCp());
        assertEquals("b2b8", uci(result.bestMove()));
        assertEquals(0, prober.dtzCalls.get(), "a probe that cannot answer must not be made");
    }

    // White has the queen. Each round e5f5 c6c1 f5e5 c1c6 returns to the starting position.
    private static final String SHUFFLE = "8/8/2Q5/4k3/8/8/8/4K3 b - - 0 1";

    @Test
    void aWinningTableMoveThatCompletesAThreefoldIsSearchedInstead() {
        CountingProber prober = new CountingProber(false, new DTZResult("c1c6", 3, WDLResult.WDL.WIN, true));
        SearchResult result = searchAfter(prober, SHUFFLE, "e5f5 c6c1 f5e5 c1c6 e5f5 c6c1 f5e5");
        assertNotEquals("c1c6", uci(result.bestMove()));
        assertTrue(result.scoreCp() > 0, "score " + result.scoreCp());
    }

    @Test
    void theRepeatingTableMoveIsPlayedWhenNoDepthCompletes() {
        // The probe can use up the clock. An unsearched move could lose here, the repetition draws.
        CountingProber prober = new CountingProber(false, new DTZResult("c1c6", 3, WDLResult.WDL.WIN, true));
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(prober);
        Board board = boardAfter(SHUFFLE, "e5f5 c6c1 f5e5 c1c6 e5f5 c6c1 f5e5");
        SearchResult result = searcher.iterativeDeepening(board, 4, () -> prober.dtzCalls.get() > 0);
        assertEquals(0, result.depthReached());
        assertEquals("c1c6", uci(result.bestMove()));
    }

    @Test
    void aFirstDepthCutBetweenTwoRootMovesDoesNotReplaceTheRepeatingTableMove() {
        // Some root moves are searched to the end here, the best of them with an exact score. Another can still be better.
        int cutBeforeTheFirstDepth = 0;
        for (int nodes = 1; nodes <= 100; nodes++) {
            Searcher searcher = new Searcher();
            searcher.setSyzygyProber(new CountingProber(false, new DTZResult("c1c6", 3, WDLResult.WDL.WIN, true)));
            SearchResult result = searcher.searchNodes(boardAfter(SHUFFLE, "e5f5 c6c1 f5e5 c1c6 e5f5 c6c1 f5e5"), nodes);
            if (result.depthReached() == 0) {
                cutBeforeTheFirstDepth++;
                assertEquals("c1c6", uci(result.bestMove()), nodes + " nodes");
            }
        }
        assertTrue(cutBeforeTheFirstDepth > 20, "only " + cutBeforeTheFirstDepth + " cuts before depth 1");
    }

    @Test
    void aSecondOccurrenceIsNotYetADrawSoTheTableMoveStands() {
        CountingProber prober = new CountingProber(false, new DTZResult("c1c6", 3, WDLResult.WDL.WIN, true));
        SearchResult result = searchAfter(prober, SHUFFLE, "e5f5 c6c1 f5e5");
        assertEquals("c1c6", uci(result.bestMove()));
        assertEquals(0, result.nodesVisited(), "no search");
    }

    @Test
    void aLostOrDrawnRootKeepsATableMoveThatRepeats() {
        // Black's e5f5 is the third occurrence of the first position.
        String start = "8/8/2Q5/5k2/8/8/8/4K3 w - - 0 1";
        String moves = "c6c1 f5e5 c1c6 e5f5 c6c1 f5e5 c1c6";
        for (WDLResult.WDL wdl : new WDLResult.WDL[] {WDLResult.WDL.LOSS, WDLResult.WDL.DRAW}) {
            CountingProber prober = new CountingProber(false, new DTZResult("e5f5", 3, wdl, true));
            SearchResult result = searchAfter(prober, start, moves);
            assertEquals("e5f5", uci(result.bestMove()), wdl.name());
            assertEquals(0, result.nodesVisited(), "no search: " + wdl);
        }
    }

    private static SearchResult searchAfter(CountingProber prober, String fen, String moves) {
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(prober);
        return searcher.iterativeDeepening(boardAfter(fen, moves), 4);
    }

    /** Plays the moves and returns the board a UCI "go" would get. */
    private static Board boardAfter(String fen, String moves) {
        Board board = new Board(fen);
        for (String move : moves.split(" ")) {
            board.makeMove(new Move(square(move.substring(0, 2)), square(move.substring(2))));
        }
        return board.snapshotForSearch().newBoard();
    }

    private static int square(String name) {
        return (8 - (name.charAt(1) - '0')) * 8 + (name.charAt(0) - 'a');
    }

    private static String uci(Move move) {
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8);
    }
}
