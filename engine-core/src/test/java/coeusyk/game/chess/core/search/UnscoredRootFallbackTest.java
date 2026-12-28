package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The answer of a search that scored no root move (#601): the move the root searches first, by the root's own ordering,
 * and not the first move in generation order. Every stop here is a supplier or a budget, so no test depends on how fast
 * the machine runs.
 * <p>
 * The tests that require the ordering fail on a417664c, which answers with the first generated move: the two table move
 * tests, the ordered capture through each of its three stops (hard stop, expired clock, node budget), searchmoves over
 * the ordered capture, the table move that is not legal here and the two cuts inside the first root move. The rest are
 * guards: a terminal root, searchmoves against an excluded table move, move ordering switched off, a reused Searcher
 * and a later search keep what a417664c did, and a quiet first move is still the answer after the quiet history it
 * filled would rank other moves ahead of it.
 */
class UnscoredRootFallbackTest {

    /** White to move. The first generated move is a knight move; the pawn can take the queen. */
    private static final String QUEEN_EN_PRISE = "4k3/8/8/N2q4/4P3/8/8/4K3 w - - 0 1";
    private static final String KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";
    private static final BooleanSupplier NEVER = () -> false;
    private static final BooleanSupplier EXPIRED = () -> true;

    private static String square(int square) {
        return "" + (char) ('a' + square % 8) + (8 - square / 8);
    }

    private static String name(Move move) {
        if (move == null) {
            return "0000";
        }
        String reaction = move.reaction == null || !move.reaction.startsWith("promote-")
                ? "" : move.reaction.substring("promote-".length());
        return square(move.startSquare) + square(move.targetSquare) + reaction;
    }

    private static List<Move> legal(Board board) {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        return moves;
    }

    private static Move find(Board board, String name) {
        return legal(board).stream().filter(m -> name(m).equals(name)).findFirst()
                .orElseThrow(() -> new AssertionError(name + " is not legal in " + board.toFen()));
    }

    private static String firstGenerated(Board board) {
        return name(legal(board).get(0));
    }

    private static TranspositionTable tableWith(Board board, int packedMove) {
        TranspositionTable table = new TranspositionTable(1);
        table.store(board.getZobristHash(), packedMove, 8, 25, TTBound.EXACT);
        return table;
    }

    private static SearchResult unsearched(Searcher searcher, Board board) {
        SearchResult result = searcher.iterativeDeepening(board, 64, NEVER, EXPIRED, null);
        assertEquals(0, result.depthReached());
        return result;
    }

    @Test
    void anExpiredLimitAnswersWithTheTableMove() {
        Board board = new Board();
        assertNotEquals("g1f3", firstGenerated(board));
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(tableWith(board, find(board, "g1f3").pack()));

        assertEquals("g1f3", name(unsearched(searcher, board).bestMove()));
    }

    @Test
    void theTableMoveOfTheSearchTwoPliesEarlierIsTheAnswer() {
        TranspositionTable table = new TranspositionTable(16);
        table.incrementGeneration();
        Searcher earlier = new Searcher();
        earlier.setSharedTranspositionTable(table);
        Board board = new Board(KIWIPETE);
        SearchResult previous = earlier.iterativeDeepening(board, 6);
        board.makeMove(previous.principalVariation().get(0));
        board.makeMove(previous.principalVariation().get(1));
        long data = table.probeData(board.getZobristHash());
        assertTrue(data != TranspositionTable.MISS && TranspositionTable.bestMoveOf(data) != Move.NONE,
                "the earlier search must have left a root entry for this test to mean anything");
        int packed = TranspositionTable.bestMoveOf(data);
        String tableMove = name(new Move(Move.from(packed), Move.to(packed), Move.reactionOf(packed)));
        assertNotEquals(tableMove, firstGenerated(board));

        table.incrementGeneration();
        Searcher now = new Searcher();
        now.setSharedTranspositionTable(table);

        assertEquals(tableMove, name(unsearched(now, board).bestMove()));
    }

    @Test
    void anExpiredLimitWithoutATableEntryAnswersWithTheOrderedCapture() {
        Board board = new Board(QUEEN_EN_PRISE);
        assertNotEquals("e4d5", firstGenerated(board));

        assertEquals("e4d5", name(unsearched(new Searcher(), board).bestMove()));
    }

    @Test
    void anExpiredClockAnswersWithTheOrderedCaptureToo() {
        TimeManager clock = new TimeManager();
        clock.configureClock(Piece.White, 3_600_000L, 3_600_000L, 0L, 0L, 0);
        clock.markRequestReceived(System.nanoTime() - 3_600_000L * 1_000_000L);

        SearchResult result = new Searcher()
                .searchWithTimeManager(new Board(QUEEN_EN_PRISE), 64, clock, NEVER, null);

        assertEquals(0, result.depthReached());
        assertEquals("e4d5", name(result.bestMove()));
    }

    @Test
    void anExhaustedNodeBudgetAnswersWithTheOrderedCapture() {
        SearchNodeBudget budget = SearchNodeBudget.unshared(1);
        assertTrue(budget.tryConsume());
        Searcher searcher = new Searcher();
        searcher.setNodeBudget(budget);

        SearchResult result = searcher.iterativeDeepening(new Board(QUEEN_EN_PRISE), 64);

        assertEquals(0, result.depthReached());
        assertEquals("e4d5", name(result.bestMove()));
    }

    @Test
    void searchMovesOrdersOnlyTheMovesItAllows() {
        Board board = new Board(QUEEN_EN_PRISE);
        String quiet = firstGenerated(board);
        Searcher searcher = new Searcher();
        searcher.setSearchMoves(List.of(find(board, quiet), find(board, "e4d5")));

        assertEquals("e4d5", name(unsearched(searcher, board).bestMove()));
    }

    @Test
    void searchMovesBindsAgainstTheTableMove() {
        Board board = new Board(QUEEN_EN_PRISE);
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(tableWith(board, find(board, "e4d5").pack()));
        List<Move> allowed = List.of(find(board, "e1f1"), find(board, "e1f2"));
        searcher.setSearchMoves(allowed);

        String answer = name(unsearched(searcher, board).bestMove());

        assertTrue(allowed.stream().map(UnscoredRootFallbackTest::name).toList().contains(answer), answer);
    }

    @Test
    void aTableMoveThatIsNotLegalHereIsNotPlayed() {
        Board board = new Board(QUEEN_EN_PRISE);
        // a8 to h1 is no move of any piece here, as after two positions that share a table key.
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(tableWith(board, new Move(0, 63).pack()));

        Move answer = unsearched(searcher, board).bestMove();

        assertEquals("e4d5", name(answer));
        assertTrue(legal(board).stream().anyMatch(m -> name(m).equals(name(answer))));
    }

    @Test
    void aTerminalRootHasNoMove() {
        for (String fen : List.of("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")) {
            Board board = new Board(fen);
            assertTrue(legal(board).isEmpty(), fen);
            Searcher searcher = new Searcher();
            searcher.setSharedTranspositionTable(tableWith(board, new Move(7, 6).pack()));

            assertNull(searcher.iterativeDeepening(board, 64, NEVER, EXPIRED, null).bestMove(), fen);
        }
    }

    /**
     * Stops from poll {@code stopAt} on and notes the first root move the search made, read from the caller's board at
     * the first poll where it differs from the root.
     */
    private static final class Watch implements BooleanSupplier {
        private final Board board;
        private final long rootKey;
        private final long stopAt;
        private long polls;
        private long firstChildPoll;
        private long childKey;
        /** First poll back at the root after the first root move, or 0 while that move is still being searched. */
        private long backAtRootPoll;

        private Watch(Board board, long stopAt) {
            this.board = board;
            this.rootKey = board.getZobristHash();
            this.stopAt = stopAt;
        }

        @Override
        public boolean getAsBoolean() {
            polls++;
            if (firstChildPoll == 0 && board.getZobristHash() != rootKey) {
                firstChildPoll = polls;
                childKey = board.getZobristHash();
            } else if (firstChildPoll != 0 && backAtRootPoll == 0 && board.getZobristHash() == rootKey) {
                backAtRootPoll = polls;
            }
            return polls >= stopAt;
        }

        private String firstSearched() {
            for (Move move : legal(board)) {
                board.makeMove(move);
                long key = board.getZobristHash();
                board.unmakeMove();
                if (key == childKey) {
                    return name(move);
                }
            }
            throw new AssertionError("no root move leads to the watched position");
        }
    }

    private static void assertACutInsideTheFirstRootMoveAnswersWithThatMove(int startDepth, long pollsInside) {
        Board board = new Board(KIWIPETE);
        Watch uncut = new Watch(board, Long.MAX_VALUE);
        new Searcher().iterativeDeepening(board, startDepth, startDepth, NEVER, uncut, null);
        String first = uncut.firstSearched();
        assertNotEquals(first, firstGenerated(board));
        assertTrue(uncut.firstChildPoll + pollsInside < uncut.backAtRootPoll, "the cut has to fall inside the first root move");

        Watch cut = new Watch(board, uncut.firstChildPoll + pollsInside);
        SearchResult result = new Searcher().iterativeDeepening(board, startDepth, startDepth, NEVER, cut, null);

        assertEquals(0, result.depthReached());
        assertEquals(cut.stopAt, cut.polls, "the stop must end the search at once, inside the first root move");
        assertNotNull(result.bestMove());
        assertEquals(first, name(result.bestMove()));
    }

    @Test
    void aCutInsideTheFirstRootMoveAnswersWithTheMoveBeingSearched() {
        assertACutInsideTheFirstRootMoveAnswersWithThatMove(1, 0);
    }

    @Test
    void aCutInsideTheFirstRootMoveOfADeeperFirstIterationDoesTheSame() {
        // A Lazy SMP helper starts deeper. The first move here is a capture, whose place does not depend on quiet
        // history; the next test has a quiet first move.
        assertACutInsideTheFirstRootMoveAnswersWithThatMove(5, 200);
    }

    @Test
    void theMoveBeingSearchedStaysTheAnswerWhenQuietHistoryWouldNowRankAnotherFirst() {
        // From the start position at depth 5 the first root move is quiet, and by the middle of its search the quiet
        // history it has filled ranks other moves ahead of it, so ordering again after the stop would answer one of
        // those. It is also the first generated move, so the helper above, which asks for a different one, does not
        // fit here.
        Board board = new Board();
        Watch uncut = new Watch(board, Long.MAX_VALUE);
        new Searcher().iterativeDeepening(board, 5, 5, NEVER, uncut, null);
        assertEquals("a2a3", uncut.firstSearched());
        assertTrue(uncut.backAtRootPoll > uncut.firstChildPoll);

        Watch cut = new Watch(board, (uncut.firstChildPoll + uncut.backAtRootPoll) / 2);
        SearchResult result = new Searcher().iterativeDeepening(board, 5, 5, NEVER, cut, null);

        assertEquals(0, result.depthReached());
        assertEquals(cut.stopAt, cut.polls, "the stop must end the search at once, inside the first root move");
        assertEquals("a2a3", name(result.bestMove()));
    }

    @Test
    void withMoveOrderingOffTheAnswerIsTheFirstGeneratedMove() {
        Board board = new Board(QUEEN_EN_PRISE);
        Searcher searcher = new Searcher(false);
        searcher.setSharedTranspositionTable(tableWith(board, find(board, "e4d5").pack()));

        assertEquals(firstGenerated(board), name(unsearched(searcher, board).bestMove()));
    }

    @Test
    void aReusedSearcherDoesNotAnswerWithAMoveOfTheEarlierPosition() {
        Searcher searcher = new Searcher();
        searcher.iterativeDeepening(new Board(KIWIPETE), 3);
        Board board = new Board(QUEEN_EN_PRISE);

        String answer = name(unsearched(searcher, board).bestMove());

        assertTrue(legal(board).stream().anyMatch(m -> name(m).equals(answer)), answer);
    }

    @Test
    void anUnscoredSearchLeavesNoTraceInALaterSearch() {
        Searcher used = new Searcher();
        unsearched(used, new Board(KIWIPETE));
        SearchResult after = used.iterativeDeepening(new Board(KIWIPETE), 6);
        SearchResult fresh = new Searcher().iterativeDeepening(new Board(KIWIPETE), 6);

        assertEquals(fresh.nodesVisited(), after.nodesVisited());
        assertEquals(fresh.scoreCp(), after.scoreCp());
        assertEquals(name(fresh.bestMove()), name(after.bestMove()));
    }
}
