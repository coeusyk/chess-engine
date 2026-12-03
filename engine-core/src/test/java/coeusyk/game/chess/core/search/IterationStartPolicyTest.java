package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The iteration start policy (#356): when an iteration is predicted not to finish before the hard limit. */
class IterationStartPolicyTest {

    private static final String MIDDLEGAME = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7";

    /** A searcher with a clock of 970 ms (hard limit) and the given cumulative completion times of depths 3 to 5. */
    private static Searcher searcherWithHistory(long msAtDepth3, long msAtDepth4, long msAtDepth5) {
        Searcher searcher = new Searcher();
        TimeManager clock = new TimeManager();
        clock.configureMovetime(1_000);
        clock.startNow();
        searcher.setTimeManagerForTesting(clock);
        SearchTimeStats stats = searcher.timeStats();
        stats.recordCompletedDepth(3, msAtDepth3, 1_000);
        stats.recordCompletedDepth(4, msAtDepth4, 3_000);
        stats.recordCompletedDepth(5, msAtDepth5, 9_000);
        return searcher;
    }

    @Test
    void anIterationThatFitsIsStarted() {
        // last iteration 200 ms after one of 100 ms: growth 2, predicted cost 400 ms, clock near 0, hard limit 970.
        assertFalse(searcherWithHistory(100, 200, 400).iterationCannotFinish(6));
    }

    @Test
    void anIterationThatCannotFitIsSkipped() {
        // last iteration 700 ms after one of 100 ms: growth 7 is bounded to 4, predicted cost 2,800 ms.
        assertTrue(searcherWithHistory(100, 200, 900).iterationCannotFinish(6));
    }

    @Test
    void theGrowthRatioIsBoundedBelowSoACheapLastStepIsNotTrustedAsFlat() {
        // last 400 ms after 400 ms would predict 400 ms (fits in 970 from clock 0), the 1.5 floor predicts 600 ms: fits.
        assertFalse(searcherWithHistory(100, 500, 900).iterationCannotFinish(6));
        // last 650 ms after 650 ms: flat would predict 650 and fit, the floor predicts 975 and does not.
        assertTrue(searcherWithHistory(100, 750, 1_400).iterationCannotFinish(6));
    }

    @Test
    void itNeverFiresWithoutAClockWithoutHistoryOrBeforeDepthSix() {
        Searcher noClock = new Searcher();
        noClock.timeStats().recordCompletedDepth(3, 100, 1);
        noClock.timeStats().recordCompletedDepth(4, 200, 1);
        noClock.timeStats().recordCompletedDepth(5, 900, 1);
        assertFalse(noClock.iterationCannotFinish(6), "no time manager");

        assertFalse(searcherWithHistory(100, 200, 900).iterationCannotFinish(5), "before depth 6");

        Searcher missingDepth = searcherWithHistory(100, 200, 900);
        missingDepth.timeStats().reset();
        missingDepth.timeStats().recordCompletedDepth(4, 200, 1);
        missingDepth.timeStats().recordCompletedDepth(5, 900, 1);
        assertFalse(missingDepth.iterationCannotFinish(6), "depth 3 was not completed in this search");
    }

    @Test
    void aFactorOfZeroTurnsThePolicyOff() {
        Searcher searcher = searcherWithHistory(100, 200, 900);
        searcher.setIterationStartFactorForTesting(0);
        assertFalse(searcher.iterationCannotFinish(6));
    }

    @Test
    void aSmallerFactorSkipsEarlier() {
        // predicted end 400 ms: fits under the hard limit of 970 ms, but not under 0.4 times it (388 ms).
        Searcher searcher = searcherWithHistory(100, 200, 400);
        assertFalse(searcher.iterationCannotFinish(6));
        searcher.setIterationStartFactorForTesting(0.4);
        assertTrue(searcher.iterationCannotFinish(6));
    }

    /** A real clocked search returns a legal answer with the policy at its default and at a very aggressive factor. */
    @Test
    void aClockedSearchStillAnswersWithThePolicyOnAndOff() {
        for (double factor : new double[] {0, 1.0, 0.05}) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            searcher.setIterationStartFactorForTesting(factor);
            TimeManager clock = new TimeManager();
            clock.configureMovetime(400);
            Board board = new Board(MIDDLEGAME);
            board.setSearchMode(true);

            SearchResult result = searcher.searchWithTimeManager(board, 30, clock);

            assertNotNull(result.bestMove(), "factor " + factor);
            assertTrue(result.depthReached() >= 1, "factor " + factor);
            if (factor == 0) {
                assertEquals(0, searcher.timeStats().iterationsSkipped, "off never skips");
            }
            assertTrue(searcher.timeStats().iterationsSkipped <= 1, "at most one skip ends the search");
        }
    }
}
