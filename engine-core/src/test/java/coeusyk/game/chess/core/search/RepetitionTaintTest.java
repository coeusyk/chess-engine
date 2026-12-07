package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Issue #287 research option: repetition taint of table entries. The default (off) path is proved elsewhere by the
 * release signature comparison; these tests cover the side array and the three modes on small cases.
 */
class RepetitionTaintTest {

    private static final String SHUFFLE_ANCHOR = "6k1/5pp1/7p/8/8/8/5PPP/3R2K1 w - - 0 1";
    // After these six moves the position stands for the second time, and Kh7-g8 two plies later would be the third
    // occurrence of the anchor, so the draw sits inside the subtree of a node one ply below the root.
    private static final List<String> SHUFFLE_SIX = List.of("d1d2", "g8h7", "d2d1", "h7g8", "d1d2", "g8h7");

    private static Board shuffleBoard() {
        Board board = TtRepetitionHistoryReuseCharacterizationTest.withHistory(SHUFFLE_ANCHOR, SHUFFLE_SIX);
        board.setSearchMode(true);
        return board;
    }

    private static SearchResult run(Searcher searcher, int depth) {
        return searcher.searchDepth(shuffleBoard(), depth);
    }

    @Test
    void sideArrayRoundTripsAndFollowsTheReplacementPolicy() {
        TranspositionTable table = new TranspositionTable(1);
        long key = 0x1234_5678_9ABC_DEF1L;
        assertEquals(0L, table.taintOf(key), "no side array: always clean");
        table.storeWithTaint(key, -1, 5, 10, TTBound.EXACT, 99L);
        assertEquals(0L, table.taintOf(key), "storeWithTaint without tracking keeps no taint");

        table.enableTaintTracking();
        table.storeWithTaint(key, -1, 5, 10, TTBound.EXACT, 99L);
        assertEquals(99L, table.taintOf(key));
        table.storeWithTaint(key, -1, 3, 20, TTBound.EXACT, 0L);
        assertEquals(99L, table.taintOf(key), "a shallower store is not kept, so its taint word is not written");
        assertEquals(10, TranspositionTable.scoreOf(table.probeData(key)));
        table.storeWithTaint(key, -1, 6, 30, TTBound.EXACT, 0L);
        assertEquals(0L, table.taintOf(key), "a replacing clean store clears the taint");
        table.storeWithTaint(key, -1, 7, 40, TTBound.EXACT, 5L);
        table.clear();
        assertEquals(0L, table.taintOf(key));
    }

    @Test
    void trackModeSearchesExactlyLikeOff() {
        Searcher off = new Searcher();
        Searcher track = new Searcher();
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        SearchResult a = run(off, 8);
        SearchResult b = run(track, 8);
        assertEquals(a.nodesVisited(), b.nodesVisited());
        assertEquals(a.scoreCp(), b.scoreCp());
        assertEquals(coeusyk.game.chess.core.notation.SanConverter.toUci(a.bestMove()),
                coeusyk.game.chess.core.notation.SanConverter.toUci(b.bestMove()));
    }

    @Test
    void aDrawInTheSubtreeTaintsTheStoredEntries() {
        Searcher track = new Searcher();
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        run(track, 6);
        long[] counters = track.getRepetitionTaintCounters();
        assertTrue(counters[0] > 0, "tainted stores: " + counters[0]);
    }

    @Test
    void aSearchWithoutRepetitionStoresNoTaint() {
        Searcher track = new Searcher();
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        track.searchDepth(new Board("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"), 5);
        assertEquals(0L, track.getRepetitionTaintCounters()[0]);
    }

    @Test
    void refuseModeRefusesATaintedHitOnAWarmTable() {
        TranspositionTable table = new TranspositionTable(4);
        Searcher track = new Searcher();
        track.setSharedTranspositionTable(table);
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        run(track, 6);
        assertTrue(track.getRepetitionTaintCounters()[0] > 0);

        // The same warm table searched again by a refusing searcher: tainted entries are hit and refused.
        Searcher refuse = new Searcher();
        refuse.setSharedTranspositionTable(table);
        refuse.setRepetitionTaintMode(Searcher.REP_TAINT_REFUSE);
        table.incrementGeneration();
        run(refuse, 6);
        long[] counters = refuse.getRepetitionTaintCounters();
        assertTrue(counters[1] > 0, "tainted hits seen by the refusing searcher: " + counters[1]);
    }

    @Test
    void offModeHasNoSideArrayEffect() {
        TranspositionTable table = new TranspositionTable(1);
        Searcher off = new Searcher();
        off.setSharedTranspositionTable(table);
        run(off, 5);
        // Never enabled, so the table has no side array and reports every entry clean.
        assertEquals(0L, table.taintOf(shuffleBoard().getZobristHash()));
        assertEquals(0L, off.getRepetitionTaintCounters()[0]);
    }
}
