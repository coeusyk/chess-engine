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

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * At a root with a bare king and no pawns a score of an earlier search counts only where it is no deeper than the node
 * asks for. The tests plant false scores two half-moves below the root and compare with a search of an empty table.
 */
class OldScoresAtBareKingRootTest {

    private static final String TWO_BISHOPS = "8/8/8/4k3/8/4K3/8/2B2B2 w - - 0 1";
    private static final int DEPTH = 5;
    /** More than any node of a search of {@link #DEPTH} asks for. */
    private static final int DEEP = 40;
    /** The search before, as in a game. Such entries are set aside and must not keep new results out of the table either. */
    private static final int SEARCHES_AGO = 1;

    @ParameterizedTest
    @ValueSource(strings = {
            TWO_BISHOPS,
            "2b2b2/8/4k3/8/4K3/8/8/8 b - - 0 1",
            "8/8/8/4k3/8/4K3/8/2B2N2 b - - 0 1",
            "8/8/8/4k3/8/8/8/R3K3 w - - 0 1"})
    void aDeeperScoreOfAnEarlierSearchIsNotUsed(String fen) {
        assertSame(search(fen, new TranspositionTable(16)), search(fen, planted(fen, DEEP, SEARCHES_AGO)));
    }

    /** A bound that would end a node is set aside like an exact score, and still ends it when the running search wrote it. */
    @ParameterizedTest
    @CsvSource({"UPPER_BOUND, -900", "LOWER_BOUND, 900"})
    void deeperOldBoundsAreNotUsedEither(TTBound bound, int score) {
        assertSame(search(TWO_BISHOPS, new TranspositionTable(16)),
                search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, SEARCHES_AGO, false, bound, score)));
        assertNotEquals(search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, 1, false, bound, score)).nodesVisited(),
                search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, 0, false, bound, score)).nodesVisited());
    }

    /**
     * Depth and age count together. Both tables of the first comparison hold the same entries and differ in one
     * generation only.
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
            "8/8/8/4k3/8/8/P7/4K3 w - - 0 1",
            "3k4/8/3K4/3B4/8/8/1r6/4R3 b - - 0 1"}) // scored by Classical for a network, and no king is bare
    void everyOtherRootUsesDeeperOldScores(String fen) {
        assertNotEquals(search(fen, new TranspositionTable(16)).nodesVisited(), search(fen, planted(fen, DEEP, SEARCHES_AGO)).nodesVisited());
    }

    /** Only the score is set aside: entries that also name a move order the moves of their positions differently. */
    @Test
    void theOldMoveStillOrdersTheMoves() {
        assertNotEquals(search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, SEARCHES_AGO, false)).nodesVisited(),
                search(TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, SEARCHES_AGO, true)).nodesVisited());
    }

    /**
     * Three searches of one searcher: ordinary, bare king, ordinary. A searcher keeps more than the table between searches,
     * so each result is compared with that of a second searcher with the same past and an empty table.
     */
    @Test
    void theDecisionIsTakenAnewForEverySearch() {
        String withPawn = "8/8/8/4k3/8/4K3/P7/2B2B2 w - - 0 1";
        Searcher planted = new Searcher();
        Searcher empty = new Searcher();
        assertSame(search(empty, withPawn, new TranspositionTable(16)), search(planted, withPawn, new TranspositionTable(16)));

        assertSame(search(empty, TWO_BISHOPS, new TranspositionTable(16)),
                search(planted, TWO_BISHOPS, planted(TWO_BISHOPS, DEEP, SEARCHES_AGO)));
        assertNotEquals(search(empty, withPawn, new TranspositionTable(16)).nodesVisited(),
                search(planted, withPawn, planted(withPawn, DEEP, SEARCHES_AGO)).nodesVisited());
    }

    /**
     * Entries of an earlier search give way to shallower results where their scores are not used, and nowhere else. The
     * planted scores lie in the mate range, which no search uses for a cutoff, so every such position is searched and stored.
     */
    @Test
    void onlyABareKingRootReplacesDeeperOldEntries() {
        for (String fen : new String[] {TWO_BISHOPS, "8/8/8/4k3/8/4K3/P7/2B2B2 w - - 0 1"}) {
            TranspositionTable table = planted(fen, DEEP, SEARCHES_AGO, false, TTBound.EXACT, Searcher.MATE_SCORE - 60);
            TranspositionTable untouched = planted(fen, DEEP, SEARCHES_AGO);
            search(fen, table);
            boolean replaced = false;
            for (long key : keysAfterTwoHalfMoves(fen)) {
                assertEquals(DEEP, TranspositionTable.depthOf(untouched.probeData(key)));
                replaced |= TranspositionTable.depthOf(table.probeData(key)) < DEEP;
            }
            assertEquals(fen.equals(TWO_BISHOPS), replaced, fen);
        }
    }

    /** A deeper result of the running search is never given up. One of any earlier search is, also after the generation has wrapped. */
    @Test
    void replacingEarlierEntriesSparesTheRunningSearch() {
        for (int searchesAgo : new int[] {0, 1, 2, 3, 128, 255}) {
            for (int start : new int[] {0, 126, 254}) {
                TranspositionTable table = new TranspositionTable(1);
                for (int i = 0; i < start; i++) {
                    table.incrementGeneration();
                }
                table.store(77L, Move.NONE, 12, 10, TTBound.EXACT);
                for (int i = 0; i < searchesAgo; i++) {
                    table.incrementGeneration();
                }
                table.store(77L, Move.NONE, 1, 20, TTBound.LOWER_BOUND, true);
                assertEquals(searchesAgo == 0 ? 12 : 1, TranspositionTable.depthOf(table.probeData(77L)), searchesAgo + " searches after generation " + start);
            }
        }
    }

    private static List<Long> keysAfterTwoHalfMoves(String fen) {
        List<Long> keys = new ArrayList<>();
        Board board = new Board(fen);
        int[] first = new int[256];
        int[] replies = new int[256];
        int count = MovesGenerator.generate(board, first);
        for (int i = 0; i < count; i++) {
            board.makeMove(first[i]);
            int replyCount = MovesGenerator.generate(board, replies);
            for (int k = 0; k < replyCount; k++) {
                board.makeMove(replies[k]);
                keys.add(board.getZobristHash());
                board.unmakeMove();
            }
            board.unmakeMove();
        }
        return keys;
    }

    /** The generation is a byte. An entry is old after the count has passed 127 and 255 as well. */
    @Test
    void anOldEntryStaysOldWhenTheGenerationWraps() {
        TranspositionTable table = new TranspositionTable(1);
        for (int generation = 0; generation < 300; generation++) {
            table.store(77L, Move.NONE, 5, 10, TTBound.EXACT);
            assertFalse(table.isFromEarlierSearch(table.probeData(77L)), "written in generation " + generation);
            table.incrementGeneration();
            assertTrue(table.isFromEarlierSearch(table.probeData(77L)), "one generation after " + generation);
        }
    }

    private static SearchResult search(String fen, TranspositionTable table) {
        return search(new Searcher(), fen, table);
    }

    private static SearchResult search(Searcher searcher, String fen, TranspositionTable table) {
        searcher.setSharedTranspositionTable(table);
        searcher.setQuietHistory(new QuietHistory());
        return searcher.searchDepth(new Board(fen), DEPTH);
    }

    private static TranspositionTable planted(String fen, int depth, int searchesAgo) {
        return planted(fen, depth, searchesAgo, false);
    }

    private static TranspositionTable planted(String fen, int depth, int searchesAgo, boolean moves) {
        return planted(fen, depth, searchesAgo, moves, TTBound.EXACT, -900);
    }

    /**
     * A table with a false score for every position after two half-moves, for the side to move there: by default lost by a
     * queen. With {@code moves} each entry also names the last legal move of its position.
     */
    private static TranspositionTable planted(String fen, int depth, int searchesAgo, boolean moves, TTBound bound, int score) {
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
                table.store(board.getZobristHash(), named, depth, score, bound);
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
