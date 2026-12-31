package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * On the network path, positions decided by exact or specialised endgame knowledge that Classical carries are scored
 * by Classical's evaluation, and every other position keeps the network's own score. One evaluator per position, no
 * blend. Revision 2 of docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md, slice E.
 */
class NnueEndgameKnowledgeTest {

    private static final NnueNetwork NET = TestNetworks.synthetic(32);

    @ParameterizedTest
    @ValueSource(strings = {
            // King and pawn against king: won and drawn, either side to move, either colour with the pawn.
            "8/8/5k2/8/8/4KP2/8/8 w - - 0 1", "8/8/5k2/8/5K2/5P2/8/8 b - - 1 1", "8/2p1k3/8/8/8/4K3/8/8 w - - 0 1",
            "8/8/4kp2/8/8/5K2/8/8 b - - 0 1",
            // A bare king against mating material, with no pawns: queen, rook, bishop and knight, bishops on both
            // colours, and more than the minimum.
            "8/8/3k4/8/8/2Q5/8/4K3 w - - 0 1", "8/8/3k4/8/8/2Q5/8/4K3 b - - 0 1", "4k3/8/8/8/8/8/8/R3K3 b - - 0 1",
            "8/3k4/8/8/8/8/2BN4/4K3 w - - 0 1", "8/3k4/8/8/8/8/2BB4/4K3 w - - 0 1", "4k3/8/8/8/8/8/8/RQ2K3 w - - 0 1",
            "3qk3/8/8/8/8/8/8/4K3 w - - 0 1", "3nkb2/8/8/8/8/8/8/4K3 b - - 0 1",
            // What a capture or a promotion leads to from those endings, so the search inside them never reads the
            // network: a lone minor piece, two knights, bishops on one colour, bare kings.
            "8/3k4/8/8/8/8/3B4/4K3 w - - 0 1", "8/3k4/8/8/8/8/3N4/4K3 b - - 0 1", "8/3k4/8/8/8/8/2NN4/4K3 w - - 0 1",
            "8/3k4/8/8/8/2B5/3B4/4K3 w - - 0 1", "8/3k4/8/8/8/8/8/4K3 w - - 0 1",
            // Rook and bishop against rook, either colour with the bishop, either side to move.
            "3k4/8/3K4/3B4/8/8/1r6/4R3 b - - 0 1", "3k4/8/3K4/3B4/8/8/1r6/4R3 w - - 0 1",
            "4r3/1R6/8/8/3b4/3k4/8/3K4 w - - 0 1", "4r3/1R6/8/8/3b4/3k4/8/3K4 b - - 0 1"})
    void positionsDecidedByEndgameKnowledgeTakeClassicalsScore(String fen) {
        Board board = new Board(fen);
        assertEquals(new ClassicalEvaluator().evaluate(board), evaluate(board));
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            // Pieces on both sides, two pawns, a pawn with a piece, a pawn on each side.
            "8/8/3k4/8/8/2Q5/5r2/4K3 w - - 0 1", "8/8/5k2/8/8/4KPP1/8/8 b - - 0 1", "8/8/5k2/8/8/4KR2/5P2/8 w - - 0 1",
            "8/3k4/8/8/8/8/2NB4/4K2n w - - 0 1", "8/3kp3/8/8/8/8/3P4/4K3 w - - 0 1",
            // Next to rook and bishop against rook: what it turns into, and one piece more or another piece.
            "3k4/8/3K4/8/8/8/1r6/4R3 b - - 0 1", "3k4/8/3K4/3B4/8/8/1r6/8 b - - 0 1",
            "3k4/8/3K4/3B4/8/7p/1r6/4R3 b - - 0 1", "3k4/8/3K4/3B4/7P/8/1r6/4R3 b - - 0 1",
            "3k4/8/3K4/3N4/8/8/1r6/4R3 b - - 0 1", "3k4/8/3K4/3Q4/8/8/1r6/4R3 b - - 0 1",
            "3k4/8/3K4/3B4/8/8/1b6/4R3 b - - 0 1", "3k4/8/3K4/3B4/8/8/1r6/3BR3 b - - 0 1",
            "3k4/7b/3K4/3B4/8/8/1r6/4R3 b - - 0 1", "3k4/8/3K4/3B4/8/8/1r6/3RR3 b - - 0 1",
            "3k4/8/3K4/3B4/8/8/1r5q/4R3 b - - 0 1", "3k4/8/3K4/3B4/8/8/1q6/4R3 b - - 0 1",
            "3k4/8/3K4/8/8/8/1b6/3RR3 b - - 0 1"})
    void everyOtherPositionKeepsTheNetworkScore(String fen) {
        Board board = new Board(fen);
        assertEquals(networkScore(board), evaluate(board));
    }

    @ParameterizedTest
    @CsvSource({"3k4/8/3K4/3B4/8/8/1r6/4R3 b - - 0 1, 4r3/1R6/8/8/3b4/3k4/8/3K4 w - - 0 1",
            "8/2k5/8/r7/4B3/3K4/8/6R1 w - - 0 1, 6r1/8/3k4/4b3/R7/8/2K5/8 b - - 0 1"})
    void rookAndBishopAgainstRookScoresBothColoursAlike(String fen, String coloursSwapped) {
        assertEquals(evaluate(new Board(fen)), evaluate(new Board(coloursSwapped)));
    }

    /** Rook and bishop against rook takes Classical's score only when the search starts in it. One that captures into it keeps the network's. */
    @Test
    void rookAndBishopAgainstRookIsClassicalsOnlyFromItsOwnRoot() {
        NnueEvaluator evaluator = new NnueEvaluator(NET);
        Board board = new Board("3k4/8/8/8/8/R2K4/1PB5/1r6 b - - 0 1");
        evaluator.reset(board);
        makeMove(board, evaluator, "b1b2");
        assertEquals(networkScore(board), evaluator.evaluate(board));

        evaluator.reset(board);
        assertEquals(new ClassicalEvaluator().evaluate(board), evaluator.evaluate(board));
        makeMove(board, evaluator, "d3e3");
        assertEquals(new ClassicalEvaluator().evaluate(board), evaluator.evaluate(board));

        Board ordinary = new Board("3k4/8/8/8/8/R2K4/1PB5/1r6 b - - 0 1");
        evaluator.reset(ordinary);
        makeMove(ordinary, evaluator, "b1b2");
        assertEquals(networkScore(ordinary), evaluator.evaluate(ordinary));
    }

    /** The accumulators are kept up to date where Classical scores, so the network's score is right after a capture leaves the class. */
    @ParameterizedTest
    @ValueSource(strings = {"3k4/8/3K4/1r1B4/8/8/8/4R3 w - - 0 1", "4r3/1R6/8/8/3b4/3k4/8/3K4 w - - 0 1"})
    void theNetworkScoreIsRightInsideAndAfterTheClass(String fen) {
        Board board = new Board(fen);
        NnueEvaluator evaluator = new NnueEvaluator(NET);
        evaluator.reset(board);
        assertEquals(0, walk(board, evaluator, 3));
    }

    private static void makeMove(Board board, NnueEvaluator evaluator, String uci) {
        int from = (8 - (uci.charAt(1) - '0')) * 8 + uci.charAt(0) - 'a';
        int to = (8 - (uci.charAt(3) - '0')) * 8 + uci.charAt(2) - 'a';
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        for (int i = 0; i < count; i++) {
            if (Move.from(moves[i]) == from && Move.to(moves[i]) == to) {
                board.makeMove(moves[i]);
                evaluator.onMake(board, moves[i], board.lastCapturedPiece());
                return;
            }
        }
        throw new IllegalArgumentException(uci);
    }

    /** The number of positions within {@code depth} half-moves where the updated score is another than that of a rebuild. */
    private static int walk(Board board, NnueEvaluator evaluator, int depth) {
        int wrong = evaluator.networkScore(board) == networkScore(board) && evaluator.evaluate(board) == evaluate(board) ? 0 : 1;
        if (depth == 0) {
            return wrong;
        }
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        for (int i = 0; i < count; i++) {
            board.makeMove(moves[i]);
            evaluator.onMake(board, moves[i], board.lastCapturedPiece());
            wrong += walk(board, evaluator, depth - 1);
            board.unmakeMove();
            evaluator.onUnmake();
        }
        return wrong;
    }

    private static int evaluate(Board board) {
        NnueEvaluator evaluator = new NnueEvaluator(NET);
        evaluator.reset(board);
        return evaluator.evaluate(board);
    }

    private static int networkScore(Board board) {
        NnueEvaluator evaluator = new NnueEvaluator(NET);
        evaluator.reset(board);
        return evaluator.networkScore(board);
    }
}
