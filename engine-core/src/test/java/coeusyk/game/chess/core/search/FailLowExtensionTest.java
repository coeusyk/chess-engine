package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The bounded extension of the hard limit while the root is failing low. No test here reads a real clock. */
class FailLowExtensionTest {

    // Frozen decisions of the external assessment (#414), by their row in its selection.
    private static final String ROW_8_NEVER_RESOLVES = "rnb1kb1r/ppp2p1p/3p1n2/6p1/P2Pp3/2P1P1Pq/1P2BPNP/RNBQK2R w KQkq - 2 7";
    private static final String ROW_12_RESOLVES_EARLY = "r2qr1k1/pp4bp/n1bp2p1/2p2p2/P1P1nP2/1PNQPNP1/1B4BP/R4RK1 w - - 6 15";
    private static final String ROW_13_CUT_WITHOUT_A_DROP = "r4rk1/pp6/2n3pb/2Pp2q1/3Np3/N1P3Pb/PP2BP1P/R2QK2R w KQ - 1 12";
    private static final String ROW_14_FINDS_ANOTHER_MOVE = "3r2k1/pbqrnpb1/1p4p1/2p1p3/P1N1NnPB/1PPP3P/2Q2PB1/R2R2K1 w - - 1 21";
    private static final String ROW_27_BASE_ADOPTS_ANOTHER_MOVE = "R7/5R2/8/6K1/2p5/p4p1p/1k1n4/8 w - - 0 53";

    /** Time set by hand. It also counts how often the search reported a fail low and keeps the last report. */
    private static final class ManualClock extends TimeManager {
        long now;
        int failLowReports;
        boolean failingLow;

        @Override
        void setRootFailingLow(boolean failingLow) {
            super.setRootFailingLow(failingLow);
            this.failingLow = failingLow;
            failLowReports += failingLow ? 1 : 0;
        }

        @Override
        public long elapsedMs() {
            return now;
        }
    }

    /**
     * Time that passes with search work: one millisecond per clock read. The search reads the clock once per 1024 polls
     * after its first 1024 polls, which read it every time and are therefore free here.
     */
    private static final class WorkClock extends TimeManager {
        private final boolean extend;
        private long reads;

        WorkClock(boolean extend) {
            this.extend = extend;
        }

        @Override
        public long elapsedMs() {
            return Math.max(0, ++reads - 1024);
        }

        long now() {
            return Math.max(0, reads - 1024);
        }

        @Override
        void setRootFailingLow(boolean failingLow) {
            super.setRootFailingLow(extend && failingLow);
        }
    }

    private record Timed(SearchResult result, SearchTimeStats stats, WorkClock clock) {
        String move() {
            return result.bestMove().startSquare + "-" + result.bestMove().targetSquare;
        }
    }

