package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** Lab only: what a growth of the history inside one reversible stretch keeps. */
class ReviewProbeTest {
    private static final String[] SHUFFLE = {"g1f3", "g8f6", "f3g1", "f6g8"};

    private static void play(Board board, String uci) {
        int from = (uci.charAt(0) - 'a') + ('8' - uci.charAt(1)) * 8;
        int to = (uci.charAt(2) - 'a') + ('8' - uci.charAt(3)) * 8;
        board.makeMove(new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .filter(m -> m.startSquare == from && m.targetSquare == to).findFirst()
                .orElseThrow(() -> new AssertionError(uci + " is not legal in " + board.toFen())));
    }

    /** The growths are at the 608th and the 1376th game move. */
    @ParameterizedTest
    @ValueSource(ints = {604, 608, 612, 1372, 1376, 1380, 3000})
    void everyOccurrenceIsStillCounted(int plies) {
        Board game = new Board();
        for (int i = 0; i < plies; i++) play(game, SHUFFLE[i % 4]);
        assertEquals(plies / 4 + 1, game.reversibleOccurrenceCount(), "game board");

        Board search = game.snapshotForSearch().newBoard();
        assertEquals(plies / 4 + 1, search.reversibleOccurrenceCount(), "search board");
        String root = search.toFen();
        for (int i = plies; i < plies + 160; i++) play(search, SHUFFLE[i % 4]);
        for (int i = 0; i < 160; i++) search.unmakeMove();
        assertEquals(root, search.toFen());

        for (int i = 0; i < plies; i++) game.unmakeMove();
        assertEquals(new Board().toFen(), game.toFen());
    }
}
