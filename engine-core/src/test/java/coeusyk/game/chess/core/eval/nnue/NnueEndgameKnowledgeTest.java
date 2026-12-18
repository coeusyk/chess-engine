package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.params.ParameterizedTest;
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
            "8/3k4/8/8/8/2B5/3B4/4K3 w - - 0 1", "8/3k4/8/8/8/8/8/4K3 w - - 0 1"})
    void positionsDecidedByEndgameKnowledgeTakeClassicalsScore(String fen) {
        Board board = new Board(fen);
        assertEquals(new ClassicalEvaluator().evaluate(board), evaluate(board));
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            // Pieces on both sides, two pawns, a pawn with a piece, a pawn on each side.
            "8/8/3k4/8/8/2Q5/5r2/4K3 w - - 0 1", "8/8/5k2/8/8/4KPP1/8/8 b - - 0 1", "8/8/5k2/8/8/4KR2/5P2/8 w - - 0 1",
            "8/3k4/8/8/8/8/2NB4/4K2n w - - 0 1", "8/3kp3/8/8/8/8/3P4/4K3 w - - 0 1"})
    void everyOtherPositionKeepsTheNetworkScore(String fen) {
        Board board = new Board(fen);
        assertEquals(networkScore(board), evaluate(board));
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
