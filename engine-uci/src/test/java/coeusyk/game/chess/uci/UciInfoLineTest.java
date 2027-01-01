package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.IterationInfo;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * What the engine reports must be what it plays. A cut-off iteration whose result the search threw away used to be
 * printed as a finished one, so the last score, depth and PV before {@code bestmove} could belong to another move.
 * The searches here are cut by a poll count, not a clock, so every run is the same.
 */
class UciInfoLineTest {

    // Row 26 of the external assessment selection (#414): cuts in it both adopt partial results and discard them, some of
    // the discarded ones with another move than the answer.
    private static final String POSITION = "3r1r2/3qp1k1/1p2bp2/n1pp4/P2P4/2R2NP1/4PPB1/1Q2R1K1 b - - 1 20";
    // Which cuts discard another move than the answer depends on the order of the moves, so one position is a thin fixture
    // for that case. This one adds four of them.
    private static final String SECOND_POSITION = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";
    // The middlegame of PartialRootResultTest. With three lines its cuts fall both in the first line and in later ones.
    private static final String MULTI_PV_POSITION = "r1bq1rk1/ppp2ppp/2np1n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 w - - 0 7";
    // Only one of the 30 cuts of the position above discards a first line, so it is a thin fixture for that case. This one
    // adds six of them.
    private static final String SECOND_MULTI_PV_POSITION = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
    private static final Move E2E4 = new Move(52, 36);

    private record Run(SearchResult result, List<IterationInfo> infos, List<String> lines) {
    }

