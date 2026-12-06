package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Late move pruning contracts. The gate is exercised guard by guard (quiet move counts per depth and the node kinds
 * that are never pruned), and whole searches show that mates and pawn endings are untouched while an ordinary
 * middlegame search visits fewer nodes.
 */
class LateMovePruningTest {

    private static final int MATE_SCORE = 100_000;
    private static final int SEARCHED_SCORE = 0;
    private static final int LATE = 50;
    // Late counts for depth 1, 2, 3 when the node is not improving: 2, 3, 5. When improving: 5, 7, 11.
    private static final int[] NOT_IMPROVING = {2, 3, 5};
    private static final int[] IMPROVING = {5, 7, 11};
    private static final String MIDDLEGAME = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7";
    private static final String PAWN_ENDING = "8/5pk1/8/8/8/8/5PK1/8 w - - 0 1";

    /** The gate for a plain quiet move at a non-PV node of a middlegame, with every guard open. */
    private static boolean gate(Searcher s, int depth, int quietsSeen, boolean improving) {
        return s.canPruneLateQuiet(depth, quietsSeen, improving, false, false, false, false, false, -1, 0, SEARCHED_SCORE, true);
    }

    @Test
    void theLimitIsTheCountForTheDepthAndTheImprovingFlag() {
        Searcher searcher = new Searcher();
        for (int depth = 1; depth <= 3; depth++) {
            int notImproving = NOT_IMPROVING[depth - 1];
            int improving = IMPROVING[depth - 1];
            assertFalse(gate(searcher, depth, notImproving, false), "depth " + depth + " at the limit");
            assertTrue(gate(searcher, depth, notImproving + 1, false), "depth " + depth + " past the limit");
            assertFalse(gate(searcher, depth, improving, true), "depth " + depth + " improving at the limit");
            assertTrue(gate(searcher, depth, improving + 1, true), "depth " + depth + " improving past the limit");
        }
    }

    @Test
    void nothingIsPrunedOutsideDepthOneToThree() {
        Searcher searcher = new Searcher();
        assertFalse(gate(searcher, 0, LATE, false));
        assertFalse(gate(searcher, 4, LATE, false));
        assertFalse(gate(searcher, 10, LATE, true));
    }

    @Test
    void gateRefusesEachExcludedMoveAndNodeKind() {
        Searcher s = new Searcher();
        assertTrue(gate(s, 2, LATE, false), "the open gate says yes");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, true, false, false, false, false, -1, 0, SEARCHED_SCORE, true), "PV node");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, true, false, false, false, -1, 0, SEARCHED_SCORE, true), "in check");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, true, false, false, -1, 0, SEARCHED_SCORE, true), "gives check");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, true, false, -1, 0, SEARCHED_SCORE, true), "killer");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, false, true, -1, 0, SEARCHED_SCORE, true), "TT move");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, false, false, -1, 0, SEARCHED_SCORE, false),
                "side to move has only pawns");
    }

    @Test
    void gateRefusesAMateRangeWindowAndANodeWithoutASearchedMove() {
        Searcher s = new Searcher();
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, false, false, MATE_SCORE - 50, MATE_SCORE - 49,
                SEARCHED_SCORE, true), "mate-range window");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, false, false, -MATE_SCORE + 50, 0,
                SEARCHED_SCORE, true), "mate-range alpha");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, false, false, -1, 0, -1_000_000, true),
                "nothing searched yet (best score still at its initial value)");
        assertFalse(s.canPruneLateQuiet(2, LATE, false, false, false, false, false, false, -1, 0, -MATE_SCORE + 20, true),
                "every searched move so far was mated");
    }

    @Test
    void disablingTheFeatureNeverPrunes() {
        Searcher searcher = new Searcher();
        searcher.setLateMovePruningEnabledForTesting(false);
        assertFalse(gate(searcher, 2, LATE, false));
    }

    @Test
    void mateInOneIsFoundWithAndWithoutThePruning() {
        for (String fen : new String[] {
                "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1",
                "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K2R w KQkq - 4 4"}) {
            SearchResult on = search(fen, 6, true);
            SearchResult off = search(fen, 6, false);

            assertNotNull(on.bestMove());
            assertEquals(off.bestMove().startSquare, on.bestMove().startSquare, fen);
            assertEquals(off.bestMove().targetSquare, on.bestMove().targetSquare, fen);
            assertEquals(off.scoreCp(), on.scoreCp(), fen);
            assertTrue(on.scoreCp() >= MATE_SCORE - 10, "mate score kept: " + on.scoreCp());
        }
    }

    @Test
    void aPawnEndingSearchesIdenticallyWithAndWithoutThePruning() {
        Searcher withPruning = new Searcher();
        SearchResult on = withPruning.searchDepth(new Board(PAWN_ENDING), 9);
        SearchResult off = search(PAWN_ENDING, 9, false);

        assertEquals(off.nodesVisited(), on.nodesVisited(), "no side has non-pawn material, so nothing may be skipped");
        assertEquals(0, withPruning.lateMovePruningSkipsForTesting());
        assertEquals(off.scoreCp(), on.scoreCp());
    }

    @Test
    void aMiddlegameVisitsFewerNodesAndSkipsQuietMovesWithThePruning() {
        Searcher withPruning = new Searcher();
        SearchResult on = withPruning.searchDepth(new Board(MIDDLEGAME), 8);
        SearchResult off = search(MIDDLEGAME, 8, false);

        assertTrue(withPruning.lateMovePruningSkipsForTesting() > 0, "some quiet moves are skipped");
        // Interior and leaf (quiescence entry) nodes together, the same total the aspiration test compares. Pruning
        // quiets removes leaf nodes, and the changed scores can add a few interior ones at a fixed depth.
        long totalOn = on.nodesVisited() + on.leafNodes();
        long totalOff = off.nodesVisited() + off.leafNodes();
        assertTrue(totalOn < totalOff, "on=" + totalOn + " off=" + totalOff);
        assertNotNull(on.bestMove());
    }

    private static SearchResult search(String fen, int depth, boolean pruning) {
        Searcher searcher = new Searcher();
        searcher.setLateMovePruningEnabledForTesting(pruning);
        return searcher.searchDepth(new Board(fen), depth);
    }
}
