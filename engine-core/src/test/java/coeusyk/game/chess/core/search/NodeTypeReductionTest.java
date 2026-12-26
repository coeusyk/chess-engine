package coeusyk.game.chess.core.search;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

/**
 * The expected node type of every child search, and internal iterative reduction, which applies to PV nodes and expected
 * cut nodes only.
 */
class NodeTypeReductionTest {

    /** A middlegame with null moves, late move reductions, re-searches and singular verification within depth 12. */
    private static final String POSITION = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";
    private static final int DEPTH = 12;

    /** The kinds of child search, each of which has to occur for the test to say anything about it. */
    private enum Kind {
        ROOT_FIRST, ROOT_ZERO_WINDOW, NULL_MOVE, FIRST_OF_CUT_NODE, FIRST_OF_ALL_NODE, PROBE_AT_CUT_NODE,
        RESEARCH_AFTER_PROBE_AT_CUT_NODE, FULL_WINDOW_RESEARCH, VERIFICATION_REPLY, DEEP_VERIFICATION_REPLY
    }

    private static final class Node {
        final long hash;
        final int depth;
        final boolean pv;
        final boolean cut;
        final boolean verificationReply;
        boolean reduced;
        int children;
        /** The last child that was not a null move and not a verification reply. */
        Node lastChild;

        Node(long hash, int depth, boolean pv, boolean cut, boolean verificationReply) {
            this.hash = hash;
            this.depth = depth;
            this.pv = pv;
            this.cut = cut;
            this.verificationReply = verificationReply;
        }
    }

    /** Rebuilds the tree from the nodes as the search enters them and checks each against its parent. */
    private static final class Checker implements Searcher.NodeTypeListener {
        final Node[] path = new Node[Searcher.MAX_PLY + 2];
        final Set<Kind> seen = EnumSet.noneOf(Kind.class);
        final List<String> wrong = new ArrayList<>();
        int reducedPv;
        int reducedCut;

        @Override
        public void entered(int ply, long hash, int depth, int alpha, int beta, boolean expectedCutNode,
                            boolean afterNullMove, boolean verificationReply) {
            boolean pv = beta - alpha > 1;
            Node node = new Node(hash, depth, pv, expectedCutNode, verificationReply);
            path[ply] = node;
            // The root is a PV node and is not searched by alphaBeta.
            Node parent = ply == 1 ? null : path[ply - 1];
            boolean parentCut = parent != null && parent.cut;

            boolean expected;
            if (pv) {
                expected = false;
                if (ply == 1) {
                    seen.add(Kind.ROOT_FIRST);
                } else if (parent.lastChild != null && parent.lastChild.hash == hash) {
                    seen.add(Kind.FULL_WINDOW_RESEARCH);
                }
            } else if (afterNullMove) {
                expected = false;
                seen.add(Kind.NULL_MOVE);
            } else if (verificationReply) {
                expected = !parentCut;
                seen.add(Kind.VERIFICATION_REPLY);
                if (depth >= 4) {
                    seen.add(Kind.DEEP_VERIFICATION_REPLY);
                }
            } else if (ply == 1) {
                expected = true;
                seen.add(Kind.ROOT_ZERO_WINDOW);
            } else {
                // A move searched with less than one ply below what its parent searches is a late move reduction probe.
                boolean probe = depth < parent.depth - (parent.reduced ? 1 : 0) - 1;
                expected = probe || !parentCut;
                boolean again = parent.lastChild != null && parent.lastChild.hash == hash;
                if (probe && parentCut) {
                    seen.add(Kind.PROBE_AT_CUT_NODE);
                } else if (again && parentCut && parent.lastChild.depth < depth) {
                    seen.add(Kind.RESEARCH_AFTER_PROBE_AT_CUT_NODE);
                } else if (parent.children == 0 && !parent.pv) {
                    seen.add(parentCut ? Kind.FIRST_OF_CUT_NODE : Kind.FIRST_OF_ALL_NODE);
                }
            }
            if (expectedCutNode != expected) {
                wrong.add("ply " + ply + " depth " + depth + " pv " + pv + " null " + afterNullMove + " verification "
                        + verificationReply + " parent cut " + parentCut + " got cut " + expectedCutNode);
            }
            if (parent != null && !afterNullMove && !verificationReply) {
                parent.children++;
                parent.lastChild = node;
            }
        }

