package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Using the exact best move of a cut-off root pass (#356): when it is allowed and when it is not. A bound of the cut pass
 * is never used here or anywhere else. The one bound that may decide the move comes from an earlier, finished fail high
 * pass (amendment of #356 on 2026-12-26 in dev-entries/misc.md, FailHighAnswerTest).
 */
class PartialRootResultTest {

    private static final int INF = 1_000_000;
    private static final Move SOME_MOVE = new Move(12, 28);

    // Italian-style middlegame with many roots moves in play, where the best move changes between depths.
    private static final String MIDDLEGAME = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7";

    @Test
    void anExactScoreStrictlyInsideTheWindowIsUsable() {
        assertTrue(Searcher.isExactRootScore(SOME_MOVE, 35, 10, 60));
        assertTrue(Searcher.isExactRootScore(SOME_MOVE, -250, -400, -100));
        assertTrue(Searcher.isExactRootScore(SOME_MOVE, 0, -INF, INF), "a full window always brackets a real score");
    }

    @Test
    void aBoundIsNeverUsable() {
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, 10, 10, 60), "a score at alpha is an upper bound (fail low)");
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, -40, 10, 60), "below alpha is a fail low as well");
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, 60, 10, 60), "a score at beta is a lower bound (fail high)");
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, 200, 10, 60), "above beta is a fail high as well");
    }

    @Test
    void aMateOrTablebaseScoreIsNeverUsable() {
        int mate = Searcher.MATE_SCORE - 7;
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, mate, -INF, INF + Searcher.MATE_SCORE));
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, -mate, -INF - Searcher.MATE_SCORE, INF));
        int tablebaseWin = Searcher.MATE_SCORE - 2 * Searcher.MAX_PLY;
        assertFalse(Searcher.isExactRootScore(SOME_MOVE, tablebaseWin, -INF, INF + Searcher.MATE_SCORE));
    }

    @Test
    void noMoveIsNeverUsable() {
        assertFalse(Searcher.isExactRootScore(null, 35, 10, 60));
    }

    /**
     * Cuts the search off after a growing number of polls. With the feature on, whenever a partial result was used the
     * answer must be a legal root move with a real (centipawn) score and a principal variation that starts with it,
     * and the feature must actually fire at least once and sometimes change the move, or this test proves nothing.
     */
    @Test
    void aUsedPartialResultIsALegalMoveWithAnExactScoreAndAMatchingVariation() {
        int adopted = 0;
        int changed = 0;
        for (int limit = 1_500; limit <= 90_000; limit += 1_500) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            searcher.setPartialRootResultEnabledForTesting(true);
            Board board = new Board(MIDDLEGAME);
            board.setSearchMode(true);
            AtomicInteger polls = new AtomicInteger();
            final int stopAfter = limit;

            SearchResult result = searcher.iterativeDeepening(
                    board, 30, () -> false, () -> polls.incrementAndGet() > stopAfter, null);

            assertNotNull(result.bestMove(), "a legal answer at poll limit " + limit);
            assertTrue(legalRootMoves(MIDDLEGAME).contains(key(result.bestMove())), "legal at " + limit);
            if (searcher.timeStats().partialRootAdopted) {
                adopted++;
                changed += searcher.timeStats().partialRootChangedMove ? 1 : 0;
                assertTrue(Math.abs(result.scoreCp()) < Searcher.MATE_SCORE - 2 * Searcher.MAX_PLY,
                        "an adopted score is a centipawn score, limit " + limit);
                assertFalse(result.principalVariation().isEmpty(), "limit " + limit);
                assertEquals(key(result.bestMove()), key(result.principalVariation().get(0)),
                        "the principal variation starts with the adopted move, limit " + limit);
            }
        }
        assertTrue(adopted > 0, "the sweep never reached a cut-off pass with an exact move");
        assertTrue(changed > 0, "the sweep never adopted a move different from the previous depth's");
    }

    @Test
    void withTheFeatureOffNothingIsAdoptedAndTheAnswerIsTheLastCompletedDepth() {
        for (int limit = 1_500; limit <= 30_000; limit += 4_500) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            searcher.setPartialRootResultEnabledForTesting(false);
            Board board = new Board(MIDDLEGAME);
            board.setSearchMode(true);
            AtomicInteger polls = new AtomicInteger();
            final int stopAfter = limit;

            SearchResult result = searcher.iterativeDeepening(
                    board, 30, () -> false, () -> polls.incrementAndGet() > stopAfter, null);

            assertFalse(searcher.timeStats().partialRootAdopted, "limit " + limit);
            Searcher reference = new Searcher();
            reference.setTranspositionTableSizeMb(16);
            Board referenceBoard = new Board(MIDDLEGAME);
            referenceBoard.setSearchMode(true);
            SearchResult completed = reference.searchDepth(referenceBoard, result.depthReached());
            assertEquals(key(completed.bestMove()), key(result.bestMove()),
                    "off: the answer is the completed depth's answer, limit " + limit);
        }
    }

    /**
     * The stability scale only runs with a clock, and the earlier tests here never had one. With a clock on, a cut-off
     * iteration leaves the depth loop before the scale is computed, so adopting its move must not change the scale
     * and must not break the answer. The position has one winning capture at every depth, so whichever depth the hard
     * limit cuts, the answer must be that capture, a legal move, and the scale must stay inside its three values.
     */
    @Test
    void aClockedSearchKeepsTheStableMoveAndTheStabilityScaleInRangeWhenACutPassIsAdopted() {
        String stable = "k7/8/8/3q4/8/8/8/K2Q4 w - - 0 1";
        Board referenceBoard = new Board(stable);
        referenceBoard.setSearchMode(true);
        Searcher reference = new Searcher();
        reference.setTranspositionTableSizeMb(16);
        String winningCapture = key(reference.searchDepth(referenceBoard, 6).bestMove());

        for (int clockMs : new int[] {300, 600, 1_200, 2_400}) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            searcher.setPartialRootResultEnabledForTesting(true);
            Board board = new Board(stable);
            board.setSearchMode(true);
            TimeManager clock = new TimeManager();
            // The increment keeps these limits at 50/100 ms or more. Without one a clock this small leaves a hard limit
            // of a few milliseconds, and a stall of that length ends the search before any root move is scored.
            clock.configureClock(board.getActiveColor(), clockMs, clockMs, 50, 50);

            SearchResult result = searcher.searchWithTimeManager(board, 30, clock);

            assertNotNull(result.bestMove(), "an answer with a " + clockMs + " ms clock");
            assertTrue(legalRootMoves(stable).contains(key(result.bestMove())), "legal with a " + clockMs + " ms clock");
            assertEquals(winningCapture, key(result.bestMove()), "the winning capture with a " + clockMs + " ms clock");
            SearchTimeStats stats = searcher.timeStats();
            assertTrue(stats.stabilityScaleLow >= 0.75 && stats.stabilityScaleHigh <= 1.20,
                    "scale in range with a " + clockMs + " ms clock: " + stats.stabilityScaleLow + " to " + stats.stabilityScaleHigh);
        }
    }

    /** Move has no equals, so moves are compared by squares and reaction. */
    private static String key(Move m) {
        return m.startSquare + "-" + m.targetSquare + "-" + m.reaction;
    }

    private static List<String> legalRootMoves(String fen) {
        Board board = new Board(fen);
        List<String> moves = new ArrayList<>();
        for (Move m : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
            moves.add(key(m));
        }
        return moves;
    }
}
