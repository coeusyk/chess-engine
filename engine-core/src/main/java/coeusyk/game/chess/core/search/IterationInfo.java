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
 *
 * <p>{@code lowerBound} is true only for a cut-off first line whose answer is a move that failed high in an earlier
 * pass of the same depth, was not searched to the end again, is not the last depth's move and has no other move of the
 * cut pass scoring above it. {@code scoreCp} is then not the move's score: the move is worth at least that much as far
 * as that pass saw it. A listener must not treat it as an exact score.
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
        boolean discarded,
        boolean lowerBound
) {
    /** A line with a score that is not marked as a bound. */
    public IterationInfo(int depth, int seldepth, int scoreCp, long nodes, long timeMs, int hashfull, List<Move> pv,
                         int multipv, boolean completed, boolean discarded) {
        this(depth, seldepth, scoreCp, nodes, timeMs, hashfull, pv, multipv, completed, discarded, false);
    }

    /** A line that was not discarded. */
    public IterationInfo(int depth, int seldepth, int scoreCp, long nodes, long timeMs, int hashfull, List<Move> pv,
                         int multipv, boolean completed) {
        this(depth, seldepth, scoreCp, nodes, timeMs, hashfull, pv, multipv, completed, false);
    }
}
