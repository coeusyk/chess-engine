package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The continuation part of {@link QuietHistory}: its index, its bound and reset, and what it may change in the order. */
class ContinuationHistoryTest {

    private static final int KEYS = QuietHistory.KEYS;
    private static final int NO_MOVE = QuietHistory.NO_MOVE;
    private static final String MIDDLEGAME = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
    private static final String CAPTURES_AND_QUIETS = "4k3/8/4p3/3p4/4P3/8/3Q4/4K3 w - - 0 1";

    @Test
    void everyColouredPieceAndSquareHasItsOwnKey() {
        Set<Integer> keys = new HashSet<>();
        for (int color : new int[]{Piece.White, Piece.Black}) {
            for (int type = Piece.Pawn; type <= Piece.King; type++) {
                for (int square = 0; square < 64; square++) {
                    int key = QuietHistory.key(color | type, square);
                    assertTrue(key >= 0 && key < KEYS, "key " + key);
                    assertTrue(keys.add(key), "repeated key " + key);
                }
            }
        }
        assertEquals(KEYS, keys.size());
    }

    @Test
    void updatesReachOnlyTheTwoPredecessorsAndStayInsideTheBound() {
        QuietHistory history = new QuietHistory();
        Board board = new Board();
        int move = quiet(board, 62, 45); // Ng1-f3
        int previous = QuietHistory.key(Piece.Black | Piece.Pawn, 27);
        int own = QuietHistory.key(Piece.White | Piece.Pawn, 36);
        int key = QuietHistory.key(board.getPiece(62), 45);

        for (int i = 0; i < 500; i++) {
            history.rewardContinuation(board, move, previous, own, 12);
        }
        short[] table = history.continuation();
        assertTrue(table[previous * KEYS + key] > 16_000 && table[previous * KEYS + key] <= 16_384);
        assertEquals(table[previous * KEYS + key], table[own * KEYS + key]);
        assertEquals(2, written(table), "no other entry may change");

        for (int i = 0; i < 1000; i++) {
            history.penalizeContinuation(board, move, previous, own, 12);
        }
        assertTrue(table[previous * KEYS + key] < -16_000 && table[previous * KEYS + key] >= -16_384);
    }

    @Test
    void aMissingPredecessorIsNeitherWrittenNorRead() {
        QuietHistory history = new QuietHistory();
        Board board = new Board();
        int move = quiet(board, 62, 45);
        history.rewardContinuation(board, move, NO_MOVE, NO_MOVE, 12);
        assertEquals(0, written(history.continuation()));

        int own = QuietHistory.key(Piece.White | Piece.Pawn, 36);
        history.rewardContinuation(board, move, NO_MOVE, own, 12);
        assertEquals(1, written(history.continuation()), "after a null move only the own earlier move counts");

        int[] expected = order(board, history, null, NO_MOVE, NO_MOVE);
        int[] actual = order(board, history, history.continuation(), NO_MOVE, NO_MOVE);
        for (int i = 0; i < expected.length; i++) {
            assertEquals(expected[i], actual[i], "without a predecessor the order is the order of the quiet history");
        }
    }

    @Test
    void clearForgetsTheContinuationToo() {
        QuietHistory history = new QuietHistory();
        Board board = new Board();
        history.clear(); // nothing allocated yet
        history.rewardContinuation(board, quiet(board, 62, 45), 5, 6, 8);
        assertTrue(written(history.continuation()) > 0);
        history.clear();
        assertEquals(0, written(history.continuation()));
    }

    @Test
    void aGoodContinuationRaisesAQuietButNeverAboveAKillerOrACapture() {
        Board board = new Board(CAPTURES_AND_QUIETS);
        QuietHistory history = new QuietHistory();
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        int wanted = find(board, moves, count, 60, 61); // Ke1-f1
        int killer = find(board, moves, count, 60, 59); // Ke1-d1
        int previous = QuietHistory.key(Piece.Black | Piece.Pawn, 27);
        int own = QuietHistory.key(Piece.White | Piece.Pawn, 36);
        for (int i = 0; i < 500; i++) {
            history.rewardContinuation(board, wanted, previous, own, 12);
        }
        int[][] killers = new int[128][2];
        killers[2][0] = killer;

        MoveOrderer orderer = new MoveOrderer();
        orderer.orderMoves(board, moves, count, 2, Move.NONE, killers, history.table(), history.continuation(), previous, own);
        int wantedAt = indexOf(moves, count, wanted);
        int killerAt = indexOf(moves, count, killer);
        assertTrue(killerAt < wantedAt, "a killer stays ahead");
        for (int i = 0; i < count; i++) {
            boolean capture = board.getPiece(Move.to(moves[i])) != Piece.None;
            boolean losing = capture && orderer.scoringBufferForPly(2)[i] < 0;
            if (capture && !losing) {
                assertTrue(i < wantedAt, "a capture that does not lose material stays ahead");
            } else if (i != killerAt && i != wantedAt) {
                assertTrue(i > wantedAt, "every other quiet and every losing capture comes later");
            }
        }
    }

