package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Late quiet pruning on the static value. A quiet move that late move reductions would reduce, at a node outside the
 * principal variation whose static value plus 40 cp for each ply left after the reduction is not above alpha, is skipped.
 * The gate is exercised guard by guard, and whole searches show where the rule acts and where it must not. That no
 * mated score comes from a skipped move is tested in {@link UnprovenMateScoreTest}.
 */
class LateQuietStaticPruningTest {

    private static final int MATE_SCORE = Searcher.MATE_SCORE;
    private static final int TB_WIN_SCORE = Searcher.MATE_SCORE - 2 * Searcher.MAX_PLY;
    private static final int NOTHING_SEARCHED = -1_000_000;
    private static final int ALPHA = 0;
    private static final int FAR_BELOW = -2_000;
    private static final String MIDDLEGAME = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7";
    private static final String PAWN_ENDING = "8/5pk1/8/8/8/8/5PK1/8 w - - 0 1";

    /** The gate for a plain late quiet move far below alpha, with every guard open. */
    private static boolean gate(Searcher s, int depth, int moveIndex) {
        return s.canPruneLateQuietOnStatic(depth, moveIndex, true, false, false, false, false, false, false, FAR_BELOW,
                ALPHA, ALPHA, true);
    }

    /** The gate at a given static value, every guard open. */
    private static boolean gateAt(Searcher s, int depth, int moveIndex, boolean improving, int staticEval) {
        return s.canPruneLateQuietOnStatic(depth, moveIndex, true, false, false, false, false, false, improving,
                staticEval, ALPHA, ALPHA, true);
    }

    @Test
    void theMarginIsFortyForEachPlyLeftAfterTheReduction() {
        Searcher s = new Searcher();
        for (boolean improving : new boolean[] {true, false}) {
            int reduction = s.getLmrReductionForTesting(10, 5) + (improving ? 0 : 1);
            int left = 10 - 1 - reduction;
            assertTrue(left > 0, "the fixture leaves depth after the reduction");
            assertTrue(gateAt(s, 10, 4, improving, ALPHA - 40 * left), "at the margin, improving=" + improving);
            assertFalse(gateAt(s, 10, 4, improving, ALPHA - 40 * left + 1), "inside the margin, improving=" + improving);
        }
    }

    /** With reductions off no ply is taken, so the margin covers every ply below the node. */
    @Test
    void withReductionsOffTheMarginCoversTheWholeRemainingDepth() {
        Searcher s = searcher(Feature.LMR);
        assertTrue(gateAt(s, 5, 9, false, ALPHA - 160), "four plies of 40");
        assertFalse(gateAt(s, 5, 9, false, ALPHA - 159), "inside the margin");
    }

    @Test
    void noMarginIsAskedWhenNoDepthIsLeftAfterTheReduction() {
        Searcher s = new Searcher();
        assertTrue(3 - 1 - s.getLmrReductionForTesting(3, 5) <= 0, "the fixture leaves no depth");
        assertTrue(gateAt(s, 3, 4, false, ALPHA), "a static value equal to alpha is not above it");
        assertFalse(gateAt(s, 3, 4, false, ALPHA + 1), "above alpha");
    }

    @Test
    void onlyAMoveThatLateMoveReductionsWouldReduceIsSkipped() {
        Searcher s = new Searcher();
        assertTrue(gate(s, 3, 4), "the open gate says yes");
        assertFalse(gate(s, 2, 4), "depth below the reduction depth");
        assertFalse(gate(s, 3, 3), "move too early in the ordering");
    }

    @Test
    void gateRefusesEachExcludedMoveAndNodeKind() {
        Searcher s = new Searcher();
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, false, false, false, false, false, false, false, FAR_BELOW, ALPHA,
                ALPHA, true), "not quiet");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, true, false, false, false, false, false, FAR_BELOW, ALPHA,
                ALPHA, true), "killer");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, true, false, false, false, false, FAR_BELOW, ALPHA,
                ALPHA, true), "TT move");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, true, false, false, false, FAR_BELOW, ALPHA,
                ALPHA, true), "PV node");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, false, true, false, false, FAR_BELOW, ALPHA,
                ALPHA, true), "in check");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, false, false, true, false, FAR_BELOW, ALPHA,
                ALPHA, true), "gives check");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, false, false, false, false, FAR_BELOW, ALPHA,
                ALPHA, false), "side to move has only pawns");
    }

    @Test
    void gateRefusesMateAndTablebaseWindowsAndANodeWithoutASearchedMove() {
        Searcher s = new Searcher();
        for (int alpha : new int[] {MATE_SCORE - 50, -MATE_SCORE + 50, TB_WIN_SCORE, -TB_WIN_SCORE}) {
            assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, false, false, false, false, -MATE_SCORE,
                    alpha, ALPHA, true), "window at " + alpha);
        }
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, false, false, false, false, FAR_BELOW, ALPHA,
                NOTHING_SEARCHED, true), "nothing searched yet");
        assertFalse(s.canPruneLateQuietOnStatic(5, 9, true, false, false, false, false, false, false, FAR_BELOW, ALPHA,
                -MATE_SCORE + 20, true), "every searched move so far was mated");
    }

    /** Its own key turns the rule off. The reductions key does not, so each key turns off one thing. */
    @Test
    void onlyItsOwnKeyTurnsTheRuleOff() {
        assertFalse(gate(searcher(Feature.LATE_QUIET_STATIC), 5, 9));
        assertTrue(gate(searcher(Feature.LMR), 5, 9));
        assertTrue(gate(searcher(Feature.LMP), 5, 9));
        assertTrue(gate(searcher(Feature.FUTILITY), 5, 9));
    }

    @Test
    void aMiddlegameSkipsQuietMovesAndTheKeyStopsIt() {
        Searcher on = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
        Searcher off = searcher(Feature.LATE_QUIET_STATIC);
        on.searchDepth(new Board(MIDDLEGAME), 8);
        off.searchDepth(new Board(MIDDLEGAME), 8);

        assertTrue(on.lateQuietStaticSkipsForTesting() > 0, "some late quiet moves are skipped");
        assertEquals(0, off.lateQuietStaticSkipsForTesting());
    }

    @Test
    void aPawnEndingSearchesIdenticallyWithAndWithoutTheRule() {
        Searcher on = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
        SearchResult with = on.searchDepth(new Board(PAWN_ENDING), 9);
        SearchResult without = searcher(Feature.LATE_QUIET_STATIC).searchDepth(new Board(PAWN_ENDING), 9);

        assertEquals(0, on.lateQuietStaticSkipsForTesting());
        assertEquals(without.nodesVisited(), with.nodesVisited(), "no side has non-pawn material");
        assertEquals(without.scoreCp(), with.scoreCp());
    }

    private static Searcher searcher(Feature off) {
        return new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(off));
    }
}