    private static Timed search(String fen, long clockMs, boolean extend) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(fen);
        board.setSearchMode(true);
        WorkClock clock = new WorkClock(extend);
        clock.configureClock(board.getActiveColor(), clockMs, clockMs, 100, 100, board.getFullMoves() - 1);
        SearchResult result = searcher.searchWithTimeManager(board, 40, clock, () -> false, null);
        return new Timed(result, searcher.timeStats(), clock);
    }

    private static ManualClock tenSecondClock() {
        ManualClock clock = new ManualClock();
        clock.configureClock(Piece.White, 10_000, 10_000, 100, 100, 20);
        assertTrue(clock.getFailLowHardLimitMs() > clock.getHardLimitMs(), "a ten second clock has room to extend");
        return clock;
    }

    @Test
    void theHardLimitMovesOnlyWhileTheRootIsFailingLow() {
        ManualClock clock = tenSecondClock();
        clock.now = clock.getHardLimitMs() - 1;
        assertFalse(clock.shouldStopHard());
        clock.now = clock.getHardLimitMs();
        assertTrue(clock.shouldStopHard(), "no fail low, no extension");
        assertFalse(clock.failLowExtensionUsed());

        clock.setRootFailingLow(true);
        assertFalse(clock.shouldStopHard());
        assertTrue(clock.failLowExtensionUsed());
        clock.setRootFailingLow(false);
        assertTrue(clock.shouldStopHard(), "resolved after the base limit: stop at once");
    }

    @Test
    void repeatedFailLowsNeverMoveTheExtendedLimit() {
        ManualClock clock = tenSecondClock();
        long base = clock.getHardLimitMs();
        long extended = clock.getFailLowHardLimitMs();
        for (clock.now = base; clock.now < extended; clock.now++) {
            clock.setRootFailingLow(false);
            clock.setRootFailingLow(true);
            assertFalse(clock.shouldStopHard());
        }
        clock.setRootFailingLow(true);
        assertTrue(clock.shouldStopHard(), "the extended limit is final");
        assertEquals(base, clock.getHardLimitMs());
        assertEquals(extended, clock.getFailLowHardLimitMs());
    }

    @Test
    void theExtendedLimitStaysInsideTheSafetyCapOnEveryClock() {
        for (long remaining = 1; remaining <= 200_000; remaining = remaining * 3 / 2 + 7) {
            for (long increment : new long[] {0, 50, 100, 1_000, 10_000}) {
                for (int moveNumber : new int[] {0, 20, 60}) {
                    for (long overhead : new long[] {0, 30, 500}) {
                        TimeManager clock = new TimeManager();
                        clock.setMoveOverheadMs(overhead);
                        clock.configureClock(Piece.White, remaining, 1, increment, 0, moveNumber);
                        String at = remaining + "+" + increment + " move " + moveNumber + " overhead " + overhead;
                        long cap = Math.max(1, (remaining - overhead) / 2);
                        assertTrue(clock.getFailLowHardLimitMs() <= cap, at);
                        assertTrue(clock.getFailLowHardLimitMs() >= clock.getHardLimitMs(), at);
                        assertTrue(clock.getFailLowHardLimitMs() <= Math.max(clock.getHardLimitMs(), clock.getHardLimitMs() * 3 / 2), at);
                    }
                }
            }
        }
    }

    @Test
    void aLowClockOrAFixedMovetimeIsNeverExtended() {
        // Soft is a fifteenth of the clock less 30 ms here, and the soft plus 50 ms floor sets the hard limit up to 1,650 ms.
        for (long remaining = 50; remaining < 1_650; remaining += 50) {
            ManualClock clock = new ManualClock();
            clock.configureClock(Piece.White, remaining, remaining, 0, 0, 40);
            assertStopsAtTheBaseLimit(clock, "clock " + remaining);
        }
        ManualClock incrementOnly = new ManualClock();
        incrementOnly.configureClock(Piece.White, 2_000, 2_000, 5_000, 5_000, 40);
        assertStopsAtTheBaseLimit(incrementOnly, "the increment already takes the base limit to the safety cap");
        for (long movetime : new long[] {1, 200, 5_000}) {
            ManualClock clock = new ManualClock();
            clock.configureMovetime(movetime);
            assertStopsAtTheBaseLimit(clock, "movetime " + movetime);
        }
    }

    private static void assertStopsAtTheBaseLimit(ManualClock clock, String at) {
        clock.setRootFailingLow(true);
        clock.now = clock.getHardLimitMs();
        assertTrue(clock.shouldStopHard(), at);
        assertEquals(clock.getHardLimitMs(), clock.getFailLowHardLimitMs(), at);
        assertFalse(clock.failLowExtensionUsed(), at);
    }

    @Test
    void ponderhitRestoresBothLimitsAndForgetsTheFailLowSeenWhilePondering() {
        ManualClock clock = tenSecondClock();
        long base = clock.getHardLimitMs();
        long extended = clock.getFailLowHardLimitMs();
        clock.configurePonder();
        clock.now = 1_000_000;
        clock.setRootFailingLow(true);
        assertFalse(clock.shouldStopHard(), "nothing stops a ponder search");
        assertFalse(clock.failLowExtensionUsed(), "and nothing was extended");

        clock.configurePonderHit(System.nanoTime());
        assertEquals(base, clock.getHardLimitMs());
        assertEquals(extended, clock.getFailLowHardLimitMs());
        clock.now = base;
        assertTrue(clock.shouldStopHard(), "the fail low has to be seen again after the hit");
    }

    @Test
    void anExternalStopEndsAnExtendedSearchAtOnce() {
        ManualClock clock = tenSecondClock();
        clock.setRootFailingLow(true);
        clock.now = clock.getHardLimitMs();
        boolean[] stop = {false};
        var hardStop = Searcher.throttledHardStop(clock, () -> stop[0], new long[1]);
        assertFalse(hardStop.getAsBoolean(), "extended");
        stop[0] = true;
        assertTrue(hardStop.getAsBoolean());
    }

    @Test
    void aFailingMoveGetsTheTimeToBeReplaced() {
        Timed base = search(ROW_14_FINDS_ANOTHER_MOVE, 8_000, false);
        Timed extended = search(ROW_14_FINDS_ANOTHER_MOVE, 8_000, true);

        assertEquals(base.clock.getHardLimitMs(), base.clock.now(), "the base search is cut by the hard limit");
        assertFalse(base.stats.failLowExtended);
        assertTrue(extended.stats.failLowExtended);
        assertTrue(extended.stats.failLowExtendedChangedMove);
        assertFalse(base.move().equals(extended.move()), "both played " + base.move());
        assertTrue(extended.clock.now() < extended.clock.getFailLowHardLimitMs(), "it stops when the iteration is done");
    }

    /**
     * Up to the base limit an extended search and a base search are the same search, so the recorded deadline move must
     * be the move the base search plays. Some of the cases must change the answer and some must not, and in at least one
     * the base search must answer with an exact partial result instead of the last completed iteration's move.
     */
    @Test
    void theDeadlineMoveIsWhatTheBaseSearchPlays() {
        int changed = 0;
        int kept = 0;
        int partial = 0;
        for (String fen : new String[] {ROW_8_NEVER_RESOLVES, ROW_12_RESOLVES_EARLY, ROW_14_FINDS_ANOTHER_MOVE,
                ROW_27_BASE_ADOPTS_ANOTHER_MOVE}) {
            for (long clockMs = 4_000; clockMs <= 10_000; clockMs += 1_000) {
                Timed extended = search(fen, clockMs, true);
                if (!extended.stats.failLowExtended) {
                    assertEquals(null, extended.stats.failLowDeadlineMove);
                    continue;
                }
                Timed base = search(fen, clockMs, false);
                Move deadline = extended.stats.failLowDeadlineMove;
                assertEquals(base.move(), deadline.startSquare + "-" + deadline.targetSquare, fen + " at " + clockMs);
                assertEquals(!base.move().equals(extended.move()), extended.stats.failLowExtendedChangedMove);
                partial += base.stats.partialRootChangedMove ? 1 : 0;
                changed += extended.stats.failLowExtendedChangedMove ? 1 : 0;
                kept += extended.stats.failLowExtendedChangedMove ? 0 : 1;
            }
        }
        assertTrue(changed > 0 && kept > 0, changed + " changed, " + kept + " kept");
        assertTrue(partial > 0, "no base search adopted a partial result with another move");
    }

    @Test
    void theSearchStopsSoonAfterAnExactBetterMoveIsFound() {
        Timed run = search(ROW_12_RESOLVES_EARLY, 4_000, true);
        assertTrue(run.stats.failLowExtended);
        assertTrue(run.stats.partialRootAdopted, "the replacement is an exact partial root result");
        assertTrue(run.stats.failLowExtendedChangedMove);
        assertTrue(run.clock.now() < run.clock.getFailLowHardLimitMs(), "ended at " + run.clock.now());
    }

    @Test
    void aFailLowThatIsNeverResolvedEndsAtTheExtendedLimit() {
        Timed run = search(ROW_8_NEVER_RESOLVES, 5_000, true);
        assertTrue(run.stats.aspirationFailLows > 1, "the case must fail low more than once");
        assertTrue(run.stats.failLowExtended);
        assertFalse(run.stats.failLowExtendedChangedMove);
        assertEquals(run.clock.getFailLowHardLimitMs(), run.clock.now());
    }

    @Test
    void aCutWithoutAScoreDropIsNotExtended() {
        Timed run = search(ROW_13_CUT_WITHOUT_A_DROP, 5_000, true);
        assertTrue(run.stats.abortedDepth > 0, "the hard limit must cut this search");
        assertFalse(run.stats.failLowExtended);
        assertEquals(run.clock.getHardLimitMs(), run.clock.now());
    }

    @Test
    void aSearchReportsFailLowsOnlyFromDepthFiveAndEndsWithTheStateCleared() {
        for (String fen : new String[] {ROW_8_NEVER_RESOLVES, ROW_12_RESOLVES_EARLY, ROW_13_CUT_WITHOUT_A_DROP, ROW_14_FINDS_ANOTHER_MOVE}) {
            assertEquals(0, reportedBy(fen, 4, 1).failLowReports, "too shallow to trust a drop: " + fen);
        }
        ManualClock deeper = reportedBy(ROW_8_NEVER_RESOLVES, 9, 1);
        assertTrue(deeper.failLowReports > 0);
        assertFalse(deeper.failingLow, "an iteration that has ended is not failing low");
    }

    @Test
    void laterMultiPvLinesNeverCountAsAFailLow() {
        // One capture wins the queen, so every later line scores far below the first.
        assertEquals(0, reportedBy("k7/8/8/3q4/8/8/8/K2Q4 w - - 0 1", 8, 3).failLowReports);
    }

    private static ManualClock reportedBy(String fen, int depth, int multiPv) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        searcher.setMultiPV(multiPv);
        Board board = new Board(fen);
        board.setSearchMode(true);
        ManualClock clock = tenSecondClock();
        searcher.searchWithTimeManager(board, depth, clock);
        return clock;
    }

    @Test
    void aFixedDepthSearchIsTheSameWithAndWithoutAClockThatCannotExpire() {
        Board board = new Board(ROW_14_FINDS_ANOTHER_MOVE);
        board.setSearchMode(true);
        Searcher fixed = new Searcher();
        fixed.setTranspositionTableSizeMb(16);
        SearchResult plain = fixed.searchDepth(board, 9);
        assertFalse(fixed.timeStats().failLowExtended);

        Board clockedBoard = new Board(ROW_14_FINDS_ANOTHER_MOVE);
        clockedBoard.setSearchMode(true);
        Searcher clocked = new Searcher();
        clocked.setTranspositionTableSizeMb(16);
        ManualClock clock = tenSecondClock();
        SearchResult timed = clocked.searchWithTimeManager(clockedBoard, 9, clock);
        assertEquals(plain.nodesVisited(), timed.nodesVisited());
        assertFalse(clocked.timeStats().failLowExtended);
    }
}
