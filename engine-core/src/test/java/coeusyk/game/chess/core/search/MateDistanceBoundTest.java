package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.util.ArrayList;
import java.util.List;

import static coeusyk.game.chess.core.search.Searcher.MATE_SCORE;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The bounds that follow from the distance to mate. A node at ply p scores between -MATE_SCORE + p (mated here) and
 * MATE_SCORE - p - 1 (mate with the next move), and a move that gives no check scores at most MATE_SCORE - p - 3. The
 * tests run one node at ply {@link #PLY} with a chosen window, which is what a parent does after it has seen a mate.
 */
class MateDistanceBoundTest {

    private static final int PLY = 4;
    private static final int INFINITE = 1_000_000;
    /** The score of a mate with the next move, seen from the node at {@link #PLY}. */
    private static final int MATE_NOW = MATE_SCORE - PLY - 1;
    /** The score of the node at {@link #PLY} when it is already checkmated. */
    private static final int MATED_NOW = -MATE_SCORE + PLY;

    private static final String MATE_IN_ONE = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1";
    private static final String CHECKMATED = "R5k1/5ppp/8/8/8/8/8/6K1 b - - 0 1";
    /** Black's only move is Kg8, and Ra8 then mates. */
    private static final String MATED_NEXT_MOVE = "7k/8/6K1/8/8/8/8/R7 b - - 1 1";
    /** Mate in two by the quiet Kg6 or Kf7. The two checks, Ra8 and Rh1, do not mate in two. */
    private static final String QUIET_MATE_IN_TWO = "7k/8/5K2/8/8/8/8/R7 w - - 0 1";

    /** Late move reductions are off, so that a node reports what is in its tree at the depth given. */
    private static Searcher searcher() {
        return new Searcher(true, true, true, false);
    }

    private static int node(Searcher searcher, String fen, int depth, int alpha, int beta) {
        return searcher.searchNodeForTesting(new Board(fen), depth, PLY, alpha, beta);
    }

    // ---- exactness: these hold with and without the bounds ----

    @Test
    void aMateWithTheNextMoveIsFoundWhenTheWindowStartsJustBelowIt() {
        assertEquals(MATE_NOW, node(searcher(), MATE_IN_ONE, 2, MATE_NOW - 1, INFINITE));
    }

    @Test
    void aNodeThatIsCheckmatedSaysSoWhenTheWindowEndsJustAboveIt() {
        assertEquals(MATED_NOW, node(searcher(), CHECKMATED, 2, -INFINITE, MATED_NOW + 1));
    }

    @Test
    void aFasterMateAgainstTheNodeIsSeenWhenASlowerOneIsInHand() {
        // The window says that a sibling is mated two plies later than this node. This node is mated sooner.
        assertEquals(MATED_NOW + 2, node(searcher(), MATED_NEXT_MOVE, 4, -INFINITE, MATED_NOW + 3));
    }

    @Test
    void aQuietMoveThatMatesInTwoIsSearchedWhileItCanStillRaiseAlpha() {
        int mateInTwo = MATE_NOW - 2;
        assertEquals(mateInTwo, node(searcher(), QUIET_MATE_IN_TWO, 6, mateInTwo - 1, INFINITE));
    }

    @Test
    void aNodeNeverClaimsLessThanAQuietMoveItDidNotSearchIsWorth() {
        // Alpha is the score of the quiet mate in two, so only the checks have to be searched. The table holds a bound
        // that makes each of them look like an ordinary advantage. The node is worth the mate, so that advantage must
        // not be reported as its upper bound.
        TranspositionTable table = new TranspositionTable(1);
        Board board = new Board(QUIET_MATE_IN_TWO);
        for (Move move : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
            board.makeMove(move);
            if (board.isActiveColorInCheck()) {
                table.store(board.getZobristHash(), Move.NONE, 30, -500, TTBound.LOWER_BOUND);
            }
            board.unmakeMove();
        }
        Searcher searcher = searcher();
        searcher.setSharedTranspositionTable(table);

        int mateInTwo = MATE_NOW - 2;
        assertEquals(mateInTwo, node(searcher, QUIET_MATE_IN_TWO, 6, mateInTwo, INFINITE));
    }

    @Test
    void theSecondLineOfMultiPvIsTheLongerMateAndBothLinesEndInMate() {
        String fen = "7k/8/6K1/8/8/8/8/R7 w - - 0 1"; // Ra8 mates at once, Kf7 mates in two
        Searcher searcher = searcher();
        searcher.setMultiPV(2);
        List<IterationInfo> lines = new ArrayList<>();
        searcher.iterativeDeepening(new Board(fen), 6, 6, () -> false, () -> false, lines::add);

        assertEquals(2, lines.size());
        assertEquals(MATE_SCORE - 1, lines.get(0).scoreCp());
        assertEquals(MATE_SCORE - 3, lines.get(1).scoreCp());
        for (IterationInfo line : lines) {
            Board board = new Board(fen);
            for (Move move : line.pv()) {
                board.makeMove(move);
            }
            assertEquals(MATE_SCORE - line.scoreCp(), line.pv().size(), "length of line " + line.multipv());
            assertTrue(board.isCheckmate(), "line " + line.multipv() + " ends in " + board.toFen());
        }
    }

    // ---- cost: these need the bounds ----

    /**
     * The start position has no checking move. No score in the window can be reached: the node can neither mate soon
     * enough nor be mated any sooner, so it is answered with no search below it and nothing is stored.
     */
    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            mate with the next move is already in hand | 99995    | 1000000
            being mated here already fails high        | -1000000 | -99996
            only a check could still raise alpha       | 99993    | 1000000
            """)
    void aNodeThatCannotChangeTheResultCostsOneCall(String why, int alpha, int beta) {
        Searcher searcher = searcher();
        TranspositionTable table = new TranspositionTable(1);
        searcher.setSharedTranspositionTable(table);
        SearchNodeBudget calls = SearchNodeBudget.unshared(1_000_000);
        searcher.setNodeBudget(calls);
        Board board = new Board();

        int score = searcher.searchNodeForTesting(board, 4, PLY, alpha, beta);

        assertEquals(alpha == -INFINITE ? beta : alpha, score, why);
        assertEquals(1, calls.nodesConsumed(), why);
        assertEquals(TranspositionTable.MISS, table.probeData(board.getZobristHash()), why);
    }

    /**
     * The quiet moves are skipped, so the node's value is its alpha. At depth 1 the checks score near the static value,
     * far below it, and at depth 6 the bound two plies below answers each of them with alpha itself. Either way the
     * value says nothing about the position.
     */
    @ParameterizedTest
    @ValueSource(ints = {1, 6})
    void aScoreTakenFromTheWindowIsNotLearnedByTheCorrectionHistory(int depth) {
        Searcher searcher = searcher();
        int mateInTwo = MATE_NOW - 2;

        assertEquals(mateInTwo, node(searcher, QUIET_MATE_IN_TWO, depth, mateInTwo, INFINITE));
        assertFalse(searcher.correctionHistoryWrittenForTesting());
    }

    /**
     * A child closed by the node bound, or one that skipped every move, returns its alpha. The nodes above take their
     * score from it, so what they would learn is a window and not their own position.
     */
    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            a child closed by the node bound cuts the node | 4 | -99995 | -99994
            a child that skipped every move cuts the node  | 4 | -99993 | -99992
            the node fails low on such a value two plies up | 3 |  99992 |  99993
            """)
    void aMateValueTakenFromAWindowBelowIsNotLearnedByTheCorrectionHistory(String why, int ply, int alpha, int beta) {
        Searcher searcher = searcher();

        int score = searcher.searchNodeForTesting(new Board(), 3, ply, alpha, beta);

        assertEquals(ply == PLY ? beta : alpha, score, why);
        assertFalse(searcher.correctionHistoryWrittenForTesting(), why);
    }
}
