package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A search that starts with a bare king and no pawns uses neither late quiet pruning on the static value nor the
 * continuation history, because the two together slow the mate with two bishops
 * (docs/engineering/investigations/2026-12-30-endgame-regression-diagnosis.md). Every other search uses both.
 */
class BareKingRootTest {

    private static final int DEPTH = 9;

    @ParameterizedTest
    @ValueSource(strings = {
            "8/8/8/4k3/8/8/8/2B1KB2 w - - 0 1",  // two bishops, the side with the pieces to move
            "8/8/8/3k4/8/2B5/8/3NK3 b - - 0 1",  // bishop and knight, the bare king to move
            "2b1kb2/8/8/8/4K3/8/8/8 b - - 0 1",  // the same for Black
            "8/8/8/3k4/8/8/8/R3K3 w - - 0 1"})
    void aBareKingRootSearchesAsIfBothFeaturesWereOff(String fen) {
        Run production = new Run(fen, SearchSwitches.production());
        Run off = new Run(fen, SearchSwitches.withOff(Feature.LATE_QUIET_STATIC, Feature.CONT_HIST));

        assertEquals(0, production.searcher.lateQuietStaticSkipsForTesting());
        assertNull(production.history.continuationForTesting(), "the continuation table is not even created");
        assertEquals(off.result.nodesVisited(), production.result.nodesVisited());
        assertEquals(off.result.scoreCp(), production.result.scoreCp());
        assertEquals(off.result.bestMove().startSquare, production.result.bestMove().startSquare);
        assertEquals(off.result.bestMove().targetSquare, production.result.bestMove().targetSquare);
    }

    /** A pawn, or a piece beside the weaker king, and the search is the ordinary one, whatever it reaches further down. */
    @ParameterizedTest
    @ValueSource(strings = {
            "8/8/8/4k3/8/8/P7/2B1KB2 w - - 0 1",
            "8/8/8/4k3/7p/8/8/2B1KB2 w - - 0 1",
            "8/8/3r4/4k3/8/8/8/2Q1K3 w - - 0 1"})
    void everyOtherRootUsesBoth(String fen) {
        Run production = new Run(fen, SearchSwitches.production());

        assertTrue(production.searcher.lateQuietStaticSkipsForTesting() > 0, "late quiet moves are skipped");
        assertNotNull(production.history.continuationForTesting());
    }

    /** A lone pawn can still promote, so king and pawn against king is an ordinary search. */
    @Test
    void aLonePawnAgainstAKingIsAnOrdinaryRoot() {
        assertNotNull(new Run("8/8/8/4k3/8/8/P7/4K3 w - - 0 1", SearchSwitches.production()).history.continuationForTesting());
    }

    /** The decision belongs to one search. The table a middlegame filled is left alone and is used again afterwards. */
    @Test
    void theDecisionIsTakenAnewForEverySearch() {
        QuietHistory history = new QuietHistory();
        Searcher searcher = searcher(history, SearchSwitches.production());
        searcher.searchDepth(new Board("8/8/3r4/4k3/8/8/8/2Q1K3 w - - 0 1"), DEPTH);
        short[] filled = history.continuationForTesting().clone();

        searcher.searchDepth(new Board("8/8/8/4k3/8/8/8/2B1KB2 w - - 0 1"), DEPTH);
        assertEquals(0, searcher.lateQuietStaticSkipsForTesting());
        assertTrue(java.util.Arrays.equals(filled, history.continuationForTesting()), "neither read nor written");

        searcher.searchDepth(new Board("8/8/3r4/4k3/8/8/8/2Q1K3 w - - 0 1"), DEPTH + 1);
        assertTrue(searcher.lateQuietStaticSkipsForTesting() > 0);
    }

    /**
     * A game enters the ending with a table and a quiet history filled by an ordinary search. Both stay in use: the
     * search equals one with both features off that starts from the same state, and differs from one that starts empty.
     */
    @ParameterizedTest
    @ValueSource(strings = {
            "8/8/8/4k3/7p/4K3/8/2B2B2 w - - 0 1,8/8/8/4k3/7B/4K3/8/5B2 b - - 0 1",
            "8/8/3r4/4k3/8/8/8/2Q1K3 w - - 0 1,8/8/3Q4/4k3/8/8/8/4K3 b - - 0 1"})
    void aBareKingRootUsesWhatAnOrdinarySearchLeftBehind(String fens) {
        String ordinary = fens.split(",")[0];
        String bare = fens.split(",")[1];
        SearchResult production = afterwards(ordinary, bare, SearchSwitches.production());
        SearchResult off = afterwards(ordinary, bare,
                SearchSwitches.withOff(Feature.LATE_QUIET_STATIC, Feature.CONT_HIST));

        assertEquals(off.nodesVisited(), production.nodesVisited());
        assertEquals(off.scoreCp(), production.scoreCp());
        assertEquals(off.bestMove().startSquare, production.bestMove().startSquare);
        assertEquals(off.bestMove().targetSquare, production.bestMove().targetSquare);
        assertNotEquals(new Run(bare, SearchSwitches.production()).result.nodesVisited(), production.nodesVisited(),
                "the entries of the ordinary search are used");
    }

    /** The search of {@code bare} with {@code switches}, after a production search of {@code ordinary} filled the tables. */
    private static SearchResult afterwards(String ordinary, String bare, SearchSwitches switches) {
        TranspositionTable table = new TranspositionTable(16);
        QuietHistory history = new QuietHistory();
        Searcher first = searcher(history, SearchSwitches.production());
        first.setSharedTranspositionTable(table);
        first.searchDepth(new Board(ordinary), DEPTH);
        table.incrementGeneration();
        Searcher second = searcher(history, switches);
        second.setSharedTranspositionTable(table);
        return second.searchDepth(new Board(bare), DEPTH);
    }

    private static Searcher searcher(QuietHistory history, SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setQuietHistory(history);
        return searcher;
    }

    private static final class Run {
        final QuietHistory history = new QuietHistory();
        final Searcher searcher;
        final SearchResult result;

        Run(String fen, SearchSwitches switches) {
            searcher = searcher(history, switches);
            result = searcher.searchDepth(new Board(fen), DEPTH);
        }
    }
}
