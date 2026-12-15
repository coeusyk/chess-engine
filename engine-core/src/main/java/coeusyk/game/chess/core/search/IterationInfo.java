package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Move;

import java.util.List;

/**
 * {@code completed} is true only when this pvIndex's root iteration finished without
 * {@code shouldStopHard} firing mid-search (i.e. {@code !RootResult.aborted}). {@link IterationListener#onIteration}
 * fires before {@code Searcher}'s own abort check, so a listener must read this field rather
 * than assume every callback represents a finished iteration.
 *
 * <p>{@code discarded} is true only for a cut-off first line whose move and score the search threw away: it answers
 * with the last completed iteration instead. Such a score is often only an upper bound (a fail low), so a listener
 * that shows the engine's answer must not show this line. A cut-off first line that is the answer (an exact partial
 * root result, or the only thing the search found) is not discarded. Lines after the first never decide the answer and
 * are searched with the full window, so they are never marked.
 */
public record IterationInfo(
        int depth,
        int seldepth,
        int scoreCp,
        long nodes,
        long timeMs,
        int hashfull,
        List<Move> pv,
        int multipv,
        boolean completed,
        boolean discarded
) {
    /** A line that was not discarded. */
    public IterationInfo(int depth, int seldepth, int scoreCp, long nodes, long timeMs, int hashfull, List<Move> pv,
                         int multipv, boolean completed) {
        this(depth, seldepth, scoreCp, nodes, timeMs, hashfull, pv, multipv, completed, false);
    }
}
