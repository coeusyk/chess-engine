package coeusyk.game.chess.core.search;

import java.util.concurrent.atomic.AtomicLong;

/**
 * Search-node budget used to bound total search work ({@code go nodes <N>}).
 *
 * <p>Counts both {@code alphaBeta} and {@code quiescence} node entries toward {@link #limit()}.
 * Single-threaded searches use plain primitive increments; Lazy SMP searches use an atomic
 * shared counter so aggregate work across main and helper threads respects the same cap.
 *
 * <p>No instance is allocated unless a node limit is requested, keeping classical and NNUE
 * unbounded hot paths free of allocation or atomic overhead.
 */
public final class SearchNodeBudget {

    private final long limit;
    private final AtomicLong sharedUsed;
    private long localUsed;
    private volatile boolean exhausted;

    private SearchNodeBudget(long limit, AtomicLong sharedUsed) {
        if (limit < 1L) {
            throw new IllegalArgumentException("node limit must be >= 1");
        }
        this.limit = limit;
        this.sharedUsed = sharedUsed;
    }

    /** Single-threaded node budget using a non-atomic local counter. */
    public static SearchNodeBudget unshared(long limit) {
        return new SearchNodeBudget(limit, null);
    }

    /** Thread-safe node budget shared across main and Lazy SMP helper threads. */
    public static SearchNodeBudget shared(long limit) {
        return new SearchNodeBudget(limit, new AtomicLong(0L));
    }

    /**
     * Attempts to claim one node from the budget.
     *
     * @return {@code true} if the claimed node is within {@link #limit()}; {@code false} once the
     * budget is exhausted (subsequent calls remain exhausted).
     */
    public boolean tryConsume() {
        if (exhausted) {
            return false;
        }
        long used = sharedUsed != null ? sharedUsed.incrementAndGet() : ++localUsed;
        if (used > limit) {
            exhausted = true;
            return false;
        }
        if (used == limit) {
            exhausted = true;
        }
        return true;
    }

    /** Returns {@code true} once at least {@link #limit()} nodes have been claimed. */
    public boolean isExhausted() {
        return exhausted;
    }

    /** Maximum number of nodes permitted before {@link #tryConsume()} rejects work. */
    public long limit() {
        return limit;
    }

    /** Number of node-entry claims processed (clamped to {@link #limit()}). */
    public long nodesConsumed() {
        long raw = sharedUsed != null ? sharedUsed.get() : localUsed;
        return Math.min(raw, limit);
    }
}
