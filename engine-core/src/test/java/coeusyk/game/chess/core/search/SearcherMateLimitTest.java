package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** {@link Searcher#setMateLimit}: when a mate score ends the iterative deepening loop. */
class SearcherMateLimitTest {
    private static final int MATE_SCORE = 100_000;
    private static final int STOP_DEPTH = 9;
    private static final String MATE_IN_ONE = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1";
    private static final String MATE_IN_TWO = "2brrb2/8/p7/7Q/1p1kpPp1/1P1pN1K1/3P4/8 w - - 0 1";
    private static final String MATE_IN_THREE = "1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1";

    /** The result of a search that a test aborts once the iteration of {@code stopDepth} has been reported. */
    private static SearchResult search(String fen, int mateLimit, int stopDepth) {
        Searcher searcher = new Searcher();
        searcher.setMateLimit(mateLimit);
        AtomicBoolean abort = new AtomicBoolean(false);
        return searcher.iterativeDeepening(new Board(fen), 40, abort::get, abort::get,
                info -> { if (info.depth() >= stopDepth) abort.set(true); });
    }

    private static SearchResult search(String fen, int mateLimit) {
        return search(fen, mateLimit, STOP_DEPTH);
    }

    private static int mateDistancePlies(int score) {
        return MATE_SCORE - score;
    }

    @Test
    void anAchievedMateEndsTheSearchBeforeTheAbort() {
        for (Object[] c : new Object[][] {{MATE_IN_ONE, 1, 1}, {MATE_IN_TWO, 2, 3}, {MATE_IN_THREE, 3, 5}}) {
            SearchResult result = search((String) c[0], (int) c[1]);
            assertFalse(result.aborted(), "the mate in " + c[1] + " did not end the search by itself");
            assertTrue(result.depthReached() < STOP_DEPTH, "searched to " + result.depthReached());
            assertEquals(c[2], mateDistancePlies(result.scoreCp()), "mate in " + c[1] + " plies");
        }
    }

    @Test
    void aLongerMateDoesNotEndTheSearch() {
        // The default search ends where the mate in 3 is first found. With a limit of 2 moves that is not a proof, so
        // the search must go on past that depth, up to the abort two iterations later. This kills a threshold of
        // 2N + 1 plies (a mate in 3 is 5 plies and would be accepted for N = 2). A threshold of 2N plies is equivalent
        // to 2N - 1, because a mate for the side to move always has an odd distance in plies.
        int foundAt = search(MATE_IN_THREE, 0).depthReached();
        SearchResult result = search(MATE_IN_THREE, 2, foundAt + 2);
        assertTrue(result.depthReached() >= foundAt + 1, "ended at depth " + result.depthReached() + ", found at " + foundAt);
        assertEquals(5, mateDistancePlies(result.scoreCp()), "the score must still be the mate in 3, never a shorter claim");
    }

    @Test
    void theDefaultStillEndsAtTheFirstMateOfAnyLength() {
        SearchResult result = search(MATE_IN_THREE, 0);
        assertFalse(result.aborted());
        assertTrue(result.depthReached() < STOP_DEPTH);
    }

    @Test
    void aMateAgainstTheSideToMoveIsNeverAProof() {
        // After the key move of the mate in 2, black is mated in 1 whatever it plays.
        Board board = new Board(MATE_IN_TWO);
        Searcher first = new Searcher();
        first.setMateLimit(2);
        board.makeMove(first.iterativeDeepening(new Board(MATE_IN_TWO), 40, () -> false).bestMove());
        String mated = board.toFen();

        SearchResult result = search(mated, 5);
        assertEquals(-(MATE_SCORE - 2), result.scoreCp(), "black is mated in 1 move: " + mated);
        assertTrue(result.aborted() || result.depthReached() >= STOP_DEPTH,
                "a mate against the side to move ended the search at depth " + result.depthReached());
    }
}
