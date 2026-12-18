package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * The network's score gets the same exact king and pawn against king knowledge as Classical's: 0 for a draw, 400 more
 * for the side with the pawn in a win. Outcomes are those of KpkSearchTest, taken from Syzygy.
 */
class NnueKpkTest {

    private static final NnueNetwork NET = TestNetworks.synthetic(32);

    @ParameterizedTest
    @ValueSource(strings = {"8/2p1k3/8/8/8/4K3/8/8 w - - 0 1", "8/8/8/8/8/6k1/P2K4/8 b - - 0 1",
            "8/6k1/8/8/8/2P3K1/8/8 b - - 0 1"})
    void aDrawnPawnEndingScoresZero(String fen) {
        assertEquals(0, evaluate(fen));
    }

    @ParameterizedTest
    @ValueSource(strings = {"8/8/5k2/8/8/4KP2/8/8 w - - 0 1", "8/8/4kp2/8/8/5K2/8/8 b - - 0 1"})
    void aWonPawnEndingGetsTheBonusWhenTheWinnerIsToMove(String fen) {
        assertEquals(networkScore(fen) + 400, evaluate(fen));
    }

    @Test
    void aWonPawnEndingLosesTheBonusWhenTheLoserIsToMove() {
        String fen = "8/8/5k2/8/5K2/5P2/8/8 b - - 1 1";
        assertEquals(networkScore(fen) - 400, evaluate(fen));
    }

    @ParameterizedTest
    @ValueSource(strings = {"8/8/5k2/8/8/4KR2/8/8 w - - 0 1", "8/8/5k2/8/8/4KPP1/8/8 b - - 0 1"})
    void otherEndingsKeepTheNetworkScore(String fen) {
        assertEquals(networkScore(fen), evaluate(fen));
    }

    private static int evaluate(String fen) {
        Board board = new Board(fen);
        NnueEvaluator evaluator = new NnueEvaluator(NET);
        evaluator.reset(board);
        return evaluator.evaluate(board);
    }

    private static int networkScore(String fen) {
        Board board = new Board(fen);
        NnueEvaluator evaluator = new NnueEvaluator(NET);
        evaluator.reset(board);
        return evaluator.networkScore(board);
    }
}
