package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Piece;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class TimeManager {
    private static final Logger LOG = LoggerFactory.getLogger(TimeManager.class);
    private static final long NO_INCREMENT_RESERVE_MS = 200;

    private long moveOverheadMs = 30;
    private volatile long softLimitMs = 1;
    private volatile long hardLimitMs = 1;
    private volatile long startNanos;
    private volatile long reportNanos;
    private boolean originPending;
    private long pendingOriginNanos;
    private long ponderSoftLimitMs;
    private long ponderHardLimitMs;

    /**
     * Multiplier applied to softLimitMs inside shouldStopSoft().
     * Values below 1.0 allow early termination on stable positions;
     * values above 1.0 extend time when the best move changes.
     * Updated by the search thread and reset by the command thread on ponderhit.
     */
    private volatile double stabilityScale = 1.0;

    /** The budget is a fixed time for this move ({@code go movetime}), which no stability scale shortens or extends. */
    private boolean fixedTime;

    public void setMoveOverheadMs(long moveOverheadMs) {
        if (moveOverheadMs < 0) {
            throw new IllegalArgumentException("move overhead must be >= 0");
        }
        this.moveOverheadMs = moveOverheadMs;
    }

    public long getMoveOverheadMs() {
        return moveOverheadMs;
    }

    /**
     * Sets the stability multiplier applied to the soft limit.
     * Must be called from the main search thread only. Has no effect on a fixed time for the move.
     *
     * @param scale multiplier in [0.4, 2.0]; clamped silently outside that range
     */
    public void setStabilityScale(double scale) {
        if (!fixedTime) {
            this.stabilityScale = Math.max(0.4, Math.min(2.0, scale));
        }
    }

    public double getStabilityScale() {
        return stabilityScale;
    }

    public void configureMovetime(long movetimeMs) {
        if (movetimeMs <= 0) {
            throw new IllegalArgumentException("movetime must be > 0");
        }

        long usable = Math.max(1, movetimeMs - moveOverheadMs);
        softLimitMs = usable;
        hardLimitMs = usable;
        stabilityScale = 1.0;
        fixedTime = true;
    }

    /**
     * Suspends the configured budget until {@code ponderhit}.
     */
    public void configurePonder() {
        ponderSoftLimitMs = softLimitMs;
        ponderHardLimitMs = hardLimitMs;
        softLimitMs = Long.MAX_VALUE / 2;
        hardLimitMs = Long.MAX_VALUE / 2;
        stabilityScale = 1.0;
    }

    /** Restores the original budget and charges it from receipt of {@code ponderhit}. */
    public synchronized void configurePonderHit(long receivedNanos) {
        // If the worker has yet to consume its origin, it must pick up the hit time.
        if (startNanos == 0 || originPending) {
            markRequestReceived(receivedNanos);
        }
        startNanos = receivedNanos;
        stabilityScale = 1.0;
        softLimitMs = ponderSoftLimitMs;
        hardLimitMs = ponderHardLimitMs;
    }

    /**
     * Configures time limits for a normal clock-based search.
     * Uses move-number-aware divisor: deeper into the game the divisor falls
     * toward 15, reflecting fewer remaining moves, so more time is spent per move
     * in the endgame and less in the opening (where positions are often stable).
     *
     * @param moveNumber full moves already played (0 = starting position); used to
     *                   estimate how many moves remain and size the soft limit
     *                   accordingly.
     */
    public void configureClock(int activeColor, long wtimeMs, long btimeMs, long wincMs, long bincMs) {
        configureClock(activeColor, wtimeMs, btimeMs, wincMs, bincMs, 0);
    }

    public void configureClock(int activeColor, long wtimeMs, long btimeMs, long wincMs, long bincMs, int moveNumber) {
        long remaining = Piece.isWhite(activeColor) ? wtimeMs : btimeMs;
        long increment = Piece.isWhite(activeColor) ? wincMs : bincMs;
        long overhead = moveOverheadMs;

        // Dynamic divisor: estimated moves left, clamped to [15, 40].
        // At move 1 the engine expects ~49 moves ahead → divisor=40 (cap).
        // At move 35+ the engine expects ~15 moves ahead → divisor=15.
        // This prevents the flat remaining/20 from over-allocating in the opening
        // and under-allocating in the endgame.
        int divisor = Math.max(15, Math.min(40, 50 - Math.max(0, moveNumber)));

        long soft = (remaining / divisor) + (increment * 3 / 4) - overhead;
        // Hard limit is capped at 2× soft to prevent a single deep iteration
        // from consuming an unreasonable fraction of the remaining clock time.
        long hard = Math.min(remaining / 3, soft * 2) - overhead;

        // Without an increment the last moves of a long game are paid from what is left, and each costs a few milliseconds
        // more than its limit. So 200 ms are kept for them, where the fixed floors of 50 ms acted before (#601): from
        // about 1.6 s down, at most 13 ms of the soft limit. Near 0.7 s the limits reach the shortest ones and stay there.
        if (increment == 0 && (soft < 50 || hard < soft + 50)) {
            long spendable = Math.max(1, remaining - NO_INCREMENT_RESERVE_MS);
            long reserved = spendable / divisor - overhead;
            hard = Math.min(spendable / 3, reserved * 2) - overhead;
            if (soft < 50) {
                soft = reserved;
            }
        }

        // The floor under the soft limit, and under the distance from it to the hard limit, is what the move gets back,
        // 50 ms at most: a fixed 50 ms uses up a clock without an increment. The hard limit keeps 5 ms, which gives the
        // first iteration a few milliseconds. On a loaded machine that can still be too little.
        long floor = Math.max(0, Math.min(50, increment));
        softLimitMs = Math.max(soft, Math.max(floor, 1));
        hardLimitMs = Math.max(hard, Math.max(softLimitMs + floor, 5));

        // Safety cap: never spend more than half of remaining clock on a single move.
        long safetyMax = Math.max(1L, (remaining - overhead) / 2);
        softLimitMs = Math.min(softLimitMs, safetyMax);
        hardLimitMs = Math.min(hardLimitMs, safetyMax);

        // Reset stability scale for the new position.
        stabilityScale = 1.0;
        fixedTime = false;

        LOG.debug(String.format("[TIME] move=%d divisor=%d allocated soft=%dms hard=%dms",
                moveNumber, divisor, softLimitMs, hardLimitMs));
    }

    /**
     * Records the monotonic time ({@link System#nanoTime()}) at which the request for this search arrived, so that
     * the work between the request and the search itself is charged to the budget. The next {@link #startNow()}
     * uses it as the clock origin instead of "now". It is consumed by that call: a manager that is reused for a
     * later search starts that search's clock at the later {@code startNow()}, unless this is called again.
     */
    public synchronized void markRequestReceived(long originNanos) {
        pendingOriginNanos = originNanos;
        originPending = true;
    }

    public synchronized void startNow() {
        startNanos = originPending ? pendingOriginNanos : System.nanoTime();
        reportNanos = startNanos;
        originPending = false;
    }

    /** Time searched, for info lines. Unlike {@link #elapsedMs()}, ponderhit does not restart it during a search. */
    public long searchedMs() {
        return reportNanos == 0 ? 0 : (System.nanoTime() - reportNanos) / 1_000_000L;
    }

    public boolean shouldStopSoft() {
        return (long) (softLimitMs * stabilityScale) <= elapsedMs();
    }

    public boolean shouldStopHard() {
        return hardLimitMs <= elapsedMs();
    }

    public long getSoftLimitMs() {
        return softLimitMs;
    }

    public long getHardLimitMs() {
        return hardLimitMs;
    }

    public long elapsedMs() {
        if (startNanos == 0) {
            return 0;
        }
        return (System.nanoTime() - startNanos) / 1_000_000L;
    }

}