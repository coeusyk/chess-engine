package coeusyk.game.chess.core.search;

/**
 * Diagnostic node accounting of one search, summed over every iteration, aspiration pass and MultiPV line of it.
 * Nothing here changes the search: the counters are plain fields that the search increments and never reads, and
 * {@code nodesVisited} and {@code quiescenceNodes} are the totals of the {@link SearchResult} they come with.
 *
 * <p>What each counter counts:
 * <ul>
 *   <li>{@code nodesVisited}: alpha-beta nodes that reached move generation. Counted after the abort, draw, depth
 *       limit, horizon, table cutoff, tablebase, reverse futility, razoring and null-move exits, so it is the number
 *       of alpha-beta calls that did not leave early. The root is not an alpha-beta call and is not counted.</li>
 *   <li>{@code quiescenceNodes}: calls of the quiescence search, counted on entry.</li>
 *   <li>{@code abEntries}: every call of the alpha-beta function, including null-move, singularity, late move
 *       reduction and principal variation re-search calls, whatever it returns. Root calls included.</li>
 *   <li>{@code rootMakes}: moves made at the root.</li>
 *   <li>{@code abMakes}: moves made in the move loop of an alpha-beta node.</li>
 *   <li>{@code singularMakes}: moves made by the singularity verification search (inside an alpha-beta node).</li>
 *   <li>{@code nullMakes}: null moves made.</li>
 *   <li>{@code qMakes}: moves made inside quiescence.</li>
 *   <li>{@code legalityMakes}: make and unmake pairs that move generation runs to verify legality (en passant and
 *       castling in the packed generator, and every king, pinned, special or in-check move of the list generator
 *       used at the root and by the fifty-move checkmate test). Static exchange evaluation and the check test make
 *       no move.</li>
 * </ul>
 *
 * <p>The early exits of alpha-beta are {@code drawOrBoundary} (insufficient material, fifty-move, repetition, the
 * ply bound), {@code horizonToQ} (depth zero handed to quiescence), {@code ttCuts}, {@code syzygyReturns},
 * {@code rfpCuts}, {@code razorReturns} (the razoring quiescence probe failed low), {@code nullCuts} and
 * {@code abortReturns}. Every call either exits through one of them or is counted in {@code nodesVisited}.
 */
public record NodeAccounting(
        long nodesVisited,
        long quiescenceNodes,
        long abEntries,
        long rootMakes,
        long abMakes,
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
        long legalityMakes
) {
    public static final NodeAccounting ZERO = new NodeAccounting(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);

    /** Field-wise sum, for totals over a set of searches. */
    public NodeAccounting plus(NodeAccounting o) {
        return new NodeAccounting(nodesVisited + o.nodesVisited, quiescenceNodes + o.quiescenceNodes,
                abEntries + o.abEntries, rootMakes + o.rootMakes, abMakes + o.abMakes,
                singularMakes + o.singularMakes, nullMakes + o.nullMakes, qMakes + o.qMakes,
                horizonToQ + o.horizonToQ, razorQCalls + o.razorQCalls, razorReturns + o.razorReturns,
                rfpCuts + o.rfpCuts, ttCuts + o.ttCuts, nullCuts + o.nullCuts, syzygyReturns + o.syzygyReturns,
                drawOrBoundary + o.drawOrBoundary, abortReturns + o.abortReturns,
                legalityMakes + o.legalityMakes);
    }

    /** Sum of the early exits of alpha-beta. */
    public long earlyExits() {
        return drawOrBoundary + horizonToQ + ttCuts + syzygyReturns + rfpCuts + razorReturns + nullCuts + abortReturns;
    }

    /** Zero when every alpha-beta call is accounted for: it either exited early or was counted in nodesVisited. */
    public long entryResidual() {
        return abEntries - nodesVisited - earlyExits();
    }

    /** Zero when every quiescence call came from a quiescence make, a horizon hand-off or a razoring probe. */
    public long quiescenceResidual() {
        return quiescenceNodes - qMakes - horizonToQ - razorQCalls;
    }

    /** Moves made inside alpha-beta nodes: move loop plus singularity search, null moves excluded. */
    public long searchEdges() {
        return abMakes + singularMakes;
    }

    /** Every make a search does for search purposes: root, alpha-beta edges, null moves and quiescence. */
    public long allSearchMakes() {
        return rootMakes + searchEdges() + nullMakes + qMakes;
    }
}