    private static Run cutAfter(String fen, int polls, int multiPv) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        searcher.setMultiPV(multiPv);
        Board board = new Board(fen);
        board.setSearchMode(true);
        List<IterationInfo> infos = new ArrayList<>();
        List<String> lines = new ArrayList<>();
        AtomicInteger polled = new AtomicInteger();
        SearchResult result = searcher.iterativeDeepening(board, 30, () -> false, () -> polled.incrementAndGet() > polls,
                info -> {
                    infos.add(info);
                    lines.add(UciApplication.infoLine(info, multiPv > 1));
                });
        return new Run(result, infos, lines);
    }

    private static String lastFirstLine(Run run, int multiPv) {
        return run.lines.stream()
                .filter(l -> l.contains(" pv ") && (multiPv == 1 || l.contains(" multipv 1 ")))
                .reduce((a, b) -> b).orElseThrow();
    }

    @Test
    void theLastReportedLineIsTheAnswerWhereverTheSearchIsCut() {
        int adopted = 0;
        int discardedOtherMove = 0;
        for (String position : new String[]{POSITION, SECOND_POSITION}) {
            for (int polls = 1_500; polls <= 90_000; polls += 1_500) {
                Run run = cutAfter(position, polls, 1);
                IterationInfo last = run.infos.get(run.infos.size() - 1);
                String best = UciApplication.moveToUci(run.result.bestMove());
                if (!last.completed()) {
                    assertTrue(run.lines.get(run.lines.size() - 1).contains(" nodes " + run.result.nodesVisited() + " "),
                            "cut at " + polls + ": the cut-off iteration still reports the final node count");
                    if (last.discarded()) {
                        discardedOtherMove += UciApplication.moveToUci(last.pv().get(0)).equals(best) ? 0 : 1;
                    } else {
                        adopted++;
                    }
                }

                String reported = lastFirstLine(run, 1);
                assertTrue((reported + " ").contains(" pv " + best + " "), "cut at " + polls + ": bestmove " + best + " after " + reported);
                assertTrue(reported.contains(" score cp " + run.result.scoreCp() + " "),
                        "cut at " + polls + ": answer score " + run.result.scoreCp() + " after " + reported);
            }
        }
        assertTrue(adopted > 0, "the sweep never adopted a partial result");
        assertTrue(discardedOtherMove > 0, "the sweep never discarded a partial result with another move");
    }

    @Test
    void aDiscardedIterationReportsItsTotalsButNoDepthScoreOrVariation() {
        IterationInfo discarded = new IterationInfo(8, 12, -55, 900, 100, 3, List.of(E2E4), 1, false, true);
        assertEquals("info nodes 900 nps 9000 time 100 hashfull 3", UciApplication.infoLine(discarded, false));
        assertEquals("info nodes 900 nps 9000 time 100 hashfull 3", UciApplication.infoLine(discarded, true));
    }

    @Test
    void anAdoptedPartialResultIsReportedAtTheDepthItWasSearched() {
        IterationInfo adopted = new IterationInfo(8, 12, 35, 900, 100, 3, List.of(E2E4), 1, false);
        assertEquals("info depth 8 seldepth 12 score cp 35 nodes 900 nps 9000 time 100 hashfull 3 pv e2e4",
                UciApplication.infoLine(adopted, false));
    }

    @Test
    void aMoveThatOnlyFailedHighIsReportedWithItsScoreMarkedAsALowerBound() {
        IterationInfo info = new IterationInfo(8, 12, 35, 900, 100, 3, List.of(E2E4), 1, false, false, true);
        assertEquals("info depth 8 seldepth 12 score cp 35 lowerbound nodes 900 nps 9000 time 100 hashfull 3 pv e2e4",
                UciApplication.infoLine(info, false));
        assertEquals("info depth 8 seldepth 12 multipv 1 score cp 35 lowerbound nodes 900 nps 9000 time 100 hashfull 3 "
                + "pv e2e4", UciApplication.infoLine(info, true));
    }

    /**
     * The plain Classical cut of FailHighAnswerTest: b4c5 fails high at depth 4 and the budget cuts the next pass. A bound
     * decides the move on the clock only, so a node limit plays and reports the last completed depth. The cut was
     * recaptured with that test after #602.
     */
    @Test
    void theLastLineOfASearchCutByNodesAfterAFailHighIsTheLastCompletedDepth() {
        Searcher searcher = new Searcher();
        searcher.setContempt(0);
        searcher.setTranspositionTableSizeMb(16);
        searcher.setPawnHashSizeMb(1);
        searcher.setNodeBudget(coeusyk.game.chess.core.search.SearchNodeBudget.unshared(840));
        List<String> lines = new ArrayList<>();
        SearchResult result = searcher.iterativeDeepening(new Board("6k1/1p2bpp1/p2B3p/2r1P3/1P6/P2p2P1/5P1P/5K2 w - - 0 25"), 100,
                () -> false, () -> false, info -> lines.add(UciApplication.infoLine(info, false)));

        String last = lines.get(lines.size() - 1);
        String played = UciApplication.moveToUci(result.bestMove());
        assertFalse(played.equals("b4c5") || result.lowerBound(), played);
        assertTrue(last.startsWith("info depth 3 ") && (last + " ").contains(" pv " + played + " "), lines.toString());
        assertTrue(lines.stream().noneMatch(line -> line.contains("bound")), lines.toString());
    }

    @Test
    void theOnlyResultOfASearchThatCompletedNothingIsReported() {
        Run run = cutAfter(POSITION, 20, 1);
        assertEquals(0, run.result.depthReached(), "the cut must fall inside the first iteration");
        assertEquals(1, run.infos.size());
        assertFalse(run.infos.get(0).completed());
        assertFalse(run.infos.get(0).discarded());
        assertTrue((lastFirstLine(run, 1) + " ").contains(" pv " + UciApplication.moveToUci(run.result.bestMove()) + " "));
    }

    @Test
    void multiPvKeepsEveryLineExceptADiscardedFirstOne() {
        int cutSecondary = 0;
        int discarded = 0;
        for (String position : new String[]{MULTI_PV_POSITION, SECOND_MULTI_PV_POSITION}) {
            for (int polls = 3_000; polls <= 90_000; polls += 3_000) {
                Run run = cutAfter(position, polls, 3);
                String best = UciApplication.moveToUci(run.result.bestMove());
                assertTrue((lastFirstLine(run, 3) + " ").contains(" pv " + best + " "), "cut at " + polls);
                for (int i = 0; i < run.infos.size(); i++) {
                    IterationInfo info = run.infos.get(i);
                    if (info.discarded()) {
                        assertEquals(1, info.multipv());
                        assertFalse(info.completed());
                        discarded++;
                    } else {
                        assertTrue(run.lines.get(i).startsWith("info depth " + info.depth() + " seldepth " + info.seldepth()
                                + " multipv " + info.multipv() + " score "), run.lines.get(i));
                        cutSecondary += !info.completed() && info.multipv() > 1 ? 1 : 0;
                    }
                }
            }
        }
        assertTrue(cutSecondary > 0, "the sweep never cut a later line");
        assertTrue(discarded > 0, "the sweep never discarded a first line");
    }
}
