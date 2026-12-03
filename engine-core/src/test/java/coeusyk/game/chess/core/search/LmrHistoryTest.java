package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * History-aware late move reductions. The adjustment is one ply in either direction at half of the table's bound and
 * zero in between, the lookup reads the same shared row the update writes, and whole searches keep their mates.
 */
class LmrHistoryTest {

    private static final int MATE_SCORE = 100_000;
    private static final String MIDDLEGAME = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7";

    @Test
    void adjustmentIsOnePlyAtTheStepAndZeroBetween() {
        int step = Searcher.LMR_HISTORY_STEP;
        assertEquals(0, Searcher.lmrHistoryAdjustment(0));
        assertEquals(0, Searcher.lmrHistoryAdjustment(step - 1));
        assertEquals(0, Searcher.lmrHistoryAdjustment(-step + 1));
        assertEquals(-1, Searcher.lmrHistoryAdjustment(step), "good history reduces one ply less");
        assertEquals(-1, Searcher.lmrHistoryAdjustment(QuietHistory.MAX), "never more than one ply");
        assertEquals(1, Searcher.lmrHistoryAdjustment(-step), "bad history reduces one ply more");
        assertEquals(1, Searcher.lmrHistoryAdjustment(-QuietHistory.MAX));
    }

    @Test
    void theStepIsBelowTheTableBound() {
        assertTrue(Searcher.LMR_HISTORY_STEP < QuietHistory.MAX, "the step must be reachable");
    }

    @Test
    void scoreReadsTheRowTheUpdateWrites() {
        Board board = new Board(MIDDLEGAME);
        QuietHistory history = new QuietHistory();
        int c4 = 34;
        int b5 = 25;
        int move = Move.of(c4, b5);
        assertEquals(0, history.score(board, move));

        history.reward(board, move, 6);
        int afterReward = history.score(board, move);
        assertTrue(afterReward > 0, "reward raises the entry: " + afterReward);

        history.penalize(board, move, 12);
        assertTrue(history.score(board, move) < afterReward, "penalty lowers it again");
        assertEquals(history.get(QuietHistory.row(board.getPiece(Move.from(move))), Move.to(move)), history.score(board, move));
    }

    @Test
    void mateInOneIsFoundWithAndWithoutTheAdjustment() {
        for (String fen : new String[] {
                "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1",
                "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K2R w KQkq - 4 4"}) {
            SearchResult on = search(fen, 6, true);
            SearchResult off = search(fen, 6, false);

            assertNotNull(on.bestMove());
            assertEquals(off.bestMove().startSquare, on.bestMove().startSquare, fen);
            assertEquals(off.bestMove().targetSquare, on.bestMove().targetSquare, fen);
            assertTrue(on.scoreCp() >= MATE_SCORE - 10, "mate score kept: " + on.scoreCp());
        }
    }

    @Test
    void aSearchWithAWarmTableStillReturnsALegalMove() {
        QuietHistory history = new QuietHistory();
        Searcher warm = new Searcher();
        warm.setQuietHistory(history);
        warm.searchDepth(new Board(MIDDLEGAME), 7);

        Searcher searcher = new Searcher();
        searcher.setQuietHistory(history);
        SearchResult result = searcher.searchDepth(new Board(MIDDLEGAME), 7);

        assertNotNull(result.bestMove());
        assertTrue(Math.abs(result.scoreCp()) < 300, "a quiet position stays near equal: " + result.scoreCp());
    }

    private static SearchResult search(String fen, int depth, boolean adjustment) {
        Searcher searcher = new Searcher();
        searcher.setLmrHistoryEnabledForTesting(adjustment);
        return searcher.searchDepth(new Board(fen), depth);
    }
}
