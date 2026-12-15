package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The search with exact king and pawn against king knowledge. Outcomes and moves come from Syzygy. */
class KpkSearchTest {

    /** One move keeps the outcome. At this depth the evaluation without the table chose another one in every row. */
    @ParameterizedTest
    @CsvSource({
            "8/8/5k2/8/8/4KP2/8/8 w - - 0 1,   e3f4, true",
            "8/8/5k2/8/2P5/4K3/8/8 w - - 0 1,  e3d4, true",
            "8/8/2k5/8/8/2K1P3/8/8 w - - 0 1,  c3c4, true",
            "8/2p1k3/8/8/8/4K3/8/8 w - - 0 1,  e3d3, false",
            "8/8/8/8/8/6k1/P2K4/8 b - - 0 1,   g3f4, false",
            "8/6k1/8/8/8/2P3K1/8/8 b - - 0 1,  g7f7, false"})
    void theOnlyMoveIsFound(String fen, String only, boolean win) {
        SearchResult result = new Searcher().iterativeDeepening(new Board(fen), 10);
        assertEquals(only, square(result.bestMove().startSquare) + square(result.bestMove().targetSquare));
        if (win) assertTrue(result.scoreCp() > 300, "score " + result.scoreCp());
        else assertEquals(0, result.scoreCp());
    }

    /** A capture leads to a drawn pawn ending. The evaluation without the table called each of these ahead by 90 cp or more. */
    @ParameterizedTest
    @CsvSource({
            "8/8/8/8/3k4/7p/4K1P1/8 w - - 0 1", "8/1p6/P7/8/4k3/8/8/4K3 b - - 0 1", "8/pRk5/8/8/8/3K4/8/8 b - - 0 1",
            "4k3/8/6r1/5K2/8/8/2P5/8 w - - 0 1"})
    void captureIntoADrawnPawnEndingIsADraw(String fen) {
        assertEquals(0, new Searcher().iterativeDeepening(new Board(fen), 6).scoreCp());
    }

    @Test
    void promotionOutOfAWonPawnEndingIsPreferredToKeepingIt() {
        SearchResult result = new Searcher().iterativeDeepening(new Board("8/4P3/8/8/8/8/5k2/K7 w - - 0 1"), 4);
        assertEquals("e7e8", square(result.bestMove().startSquare) + square(result.bestMove().targetSquare));
        assertTrue(result.scoreCp() > 900, "score " + result.scoreCp());
    }

    /** The table ignores the clock, so the search has to stop a win that arrives too late: only Kd4 wins, and it fills the clock. */
    @Test
    void theFiftyMoveRuleStillDraws() {
        assertTrue(score("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1") > 300);
        int late = score("8/8/5k2/8/2P5/4K3/8/8 w - - 99 80");
        assertTrue(Math.abs(late) < 100, "score " + late);
    }

    @Test
    void repetitionStillDraws() {
        Board board = new Board("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1");
        Move winning = move(board, "e3d4");
        Searcher fresh = new Searcher();
        fresh.setSearchMoves(List.of(winning));
        assertTrue(fresh.iterativeDeepening(board, 6).scoreCp() > 300);

        for (String uci : List.of("e3d4", "f6e6", "d4e3", "e6f6", "e3d4", "f6e6", "d4e3", "e6f6")) {
            board.makeMove(move(board, uci));
        }
        Searcher repeated = new Searcher();
        repeated.setSearchMoves(List.of(move(board, "e3d4")));
        int score = repeated.iterativeDeepening(board, 6).scoreCp();
        assertTrue(Math.abs(score) < 100, "score " + score);
    }

    private static int score(String fen) {
        return new Searcher().iterativeDeepening(new Board(fen), 6).scoreCp();
    }

    private static Move move(Board board, String uci) {
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .filter(m -> (square(m.startSquare) + square(m.targetSquare)).equals(uci)).findFirst().orElseThrow();
    }

    private static String square(int s) {
        return "" + (char) ('a' + s % 8) + (8 - s / 8);
    }
}
