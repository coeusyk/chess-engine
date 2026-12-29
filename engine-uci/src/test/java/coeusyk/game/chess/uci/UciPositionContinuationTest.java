package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.uci.UciApplicationIntegrationTest.UciHarness;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;

/** Issue #601: a position command that continues the last one plays only the new moves, with the board of a full replay. */
class UciPositionContinuationTest {
    private static final String KNIGHTS = "position startpos moves g1f3 g8f6 f3g1 f6g8";
    private final UciApplication app = new UciApplication();

    /** The board of an engine that has seen this command only. */
    private static Board replayed(String command) {
        UciApplication fresh = new UciApplication();
        fresh.handlePosition(command);
        return fresh.board;
    }

    private void assertLikeReplay(String command) {
        app.handlePosition(command);
        Board expected = replayed(command);
        assertEquals(expected.toFen(), app.board.toFen(), command);
        assertEquals(expected.getZobristHash(), app.board.getZobristHash(), command);
        assertEquals(expected.boardStates, app.board.boardStates, command);
        assertEquals(expected.isThreefoldRepetition(), app.board.isThreefoldRepetition(), command);
        // What a search gets: the position and the history for repetitions.
        Board a = expected.snapshotForSearch().newBoard();
        Board b = app.board.snapshotForSearch().newBoard();
        assertEquals(a.toFen(), b.toFen(), command);
        assertEquals(a.isRepetitionDraw(), b.isRepetitionDraw(), command);
    }

    @Test
    void randomGamesGiveTheBoardOfAFullReplay() {
        Random random = new Random(601);
        for (int game = 0; game < 12; game++) {
            Board board = new Board();
            List<String> moves = new ArrayList<>();
            while (moves.size() < 160) {
                List<Move> legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
                if (legal.isEmpty()) break;
                Move move = legal.get(random.nextInt(legal.size()));
                moves.add(UciApplication.moveToUci(move));
                board.makeMove(move);
                if (moves.size() % 2 == game % 2) assertLikeReplay("position startpos moves " + String.join(" ", moves));
            }
        }
    }

    @Test
    void onlyAContinuationKeepsTheBoard() {
        app.handlePosition(KNIGHTS);
        Board board = app.board;
        assertLikeReplay(KNIGHTS + " g1f3 g8f6 f3g1 f6g8");
        assertSame(board, app.board, "a longer game is continued");
        assertEquals(true, app.board.isThreefoldRepetition());
        assertLikeReplay(KNIGHTS + " g1f3 g8f6 f3g1 f6g8");
        assertSame(board, app.board, "the same command again changes nothing");

        assertLikeReplay(KNIGHTS);
        assertNotSame(board, app.board, "a move taken back is replayed");
        assertLikeReplay("position startpos moves g1f3 g8f6 b1c3");
        assertLikeReplay("position startpos");
        assertLikeReplay("position startpos moves e2e4");
        assertLikeReplay("position startpos moves e2e4 e7e5");
    }

    @Test
    void aMoveThatOnlyBeginsLikeTheLastOneIsNoContinuation() {
        String pawn = "position fen 8/P6k/8/8/8/8/7K/8 w - - 0 1 moves a7a8";
        assertLikeReplay(pawn);
        assertLikeReplay(pawn + "q");
        assertLikeReplay(pawn + "n");
        assertLikeReplay(KNIGHTS);
        assertLikeReplay(KNIGHTS + "q");
    }

    @Test
    void aGameFromAFenIsContinuedAcrossCastlingEnPassantAndPromotion() {
        String game = "position fen r3k2r/6P1/8/8/5p2/8/4P3/R3K2R w KQkq - 3 40 moves e1g1";
        assertLikeReplay(game);
        Board board = app.board;
        for (String move : new String[] {" e8c8", " e2e4", " f4e3", "   g7g8q"}) {
            game += move;
            assertLikeReplay(game);
        }
        assertSame(board, app.board);
    }

    @Test
    void aGameLongerThanTheFirstHistoryIsContinued() {
        String shuffle = " g1f3 g8f6 f3g1 f6g8";
        String game = KNIGHTS;
        app.handlePosition(game);
        Board board = app.board;
        for (int i = 0; i < 220; i++) {
            game += shuffle;
            if (i < 219) app.handlePosition(game);
        }
        assertLikeReplay(game);
        assertSame(board, app.board);
    }

    @Test
    void anIllegalMoveStopsWhereAReplayStops() {
        assertLikeReplay(KNIGHTS);
        assertLikeReplay(KNIGHTS + " e2e4 e2e4");
        assertLikeReplay(KNIGHTS + " e2e4 e2e4 e7e5");
        assertLikeReplay(KNIGHTS + " e2e4 e7e5");
    }

    @Test
    void aNewGameStartsFromTheFullCommand() throws Exception {
        try (UciHarness harness = UciHarness.start()) {
            // Only White's queen side rook can move to a4 here, so an unplayed game would refuse the move.
            String game = "position startpos moves a2a4 e7e5 a4a5 e5e4";
            harness.send(game);
            harness.send("ucinewgame");
            harness.send(game);
            harness.send("go depth 1 searchmoves a1a4");
            assertEquals("bestmove a1a4", harness.awaitLine(line -> line.startsWith("bestmove "), Duration.ofSeconds(20)).substring(0, 13));
        }
    }
}
