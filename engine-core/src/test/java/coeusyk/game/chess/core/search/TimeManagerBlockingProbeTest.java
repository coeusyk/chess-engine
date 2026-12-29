package coeusyk.game.chess.core.search;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** A probe that blocks gets half of the soft limit, and nothing when that is less than 50 ms. No test here waits. */
class TimeManagerBlockingProbeTest {

    /** A move of {@code limitMs} after the overhead that was asked for {@code agoMs} before now. */
    private static TimeManager move(long limitMs, long agoMs) {
        TimeManager manager = new TimeManager();
        manager.setMoveOverheadMs(0);
        manager.configureMovetime(limitMs);
        manager.markRequestReceived(System.nanoTime() - agoMs * 1_000_000);
        manager.startNow();
        return manager;
    }

    @Test
    void halfOfTheSoftLimitIsTheShare() {
        assertFalse(move(100_000, 40_000).isBlockingProbeTimeSpent());
        assertTrue(move(100_000, 50_000).isBlockingProbeTimeSpent());
    }

    @Test
    void aShareBelowFiftyMillisecondsIsNone() {
        assertTrue(move(99, 0).isBlockingProbeTimeSpent());
        assertFalse(move(20_000, 0).isBlockingProbeTimeSpent());
    }

    @Test
    void ponderingHasNoLimitUntilTheHit() {
        TimeManager manager = move(1_000, 0);
        manager.configurePonder();
        assertFalse(manager.isBlockingProbeTimeSpent());
        manager.configurePonderHit(System.nanoTime() - 600_000_000L);
        assertTrue(manager.isBlockingProbeTimeSpent());
    }
}
