package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.function.IntPredicate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** ProbCut: its gate, the moves it may try, and that it cuts in a search and not with its key off. */
class ProbCutTest {

    private static final String MIDDLEGAME = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";

    private static Searcher searcher(SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        return searcher;
    }

    @Test
    void theGateOpensOnlyAtADeepEnoughNonPvNodeOutOfCheckAndAwayFromTheMateRange() {
        Searcher on = searcher(SearchSwitches.production());
        int mate = Searcher.MATE_SCORE - 9;
        int tablebase = Searcher.MATE_SCORE - 2 * 128;

        assertTrue(on.canApplyProbCut(5, 0, 1, 0, false, false, false));
        assertFalse(on.canApplyProbCut(4, 0, 1, 0, false, false, false), "depth");
        assertFalse(on.canApplyProbCut(5, 0, 1, 0, true, false, false), "principal variation");
        assertFalse(on.canApplyProbCut(5, 0, 1, 0, false, true, false), "check");
        assertFalse(on.canApplyProbCut(5, 0, 1, 0, false, false, true), "singular verification");
        assertFalse(on.canApplyProbCut(5, mate - 1, mate, 0, false, false, false), "mate window");
        assertFalse(on.canApplyProbCut(5, -mate, -mate + 1, 0, false, false, false), "mated window");
        assertFalse(on.canApplyProbCut(5, tablebase - 1, tablebase, 0, false, false, false), "tablebase window");
        assertFalse(on.canApplyProbCut(5, 0, 1, 80, false, false, false), "fifty-move horizon");
        assertFalse(searcher(SearchSwitches.withOff(SearchSwitches.Feature.PROBCUT))
                .canApplyProbCut(5, 0, 1, 0, false, false, false), "key off");
    }

    @Test
    void onlyCapturesAndQueenPromotionsWhoseExchangeReachesTheThresholdQualify() {
        // A queen that can be taken for nothing.
        assertTrue(anyReaches("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1", move -> true, 200));
        assertFalse(anyReaches("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1", move -> true, 1000));
        // The knight takes a defended pawn: a losing capture, and every other move is quiet.
        assertFalse(anyReaches("4k3/5p2/4p3/8/5N2/8/8/4K3 w - - 0 1", move -> true, 0));
        // A quiet queen promotion on a free square, and one on a square the rook covers.
        IntPredicate queen = move -> Move.flag(move) == Move.FLAG_PROMO_Q;
        assertTrue(anyReaches("8/P6k/8/8/8/8/8/4K3 w - - 0 1", queen, 800));
        assertFalse(anyReaches("8/P6k/8/8/8/8/8/4K3 w - - 0 1", queen, 801));
        assertFalse(anyReaches("7r/P6k/8/8/8/8/8/4K3 w - - 0 1", queen, 0));
        // An under-promotion is not a queen promotion.
        assertFalse(anyReaches("8/P6k/8/8/8/8/8/4K3 w - - 0 1", move -> Move.flag(move) == Move.FLAG_PROMO_N, 0));
    }

    private static boolean anyReaches(String fen, IntPredicate which, int threshold) {
        Board board = new Board(fen);
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        Searcher searcher = searcher(SearchSwitches.production());
        boolean reached = false;
        for (int i = 0; i < count; i++) {
            reached |= which.test(moves[i]) && searcher.exchangeReaches(board, moves[i], threshold);
        }
        return reached;
    }

    @Test
    void theTableDeniesTheTrialOnlyWithADeepEnoughScoreBelowTheRaisedBeta() {
        TranspositionTable table = new TranspositionTable(1);
        table.store(42L, Move.NONE, 4, 100, TTBound.UPPER_BOUND);
        long data = table.probeData(42L);

        assertTrue(Searcher.tableDeniesProbCut(data, true, 7, 101, 0));
        assertFalse(Searcher.tableDeniesProbCut(data, true, 7, 100, 0), "the score reaches the raised beta");
        assertFalse(Searcher.tableDeniesProbCut(data, true, 8, 101, 0), "too shallow");
        assertFalse(Searcher.tableDeniesProbCut(data, false, 7, 101, 0), "no usable entry");
    }

    @Test
    void aSearchCutsWithTheRuleAndNotWithItsKeyOff() {
        Searcher on = searcher(SearchSwitches.production());
        Searcher off = searcher(SearchSwitches.withOff(SearchSwitches.Feature.PROBCUT));
        for (Searcher searcher : new Searcher[] {on, off}) {
            Board board = new Board(MIDDLEGAME);
            board.setSearchMode(true);
            searcher.searchDepth(board, 9);
            assertEquals(MIDDLEGAME, board.toFen(), "every make is unmade");
        }
        assertTrue(on.probCutCutsForTesting() > 0);
        assertEquals(0, off.probCutCutsForTesting());
    }
}
