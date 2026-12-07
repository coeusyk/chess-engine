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

    @Test
    void rebuiltRepetitionContextAnswersLikeTheOriginal() {
        Board original = shuffleBoard();
        original.markSearchRoot();
        Board rebuilt = Board.fromRepetitionContext(original.toFen(), original.repetitionWindow(),
                original.repetitionWindowRootIndex());
        assertEquals(original.getZobristHash(), rebuilt.getZobristHash());
        for (String uci : List.of("d2d1", "h7g8", "d1d2", "g8h7")) {
            original.makeMove(TtRepetitionHistoryReuseCharacterizationTest.legal(original, uci));
            rebuilt.makeMove(TtRepetitionHistoryReuseCharacterizationTest.legal(rebuilt, uci));
            assertEquals(original.isRepetitionDraw(), rebuilt.isRepetitionDraw(), "after " + uci);
            assertEquals(original.repetitionContextSignature() == 0L, rebuilt.repetitionContextSignature() == 0L);
        }
    }

    @Test
    void placeboRefusesNothingAtRateZeroAndEveryCleanCutoffAtRateOne() {
        Searcher track = new Searcher();
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        SearchResult baseline = run(track, 8);

        double[] rates = new double[Searcher.REP_STRATA];
        Searcher none = new Searcher();
        none.setRepetitionTaintMode(Searcher.REP_TAINT_PLACEBO);
        none.setPlaceboRates(rates, 7L);
        SearchResult withoutRefusals = run(none, 8);
        assertEquals(baseline.nodesVisited(), withoutRefusals.nodesVisited());
        assertEquals(0L, java.util.Arrays.stream(none.getRepetitionStratumCounters()[3]).sum());

        java.util.Arrays.fill(rates, 1.0);
        Searcher every = new Searcher();
        every.setRepetitionTaintMode(Searcher.REP_TAINT_PLACEBO);
        every.setPlaceboRates(rates, 7L);
        run(every, 8);
        long[][] strata = every.getRepetitionStratumCounters();
        assertEquals(java.util.Arrays.stream(strata[1]).sum(), java.util.Arrays.stream(strata[3]).sum());
        assertTrue(java.util.Arrays.stream(strata[3]).sum() > 0, "the search met untainted cutoff hits");
    }

    @Test
    void placeboDecisionsDoNotDependOnVisitOrderOrRepeat() {
        double[] rates = new double[Searcher.REP_STRATA];
        java.util.Arrays.fill(rates, 0.5);
        Searcher a = new Searcher();
        a.setRepetitionTaintMode(Searcher.REP_TAINT_PLACEBO);
        a.setPlaceboRates(rates, 11L);
        Searcher b = new Searcher();
        b.setRepetitionTaintMode(Searcher.REP_TAINT_PLACEBO);
        b.setPlaceboRates(rates, 11L);
        SearchResult ra = run(a, 8);
        SearchResult rb = run(b, 8);
        assertEquals(ra.nodesVisited(), rb.nodesVisited());
        assertEquals(java.util.Arrays.toString(a.getRepetitionStratumCounters()[3]),
                java.util.Arrays.toString(b.getRepetitionStratumCounters()[3]));
    }

    @Test
    void cleanCutoffSamplingFollowsTheStratumCounters() {
        TranspositionTable table = new TranspositionTable(4);
        java.util.List<Searcher.RepTaintEvent> clean = new java.util.ArrayList<>();
        Searcher track = new Searcher();
        track.setSharedTranspositionTable(table);
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        track.setRepetitionTaintListener(new Searcher.RepTaintListener() {
            @Override
            public void onDifferingContextCutoff(Searcher.RepTaintEvent event) {
            }

            @Override
            public void onCleanCutoff(Searcher.RepTaintEvent event) {
                clean.add(event);
            }
        });
        track.setRepetitionEventSampling(0, 1);
        run(track, 7);
        table.incrementGeneration();
        run(track, 7);
        long seen = java.util.Arrays.stream(track.getRepetitionStratumCounters()[1]).sum();
        assertTrue(seen > 0, "the second search on a warm table hits untainted entries");
        assertEquals(seen, clean.size());
        clean.forEach(e -> assertTrue(e.stored() == null && e.pathMoves().length >= SHUFFLE_SIX.size()));
    }

    @Test
    void differingContextUsesAreLoggedWithTheirContexts() {
        TranspositionTable table = new TranspositionTable(4);
        java.util.List<Searcher.RepTaintEvent> events = new java.util.ArrayList<>();
        Searcher track = new Searcher();
        track.setSharedTranspositionTable(table);
        track.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
        track.setRepetitionTaintListener(events::add);
        run(track, 7);
        // The same table once the history has grown by one move: tainted entries are probed under another context.
        Board grown = TtRepetitionHistoryReuseCharacterizationTest.withHistory(SHUFFLE_ANCHOR,
                List.of("d1d2", "g8h7", "d2d1", "h7g8", "d1d2", "g8h7", "d2d1"));
        grown.setSearchMode(true);
        table.incrementGeneration();
        track.searchDepth(grown, 7);
        for (Searcher.RepTaintEvent e : events) {
            assertTrue(e.entryDepth() >= e.effectiveDepth());
            assertTrue(e.window() != null || e.nullMoveOnPath(), "a window is missing only after a null move");
        }
        assertEquals(track.getRepetitionTaintCounters()[4] > 0, !events.isEmpty());
    }
}
