package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Piece;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The floors under the clock limits (#601). A move may not take a fixed 50 ms that a clock without an increment never
 * gets back. {@link #formula} writes out the rule as it was before #601, unfloored, and {@link #before} adds its floors,
 * so that the limits can be compared with it over a grid.
 */
class TimeManagerClockFloorTest {

    private static final long[] OVERHEADS = {0, 1, 2, 5, 10, 29, 30, 31, 50, 100, 150, 200};

    /** Soft and hard limit of the clock formula alone, without floors and without the cap of half the clock. */
    private static long[] formula(long remaining, long increment, int moveNumber, long overhead) {
        int divisor = Math.max(15, Math.min(40, 50 - Math.max(0, moveNumber)));
        long soft = (remaining / divisor) + (increment * 3 / 4) - overhead;
        long hard = Math.min(remaining / 3, soft * 2) - overhead;
        return new long[] {soft, hard};
    }

    /** The limits as they were before #601. */
    private static long[] before(long remaining, long increment, int moveNumber, long overhead) {
        long[] f = formula(remaining, increment, moveNumber, overhead);
        long soft = Math.max(f[0], 50);
        long hard = Math.max(f[1], soft + 50);
        long cap = Math.max(1L, (remaining - overhead) / 2);
        return new long[] {Math.min(soft, cap), Math.min(hard, cap)};
    }

    /**
     * The rule of #601 written out: the floor under the limits is the mover's increment, 50 ms at most, and a clock
     * without an increment is taken for 200 ms less where a floor would have acted before #601.
     */
    private static long[] rule(long remaining, long increment, int moveNumber, long overhead) {
        long[] f = formula(remaining, increment, moveNumber, overhead);
        if (increment == 0 && (f[0] < 50 || f[1] < f[0] + 50)) {
            long[] reserved = formula(Math.max(1, remaining - 200), 0, moveNumber, overhead);
            f = new long[] {f[0] < 50 ? reserved[0] : f[0], reserved[1]};
        }
        long floor = Math.max(0, Math.min(50, increment));
        long soft = Math.max(f[0], Math.max(floor, 1));
        long hard = Math.max(f[1], Math.max(soft + floor, 5));
        long cap = Math.max(1L, (remaining - overhead) / 2);
        return new long[] {Math.min(soft, cap), Math.min(hard, cap)};
    }

    /** Both colours, with another clock and increment on the other side so that reading the wrong side shows. */
    private static long[] limits(TimeManager manager, int color, long remaining, long increment, int moveNumber) {
        if (Piece.isWhite(color)) {
            manager.configureClock(color, remaining, remaining + 77_777, increment, increment + 333, moveNumber);
        } else {
            manager.configureClock(color, remaining + 77_777, remaining, increment + 333, increment, moveNumber);
        }
        return new long[] {manager.getSoftLimitMs(), manager.getHardLimitMs()};
    }

    /** Every clock to 700 ms, then about 2 percent steps to 10 minutes. */
    private static List<Long> clocks() {
        List<Long> clocks = new ArrayList<>();
        for (long t = 1; t < 600_000; t += t < 700 ? 1 : t / 50) {
            clocks.add(t);
        }
        for (long t : new long[] {1_200, 1_650, 3_199, 3_200, 3_201, 600_000}) {
            clocks.add(t);
        }
        return clocks;
    }

    private static List<Integer> moveNumbers() {
        List<Integer> moves = new ArrayList<>();
        for (int m = 0; m <= 200; m += m < 40 ? 1 : 20) {
            moves.add(m);
        }
        return moves;
    }

    @Test
    void anIncrementOfAtLeastFiftyMillisecondsLeavesEveryLimitAsItWas() {
        TimeManager manager = new TimeManager();
        for (long overhead : OVERHEADS) {
            manager.setMoveOverheadMs(overhead);
            for (long increment : new long[] {50, 51, 100, 1_000, 10_000}) {
                for (long remaining : clocks()) {
                    for (int move : moveNumbers()) {
                        long[] expected = before(remaining, increment, move, overhead);
                        for (int color : new int[] {Piece.White, Piece.Black}) {
                            long[] actual = limits(manager, color, remaining, increment, move);
                            if (actual[0] != expected[0] || actual[1] != expected[1]) {
                                assertArrayEquals(expected, actual, "clock " + remaining + " increment " + increment
                                        + " move " + move + " overhead " + overhead);
                            }
                        }
                    }
                }
            }
        }
    }

    /** No floor applies where the formula itself gives at least 50 ms for the soft limit and 50 ms more for the hard one. */
    @Test
    void aSmallOrNoIncrementLeavesTheLimitsAsTheyWereWhileNoFloorApplies() {
        TimeManager manager = new TimeManager();
        int compared = 0;
        for (long overhead : OVERHEADS) {
            manager.setMoveOverheadMs(overhead);
            for (long increment : new long[] {0, 1, 10, 49}) {
                for (long remaining : clocks()) {
                    for (int move : moveNumbers()) {
                        long[] f = formula(remaining, increment, move, overhead);
                        if (f[0] < 50 || f[1] < f[0] + 50) {
                            continue;
                        }
                        long[] expected = before(remaining, increment, move, overhead);
                        for (int color : new int[] {Piece.White, Piece.Black}) {
                            long[] actual = limits(manager, color, remaining, increment, move);
                            compared++;
                            if (actual[0] != expected[0] || actual[1] != expected[1]) {
                                assertArrayEquals(expected, actual, "clock " + remaining + " increment " + increment
                                        + " move " + move + " overhead " + overhead);
                            }
                        }
                    }
                }
            }
        }
        assertTrue(compared > 100_000, "points compared: " + compared);
    }

    @Test
    void theFloorIsNoMoreThanTheMoveGetsBack() {
        TimeManager manager = new TimeManager();
        // clock, increment, soft, hard at move 40 with the default overhead of 30 ms.
        long[][] cases = {
            {320, 0, 1, 5},         // the formula is negative here, the hard limit keeps 5 ms
            {640, 0, 1, 5},         // the reserve leaves 440 ms, for which the formula is negative
            {1_000, 0, 23, 23},     // the formula at 800 ms, nothing is added to the hard limit
            {1_400, 0, 63, 70},     // the soft limit needs no floor and stays, the hard one is that of 1,200 ms
            {640, 10, 19, 29},      // the hard limit one increment above the soft one
            {36, 0, 1, 3},          // the cap of half the clock is below 5 ms
            {3_200, 0, 183, 336},   // formula only
            {100, 50, 35, 35},      // the cap of half the clock, unchanged
        };
        for (long[] c : cases) {
            assertArrayEquals(new long[] {c[2], c[3]}, limits(manager, Piece.White, c[0], c[1], 40),
                    "clock " + c[0] + " increment " + c[1]);
        }
    }

    /**
     * The floor is the increment of the side to move at every increment below 50 ms and at every move number. The clocks
     * are small, so that each row is decided by the floor or by its absence.
     */
    @Test
    void theFloorFollowsTheIncrementOfTheSideToMoveAtEveryMoveNumber() {
        TimeManager manager = new TimeManager();
        int w = Piece.White;
        int b = Piece.Black;
        // side to move, wtime, btime, winc, binc, move, soft, hard with the default overhead of 30 ms.
        long[][] cases = {
            {w, 320, 320, 20, 20, 40, 20, 40},      // both limits come from a floor of 20 ms
            {w, 320, 320, 49, 49, 40, 49, 98},      // and of 49 ms
            {b, 1_000, 1_000, 50, 0, 40, 23, 23},   // Black has no increment, White has one
            {w, 1_000, 1_000, 0, 50, 40, 23, 23},   // White has no increment, Black has one
            {w, 2_000, 2_000, 0, 0, 10, 15, 15},    // no floor before move 35 either
        };
        for (long[] c : cases) {
            manager.configureClock((int) c[0], c[1], c[2], c[3], c[4], (int) c[5]);
            assertArrayEquals(new long[] {c[6], c[7]},
                    new long[] {manager.getSoftLimitMs(), manager.getHardLimitMs()},
                    "colour " + c[0] + " clocks " + c[1] + "/" + c[2] + " increments " + c[3] + "/" + c[4]
                            + " move " + c[5]);
        }
    }

    /** Includes the clocks where a floor binds. The other side's increment differs from the mover's. */
    @Test
    void everyLimitFollowsTheRuleForEitherSideAtAnyMoveNumber() {
        TimeManager manager = new TimeManager();
        for (long overhead : new long[] {0, 30, 200}) {
            manager.setMoveOverheadMs(overhead);
            for (long increment : new long[] {-50, 0, 1, 5, 9, 10, 20, 49, 50}) {
                for (long other : new long[] {0, 1_000}) {
                    for (long remaining : clocks()) {
                        for (int move : new int[] {0, 10, 34, 35, 40, 80}) {
                            long[] expected = rule(remaining, increment, move, overhead);
                            for (int color : new int[] {Piece.White, Piece.Black}) {
                                boolean white = Piece.isWhite(color);
                                manager.configureClock(color,
                                        white ? remaining : remaining + 77_777, white ? remaining + 77_777 : remaining,
                                        white ? increment : other, white ? other : increment, move);
                                if (manager.getSoftLimitMs() != expected[0] || manager.getHardLimitMs() != expected[1]) {
                                    assertArrayEquals(expected,
                                            new long[] {manager.getSoftLimitMs(), manager.getHardLimitMs()},
                                            "colour " + color + " clock " + remaining + " increment " + increment
                                                    + " other " + other + " move " + move + " overhead " + overhead);
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    @Test
    void everyLimitIsAtLeastOneMillisecondAndSoftNeverExceedsHard() {
        TimeManager manager = new TimeManager();
        List<Long> clocks = clocks();
        clocks.add(0L);
        clocks.add(-500L);
        for (long overhead : new long[] {0, 30, 200, 5_000}) {
            manager.setMoveOverheadMs(overhead);
            for (long increment : new long[] {0, 1, 10, 49, 50, 1_000}) {
                for (long remaining : clocks) {
                    for (int move : moveNumbers()) {
                        long[] actual = limits(manager, Piece.White, remaining, increment, move);
                        // With 10 ms of clock above the overhead the first iteration gets 5 ms before the hard limit.
                        boolean tooShort = remaining - overhead >= 10 && actual[1] < 5;
                        if (actual[0] < 1 || actual[1] < actual[0] || tooShort) {
                            assertTrue(false, "clock " + remaining + " increment " + increment + " move " + move
                                    + " overhead " + overhead + ": soft " + actual[0] + " hard " + actual[1]);
                        }
                    }
                }
            }
        }
    }

    /** Moves answered before the clock is used up, at most 200, when every answer takes the hard limit plus the lag. */
    private static int movesSurvived(long base, long increment, long lag) {
        TimeManager manager = new TimeManager();
        long clock = base;
        for (int move = 0; move < 200; move++) {
            manager.configureClock(Piece.White, clock, clock, increment, increment, move);
            clock -= manager.getHardLimitMs() + lag;
            if (clock < 0) {
                return move;
            }
            clock += increment;
        }
        return 200;
    }

    @Test
    void aTwoHundredMoveGameAtTheHardLimitDoesNotUseUpTheClock() {
        assertEquals(200, movesSurvived(10_000, 0, 0), "10+0");
        assertEquals(200, movesSurvived(60_000, 0, 0), "60+0");
        assertEquals(200, movesSurvived(180_000, 0, 0), "180+0");
        assertEquals(200, movesSurvived(60_000, 10, 0), "60+0.01");
    }

    /**
     * With a real lag of 30 ms on every move 200 moves cannot be guaranteed. The limits are unchanged while the clock
     * is large, and the lag of the remaining moves is more than the clock left when the floors begin. The counts below
     * were 47, 58, 66 and 59 before #601.
     */
    @Test
    void withTheDefaultOverheadPaidAsLagTheClockLastsLongerThanItDid() {
        long lag = new TimeManager().getMoveOverheadMs();
        long[][] games = {{10_000, 0, 63}, {60_000, 0, 75}, {180_000, 0, 82}, {60_000, 10, 71}};
        for (long[] g : games) {
            int moves = movesSurvived(g[0], g[1], lag);
            assertTrue(moves >= g[2], "clock " + g[0] + " increment " + g[1] + ": " + moves + " moves");
        }
    }
}
