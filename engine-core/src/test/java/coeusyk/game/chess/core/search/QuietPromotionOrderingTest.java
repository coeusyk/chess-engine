package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A non-capturing queen promotion is never written to the killer slots or the quiet history (Searcher excludes
 * promotions from both), and every pawn move to the last rank is a promotion, so its history cell stays at zero. Scored
 * as a plain quiet move it therefore ranked behind both killers and every quiet move with positive history.
 */
class QuietPromotionOrderingTest {

    // White pawn on a7 with a8 empty, kings on e1 and e8. Squares: a8 = 0, a7 = 8, e1 = 60, d2 = 51, f1 = 61.
    private static final String FEN = "4k3/P7/8/8/8/8/8/4K3 w - - 0 1";
    private static final int QUEEN_PROMOTION = Move.of(8, 0, Move.FLAG_PROMO_Q);
    private static final int KNIGHT_PROMOTION = Move.of(8, 0, Move.FLAG_PROMO_N);
    private static final int KILLER = Move.of(60, 61);
    private static final int HISTORY_QUIET = Move.of(60, 51);

    private static Board board() {
        Board board = new Board(FEN);
        board.setSearchMode(true);
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        List<Integer> generated = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            generated.add(moves[i]);
        }
        assertTrue(generated.contains(QUEEN_PROMOTION), "a7a8=Q must be generated with the queen promotion flag");
        assertTrue(generated.contains(KILLER) && generated.contains(HISTORY_QUIET), "both king moves must be legal");
        return board;
    }

    private static int[][] killers() {
        int[][] killers = new int[128][2];
        for (int[] slot : killers) {
            slot[0] = Move.NONE;
            slot[1] = Move.NONE;
        }
        killers[0][0] = KILLER;
        return killers;
    }

    private static int[][] historyFavouringTheKingMove(Board board) {
        int[][] history = new QuietHistory().table();
        history[QuietHistory.row(board.getPiece(60))][51] = QuietHistory.MAX;
        return history;
    }

    @Test
    void aQuietQueenPromotionIsScoredAheadOfKillersAndHistoryQuiets() {
        Board board = board();
        MoveOrderer orderer = new MoveOrderer();
        int[][] killers = killers();
        int[][] history = historyFavouringTheKingMove(board);

        int promotion = orderer.scoreMove(board, QUEEN_PROMOTION, 0, Move.NONE, killers, history);
        int killer = orderer.scoreMove(board, KILLER, 0, Move.NONE, killers, history);
        int quiet = orderer.scoreMove(board, HISTORY_QUIET, 0, Move.NONE, killers, history);

        assertTrue(promotion > killer, "queen promotion " + promotion + " must outrank the killer " + killer);
        assertTrue(killer > quiet, "the killer " + killer + " must still outrank the history quiet " + quiet);
    }

    @Test
    void theRootPathScoresTheQueenPromotionTheSameWay() {
        Board board = board();
        MoveOrderer orderer = new MoveOrderer();
        int[][] killers = killers();
        int[][] history = historyFavouringTheKingMove(board);

        List<Move> moves = new ArrayList<>(List.of(
                new Move(60, 51, null), new Move(60, 61, null), new Move(8, 0, "promote-q")));
        orderer.orderMoves(board, moves, 0, null, killers, history);

        assertTrue("promote-q".equals(moves.get(0).reaction) && moves.get(0).targetSquare == 0,
                "the queen promotion must be ordered first at the root, got " + moves.get(0).startSquare + "-"
                        + moves.get(0).targetSquare);
    }

    @Test
    void theTableMoveAndAPawnTakingAQueenStayAheadOfTheQueenPromotionOnBothPaths() {
        // The same promotion, with a pawn on c3 (42) that can take a black queen on d4 (35).
        Board board = new Board("4k3/P7/8/8/3q4/2P5/8/4K3 w - - 0 1");
        board.setSearchMode(true);
        MoveOrderer orderer = new MoveOrderer();
        int[][] killers = killers();
        int[][] history = new QuietHistory().table();

        int promotion = orderer.scoreMove(board, QUEEN_PROMOTION, 0, KILLER, killers, history);
        int tableMove = orderer.scoreMove(board, KILLER, 0, KILLER, killers, history);
        int pawnTakesQueen = orderer.scoreMove(board, Move.of(42, 35), 0, KILLER, killers, history);
        assertTrue(tableMove > promotion, "the table move must outrank the queen promotion " + promotion);
        assertTrue(pawnTakesQueen > promotion, "pawn takes queen must outrank the queen promotion " + promotion);

        List<Move> moves = new ArrayList<>(List.of(
                new Move(8, 0, "promote-q"), new Move(42, 35, null), new Move(60, 61, null)));
        orderer.orderMoves(board, moves, 0, new Move(60, 61, null), killers, history);
        assertEquals(List.of(60, 42, 8), moves.stream().map(move -> move.startSquare).toList(),
                "root order: table move, pawn takes queen, queen promotion");
    }

    @Test
    void anUnderPromotionKeepsItsQuietScore() {
        Board board = board();
        MoveOrderer orderer = new MoveOrderer();
        int[][] killers = killers();
        int[][] history = historyFavouringTheKingMove(board);

        int underPromotion = orderer.scoreMove(board, KNIGHT_PROMOTION, 0, Move.NONE, killers, history);
        int killer = orderer.scoreMove(board, KILLER, 0, Move.NONE, killers, history);

        assertTrue(underPromotion < killer, "an under-promotion is not moved up: " + underPromotion);
    }

    @Test
    void theSwitchRestoresTheQuietScoreOnBothPaths() {
        Board board = board();
        MoveOrderer orderer = new MoveOrderer();
        orderer.quietQueenPromotionFirst = false;
        int[][] killers = killers();
        int[][] history = historyFavouringTheKingMove(board);

        assertEquals(0, orderer.scoreMove(board, QUEEN_PROMOTION, 0, Move.NONE, killers, history));

        List<Move> moves = new ArrayList<>(List.of(
                new Move(8, 0, "promote-q"), new Move(60, 51, null), new Move(60, 61, null)));
        orderer.orderMoves(board, moves, 0, null, killers, history);

        assertEquals("promote-q", moves.get(2).reaction, "the queen promotion is ordered last again");
    }
}