    @Test
    void eachEarlierMoveCountsAloneAndAMissingOneChangesNothing() {
        Board board = new Board(CAPTURES_AND_QUIETS);
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        int wanted = find(board, moves, count, 60, 61);
        int secondKiller = find(board, moves, count, 60, 59);
        int previous = QuietHistory.key(Piece.Black | Piece.Pawn, 27);
        int own = QuietHistory.key(Piece.White | Piece.Pawn, 36);
        QuietHistory history = new QuietHistory();
        history.penalizeContinuation(board, wanted, NO_MOVE, NO_MOVE, 12);
        history.rewardContinuation(board, wanted, NO_MOVE, NO_MOVE, 12);
        assertEquals(0, written(history.continuation()), "nothing is written without an earlier move");
        for (int i = 0; i < 500; i++) {
            history.reward(board, wanted, 12);
            history.rewardContinuation(board, wanted, previous, NO_MOVE, 12);
            history.penalizeContinuation(board, wanted, NO_MOVE, own, 12);
        }
        int[][] killers = new int[128][2];
        killers[2][1] = secondKiller;
        int plain = scoreAfterOrdering(board, history, killers, wanted, NO_MOVE, NO_MOVE);
        int afterPrevious = scoreAfterOrdering(board, history, killers, wanted, previous, NO_MOVE);
        int afterOwn = scoreAfterOrdering(board, history, killers, wanted, NO_MOVE, own);
        assertTrue(plain > 0 && afterPrevious > plain && afterOwn < plain, plain + " " + afterPrevious + " " + afterOwn);
        assertEquals(afterPrevious + afterOwn - plain, scoreAfterOrdering(board, history, killers, wanted, previous, own));

        for (int i = 0; i < 1_000; i++) {
            history.rewardContinuation(board, wanted, NO_MOVE, own, 12);
        }
        assertTrue(scoreAfterOrdering(board, history, killers, wanted, previous, own)
                < scoreAfterOrdering(board, history, killers, secondKiller, previous, own),
                "all three histories at their best stay below the second killer");
    }

    private static int scoreAfterOrdering(Board board, QuietHistory history, int[][] killers, int move, int previous, int own) {
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        MoveOrderer orderer = new MoveOrderer();
        orderer.orderMoves(board, moves, count, 2, Move.NONE, killers, history.table(), history.continuation(), previous, own);
        return orderer.scoringBufferForPly(2)[indexOf(moves, count, move)];
    }

    @Test
    void theWorstQuietStaysAboveALosingCapture() {
        Board board = new Board(CAPTURES_AND_QUIETS);
        QuietHistory history = new QuietHistory();
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        int bad = find(board, moves, count, 60, 61);
        int previous = QuietHistory.key(Piece.Black | Piece.Pawn, 27);
        int own = QuietHistory.key(Piece.White | Piece.Pawn, 36);
        for (int i = 0; i < 500; i++) {
            history.penalize(board, bad, 12);
            history.penalizeContinuation(board, bad, previous, own, 12);
        }
        MoveOrderer orderer = new MoveOrderer();
        orderer.orderMoves(board, moves, count, 2, Move.NONE, new int[128][2], history.table(), history.continuation(),
                previous, own);
        int badAt = indexOf(moves, count, bad);
        int losingAt = indexOf(moves, count, find(board, moves, count, 51, 27)); // Qd2xd5, defended by e6
        assertTrue(orderer.scoringBufferForPly(2)[losingAt] < 0, "the queen capture loses material");
        assertTrue(badAt < losingAt);
    }

    @Test
    void aSearchFillsBothOffsetsAndOnlyPossibleEntries() {
        QuietHistory history = new QuietHistory();
        search(MIDDLEGAME, history, SearchSwitches.production(), 9);
        short[] table = history.continuation();
        int previousOffset = 0;
        int ownOffset = 0;
        for (int i = 0; i < table.length; i++) {
            if (table[i] == 0) {
                continue;
            }
            int earlier = i / KEYS;
            int current = i % KEYS;
            boolean sameColor = earlier / 384 == current / 384;
            if (sameColor) {
                ownOffset++;
            } else {
                previousOffset++;
            }
            // Square 0 is a8. A pawn never arrives on its own first two ranks, and a quiet that is recorded is no promotion.
            assertPawnSquarePossible(earlier, true);
            assertPawnSquarePossible(current, false);
        }
        assertTrue(previousOffset > 0, "one ply back: the opponent's move, so the colours differ");
        assertTrue(ownOffset > 0, "two plies back: the own move, so the colours agree");
    }

    /**
     * The search tells its evaluator about every made and unmade move, null moves included. This evaluator keeps its own
     * record of the line and compares it with the keys of the search at every null move, where the line is always the line
     * of the main search. Root moves, singular searches, promotions and earlier null moves all lie on such lines.
     */
    @Test
    void theKeysOfTheLineAreTheMovesThatWereMade() {
        Searcher searcher = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
        LineRecorder recorder = new LineRecorder(searcher);
        searcher.setEvaluatorStrategy(recorder);
        searcher.setTranspositionTableSizeMb(16);
        // The second position has promotions close to the root.
        for (String fen : new String[]{MIDDLEGAME, "3rk3/1P3ppp/8/8/3p4/8/5PPP/1R4K1 w - - 0 1"}) {
            Board board = new Board(fen);
            board.setSearchMode(true);
            searcher.searchDepth(board, 11);
        }
        assertTrue(recorder.compared > 1_000, "null moves compared: " + recorder.compared);
        assertTrue(recorder.promotions > 0, "promotions on a compared line: " + recorder.promotions);
        assertTrue(searcher.singularExtensionsAppliedForTesting() > 0, "the searches must reach singular searches");
    }

