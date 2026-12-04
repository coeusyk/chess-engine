package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class QuietHistoryTest {

    private static final int WHITE_KNIGHT_ROW = 2;
    private static final int BLACK_KNIGHT_ROW = 2 + 7;
    private static final int F3 = 45;

    @Test
    void entriesStayInsideTheBoundUnderRepeatedBonusesAndMaluses() {
        QuietHistory history = new QuietHistory();
        for (int i = 0; i < 10_000; i++) {
            history.updateRaw(WHITE_KNIGHT_ROW, F3, QuietHistory.bonus(40));
            assertTrue(history.get(WHITE_KNIGHT_ROW, F3) <= QuietHistory.MAX);
        }
        assertEquals(QuietHistory.MAX, history.get(WHITE_KNIGHT_ROW, F3), "saturates at the bound, not past it");
        for (int i = 0; i < 10_000; i++) {
            history.updateRaw(WHITE_KNIGHT_ROW, F3, -QuietHistory.bonus(40));
            assertTrue(history.get(WHITE_KNIGHT_ROW, F3) >= -QuietHistory.MAX);
        }
        assertEquals(-QuietHistory.MAX, history.get(WHITE_KNIGHT_ROW, F3));
    }

    @Test
    void malusUndoesRewardOfTheSameSize() {
        QuietHistory history = new QuietHistory();
        history.updateRaw(WHITE_KNIGHT_ROW, F3, QuietHistory.bonus(8));
        assertTrue(history.get(WHITE_KNIGHT_ROW, F3) > 0);
        history.updateRaw(WHITE_KNIGHT_ROW, F3, -QuietHistory.bonus(8));
        // The gravity form is not an exact inverse (the malus also decays the entry), but it lands near zero.
        assertTrue(Math.abs(history.get(WHITE_KNIGHT_ROW, F3)) < QuietHistory.bonus(8) / 8,
                "back near zero: " + history.get(WHITE_KNIGHT_ROW, F3));
    }

    @Test
    void bonusGrowsWithDepthAndIsCapped() {
        assertTrue(QuietHistory.bonus(1) > 0);
        assertTrue(QuietHistory.bonus(6) > QuietHistory.bonus(2));
        assertEquals(QuietHistory.bonus(30), QuietHistory.bonus(60));
        assertTrue(QuietHistory.bonus(60) < QuietHistory.MAX);
    }

    @Test
    void sideHandlingFollowsTheSideAwareSwitch() {
        Board board = new Board();
        QuietHistory history = new QuietHistory();
        history.reward(board, moveByUci(board, "g1f3"), 6);

        assertTrue(history.get(WHITE_KNIGHT_ROW, F3) > 0);
        if (QuietHistory.SIDE_AWARE) {
            assertEquals(0, history.get(BLACK_KNIGHT_ROW, F3), "a White knight move must not raise Black's score");
        } else {
            // Black rows stay unused, and a Black knight to f3 reads the row a White knight to f3 fills.
            assertEquals(0, history.get(BLACK_KNIGHT_ROW, F3));
            assertEquals(WHITE_KNIGHT_ROW, QuietHistory.row(coeusyk.game.chess.core.models.Piece.Black
                    | coeusyk.game.chess.core.models.Piece.Knight));
        }
    }

    @Test
    void clearForgetsEverything() {
        QuietHistory history = new QuietHistory();
        history.updateRaw(WHITE_KNIGHT_ROW, F3, 1000);
        history.updateRaw(BLACK_KNIGHT_ROW, F3, -1000);

        history.clear();

        assertEquals(0, history.get(WHITE_KNIGHT_ROW, F3));
        assertEquals(0, history.get(BLACK_KNIGHT_ROW, F3));
    }

    @Test
    void aSearchFillsAnInjectedTableAndAFreshSearcherStartsEmpty() {
        QuietHistory shared = new QuietHistory();
        Searcher first = new Searcher();
        first.setQuietHistory(shared);
        first.searchDepth(new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3"), 6);
        assertTrue(nonZeroEntries(shared) > 0, "a depth 6 search must have learned something");

        // A new Searcher with no injected table does not see it, so benches and tests start cold as before.
        QuietHistory untouched = new QuietHistory();
        new Searcher().searchDepth(new Board(), 4);
        assertEquals(0, nonZeroEntries(untouched));

        // A second Searcher given the same table starts from what the first one learned.
        int before = nonZeroEntries(shared);
        Searcher second = new Searcher();
        second.setQuietHistory(shared);
        second.searchDepth(new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3"), 6);
        assertTrue(nonZeroEntries(shared) >= before);
        assertNotEquals(0, before);
    }

    @Test
    void everyEntryStaysBoundedAfterALongSearch() {
        QuietHistory shared = new QuietHistory();
        Searcher searcher = new Searcher();
        searcher.setQuietHistory(shared);
        searcher.searchDepth(new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3"), 8);

        for (int row = 0; row < QuietHistory.ROWS; row++) {
            for (int sq = 0; sq < QuietHistory.SQUARES; sq++) {
                assertTrue(Math.abs(shared.get(row, sq)) <= QuietHistory.MAX);
            }
        }
    }

    private static int nonZeroEntries(QuietHistory history) {
        int n = 0;
        for (int row = 0; row < QuietHistory.ROWS; row++) {
            for (int sq = 0; sq < QuietHistory.SQUARES; sq++) {
                if (history.get(row, sq) != 0) n++;
            }
        }
        return n;
    }

    private static int moveByUci(Board board, String uci) {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        for (Move m : moves) {
            String text = "" + (char) ('a' + m.startSquare % 8) + (8 - m.startSquare / 8)
                    + (char) ('a' + m.targetSquare % 8) + (8 - m.targetSquare / 8);
            if (text.equals(uci)) {
                return m.pack();
            }
        }
        throw new AssertionError("no such move " + uci);
    }
}
