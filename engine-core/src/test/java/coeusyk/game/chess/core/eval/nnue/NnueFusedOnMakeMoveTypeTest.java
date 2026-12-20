package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Pins {@link NnueEvaluator#onMake} (fused copy-and-delta) directly against a fresh {@link NnueEvaluator#reset}
 * for every rare move type (castling K/Q both colors, en passant both colors, quiet and capture promotions).
 */
class NnueFusedOnMakeMoveTypeTest {

    private record Case(String label, String fen, int from, int to, int flag) {}

    private static final List<Case> CASES = List.of(
            new Case("white castle kingside", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", 60, 62, Move.FLAG_CASTLING_K),
            new Case("white castle queenside", "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", 60, 58, Move.FLAG_CASTLING_Q),
            new Case("black castle kingside", "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", 4, 6, Move.FLAG_CASTLING_K),
            new Case("black castle queenside", "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", 4, 2, Move.FLAG_CASTLING_Q),
            new Case("white en passant", "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", 28, 19, Move.FLAG_EN_PASSANT),
            new Case("black en passant", "4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 1", 35, 44, Move.FLAG_EN_PASSANT),
            new Case("white quiet promo Q", "4k3/P7/8/8/8/8/8/4K3 w - - 0 1", 8, 0, Move.FLAG_PROMO_Q),
            new Case("white quiet promo N", "4k3/P7/8/8/8/8/8/4K3 w - - 0 1", 8, 0, Move.FLAG_PROMO_N),
            new Case("white capture promo R", "1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", 8, 1, Move.FLAG_PROMO_R),
            new Case("black capture promo B", "4k3/8/8/8/8/8/p7/1R2K3 b - - 0 1", 48, 57, Move.FLAG_PROMO_B)
    );

    @Test
    void fusedOnMakeMatchesFreshResetAcrossAllRareMoveTypes() {
        NnueNetwork network = TestNetworks.synthetic(256, 127, 64, 20);
        NnueEvaluator inc = new NnueEvaluator(network);
        NnueEvaluator ref = new NnueEvaluator(network);
        int[] buf = new int[256];

        for (Case c : CASES) {
            Board board = new Board(c.fen());
            board.setSearchMode(true);
            int target = Move.of(c.from(), c.to(), c.flag());
            int count = MovesGenerator.generate(board, buf);
            boolean found = false;
            for (int i = 0; i < count; i++) {
                found |= buf[i] == target;
            }
            assertTrue(found, "move must be legal: " + c.label());

            inc.reset(board);
            board.makeMove(target);
            inc.onMake(board, target, board.lastCapturedPiece());
            ref.reset(board);

            assertArrayEquals(ref.currentAccumulator(Piece.White), inc.currentAccumulator(Piece.White),
                    "white accumulator mismatch: " + c.label());
            assertArrayEquals(ref.currentAccumulator(Piece.Black), inc.currentAccumulator(Piece.Black),
                    "black accumulator mismatch: " + c.label());
        }
    }
}