    private static final class LineRecorder implements EvaluatorStrategy {
        private final EvaluatorStrategy classical = new ClassicalEvaluator();
        private final Searcher searcher;
        private final int[] line = new int[512];
        private final boolean[] promotion = new boolean[512];
        private int size;
        private long compared;
        private long promotions;

        LineRecorder(Searcher searcher) {
            this.searcher = searcher;
        }

        @Override
        public int evaluate(Board board) {
            return classical.evaluate(board);
        }

        @Override
        public void onMake(Board board, int move, int capturedPiece) {
            int piece = board.getPiece(Move.to(move));
            promotion[size] = Move.isPromotion(move);
            if (promotion[size]) {
                piece = Piece.color(piece) | Piece.Pawn;
            }
            line[size++] = QuietHistory.key(piece, Move.to(move));
        }

        @Override
        public void onUnmake() {
            size--;
        }

        @Override
        public void onMakeNull() {
            int[] keys = searcher.lineKeysForTesting();
            line[size] = NO_MOVE;
            promotion[size++] = false;
            for (int ply = 0; ply < size; ply++) {
                assertEquals(line[ply], keys[ply], "key at ply " + ply + " of " + size);
                promotions += promotion[ply] ? 1 : 0;
            }
            compared++;
        }

        @Override
        public void onUnmakeNull() {
            size--;
        }
    }

    @Test
    void theSwitchedOffFeatureAllocatesNothingAndIgnoresAFilledTable() {
        QuietHistory unused = new QuietHistory();
        SearchResult off = search(MIDDLEGAME, unused, SearchSwitches.withOff(SearchSwitches.Feature.CONT_HIST), 8);
        assertNull(unused.continuationForTesting(), "the table is only created for a search that uses it");

        QuietHistory filled = new QuietHistory();
        java.util.Arrays.fill(filled.continuation(), (short) 12_345);
        SearchResult offFilled = search(MIDDLEGAME, filled, SearchSwitches.withOff(SearchSwitches.Feature.CONT_HIST), 8);
        assertEquals(off.nodesVisited(), offFilled.nodesVisited());
        assertEquals(off.scoreCp(), offFilled.scoreCp());

        QuietHistory used = new QuietHistory();
        search(MIDDLEGAME, used, SearchSwitches.production(), 8);
        assertNotNull(used.continuationForTesting());
        assertFalse(written(used.continuation()) == 0);
    }

    @Test
    void twoSearchersWithTheirOwnHistoryDoNotShareEntries() {
        QuietHistory first = new QuietHistory();
        QuietHistory second = new QuietHistory();
        search(MIDDLEGAME, first, SearchSwitches.production(), 6);
        assertTrue(written(first.continuation()) > 0);
        assertEquals(0, written(second.continuation()));
    }

    private static void assertPawnSquarePossible(int key, boolean promotionAllowed) {
        int type = key % 384 / 64 + 1;
        int rankFromTop = key % 64 / 8;
        if (type != Piece.Pawn) {
            return;
        }
        boolean white = key < 384;
        int steps = white ? 7 - rankFromTop : rankFromTop; // 0 is the own back rank
        assertTrue(steps >= 2 && (promotionAllowed || steps <= 6), "impossible pawn target, key " + key);
    }

    private static SearchResult search(String fen, QuietHistory history, SearchSwitches switches, int depth) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        searcher.setQuietHistory(history);
        Board board = new Board(fen);
        board.setSearchMode(true);
        return searcher.searchDepth(board, depth);
    }

    private static int[] order(Board board, QuietHistory history, short[] continuation, int previous, int own) {
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        new MoveOrderer().orderMoves(board, moves, count, 2, Move.NONE, new int[128][2], history.table(), continuation,
                previous, own);
        return java.util.Arrays.copyOf(moves, count);
    }

    private static int quiet(Board board, int from, int to) {
        int[] moves = new int[256];
        return find(board, moves, MovesGenerator.generate(board, moves), from, to);
    }

    private static int find(Board board, int[] moves, int count, int from, int to) {
        for (int i = 0; i < count; i++) {
            if (Move.from(moves[i]) == from && Move.to(moves[i]) == to) {
                return moves[i];
            }
        }
        throw new AssertionError("no move " + from + "-" + to + " in " + board.toFen());
    }

    private static int indexOf(int[] moves, int count, int move) {
        for (int i = 0; i < count; i++) {
            if (moves[i] == move) {
                return i;
            }
        }
        throw new AssertionError("move not in the list");
    }

    private static int written(short[] table) {
        int n = 0;
        for (short entry : table) {
            if (entry != 0) {
                n++;
            }
        }
        return n;
    }
}
