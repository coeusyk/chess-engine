package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A node with one legal move is not ordered, so the ordering score that decides "losing capture" used to be whatever an
 * earlier node at the same ply had written. A negative leftover pruned the node's only legal capture, and the node failed
 * low without searching anything (issue #415).
 */
class ForcedSingleCaptureTest {

    /** White has exactly three captures and each loses material, so ordering this node leaves a negative score. */
    private static final String THREE_LOSING_CAPTURES = "1r5k/8/8/8/8/p5pp/P5pp/K5nQ w - - 0 1";

    /** White is not in check and has one legal move, which takes an undefended rook and leaves bare kings (a draw). */
    private static final String ONLY_CAPTURE_WINS_A_ROOK = "7k/8/8/8/8/8/1r6/K7 w - - 0 1";

    @Test
    void theOnlyLegalCaptureIsSearchedAfterAnEarlierNodeLeftANegativeScore() throws Exception {
        Searcher searcher = new Searcher();
        assertEquals(1, MovesGenerator.generate(board(ONLY_CAPTURE_WINS_A_ROOK), new int[256]));

        alphaBeta(searcher, board(THREE_LOSING_CAPTURES), 1, -30_000, 30_000);
        assertTrue(scoreSlotAtPlyOne(searcher) < 0, "the setup must leave a negative score at ply 1");

        // A zero window below the draw: only searching the capture can fail high.
        int score = alphaBeta(searcher, board(ONLY_CAPTURE_WINS_A_ROOK), 2, -300, -299);

        assertTrue(score >= -299, "the only legal move was not searched, the node returned " + score);
    }

    /**
     * The same defect seen from the root. Black mates in 9 plies (confirmed by an exhaustive search without pruning).
     * Before the fix one node inside this depth 6 search pruned White's only move, Kxg3, and the root reported +1700.
     * The expected score pins this search shape: a later pruning change may move the depth at which the mate is seen.
     */
    @Test
    void thePrunedForcedCaptureHidAMateFromTheRoot() {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(1);

        SearchResult result = searcher.searchDepth(board("8/8/2r5/2n5/6K1/8/k7/7r b - - 0 1"), 6);

        assertEquals(99_991, result.scoreCp());
    }

    private static Board board(String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return board;
    }

    private static int scoreSlotAtPlyOne(Searcher searcher) throws Exception {
        Field orderer = Searcher.class.getDeclaredField("moveOrderer");
        orderer.setAccessible(true);
        return ((MoveOrderer) orderer.get(searcher)).scoringBufferForPly(1)[0];
    }

    private static int alphaBeta(Searcher searcher, Board board, int depth, int alpha, int beta) throws Exception {
        Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class, boolean.class);
        alphaBeta.setAccessible(true);
        return (int) alphaBeta.invoke(searcher, board, depth, 1, alpha, beta,
                (BooleanSupplier) () -> false, false, 0, 0, false, false);
    }
}
