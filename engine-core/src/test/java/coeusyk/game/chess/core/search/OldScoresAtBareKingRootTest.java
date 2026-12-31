package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

/**
 * At a root with a bare king and no pawns a score of an earlier search counts only where it is no deeper than the node
 * asks for. The tests plant false scores two half-moves below the root and compare with a search of an empty table.
 */
class OldScoresAtBareKingRootTest {

    private static final String TWO_BISHOPS = "8/8/8/4k3/8/4K3/8/2B2B2 w - - 0 1";
    private static final int DEPTH = 5;
    /** More than any node of a search of {@link #DEPTH} asks for. */
    private static final int DEEP = 40;
    /** The table lets the running search replace entries of this age, so nothing of the planted ones stays in its way. */
    private static final int SEARCHES_AGO = 4;

    @ParameterizedTest
    @ValueSource(strings = {
            TWO_BISHOPS,
            "2b2b2/8/4k3/8/4K3/8/8/8 b - - 0 1",
            "8/8/8/4k3/8/4K3/8/2B2N2 b - - 0 1",
            "8/8/8/4k3/8/8/8/R3K3 w - - 0 1"})
    void aDeeperScoreOfAnEarlierSearchIsNotUsed(String fen) {
        assertSame(search(fen, new TranspositionTable(16)), search(fen, planted(fen, DEEP, SEARCHES_AGO)));
    }

    /**
     * Depth and age count together. Both tables of the first comparison hold the same entries, which stay in place for
     * the whole search. They differ in one generation only.
     */
    @Test
    void otherScoresCountAsBefore() {
        assertNotEquals(search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, 1)).nodesVisited(),
                search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, 0)).nodesVisited(), "a deeper score of the running search");
        assertNotEquals(search(TWO_BISHOPS, new TranspositionTable(16)).nodesVisited(),
                search(TWO_BISHOPS, planted(TWO_BISHOPS, 1, SEARCHES_AGO)).nodesVisited(),
                "an old score of depth 1, which the third iteration asks for two half-moves below the root");
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "8/8/8/4k3/8/4K3/P7/2B2B2 w - - 0 1",
            "8/7p/8/4k3/8/4K3/8/2B2B2 w - - 0 1",
            "8/8/3r4/4k3/8/8/8/2Q1K3 w - - 0 1",
            "8/8/8/4k3/8/8/P7/4K3 w - - 0 1"})
    void everyOtherRootUsesDeeperOldScores(String fen) {
        assertNotEquals(search(fen, new TranspositionTable(16)).nodesVisited(), search(fen, planted(fen, DEEP, SEARCHES_AGO)).nodesVisited());
    }

    /** Only the score is set aside: entries that also name a move order the moves of their positions differently. */
    @Test
    void theOldMoveStillOrdersTheMoves() {
        assertNotEquals(search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, SEARCHES_AGO, false)).nodesVisited(),
                search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, SEARCHES_AGO, true)).nodesVisited());
    }

    private static SearchResult search(String fen, TranspositionTable table) {
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        return searcher.searchDepth(new Board(fen), DEPTH);
    }

    private static TranspositionTable planted(String fen, int depth, int searchesAgo) {
        return planted(fen, depth, searchesAgo, false);
    }

    /**
     * A table in which every position after two half-moves is lost by a queen for the side to move, which is false. With
     * {@code moves} each entry also names the last legal move of its position.
     */
    private static TranspositionTable planted(String fen, int depth, int searchesAgo, boolean moves) {
        TranspositionTable table = new TranspositionTable(16);
        Board board = new Board(fen);
        int[] first = new int[256];
        int[] replies = new int[256];
        int[] next = new int[256];
        int count = MovesGenerator.generate(board, first);
        for (int i = 0; i < count; i++) {
            board.makeMove(first[i]);
            int replyCount = MovesGenerator.generate(board, replies);
            for (int k = 0; k < replyCount; k++) {
                board.makeMove(replies[k]);
                int nextCount = moves ? MovesGenerator.generate(board, next) : 0;
                int named = nextCount == 0 ? Move.NONE : next[nextCount - 1];
                table.store(board.getZobristHash(), named, depth, -900, TTBound.EXACT);
                board.unmakeMove();
            }
            board.unmakeMove();
        }
        for (int i = 0; i < searchesAgo; i++) {
            table.incrementGeneration();
        }
        return table;
    }

    private static void assertSame(SearchResult expected, SearchResult actual) {
        assertEquals(expected.scoreCp(), actual.scoreCp());
        assertEquals(expected.nodesVisited(), actual.nodesVisited());
        assertEquals(expected.bestMove().startSquare, actual.bestMove().startSquare);
        assertEquals(expected.bestMove().targetSquare, actual.bestMove().targetSquare);
    }
}
