package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Piece;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class TimeManager {
    private static final Logger LOG = LoggerFactory.getLogger(TimeManager.class);
    private long moveOverheadMs = 30;
    private volatile long softLimitMs = 1;
    private volatile long hardLimitMs = 1;
    private volatile long startNanos;
    private boolean originPending;
    private long pendingOriginNanos;
    private long ponderSoftLimitMs;
    private long ponderHardLimitMs;
    private long ponderFailLowHardLimitMs;

    /**
     * The hard limit while the root is failing low: fixed when the clock is configured, never above its safety cap.
     * Equal to {@link #hardLimitMs} when there is nothing to extend (movetime, a low clock).
     */
    private volatile long failLowHardLimitMs = 1;
    /** Set by the search thread after a root move, see {@link #setRootFailingLow}. */
    private volatile boolean rootFailingLow;
    private volatile boolean failLowExtensionUsed;

    /**
     * Multiplier applied to softLimitMs inside shouldStopSoft().
     * Values below 1.0 allow early termination on stable positions;
     * values above 1.0 extend time when the best move changes.
     * Updated by the search thread and reset by the command thread on ponderhit.
     */
    private volatile double stabilityScale = 1.0;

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
     * Must be called from the main search thread only.
     *
     * @param scale multiplier in [0.4, 2.0]; clamped silently outside that range
     */
    public void setStabilityScale(double scale) {
        this.stabilityScale = Math.max(0.4, Math.min(2.0, scale));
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
        failLowHardLimitMs = usable;
        stabilityScale = 1.0;
        resetFailLow();
    }

    /**
     * Tells the manager whether the iteration being searched has lost ground against the last completed one without an
     * exact better answer so far. While it has, {@link #shouldStopHard()} uses the extended limit. This is a state and
     * not a grant: the limit is always one of two values fixed by {@link #configureClock}, so repeated fail lows cannot
     * add up, and a search that resolves the fail low after the base limit stops at its next clock read.
     */
    void setRootFailingLow(boolean failingLow) {
        rootFailingLow = failingLow;
    }

    /** Whether this search ran past its base hard limit because the root was failing low. */
    boolean failLowExtensionUsed() {
        return failLowExtensionUsed;
    }

    /** Called at the start of a search and whenever the limits are set. */
    void resetFailLow() {
        rootFailingLow = false;
        failLowExtensionUsed = false;
    }

    /**
     * Suspends the configured budget until {@code ponderhit}.
     */
    public void configurePonder() {
        ponderSoftLimitMs = softLimitMs;
        ponderHardLimitMs = hardLimitMs;
        ponderFailLowHardLimitMs = failLowHardLimitMs;
        softLimitMs = Long.MAX_VALUE / 2;
        hardLimitMs = Long.MAX_VALUE / 2;
        failLowHardLimitMs = Long.MAX_VALUE / 2;
        stabilityScale = 1.0;
        resetFailLow();
    }

    /** Restores the original budget and charges it from receipt of {@code ponderhit}. */
    public synchronized void configurePonderHit(long receivedNanos) {
        // If the worker has yet to consume its origin, it must pick up the hit time.
        if (startNanos == 0 || originPending) {
            markRequestReceived(receivedNanos);
        }
        startNanos = receivedNanos;
        stabilityScale = 1.0;
        resetFailLow();
        softLimitMs = ponderSoftLimitMs;
        // The base limit last: once it applies, the extended one must no longer be the ponder value.
        failLowHardLimitMs = ponderFailLowHardLimitMs;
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

        softLimitMs = Math.max(soft, 50);
        hardLimitMs = Math.max(hard, softLimitMs + 50);

        // Safety cap: never spend more than half of remaining clock on a single move.
        long safetyMax = Math.max(1L, (remaining - overhead) / 2);
        softLimitMs = Math.min(softLimitMs, safetyMax);
        hardLimitMs = Math.min(hardLimitMs, safetyMax);

        // Half as much again while the root is failing low, under the same safety cap. When a floor above set the base
        // limit, the clock is too low to spend more on one move and there is no extension.
        failLowHardLimitMs = hardLimitMs > hard ? hardLimitMs : Math.min(hard * 3 / 2, safetyMax);

        // Reset the per-search state for the new position.
        stabilityScale = 1.0;
        resetFailLow();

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
        originPending = false;
    }

    public boolean shouldStopSoft() {
        return (long) (softLimitMs * stabilityScale) <= elapsedMs();
    }

    public boolean shouldStopHard() {
        long elapsed = elapsedMs();
        if (elapsed < hardLimitMs) {
            return false;
        }
        if (!rootFailingLow || failLowHardLimitMs <= elapsed) {
            return true;
        }
        failLowExtensionUsed = true;
        return false;
    }

    public long getSoftLimitMs() {
        return softLimitMs;
    }

    public long getHardLimitMs() {
        return hardLimitMs;
    }

    public long getFailLowHardLimitMs() {
        return failLowHardLimitMs;
    }

    public long elapsedMs() {
        if (startNanos == 0) {
            return 0;
        }
        return (System.nanoTime() - startNanos) / 1_000_000L;
    }

}