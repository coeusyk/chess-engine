package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Arrays;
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
            only a check, one ply above that threshold | 99994    | 1000000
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
            a child closed by the node bound cuts the node   | 4 | 3 | -99995 | -99994
            a child that skipped every move cuts the node    | 4 | 3 | -99993 | -99992
            the node fails low on such a value two plies up  | 3 | 3 |  99992 |  99993
            the node fails low on such a value four plies up | 3 | 5 |  99990 |  99991
            """)
    void aMateValueTakenFromAWindowBelowIsNotLearnedByTheCorrectionHistory(
            String why, int ply, int depth, int alpha, int beta) {
        Searcher searcher = searcher();

        int score = searcher.searchNodeForTesting(new Board(), depth, ply, alpha, beta);

        assertEquals(ply == PLY ? beta : alpha, score, why);
        assertFalse(searcher.correctionHistoryWrittenForTesting(), why);
    }

    /**
     * The other side of the rule above: a mate the node finds inside its window is its own value, and it is learned as
     * before. One row mates, the other is mated. The entry read is the one of the side to move at the node.
     */
    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            the node mates with its next move | 6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1 | 0 | 1 | 99995
            the node is mated two plies later | 7k/8/6K1/8/8/8/8/R7 b - - 1 1     | 1 | 2 | -99994
            """)
    void aMateFoundInsideTheWindowIsStillLearnedByTheCorrectionHistory(
            String why, String fen, int side, int depth, int mateScore) throws ReflectiveOperationException {
        Searcher searcher = searcher();

        assertEquals(mateScore, node(searcher, fen, depth, -INFINITE, INFINITE), why);

        Field field = Searcher.class.getDeclaredField("correctionHistory");
        field.setAccessible(true);
        int[] learned = ((int[][]) field.get(searcher))[side];
        assertTrue(Arrays.stream(learned).anyMatch(value -> Integer.signum(value) == Integer.signum(mateScore)), why);
    }

    /** The checks were searched and the quiet mate was not, so the entry may only say that the node is worth no more. */
    @Test
    void aFlooredNodeThatSearchedItsChecksStoresAnUpperBound() {
        Searcher searcher = searcher();
        TranspositionTable table = new TranspositionTable(1);
        searcher.setSharedTranspositionTable(table);
        int mateInTwo = MATE_NOW - 2;

        node(searcher, QUIET_MATE_IN_TWO, 1, mateInTwo, INFINITE);

        long entry = table.probeData(new Board(QUIET_MATE_IN_TWO).getZobristHash());
        assertEquals(TTBound.UPPER_BOUND, TranspositionTable.boundOf(entry));
        assertEquals(Searcher.scoreToTT(mateInTwo, PLY), TranspositionTable.scoreOf(entry));
    }

    /** White can take on d5 and promote on b8, and none of that checks: at the move bound it is all skipped. */
    @Test
    void aCaptureOrPromotionThatGivesNoCheckIsSkippedToo() {
        Searcher searcher = searcher();
        SearchNodeBudget calls = SearchNodeBudget.unshared(1_000_000);
        searcher.setNodeBudget(calls);

        int score = node(searcher, "8/1P6/7k/3p4/8/2N5/8/K7 w - - 0 1", 4, MATE_NOW - 2, INFINITE);

        assertEquals(MATE_NOW - 2, score);
        assertEquals(1, calls.nodesConsumed());
    }

    /** f5xg6 en passant is the only mate. It is a check, so the move bound must not skip it. */
    @Test
    void aMateByEnPassantIsFoundWhenAlphaHasReachedTheMoveBound() {
        String fen = "6nr/7k/R7/5Pp1/8/8/1B6/2B1K3 w - g6 0 1";

        assertEquals(MATE_NOW, node(searcher(), fen, 2, MATE_NOW - 2, INFINITE));
    }

    /**
     * The window is open when the node is entered. The first move, Kg6, mates in two and raises alpha to the move bound,
     * so the quiet moves after it are skipped and the position after Ra2 is never reached.
     */
    @Test
    void aQuietMoveIsSkippedOnceAnEarlierMoveHasRaisedAlphaToTheMoveBound() {
        Board board = new Board(QUIET_MATE_IN_TWO);
        TranspositionTable table = new TranspositionTable(1);
        // An entry too shallow to answer the node, which only puts Kg6 (f6 to g6) first.
        table.store(board.getZobristHash(), Move.of(21, 22), 0, 0, TTBound.LOWER_BOUND);
        Searcher searcher = searcher();
        searcher.setSharedTranspositionTable(table);

        assertEquals(MATE_NOW - 2, node(searcher, QUIET_MATE_IN_TWO, 4, 0, INFINITE));
        board.makeMove(Move.of(56, 48)); // Ra2
        assertEquals(TranspositionTable.MISS, table.probeData(board.getZobristHash()));
    }
}
