package coeusyk.game.chess.core.search;

/**
 * Diagnostic node accounting of one search, summed over every iteration, aspiration pass and MultiPV line of it.
 * Nothing here changes the search: the counters are plain fields that the search increments and never reads, and
 * {@code nodesVisited} and {@code quiescenceNodes} are the totals of the {@link SearchResult} they come with.
 *
 * <p>The counters run only when {@code -Dvex.nodeAccounting=true} was set before the search classes were first used
 * (see {@code Board.NODE_ACCOUNTING}). In a default run every counter except {@code nodesVisited} and
 * {@code quiescenceNodes} is zero.
 *
 * <p>What each counter counts:
 * <ul>
 *   <li>{@code nodesVisited}: alpha-beta nodes that reached move generation. Counted after the abort, draw, depth
 *       limit, horizon, table cutoff, tablebase, reverse futility, razoring and null-move exits, so it is the number
 *       of alpha-beta calls that did not leave early. The root is not an alpha-beta call and is not counted.</li>
 *   <li>{@code quiescenceNodes}: calls of the quiescence search, counted on entry.</li>
 *   <li>{@code abEntries}: every call of the alpha-beta function, whatever it returns: the calls made from the root,
 *       null-move and singularity calls, and the calls of the move loop including its re-searches.</li>
 *   <li>{@code rootMakes}: moves made at the root. {@code rootReSearches}: second calls for a root move whose zero
 *       window result landed inside the window.</li>
 *   <li>{@code abMakes}: moves made in the move loop of an alpha-beta node. {@code reSearches}: calls beyond the first
 *       one for such a move (the full depth call after a reduced one fails high, and the full window call).</li>
 *   <li>{@code singularMakes}: moves made by the singularity verification search (inside an alpha-beta node).</li>
 *   <li>{@code nullMakes}: null moves made.</li>
 *   <li>{@code qMakes}: moves made inside quiescence.</li>
 *   <li>{@code legalityMakes}: make and unmake pairs that move generation runs to verify legality (en passant and
 *       castling in the packed generator, and every king, pinned, special or in-check move of the list generator
 *       used at the root and by the fifty-move checkmate test). Static exchange evaluation and the check test make
 *       no move.</li>
 *   <li>{@code probCutMakes}: moves made by ProbCut, each of which calls quiescence once. {@code probCutSearches}:
 *       the reduced alpha-beta calls that follow when quiescence reaches the raised beta.</li>
 * </ul>
 *
 * <p>The early exits of alpha-beta are {@code drawOrBoundary} (insufficient material, fifty-move, repetition, the
 * ply bound), {@code horizonToQ} (depth zero handed to quiescence), {@code ttCuts}, {@code syzygyReturns},
 * {@code rfpCuts}, {@code razorReturns} (the razoring quiescence probe failed low), {@code nullCuts} and
 * {@code abortReturns}. Every call either exits through one of them or is counted in {@code nodesVisited}.
 *
 * <p>Three identities hold exactly and are tested: {@link #entryResidual()}, {@link #callResidual()} and
 * {@link #quiescenceResidual()} are all zero.
 */
public record NodeAccounting(
        long nodesVisited,
        long quiescenceNodes,
        long abEntries,
        long rootMakes,
        long rootReSearches,
        long abMakes,
        long reSearches,
        long singularMakes,
        long nullMakes,
        long qMakes,
        long horizonToQ,
        long razorQCalls,
        long razorReturns,
        long rfpCuts,
        long ttCuts,
        long nullCuts,
        long syzygyReturns,
        long drawOrBoundary,
        long abortReturns,
        long legalityMakes,
        long probCutMakes,
        long probCutSearches
) {
    public static final NodeAccounting ZERO =
            new NodeAccounting(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);

    /** Field-wise sum, for totals over a set of searches. */
    public NodeAccounting plus(NodeAccounting o) {
        return new NodeAccounting(nodesVisited + o.nodesVisited, quiescenceNodes + o.quiescenceNodes,
                abEntries + o.abEntries, rootMakes + o.rootMakes, rootReSearches + o.rootReSearches,
                abMakes + o.abMakes, reSearches + o.reSearches, singularMakes + o.singularMakes,
                nullMakes + o.nullMakes, qMakes + o.qMakes, horizonToQ + o.horizonToQ,
                razorQCalls + o.razorQCalls, razorReturns + o.razorReturns, rfpCuts + o.rfpCuts,
                ttCuts + o.ttCuts, nullCuts + o.nullCuts, syzygyReturns + o.syzygyReturns,
                drawOrBoundary + o.drawOrBoundary, abortReturns + o.abortReturns,
                legalityMakes + o.legalityMakes, probCutMakes + o.probCutMakes,
                probCutSearches + o.probCutSearches);
    }

    /** Sum of the early exits of alpha-beta. */
    public long earlyExits() {
        return drawOrBoundary + horizonToQ + ttCuts + syzygyReturns + rfpCuts + razorReturns + nullCuts + abortReturns;
    }

    /** Zero when every alpha-beta call is accounted for: it either exited early or was counted in nodesVisited. */
    public long entryResidual() {
        return abEntries - nodesVisited - earlyExits();
    }

    /**
     * Zero when every alpha-beta call has a known origin: one call per root move plus its root re-searches, one per
     * move of a move loop plus its re-searches, one per null move, one per singularity move and one per reduced
     * ProbCut search. A missing make counter or re-search counter shows up here.
     */
    public long callResidual() {
        return abEntries - (rootMakes + rootReSearches + abMakes + reSearches + singularMakes + nullMakes
                + probCutSearches);
    }

    /**
     * Zero when every quiescence call came from a quiescence make, a horizon hand-off, a razoring probe or a ProbCut
     * make.
     */
    public long quiescenceResidual() {
        return quiescenceNodes - qMakes - horizonToQ - razorQCalls - probCutMakes;
    }

    /** Moves made inside alpha-beta nodes: move loop, singularity search and ProbCut, null moves excluded. */
    public long searchEdges() {
        return abMakes + singularMakes + probCutMakes;
    }

    /** Every make a search does for search purposes: root, alpha-beta edges, null moves and quiescence. */
    public long allSearchMakes() {
        return rootMakes + searchEdges() + nullMakes + qMakes;
    }
}
