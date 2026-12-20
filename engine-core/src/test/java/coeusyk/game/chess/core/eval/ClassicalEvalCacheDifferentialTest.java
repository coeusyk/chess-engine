package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ClassicalEvalCacheDifferentialTest {

    private static final String[] SEEDS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39"
    };

    @Test
    void cachedEvaluationMatchesUncachedAcrossRandomWalksAndRepeats() {
        ClassicalEvaluator cached = new ClassicalEvaluator();
        Evaluator uncached = new Evaluator();
        Random rng = new Random(20261220L);
        int[] moves = new int[256];
        int checked = 0;
        for (int walk = 0; walk < 200; walk++) {
            Board board = new Board(SEEDS[walk % SEEDS.length]);
            board.setSearchMode(true);
            for (int ply = 0; ply < 50; ply++) {
                int expected = uncached.evaluate(board);
                assertEquals(expected, cached.evaluate(board), "first call mismatch");
                assertEquals(expected, cached.evaluate(board), "repeat hit mismatch");
                checked++;
                int count = MovesGenerator.generate(board, moves);
                if (count == 0) break;
                board.makeMove(moves[rng.nextInt(count)]);
            }
        }
        org.junit.jupiter.api.Assertions.assertTrue(checked > 5_000, "checked=" + checked);
    }
}
