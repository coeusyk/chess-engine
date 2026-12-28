package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.uci.UciApplicationIntegrationTest.UciHarness;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Issue #596: a legal game of any length in the position command. Board started with room for 768 plies. */
class UciLongGameTest {
    /** Four knight plies that lead back to the position they started from. */
    private static final List<String> SHUFFLE = List.of("g1f3", "g8f6", "f3g1", "f6g8");
    /** One pawn push by each side, so the knights are at home and White is to move again. */
    private static final List<String> PAWN_PAIRS = List.of(
            "a2a3 a7a6", "b2b3 b7b6", "c2c3 c7c6", "d2d3 d7d6", "e2e3 e7e6", "h2h3 h7h6",
            "a3a4 a6a5", "b3b4 b6b5", "c3c4 c6c5", "d3d4 d6d5", "e3e4 e6e5", "h3h4 h6h5");

    private UciHarness harness;

    @AfterEach
    void cleanup() throws Exception {
        if (harness != null) harness.close();
    }

    private static List<String> shuffle(int plies) {
        List<String> moves = new ArrayList<>(plies);
        for (int i = 0; i < plies; i++) moves.add(SHUFFLE.get(i % 4));
        return moves;
    }

    /** The pawn moves alone. They reach the position of {@link #longGame()} in 24 plies. */
    private static List<String> pawnMoves() {
        return List.of(String.join(" ", PAWN_PAIRS).split(" "));
    }

    /** 984 plies: 80 knight plies before each pawn pair, so the fifty-move rule never applies. */
    private static List<String> longGame() {
        List<String> moves = new ArrayList<>();
        for (String pair : PAWN_PAIRS) {
            moves.addAll(shuffle(80));
            moves.addAll(List.of(pair.split(" ")));
        }
        return moves;
    }

    private static List<String> concat(List<String> first, List<String> second) {
        List<String> all = new ArrayList<>(first);
        all.addAll(second);
        return all;
    }

    private static String uci(Move m) {
        return "" + (char) ('a' + m.startSquare % 8) + (char) ('8' - m.startSquare / 8)
                + (char) ('a' + m.targetSquare % 8) + (char) ('8' - m.targetSquare / 8);
    }

    private static Move legalMove(Board board, String uci) {
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .filter(m -> uci(m).equals(uci)).findFirst()
                .orElseThrow(() -> new AssertionError(uci + " is not legal in " + board.toFen()));
    }

    private void position(List<String> moves) throws Exception {
        position("startpos", moves);
    }

    private void position(String start, List<String> moves) throws Exception {
        harness = UciHarness.start();
        harness.send("position " + start + " moves " + String.join(" ", moves));
        harness.barrier();
    }

    /**
     * go depth 8 reaches its depth, and the answer is legal in the position that the short move list reaches. A
     * search thread that dies still prints a move, so the move alone would not show a finished search.
     */
    private void assertSearches(List<String> sameAsShortList) throws Exception {
        assertSearches(new Board(), sameAsShortList);
    }

    private void assertSearches(Board board, List<String> sameAsShortList) throws Exception {
        for (String move : sameAsShortList) board.makeMove(legalMove(board, move));
        harness.send("go depth 8");
        String best = harness.awaitLine(line -> line.startsWith("bestmove "), Duration.ofSeconds(60));
        assertNotNull(best, "no bestmove");
        assertTrue(harness.history().stream().anyMatch(line -> line.startsWith("info depth 8 ")),
                "the search did not finish depth 8");
        legalMove(board, best.split(" ")[1]);
    }

    private void assertDrawScore(String move) throws Exception {
        harness.send("go depth 1 searchmoves " + move);
        String info = harness.awaitLine(line -> line.startsWith("info depth 1 "), Duration.ofSeconds(10));
        assertNotNull(info, "no depth 1 line");
        assertTrue(info.contains(" score cp 0 "), info);
    }

    @Test
    void aGameOfMoreThan768PliesIsAcceptedAndSearched() throws Exception {
        position(longGame());
        assertSearches(pawnMoves());
    }

    @Test
    void thirdOccurrenceAfterALongGameIsADraw() throws Exception {
        position(concat(longGame(), shuffle(7)));
        assertDrawScore("f6g8");
    }

    @Test
    void fiftyMoveDrawAfterALongGame() throws Exception {
        position(concat(longGame(), shuffle(99)));
        // The knight has not been on a6 before, so only the hundredth halfmove can make this a draw.
        assertDrawScore("b8a6");
    }

    /**
     * No capture and no pawn move, so the whole game stays in the history the search gets. 767 plies are accepted by
     * the position command and leave no room for the first search move.
     */
    @ParameterizedTest
    @ValueSource(ints = {767, 1000})
    void aLongReversibleGameIsSearched(int plies) throws Exception {
        position(shuffle(plies));
        assertSearches(shuffle(plies % 4));
    }

    @Test
    void aLongGameFromAFenPositionIsSearched() throws Exception {
        String fen = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2";
        position("fen " + fen, shuffle(800));
        assertSearches(new Board(fen), List.of());
    }

    /** The clock claims far more reversible plies than there are position keys. */
    @Test
    void aPositionWithAVeryHighHalfMoveClockIsSearched() throws Exception {
        String fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 2000 1001";
        position("fen " + fen, shuffle(4));
        assertSearches(new Board(fen), shuffle(4));
    }
}