        @Override
        public void reduced(int ply) {
            Node node = path[ply];
            node.reduced = true;
            if (node.pv) {
                reducedPv++;
            } else if (node.cut) {
                reducedCut++;
            } else {
                wrong.add("reduced an expected all node at ply " + ply + " depth " + node.depth);
            }
            if (node.verificationReply) {
                wrong.add("reduced a verification reply at ply " + ply + " depth " + node.depth);
            }
        }
    }

    private static Checker search(SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        Checker checker = new Checker();
        searcher.setNodeTypeListenerForTesting(checker);
        Board board = new Board(POSITION);
        board.setSearchMode(true);
        searcher.searchDepth(board, DEPTH);
        return checker;
    }

    @Test
    void everyKindOfChildSearchGetsItsNodeTypeAndNoAllNodeIsReduced() {
        Checker checker = search(SearchSwitches.production());
        assertEquals(List.of(), checker.wrong.subList(0, Math.min(5, checker.wrong.size())));
        assertEquals(EnumSet.allOf(Kind.class), checker.seen);
        assertTrue(checker.reducedPv > 0, "no PV node was reduced");
        assertTrue(checker.reducedCut > 0, "no expected cut node was reduced");
    }

    @Test
    void switchedOffNoNodeIsReduced() {
        Checker checker = search(SearchSwitches.withOff(SearchSwitches.Feature.IIR));
        assertEquals(0, checker.reducedPv + checker.reducedCut);
    }

    @Test
    void theGateAsksForAPvOrCutNodeWithoutATableMove() {
        Searcher s = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
        assertTrue(s.canReduceWithoutTableMove(4, Move.NONE, true, false, false, 0));
        assertFalse(s.canReduceWithoutTableMove(8, Move.NONE, false, false, false, 0), "an expected all node");
        assertFalse(s.canReduceWithoutTableMove(3, Move.NONE, true, false, false, 0), "below the minimum depth");
        assertFalse(s.canReduceWithoutTableMove(8, 1, true, false, false, 0), "a table move orders the node");
        assertFalse(s.canReduceWithoutTableMove(8, Move.NONE, true, true, false, 0), "in check");
        assertFalse(s.canReduceWithoutTableMove(8, Move.NONE, true, false, true, 0), "a verification reply");
        assertTrue(s.canReduceWithoutTableMove(4, Move.NONE, true, false, false, 79));
        assertFalse(s.canReduceWithoutTableMove(4, Move.NONE, true, false, false, 80), "a depth 4 result is never stored");
        assertFalse(s.canReduceWithoutTableMove(14, Move.NONE, true, false, false, 70), "nor a depth 14 result at 70");
    }

    /** The depth that the table records for the child of the root after {@code from}{@code to}, or -1. */
    private static int storedChildDepth(SearchSwitches switches, String fen, int from, int to) {
        TranspositionTable table = new TranspositionTable(4);
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setSharedTranspositionTable(table);
        Board board = new Board(fen);
        Move move = new MovesGenerator(board).getActiveMoves(board.getActiveColor())
                .stream().filter(m -> m.startSquare == from && m.targetSquare == to).findFirst().orElseThrow();
        searcher.setSearchMoves(List.of(move));
        searcher.iterativeDeepening(board, 5, 5, () -> false, () -> false, null);
        board.makeMove(move);
        long data = table.probeData(board.getZobristHash());
        return data == TranspositionTable.MISS ? -1 : TranspositionTable.depthOf(data);
    }

    @Test
    void aPvNodeWithoutATableMoveIsSearchedAndStoredOnePlyShallower() {
        String start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
        // One iteration at depth 5 with one root move asks its child, a PV node, for depth 4.
        assertEquals(3, storedChildDepth(SearchSwitches.production(), start, 52, 36));
        assertEquals(4, storedChildDepth(SearchSwitches.withOff(SearchSwitches.Feature.IIR), start, 52, 36));
    }

    @Test
    void theCheckExtensionComesFirstAndANodeInCheckIsNotReduced() {
        // Bb5 gives check, so the child is extended to depth 5 and keeps it.
        assertEquals(5, storedChildDepth(SearchSwitches.production(),
                "rnbqkbnr/ppp1pppp/3p4/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2", 61, 25));
    }
}
