package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The node accounting counters of {@link NodeAccounting}: exact values on searches small enough to count by hand, the
 * two accounting identities on real searches, and the reset between searches. That the counters leave the search
 * itself alone is pinned by {@code NodeCountRegressionTest} (nodes, best move and score of five positions) and by the
 * 31 position bench total.
 */
class NodeAccountingTest {

    private static final String START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    private static final String KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";
    private static final String KINGS_ONLY = "7k/8/8/8/8/8/8/K7 w - - 0 1";

    private static NodeAccounting search(Searcher searcher, String fen, int depth) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        SearchResult result = searcher.searchDepth(board, depth);
        return searcher.nodeAccounting(result);
    }

    private static NodeAccounting search(String fen, int depth) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        return search(searcher, fen, depth);
    }

    /**
     * Two bare kings: the king on a1 has three moves (a2, b1, b2), and each child is an insufficient material draw that
     * alpha-beta returns before it does anything else. At depth 1 that is 3 root makes and 3 entries, all draws. At
     * depth 2 the same three moves are made again by the second iteration and nothing is searched below them.
     */
    @Test
    void bareKingsCountOneEntryPerRootMoveAndNothingElse() {
        NodeAccounting depth1 = search(KINGS_ONLY, 1);
        assertEquals(3, depth1.rootMakes());
        assertEquals(3, depth1.abEntries());
        assertEquals(3, depth1.drawOrBoundary());
        assertEquals(0, depth1.nodesVisited());
        assertEquals(0, depth1.quiescenceNodes());
        assertEquals(0, depth1.qMakes());
        assertEquals(0, depth1.abMakes() + depth1.singularMakes() + depth1.nullMakes());
        assertEquals(3, depth1.legalityMakes(), "the root list generator makes each king move to test it");
        assertEquals(0, depth1.entryResidual());

        NodeAccounting depth2 = search(KINGS_ONLY, 2);
        assertEquals(6, depth2.rootMakes());
        assertEquals(6, depth2.abEntries());
        assertEquals(6, depth2.drawOrBoundary());
        assertEquals(0, depth2.nodesVisited());
        assertEquals(6, depth2.legalityMakes(), "one root generation per iteration");
    }

    /**
     * Start position, depth 1: 20 root moves, each child called at depth 0 and handed straight to quiescence, where
     * the side to move has no capture. So no alpha-beta node is counted at all, every entry is a horizon hand-off, and
     * every entry is one quiescence call. The root can re-search a move that beats the first, so the entry count is
     * at least 20 but the make count is exactly 20. Depth 2 repeats the 20 root makes.
     */
    @Test
    void startPositionDepthOneCountsNoNodesAndOneQuiescenceCallPerEntry() {
        NodeAccounting depth1 = search(START, 1);
        assertEquals(20, depth1.rootMakes());
        assertEquals(0, depth1.nodesVisited());
        assertTrue(depth1.abEntries() >= 20);
        assertEquals(depth1.abEntries(), depth1.horizonToQ());
        assertEquals(depth1.abEntries(), depth1.quiescenceNodes());
        assertEquals(0, depth1.qMakes());
        assertEquals(0, depth1.abMakes() + depth1.singularMakes() + depth1.nullMakes());
        assertEquals(0, depth1.legalityMakes(), "no castling, en passant, king move or pin in the start position");
        assertEquals(0, depth1.entryResidual());
        assertEquals(0, depth1.quiescenceResidual());

        NodeAccounting depth2 = search(START, 2);
        assertEquals(40, depth2.rootMakes());
        assertTrue(depth2.nodesVisited() > 0);
    }

    /** The root list generator verifies the king moves and castling of Kiwipete by making them. */
    @Test
    void rootLegalityMovesAreCountedAsAuxiliaryWork() {
        NodeAccounting depth1 = search(KIWIPETE, 1);
        assertTrue(depth1.legalityMakes() >= 4, "two king steps and two castling moves at least");
        assertEquals(0, depth1.entryResidual());
        assertEquals(0, depth1.quiescenceResidual());
    }

    /**
     * White Ka1 against a black pawn on a2 (the pawn attacks b1, not a1, so white is not in check). A quiescence call
     * from here makes one capture, Kxa2, and the child finds nothing to capture, so there are 2 calls and 1 make.
     */
    @Test
    void quiescenceCountsOneCaptureByHand() throws Exception {
        Searcher searcher = new Searcher();
        Board board = new Board("k7/8/8/8/8/8/p7/K7 w - - 0 1");
        board.setSearchMode(true);
        searcher.quiescenceForTesting(board, -1000, 1000, 0);

        var calls = Searcher.class.getDeclaredField("quiescenceNodes");
        calls.setAccessible(true);
        assertEquals(2L, calls.getLong(searcher));
        SearchResult empty = new SearchResult(null, 0, 0, List.of(), 0, 0, 0, 0.0, 0, 0, 0, 0.0, false,
                0, 0, 0, 0, 0, 0, 0, 0, false);
        assertEquals(1L, searcher.nodeAccounting(empty).qMakes());
    }

    /**
     * Whatever the search does, every alpha-beta call either leaves through one of the counted early exits or is a
     * counted node, and every quiescence call comes from a quiescence make, a horizon hand-off or a razoring probe.
     * Both residuals must be zero, which is how a counter that was left out of a return path shows up. The call
     * residual pins the make counters: every alpha-beta call is a root move, a root re-search, a move loop move, a
     * re-search of one, a null move or a singularity move, so removing any one increment leaves a gap. The totals
     * must show that each of those kinds occurred, or the identity would not cover it.
     */
    @Test
    void everyCallIsAccountedForOnRealSearches() {
        NodeAccounting total = NodeAccounting.ZERO;
        String[] fens = {
            START,
            KIWIPETE,
            "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39",
            "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
        };
        for (String fen : fens) {
            NodeAccounting a = search(fen, 8);
            assertEquals(0, a.entryResidual(), "alpha-beta entries, " + fen);
            assertEquals(0, a.quiescenceResidual(), "quiescence entries, " + fen);
            assertEquals(0, a.abortReturns(), "a fixed depth search is never aborted, " + fen);
            assertTrue(a.nodesVisited() > 0 && a.quiescenceNodes() > 0 && a.rootMakes() > 0, fen);
            assertEquals(0, a.callResidual(), "alpha-beta call origins, " + fen);
            assertTrue(a.rfpCuts() > 0 || a.razorReturns() > 0 || a.ttCuts() > 0 || a.nullCuts() > 0,
                    "an early exit that is counted must occur at depth 8, " + fen);
            total = total.plus(a);
        }
        assertTrue(total.abMakes() > 0 && total.nullMakes() > 0 && total.qMakes() > 0, "makes of each kind");
        assertTrue(total.reSearches() > 0 && total.rootReSearches() > 0, "re-searches of each kind");
    }

    /**
     * The singularity search needs a node at depth 8 or more with a usable table move, which a depth 8 search from
     * the root does not reach. At depth 11 it runs, and its makes then have to close the call identity as well.
     */
    @Test
    void singularityMakesArePinnedByTheCallIdentity() {
        NodeAccounting a = search(KIWIPETE, 11);
        assertTrue(a.singularMakes() > 0, "singularity makes must occur here or the identity does not pin them");
        assertEquals(0, a.callResidual());
        assertEquals(0, a.entryResidual());
        assertEquals(0, a.quiescenceResidual());
    }

    @Test
    void countersStartFromZeroForEachSearch() {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        NodeAccounting first = search(searcher, START, 4);
        assertTrue(first.nodesVisited() > 0);
        NodeAccounting second = search(searcher, KINGS_ONLY, 1);
        assertEquals(3, second.rootMakes());
        assertEquals(3, second.abEntries());
        assertEquals(0, second.nodesVisited());
        assertEquals(3, second.legalityMakes());
    }

    @Test
    void identicalSearchesGiveIdenticalAccounting() {
        assertEquals(search(KIWIPETE, 6), search(KIWIPETE, 6));
    }
}
