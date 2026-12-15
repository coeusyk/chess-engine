package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Move;

/**
 * Where the time of one search went, for measuring before anything in time allocation changes (the no-game measurement of #356).
 *
 * <p>The {@link Searcher} writes these counters at the root only, between iterations and between aspiration passes,
 * never inside {@code alphaBeta}, so the hot path is untouched and nothing is allocated per node. One instance
 * lives in each Searcher and is reset at the start of every iterative deepening call.
 *
 * <p>Definitions, all for the first principal variation:
 * <ul>
 *   <li>{@code completedIterations}: depths whose iteration finished without an abort.</li>
 *   <li>{@code abortedDepth}: the depth being searched when the hard limit or a stop fired, 0 when the search ended
 *       by the soft limit, the depth limit or a node budget before starting an iteration.</li>
 *   <li>{@code abortedIterationNodes}: nodes spent on that iteration across all of its aspiration passes. It is
 *       wasted unless the aborted pass had already found a usable move.</li>
 *   <li>{@code abortedRootMovesDone} and {@code abortedRootMovesTotal}: root moves fully searched in the aborted
 *       pass, and root moves it had to search.</li>
 *   <li>{@code abortedInResearch}: the abort fell in an aspiration re-search pass, not the first pass.</li>
 *   <li>{@code aspirationFailLows}, {@code aspirationFailHighs}, {@code aspirationFullWindowFallbacks}: passes that
 *       returned at or below alpha, at or above beta, and the second failure that forces a full window search.</li>
 *   <li>{@code aspirationWastedNodes}: nodes of the passes that failed and were redone.</li>
 *   <li>{@code elapsedMsAtDepth[d]} and {@code nodesAtDepth[d]}: clock time and cumulative nodes when depth d
 *       completed, 0 for depths never completed; {@code completedAtDepth[d]} tells the two apart.</li>
 * </ul>
 */
public final class SearchTimeStats {
    static final int MAX_DEPTH_SLOTS = 128;

    public int completedIterations;
    public int abortedDepth;
    public long abortedIterationNodes;
    public int abortedRootMovesDone;
    public int abortedRootMovesTotal;
    public boolean abortedInResearch;
    /** The cut-off pass had an exact best move and the search returned it (set only by the partial root result path). */
    public boolean partialRootAdopted;
    /** The adopted partial result was a different move from the previous completed depth's. */
    public boolean partialRootChangedMove;
    /** The search ran past its base hard limit because the root was failing low (see {@link TimeManager}). */
    public boolean failLowExtended;
    /** The answer an extended search would have given by stopping at its base hard limit, null without an extension. */
    public Move failLowDeadlineMove;
    /** The search answered with another move than {@link #failLowDeadlineMove}. */
    public boolean failLowExtendedChangedMove;
    public int aspirationFailLows;
    public int aspirationFailHighs;
    public int aspirationFullWindowFallbacks;
    public long aspirationWastedNodes;
    public final long[] elapsedMsAtDepth = new long[MAX_DEPTH_SLOTS];
    public final long[] nodesAtDepth = new long[MAX_DEPTH_SLOTS];
    /**
     * Whether depth d completed in this search. The two arrays above cannot say it: a warm search can finish depth 1
     * in 0 ms with 0 cumulative nodes, which looks exactly like a depth that never ran.
     */
    public final boolean[] completedAtDepth = new boolean[MAX_DEPTH_SLOTS];
    /** Lowest and highest best-move stability scale the search applied to the soft limit (1.0 when none was set). */
    public double stabilityScaleLow = 1.0;
    public double stabilityScaleHigh = 1.0;

    void reset() {
        completedIterations = 0;
        abortedDepth = 0;
        abortedIterationNodes = 0;
        abortedRootMovesDone = 0;
        abortedRootMovesTotal = 0;
        abortedInResearch = false;
        partialRootAdopted = false;
        partialRootChangedMove = false;
        failLowExtended = false;
        failLowDeadlineMove = null;
        failLowExtendedChangedMove = false;
        aspirationFailLows = 0;
        aspirationFailHighs = 0;
        aspirationFullWindowFallbacks = 0;
        aspirationWastedNodes = 0;
        java.util.Arrays.fill(elapsedMsAtDepth, 0L);
        java.util.Arrays.fill(nodesAtDepth, 0L);
        java.util.Arrays.fill(completedAtDepth, false);
        stabilityScaleLow = 1.0;
        stabilityScaleHigh = 1.0;
    }

    void recordStabilityScale(double scale) {
        stabilityScaleLow = Math.min(stabilityScaleLow, scale);
        stabilityScaleHigh = Math.max(stabilityScaleHigh, scale);
    }

    void recordCompletedDepth(int depth, long elapsedMs, long cumulativeNodes) {
        completedIterations++;
        if (depth >= 0 && depth < MAX_DEPTH_SLOTS) {
            elapsedMsAtDepth[depth] = elapsedMs;
            nodesAtDepth[depth] = cumulativeNodes;
            completedAtDepth[depth] = true;
        }
    }

    /** {@code depth:elapsedMs:cumulativeNodes} for every completed depth, comma separated, for offline policy checks. */
    String depthTrace() {
        StringBuilder trace = new StringBuilder();
        for (int d = 0; d < MAX_DEPTH_SLOTS; d++) {
            if (completedAtDepth[d]) {
                if (trace.length() > 0) {
                    trace.append(',');
                }
                trace.append(d).append(':').append(elapsedMsAtDepth[d]).append(':').append(nodesAtDepth[d]);
            }
        }
        return trace.length() == 0 ? "-" : trace.toString();
    }

    /** One line of key=value pairs for a diagnostic log, {@code lastCompletedDepth} read from the search result. */
    public String toLine(int lastCompletedDepth, long finalElapsedMs, long softLimitMs, long hardLimitMs) {
        long lastDepthElapsed = lastCompletedDepth >= 0 && lastCompletedDepth < MAX_DEPTH_SLOTS
                ? elapsedMsAtDepth[lastCompletedDepth] : 0L;
        return "completed_depth=" + lastCompletedDepth
                + " completed_iterations=" + completedIterations
                + " aborted_depth=" + abortedDepth
                + " aborted_nodes=" + abortedIterationNodes
                + " aborted_root_moves=" + abortedRootMovesDone + "/" + abortedRootMovesTotal
                + " aborted_in_research=" + abortedInResearch
                + " partial_adopted=" + partialRootAdopted
                + " partial_changed_move=" + partialRootChangedMove
                + " fail_low_extended=" + failLowExtended
                + " fail_low_extended_changed_move=" + failLowExtendedChangedMove
                + " asp_fail_low=" + aspirationFailLows
                + " asp_fail_high=" + aspirationFailHighs
                + " asp_full_window=" + aspirationFullWindowFallbacks
                + " asp_wasted_nodes=" + aspirationWastedNodes
                + " elapsed_ms=" + finalElapsedMs
                + " last_depth_done_ms=" + lastDepthElapsed
                + " tail_ms=" + Math.max(0L, finalElapsedMs - lastDepthElapsed)
                + " soft_ms=" + softLimitMs
                + " hard_ms=" + hardLimitMs
                + " scale_low=" + stabilityScaleLow
                + " scale_high=" + stabilityScaleHigh
                + " depth_trace=" + depthTrace();
    }
}
