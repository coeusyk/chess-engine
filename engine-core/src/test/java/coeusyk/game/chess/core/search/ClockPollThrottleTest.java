package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The UCI timed path reads the stop flag at every poll and the clock at every one of the first 1024 polls (the loop
 * head before the first iteration and the whole of a depth 1 search), then once in 1024 polls.
 */
class ClockPollThrottleTest {

    private static final String FEN = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";

    private static final class CountingClock extends TimeManager {
        private final int expireOnRead;
        private int reads;

        private CountingClock(int expireOnRead) {
            this.expireOnRead = expireOnRead;
            configureMovetime(3_600_000L);
        }

        @Override
        public boolean shouldStopHard() {
            return ++reads == expireOnRead;
        }
    }

    @Test
    void readsTheClockOncePer1024Polls() {
        CountingClock clock = new CountingClock(0);
        long[] polls = {0};
        new Searcher().searchWithTimeManager(new Board(FEN), 7, clock, () -> {
            polls[0]++;
            return false;
        }, null);

        // The soft stop also asks the external flag, a few times per search.
        assertTrue(polls[0] > 20_000, "the position must poll often enough to show a ratio: " + polls[0]);
        // One read at each of the first 1024 polls, then one per 1024 polls: the window is one read wide.
        assertTrue(clock.reads >= 1024 + polls[0] / 1024 - 1 && clock.reads <= 1024 + polls[0] / 1024,
                clock.reads + " clock reads for " + polls[0] + " polls");
    }

    @Test
    void theThrottleSurvivesThePollCounterPassingTheIntRange() {
        CountingClock clock = new CountingClock(0);
        // Seeded a few polls before Integer.MAX_VALUE: an int counter would wrap negative here and, being below 1024,
        // would read the clock at every poll from then on.
        long[] polls = {Integer.MAX_VALUE - 3L};
        java.util.function.BooleanSupplier hardStop = Searcher.throttledHardStop(clock, () -> false, polls);

        for (int i = 0; i < 10_000; i++) {
            assertFalse(hardStop.getAsBoolean());
        }

        assertTrue(polls[0] > Integer.MAX_VALUE, "the counter must have passed the int range");
        assertTrue(clock.reads <= 10_000 / 1024 + 1, clock.reads + " clock reads for 10000 polls");
    }

    @Test
    void anExpiredClockAbortsTheSearchWithoutFurtherReads() {
        CountingClock clock = new CountingClock(3);

        SearchResult result = new Searcher().searchWithTimeManager(new Board(FEN), 30, clock, () -> false, null);

        assertTrue(result.aborted());
        assertEquals(3, clock.reads);
    }
}
