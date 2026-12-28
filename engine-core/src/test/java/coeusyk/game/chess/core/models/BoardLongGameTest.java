package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Issue #596: the undo stack and the position-key history of a game longer than their initial length. */
class BoardLongGameTest {
    /** Four knight plies that lead back to the position they started from. */
    private static final String[] SHUFFLE = {"g1f3", "g8f6", "f3g1", "f6g8"};
    /** One pawn push by each side, so the knights are at home and White is to move again. */
    private static final String[] PAWN_PAIRS = {
            "a2a3 a7a6", "b2b3 b7b6", "c2c3 c7c6", "d2d3 d7d6", "e2e3 e7e6", "h2h3 h7h6",
            "a3a4 a6a5", "b3b4 b6b5", "c3c4 c6c5", "d3d4 d6d5", "e3e4 e6e5", "h3h4 h6h5"};
    /** Searcher.MAX_PLY, plus the one make with which move generation checks legality. */
    private static final int SEARCH_PLIES = 129;

    private static void play(Board board, String uci) {
        int from = (uci.charAt(0) - 'a') + ('8' - uci.charAt(1)) * 8;
        int to = (uci.charAt(2) - 'a') + ('8' - uci.charAt(3)) * 8;
        board.makeMove(new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .filter(m -> m.startSquare == from && m.targetSquare == to).findFirst()
                .orElseThrow(() -> new AssertionError(uci + " is not legal in " + board.toFen())));
    }

    /** 984 plies: 80 knight plies before each pawn pair. */
    private static Board longGame() {
        Board board = new Board();
        for (String pair : PAWN_PAIRS) {
            for (int i = 0; i < 80; i++) play(board, SHUFFLE[i % 4]);
            for (String move : pair.split(" ")) play(board, move);
        }
        return board;
    }

    private static List<Object> drawAnswers(Board board) {
        return List.of(board.isRepetitionDraw(), board.reversibleOccurrenceCount(), board.isThreefoldRepetition(),
                board.isFiftyMoveRuleDraw());
    }

    @Test
    void drawRulesAfterALongGameAnswerAsAfterAShortOne() {
        Board game = longGame();
        // The last move was a pawn push, so nothing before this position can matter.
        Board reference = new Board(game.toFen());

        List<Boolean> fifty = new ArrayList<>();
        for (int ply = 1; ply <= 104; ply++) {
            play(game, SHUFFLE[(ply - 1) % 4]);
            play(reference, SHUFFLE[(ply - 1) % 4]);
            assertEquals(drawAnswers(reference), drawAnswers(game), "ply " + ply);
            assertEquals(drawAnswers(reference.snapshotForSearch().newBoard()),
                    drawAnswers(game.snapshotForSearch().newBoard()), "search board, ply " + ply);
            fifty.add(game.isFiftyMoveRuleDraw());
            if (ply == 4) assertEquals(2, game.reversibleOccurrenceCount());
            if (ply == 8) assertTrue(game.snapshotForSearch().newBoard().isRepetitionDraw());
        }
        assertEquals(List.of(false, true), fifty.subList(98, 100));
    }

    @Test
    void aLongGameUnmakesBackToTheStart() {
        Board board = longGame();
        for (int i = 0; i < 12 * 82; i++) board.unmakeMove();

        Board start = new Board();
        assertEquals(start.toFen(), board.toFen());
        assertEquals(start.getZobristHash(), board.getZobristHash());
        assertTrue(board.movesPlayed.isEmpty());
        assertEquals(1, board.boardStates.size());
        assertOnlyTheStartKeyIsLeft(board);
    }

    /**
     * The first count is 0 when too many keys were popped. The second reads every key below the stack pointer, so it sees
     * the earlier visits of the start position when too few were popped.
     */
    private static void assertOnlyTheStartKeyIsLeft(Board board) {
        assertEquals(1, board.reversibleOccurrenceCount());
        assertFalse(board.isThreefoldRepetition());
    }

    /** The game board itself is searched, without a snapshot, so the room is what its last game move reserved. */
    @ParameterizedTest
    @ValueSource(ints = {639, 640, 767})
    void aBoardSwitchedToSearchModeAfterALongGameHasRoomForAFullSearch(int plies) {
        Board board = new Board();
        for (int i = 0; i < plies; i++) play(board, SHUFFLE[i % 4]);
        String root = board.toFen();

        board.setSearchMode(true);
        for (int i = plies; i < plies + SEARCH_PLIES; i++) play(board, SHUFFLE[i % 4]);
        for (int i = 0; i < SEARCH_PLIES; i++) board.unmakeMove();
        board.setSearchMode(false);
        assertEquals(root, board.toFen());

        for (int i = 0; i < plies; i++) board.unmakeMove();
        assertEquals(new Board().toFen(), board.toFen());
        assertOnlyTheStartKeyIsLeft(board);
    }

    /** No capture and no pawn move, so the search board gets the whole game as history. */
    @ParameterizedTest
    @ValueSource(ints = {639, 640, 700, 767, 1000})
    void aSearchBoardAfterALongReversibleStretchHasRoomForAFullSearch(int plies) {
        Board game = new Board();
        for (int i = 0; i < plies; i++) play(game, SHUFFLE[i % 4]);
        Board search = game.snapshotForSearch().newBoard();
        String root = search.toFen();
        // Every fourth ply repeats, so a growth that drops earlier position keys lowers this count.
        assertEquals(plies / 4 + 1, search.reversibleOccurrenceCount());

        for (int i = plies; i < plies + SEARCH_PLIES; i++) play(search, SHUFFLE[i % 4]);
        assertTrue(search.isRepetitionDraw());
        for (int i = 0; i < SEARCH_PLIES; i++) search.unmakeMove();

        assertEquals(root, search.toFen());
    }
}
