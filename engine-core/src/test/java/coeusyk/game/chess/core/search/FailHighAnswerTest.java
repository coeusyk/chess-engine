package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.notation.SanConverter;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The answer after a fail high: when the first line's iteration is cut and a root move failed high in an earlier pass of
 * that depth and was not searched to the end again, that move is played. Every case is a node budget cut of a position
 * from the study in docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md, so the fail high is the
 * search's own. The moves and budgets come from the study's logs, not from this code, except for the recaptured cuts
 * described below.
 *
 * <p>Every budget cut is pinned to the shape of the tree. Late quiet pruning on the static value (#588) and continuation
 * history (#602) changed that shape, and some cuts no longer showed their case. They were recaptured each time: the new
 * budgets and moves come from a temporary root logger in a copy of develop, which does not have the rule. Each keeps the
 * case it tests, and the reason stands with each. A cut that shows nothing any more can still pass a test that expects the
 * answer from before the rule. It did twice, so every cut now also has to fall in a later pass of its depth.
 */
class FailHighAnswerTest {

    private static final NnueNetwork NETWORK = network();

    /** A cut: where it is, the move that failed high, and the move the search answered with before this rule. */
    private record Cut(boolean nnue, String fen, long budget, String failHigh, String before) {
    }

    // Recaptured after #602. The two plain cuts also drive the timed cases, so they stay below 1,000 nodes: a timed search
    // reads its clock at every poll for the first 1,024 polls and once in 1,024 polls after that.
    private static final Cut PLAIN_CLASSICAL = new Cut(false,
            "6k1/1p2bpp1/p2B3p/2r1P3/1P6/P2p2P1/5P1P/5K2 w - - 0 25", 840, "b4c5", "d6c5");
    private static final Cut PLAIN_NNUE = new Cut(true,
            "8/4r1p1/P1Pk3p/P6P/4B3/5K2/6P1/8 b - - 5 35", 655, "e7a7", "d6c5");
    // Recaptured after #588: the cut pass of the position used before now scores a third move above the bound.
    private static final Cut OVER_AN_EXACT_THIRD_CLASSICAL = new Cut(false,
            "4r1k1/6bp/ppq1b3/3p1N2/P1pP4/1nP2pBP/1PQ5/3RR1K1 b - - 3 28", 10_000, "c6d7", "c6a4");
    // Recaptured after #588: the cut pass of the position used before has no third move with an exact score any more.
    private static final Cut OVER_AN_EXACT_THIRD_NNUE = new Cut(true,
            "1k4r1/2r1bp1p/2B1p2q/N4p1N/Pp1p1P2/3P1QP1/7P/5RK1 w - - 1 29", 10_000, "c6b5", "c6b7");
    // Recaptured after #602: at the ending used before, the move that failed high at depth 10 is now scored inside the window.
    private static final Cut DEPTH_ELEVEN = new Cut(false,
            "r3r1k1/1ppbqpp1/1pn4p/4pP2/4P3/P1Q2NP1/1PP3BP/R3R1K1 w - - 1 16", 110_000, "b2b4", "a1d1");
    // Recaptured after #588 and again after #602: same position and move, 1,133 nodes earlier. At 15,000 the last pass has
    // searched the move to the end again.
    private static final Cut DEPTH_NINE_NNUE = new Cut(true, "8/2B2K2/8/p5kp/Pb6/7P/8/8 w - - 4 74", 13_867, "c7d8", "f7g7");
    private static final Cut LATER_PASS_NOT_THERE_YET = new Cut(false,
            "8/p7/Pk2bp2/2p5/4p1p1/2K1P1Pp/4BP1P/8 b - - 1 45", 870, "e6c8", "f6f5");

    private static final List<Cut> STANDING = List.of(PLAIN_CLASSICAL, PLAIN_NNUE, OVER_AN_EXACT_THIRD_CLASSICAL,
            OVER_AN_EXACT_THIRD_NNUE, DEPTH_ELEVEN, DEPTH_NINE_NNUE, LATER_PASS_NOT_THERE_YET);

    @Test
    void theMoveThatFailedHighIsPlayedAndReportedAsALowerBound() {
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            assertFailHighAnswer(cut);
        }
    }

    @Test
    void itGoesAheadOfAThirdMoveWithAnExactScoreInTheCutPass() {
        assertFailHighAnswer(OVER_AN_EXACT_THIRD_CLASSICAL);
        assertFailHighAnswer(OVER_AN_EXACT_THIRD_NNUE);
    }

    @Test
    void itHoldsAtDeeperIterations() {
        assertFailHighAnswer(DEPTH_ELEVEN);
        assertFailHighAnswer(DEPTH_NINE_NNUE);
    }

    @Test
    void aLaterPassThatHasNotReachedTheMoveLeavesItStanding() {
        assertFailHighAnswer(LATER_PASS_NOT_THERE_YET);
    }

    /** The same kind of cut, later: a later pass has searched the move to the end again without it failing high. */
    @Test
    void aMoveSearchedToTheEndAgainIsNoLongerTheAnswer() {
        // Recaptured after #602 in the same position: b4d2 fails high (-69) and scores -88 in the next pass.
        for (Cut cut : List.of(
                new Cut(false, "8/8/8/6k1/1bN2p1p/3BpK2/6P1/8 b - - 3 57", 1266, "b4d2", "b4c3"),
                new Cut(true, "1r4k1/5pp1/3p3p/1p1PbP1P/4P3/PB4P1/1PR3K1/q4Q2 b - - 5 47", 808, "e5b2", "a1f1"))) {
            assertBefore(cut, search(cut, SearchSwitches.production()));
        }
    }

    @Test
    void aFailLowAfterTheFailHighDropsTheMoveOnceThePassReachesIt() {
        for (Cut cut : List.of(
                new Cut(false, "8/pp3k1p/3p2p1/1Pp1bp2/r4N2/n1P1P1P1/3R1PKP/B7 w - - 0 27", 1653, "f4d3", "d2a2"),
                new Cut(true, "8/1p6/2p2k2/2R2b2/P4N1r/2P1K3/2P5/8 b - - 1 32", 1349, "f5c2", "f5c8"))) {
            assertBefore(cut, search(cut, SearchSwitches.production()));
        }
    }

    /** A mate score is a distance and not a strength, so a bound on one decides nothing. */
    @Test
    void aMoveThatFailedHighWithAMateScoreIsNotPlayed() {
        // Recaptured after #588 and again after #602. No cut of the study's positions has a standing fail high with a mate
        // score any more, so this is a mate in 3 of the known mate list. The last pass has not reached the move again.
        Cut cut = new Cut(true, "r1bq4/ppp1nprp/8/2bk2B1/P2pN3/3Q4/1PP2PPP/R3R1K1 w - - 0 1", 2928, "e4f6", "d3b3");

        assertBefore(cut, search(cut, SearchSwitches.production()));
    }

    /**
     * When the move that failed high is the last depth's move, it is the answer already. Raising its score to the bound
     * would change no move and would pass a bound to readers that take it for a score, so nothing is changed: not the
     * score, the depth, the line or the reports.
     */
    @Test
    void aFailHighByTheMoveThatIsPlayedAnywayChangesNothing() {
        Properties off = new Properties();
        off.setProperty("vex.failhighanswer", "off");
        // The Classical cut was recaptured after #588 and again after #602: at both used before nothing fails high any more,
        // which this test cannot notice by itself.
        for (Cut cut : List.of(
                new Cut(false, "r2qk2r/R2b1pp1/1p1bpn1p/3p4/3P4/4P2P/1PP1BPP1/1N1QK1NR w Kk - 3 8", 10_000, "a7a8", "a7a8"),
                new Cut(true, "8/1r6/7k/p7/P5pP/1PR5/5PK1/8 b - - 1 51", 10_000, "b7b4", "b7b4"))) {
            assertEquals(report(search(cut, SearchSwitches.parse(off))), report(search(cut, SearchSwitches.production())),
                    cut.toString());
        }
    }

    /**
     * The cut pass has scored a move exactly above the bound of the move that failed high: in the first cut the last
     * depth's move, searched again (325 against 288), in the second a third move (206 against 198). "At least 288" does
     * not say "better than 325", so the answer and the reports are those without the rule.
     *
     * <p>Both were recaptured after #588 and again after #602. At the budgets of the study no cut is of this kind any
     * more. These are positions of the study at other budgets.
     */
    @Test
    void aBoundDoesNotOutrankAHigherScoreOfTheCutPass() {
        Properties off = new Properties();
        off.setProperty("vex.failhighanswer", "off");
        for (Cut cut : List.of(
                new Cut(true, "2R2b2/r5k1/5p1p/P3p2P/2N1r3/1PB3PK/5P2/8 w - - 5 39", 34_898, "b3b4", "c4e3"),
                new Cut(false, "4r1k1/1rq2pb1/2p3p1/2n1p2p/p1PpP1bP/3P1NP1/RPQN1PB1/1K3R2 b - - 11 31", 3221, "e8b8",
                        "c7e7"))) {
            Answer answer = search(cut, SearchSwitches.production());
            assertBefore(cut, answer);
            assertEquals(report(search(cut, SearchSwitches.parse(off))), report(answer), cut.toString());
        }
    }

    /**
     * What the rule can cost. The bound is not a score: searched to the end of the same depth, the engine goes back to
     * the move from before the rule. In the first two cuts, positions of the study, Stockfish 18 (1,500,000 nodes, each
     * move alone) finds the move that failed high the worse one: f3g5 where c3d4 keeps the balance (-176 against -43),
     * and b3b4 where d4d2 holds better (-148 against -82). In the third, with Empyrean I, both moves win (+458 and
     * +441), so there the rule costs nothing.
     *
     * <p>The second and the third were taken after #602, when the two Empyrean I cuts used before stopped showing the
     * case. Of the 144 cuts of the replay where the rule applies on develop 7b347c2b, 21 are taken back at the end of the
     * depth, and only these two Classical positions have a move that Stockfish finds worse by more than 0.01 in expected
     * score.
     */
    @Test
    void theRestOfTheDepthCanTakeBackTheMoveThatFailedHigh() {
        record Refuted(Cut cut, int depth) {
        }
        for (Refuted r : List.of(
                new Refuted(new Cut(false, "1r3rk1/1ppq2pp/p1n5/2b5/3pQ1b1/2P2NP1/PB3PBP/1R1R2K1 w - - 0 15", 10_000,
                        "f3g5", "c3d4"), 6),
                new Refuted(new Cut(false, "2br4/5pk1/p1Rb1n2/Pp1P2p1/3R2P1/1P3B1P/5PK1/8 w - - 7 31", 22_000, "b3b4",
                        "d4d2"), 8),
                new Refuted(new Cut(true, "3r4/3r3p/1P4pk/p4p2/2R5/8/6P1/1R3B1K w - - 1 40", 10_000, "f1e2",
                        "c4c7"), 6))) {
            assertFailHighAnswer(r.cut());
            Searcher searcher = searcher(r.cut(), SearchSwitches.production());
            SearchResult finished = searcher.searchDepth(new Board(r.cut().fen()), r.depth());
            assertEquals(r.cut().before(), SanConverter.toUci(finished.bestMove()), "depth " + r.depth() + ": " + r.cut());
            assertFalse(finished.lowerBound(), "a completed depth has an exact score: " + r.cut());
        }
    }

    // The scripted cases below drive one iteration's aspiration passes directly, from a previous score of 0 (window -25
    // to 25, then -25 to 50, then full). The root moves are tried in generation order after the last depth's move, and
    // each entry of a script is the root score that the next search of that move's child returns.

    /** A fail high of a finished pass is played, and the unfinished search of another move in the next pass is not. */
    @Test
    void anUnfinishedResearchIsNotPlayedAndDoesNotReplaceTheFinishedFailHigh() throws Exception {
        // Pass 1: the third move fails high. Pass 2: the second move's zero window search says it is above alpha, and the
        // stop comes before its full window search. That result is unfinished and is dropped.
        Scripted s = new Scripted().move(0, 0, 0).move(1, -5, 10).move(2, 80).stopAt(1, 2);
        assertFailHigh(s.run(), s.moves.get(2), 80);
    }

    /** With no finished fail high, a zero window search above alpha whose full window search is cut decides nothing. */
    @Test
    void anUnfinishedResearchWithoutAFinishedFailHighDecidesNothing() throws Exception {
        Scripted s = new Scripted().move(0, 0).move(1, 10).stopAt(1, 1);
        assertNotFailHigh(s.run(), s.moves.get(0));
    }

    @Test
    void theLaterOfTwoFailHighsIsPlayed() throws Exception {
        Scripted s = new Scripted().move(0, 0, 0).move(1, -5, 60).move(2, 80).stopAt(1, 2);
        assertFailHigh(s.run(), s.moves.get(1), 60);
    }

    @Test
    void aMoveRefutedByTheNextPassIsNotPlayed() throws Exception {
        Scripted s = new Scripted().move(0, 0, 0).move(1, 80, -100).stopAt(1, 2);
        assertNotFailHigh(s.run(), s.moves.get(0));
    }

    /** After two fail highs the full window pass scores the last depth's move at 200: "at least 80" does not beat it. */
    @Test
    void aHigherExactScoreOfTheLastDepthsMoveIsKept() throws Exception {
        Scripted s = new Scripted().move(0, 0, 0, 200).move(1, -5).move(2, 80, 80).stopAt(0, 3);
        Object result = s.run();
        assertNotFailHigh(result, s.moves.get(0));
        assertEquals(200, field(result, "bestScore"));
    }

    /** The full window pass finds a mate with another move. It is no exact score, but the bound does not go ahead of it. */
    @Test
    void aMateFoundByTheCutPassIsNotPassedOverForTheBound() throws Exception {
        int mate = Searcher.MATE_SCORE - 9;
        Scripted s = new Scripted().move(0, 0, 0, 0).move(1, -5, -5, mate, mate).move(2, 80, 80).stopAt(1, 4);
        Object result = s.run();
        assertNotFailHigh(result, s.moves.get(1));
        assertEquals(false, field(result, "exactPartial"), "so develop's answer, the last depth's move, stands");
    }

    /** Interrupting after a decisive fail high leaves the searcher as it is left without the rule. */
    @Test
    void theRuleChangesNoSearchState() {
        Properties off = new Properties();
        off.setProperty("vex.failhighanswer", "off");
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            List<String> next = new ArrayList<>();
            for (SearchSwitches switches : List.of(SearchSwitches.production(), SearchSwitches.parse(off))) {
                Searcher searcher = searcher(cut, switches);
                searcher.setNodeBudget(SearchNodeBudget.unshared(cut.budget()));
                Board board = new Board(cut.fen());
                long hash = board.getZobristHash();
                searcher.iterativeDeepening(board, 100, () -> false, () -> false, null);
                assertEquals(hash, board.getZobristHash(), cut.toString());
                searcher.setNodeBudget(null);
                List<IterationInfo> infos = new ArrayList<>();
                SearchResult after = searcher.iterativeDeepening(board, 7, () -> false, () -> false, infos::add);
                next.add(report(new Answer(after, infos)));
            }
            assertEquals(next.get(1), next.get(0), cut.toString());
        }
    }

    @Test
    void theSwitchGivesTheAnswerFromBeforeTheRule() {
        Properties off = new Properties();
        off.setProperty("vex.failhighanswer", "off");
        for (Cut cut : STANDING) {
            assertBefore(cut, search(cut, SearchSwitches.parse(off)));
        }
    }

    /** The exception to #356 is for the clock. A node limit gives the answer from before the rule. */
    @Test
    void aNodeLimitDoesNotPlayTheMoveThatFailedHigh() {
        for (Cut cut : STANDING) {
            Searcher searcher = searcher(cut, SearchSwitches.production());
            searcher.clockExpired = new Searcher().clockExpired;
            assertBefore(cut, search(cut, searcher));
        }
    }

    /** The same script as in anUnfinishedResearchIsNotPlayedAndDoesNotReplaceTheFinishedFailHigh, cut by a command. */
    @Test
    void aStopCommandDoesNotPlayTheMoveThatFailedHigh() throws Exception {
        Scripted s = new Scripted().move(0, 0, 0).move(1, -5, 10).move(2, 80).stopAt(1, 2).byCommand();
        assertNotFailHigh(s.run(), s.moves.get(0));
    }

    /** A timed search that something else cuts before its time is up is no clock cut either. */
    @Test
    void aTimedSearchCutBeforeItsTimeDoesNotPlayTheMoveThatFailedHigh() {
        TimeManager time = new TimeManager();
        time.configureMovetime(3_600_000);
        Searcher searcher = searcher(PLAIN_CLASSICAL, SearchSwitches.production());
        searcher.setNodeBudget(SearchNodeBudget.unshared(PLAIN_CLASSICAL.budget()));
        List<IterationInfo> infos = new ArrayList<>();
        SearchResult result = searcher.searchWithTimeManager(new Board(PLAIN_CLASSICAL.fen()), 100, time, () -> false,
                infos::add);
        assertBefore(PLAIN_CLASSICAL, new Answer(result, infos));
    }

    /** In a timed search the rule reads the hard limit of that search, and nothing of it is left afterwards. */
    @Test
    void theClockOfATimedSearchIsReadWhileItRuns() {
        TimeManager time = new TimeManager();
        time.configureMovetime(3_600_000);
        Searcher searcher = new Searcher();
        List<Boolean> read = new ArrayList<>();
        SearchResult result = searcher.searchWithTimeManager(new Board(), 100, time, () -> false, info -> {
            if (read.isEmpty()) {
                read.add(searcher.clockExpired.getAsBoolean());
                time.configureMovetime(1);
                while (!time.shouldStopHard()) {
                    Thread.onSpinWait();
                }
                read.add(searcher.clockExpired.getAsBoolean());
            }
        });
        assertEquals(List.of(false, true), read);
        assertFalse(searcher.clockExpired.getAsBoolean(), "the clock of a finished search is still read");
        assertTrue(result.depthReached() < 100);
    }

    // The timed cases below cut a timed search at a node count, and every limit and command becomes true at that count,
    // so that the cut falls where the study's cut falls and nothing depends on the wall clock.

    /** The control of the two cases after it: the same cut made by the hard limit plays the move. */
    @Test
    void theHardLimitOfATimedSearchPlaysTheMoveThatFailedHigh() {
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            Searcher searcher = searcher(cut, SearchSwitches.production());
            BooleanSupplier reached = nodesPast(searcher, cut);
            TestClock time = new TestClock();
            time.softPassed = reached;
            time.hardPassed = reached;

            assertFailHighAnswer(cut, timed(cut, searcher, time, () -> false));
        }
    }

    /** A stop command after the soft limit and before the hard limit is not the clock. */
    @Test
    void aStopBetweenTheTimeLimitsDoesNotPlayTheMoveThatFailedHigh() {
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            Searcher searcher = searcher(cut, SearchSwitches.production());
            BooleanSupplier reached = nodesPast(searcher, cut);
            TestClock time = new TestClock();
            time.softPassed = reached;

            assertBefore(cut, timed(cut, searcher, time, reached));
        }
    }

    /**
     * Documents present behaviour, which no decision has confirmed: a stop command that is up when the hard limit has
     * expired too counts as the clock, so the move that failed high is played. The amendment of #356 does not name this
     * case. If it is read the other way, this expectation changes with the code.
     */
    @Test
    void aStopTogetherWithAnExpiredHardLimitPlaysTheMoveThatFailedHighAsTheCodeStands() {
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            Searcher searcher = searcher(cut, SearchSwitches.production());
            BooleanSupplier reached = nodesPast(searcher, cut);
            TestClock time = new TestClock();
            time.hardPassed = reached;

            assertFailHighAnswer(cut, timed(cut, searcher, time, reached));
        }
    }

    /** A spent node budget after the soft limit and before the hard limit is not the clock either. */
    @Test
    void aNodeLimitBetweenTheTimeLimitsDoesNotPlayTheMoveThatFailedHigh() {
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            Searcher searcher = searcher(cut, SearchSwitches.production());
            SearchNodeBudget budget = SearchNodeBudget.unshared(cut.budget());
            searcher.setNodeBudget(budget);
            TestClock time = new TestClock();
            time.softPassed = budget::isExhausted;

            assertBefore(cut, timed(cut, searcher, time, () -> false));
        }
    }

    /**
     * A pondering search has no clock, so a stop command gets the answer from before the rule. From ponderhit on it is a
     * timed search, and the hard limit that expires then may play the move. The hit is dated two hours back, which spends
     * the hour of the move time at once.
     */
    @Test
    void aPonderSearchPlaysTheMoveThatFailedHighOnlyWhenTheClockExpiresAfterPonderhit() {
        for (Cut cut : List.of(PLAIN_CLASSICAL, PLAIN_NNUE)) {
            Searcher stopped = searcher(cut, SearchSwitches.production());
            assertBefore(cut, timed(cut, stopped, pondering(), nodesPast(stopped, cut)));

            Searcher hit = searcher(cut, SearchSwitches.production());
            BooleanSupplier reached = nodesPast(hit, cut);
            TimeManager time = pondering();
            AtomicBoolean sent = new AtomicBoolean();
            // The command thread of UCI is stood in for by the poll of the stop flag, which no stop command raises here.
            assertFailHighAnswer(cut, timed(cut, hit, time, () -> {
                if (reached.getAsBoolean() && sent.compareAndSet(false, true)) {
                    time.configurePonderHit(System.nanoTime() - TimeUnit.HOURS.toNanos(2));
                }
                return false;
            }));
        }
    }

    /** The overload without a stop flag or a listener reads the clock too, and leaves nothing of it behind. */
    @Test
    void theTimedSearchWithoutAListenerPlaysTheMoveThatFailedHighOnTheClock() {
        Searcher searcher = searcher(PLAIN_CLASSICAL, SearchSwitches.production());
        searcher.clockExpired = new Searcher().clockExpired;
        TestClock time = new TestClock();
        time.hardPassed = nodesPast(searcher, PLAIN_CLASSICAL);

        SearchResult result = searcher.searchWithTimeManager(new Board(PLAIN_CLASSICAL.fen()), 100, time);

        assertEquals(PLAIN_CLASSICAL.failHigh(), SanConverter.toUci(result.bestMove()));
        assertTrue(result.lowerBound());
        assertFalse(searcher.clockExpired.getAsBoolean(), "the clock of a finished search is still read");
    }

    @Test
    void aMoveThatFailedHighWithATablebaseScoreIsNotPlayed() throws Exception {
        // A table win found n plies below the root scores n less than one at the root.
        for (int ply : new int[] {0, 1, 40}) {
            int tablebaseWin = Searcher.MATE_SCORE - 2 * Searcher.MAX_PLY - ply;
            Scripted s = new Scripted().move(0, 0, 0).move(1, -5, 10).move(2, tablebaseWin).stopAt(1, 2);
            assertNotFailHigh(s.run(), s.moves.get(0));
        }
    }

    @Test
    void theSwitchIsOnByDefaultEchoedWhenOffAndRefusesOtherValues() {
        assertTrue(SearchSwitches.production().failHighAnswer());
        Properties p = new Properties();
        p.setProperty("vex.failhighanswer", "on");
        assertNull(SearchSwitches.parse(p).echoLine());
        p.setProperty("vex.failhighanswer", "OFF");
        assertFalse(SearchSwitches.parse(p).failHighAnswer());
        assertEquals(SearchSwitches.ECHO_PREFIX + "failhighanswer", SearchSwitches.parse(p).echoLine());
        p.setProperty("vex.off", "lmr");
        assertEquals(SearchSwitches.ECHO_PREFIX + "lmr,failhighanswer", SearchSwitches.parse(p).echoLine());
        p.setProperty("vex.failhighanswer", "false");
        assertThrows(IllegalArgumentException.class, () -> SearchSwitches.parse(p));
    }

    private record Answer(SearchResult result, List<IterationInfo> infos) {
        IterationInfo last() {
            return infos.get(infos.size() - 1);
        }
    }

    /** Everything the search says, apart from the clock and the table fill. */
    private static String report(Answer answer) {
        StringBuilder sb = new StringBuilder();
        SearchResult result = answer.result();
        sb.append(SanConverter.toUci(result.bestMove())).append(' ').append(result.scoreCp()).append(' ')
                .append(result.depthReached()).append(' ').append(uci(result.principalVariation()));
        for (IterationInfo info : answer.infos()) {
            sb.append(" | ").append(info.depth()).append(' ').append(info.seldepth()).append(' ').append(info.scoreCp())
                    .append(' ').append(info.nodes()).append(' ').append(uci(info.pv())).append(' ')
                    .append(info.completed()).append(info.discarded()).append(info.lowerBound());
        }
        return sb.toString();
    }

    private static List<String> uci(List<Move> moves) {
        return moves.stream().map(SanConverter::toUci).toList();
    }

    /** A time manager whose limits pass when a test says so, and not by the wall clock. */
    private static final class TestClock extends TimeManager {
        private BooleanSupplier softPassed = () -> false;
        private BooleanSupplier hardPassed = () -> false;

        @Override
        public boolean shouldStopSoft() {
            return softPassed.getAsBoolean();
        }

        @Override
        public boolean shouldStopHard() {
            return hardPassed.getAsBoolean();
        }
    }

    /** True once the search has entered more nodes than the cut's budget. The budget given here only counts. */
    private static BooleanSupplier nodesPast(Searcher searcher, Cut cut) {
        SearchNodeBudget counter = SearchNodeBudget.unshared(Long.MAX_VALUE);
        searcher.setNodeBudget(counter);
        return () -> counter.nodesConsumed() > cut.budget();
    }

    private static TimeManager pondering() {
        TimeManager time = new TimeManager();
        time.configureMovetime(3_600_000);
        time.configurePonder();
        return time;
    }

    private static Answer timed(Cut cut, Searcher searcher, TimeManager time, BooleanSupplier externalStop) {
        List<IterationInfo> infos = new ArrayList<>();
        SearchResult result = searcher.searchWithTimeManager(new Board(cut.fen()), 100, time, externalStop, infos::add);
        return new Answer(result, infos);
    }

    private static void assertFailHighAnswer(Cut cut) {
        assertFailHighAnswer(cut, search(cut, SearchSwitches.production()));
    }

    private static void assertFailHighAnswer(Cut cut, Answer answer) {
        SearchResult result = answer.result();
        IterationInfo last = answer.last();
        assertEquals(cut.failHigh(), SanConverter.toUci(result.bestMove()), cut.toString());
        assertEquals(cut.failHigh(), SanConverter.toUci(result.principalVariation().get(0)), cut.toString());
        assertEquals(cut.failHigh(), SanConverter.toUci(last.pv().get(0)), cut.toString());
        assertTrue(result.principalVariation().size() > 1, "the line has no ponder move: " + cut);
        assertEquals(uci(result.principalVariation()), uci(last.pv()), cut.toString());
        Board board = new Board(cut.fen());
        for (String step : uci(result.principalVariation())) {
            List<Move> legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
            int index = uci(legal).indexOf(step);
            assertTrue(index >= 0, step + " in the line is not legal: " + cut);
            board.makeMove(legal.get(index));
        }
        assertTrue(last.lowerBound(), cut.toString());
        assertFalse(last.completed(), cut.toString());
        assertFalse(last.discarded(), cut.toString());
        assertEquals(result.scoreCp(), last.scoreCp(), cut.toString());
        assertEquals(result.depthReached() + 1, last.depth(), "the depth of the cut iteration: " + cut);
        assertTrue(result.aborted(), cut.toString());
        assertTrue(result.lowerBound(), "the result says that its score is a bound: " + cut);
    }

    private static void assertBefore(Cut cut, Answer answer) {
        assertEquals(cut.before(), SanConverter.toUci(answer.result().bestMove()), cut.toString());
        assertTrue(answer.infos().stream().noneMatch(IterationInfo::lowerBound), cut.toString());
        assertFalse(answer.result().lowerBound(), cut.toString());
    }

    /** The settings of the study's harness, so that a budget cuts where it cut there. The budget stands in for the clock. */
    private static Searcher searcher(Cut cut, SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setContempt(0);
        searcher.setTranspositionTableSizeMb(16);
        searcher.setPawnHashSizeMb(1);
        if (cut.nnue()) {
            searcher.setEvaluatorStrategy(new NnueEvaluator(NETWORK));
        }
        searcher.clockExpired = () -> true;
        return searcher;
    }

    private static void assertFailHigh(Object result, Move move, int bound) throws Exception {
        assertEquals(SanConverter.toUci(move), SanConverter.toUci((Move) field(result, "bestMove")));
        assertEquals(true, field(result, "lowerBound"));
        assertEquals(bound, field(result, "bestScore"));
    }

    private static void assertNotFailHigh(Object result, Move move) throws Exception {
        assertEquals(SanConverter.toUci(move), SanConverter.toUci((Move) field(result, "bestMove")));
        assertEquals(false, field(result, "lowerBound"));
    }

    private static Object field(Object rootResult, String name) throws Exception {
        Method accessor = rootResult.getClass().getDeclaredMethod(name);
        accessor.setAccessible(true);
        return accessor.invoke(rootResult);
    }

    /** One iteration with a controlled score per search of each root move, stopped by the search that is named. */
    private static final class Scripted {
        private final Board board = new Board("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1");
        private final List<Move> moves;
        private final Map<Long, int[]> scripts = new HashMap<>();
        private final Map<Long, Integer> searches = new HashMap<>();
        private final AtomicBoolean stop = new AtomicBoolean();
        private long stopHash;
        private int stopSearch;
        private boolean clock = true;

        Scripted() {
            board.setSearchMode(true);
            moves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        }

        Scripted move(int index, int... rootScores) {
            scripts.put(childHash(index), rootScores);
            return this;
        }

        /** The stop flag goes up during search number {@code search} (from 1) of that move's child. */
        Scripted stopAt(int index, int search) {
            stopHash = childHash(index);
            stopSearch = search;
            return this;
        }

        /** The cut is a stop command and not the clock. */
        Scripted byCommand() {
            clock = false;
            return this;
        }

        private long childHash(int index) {
            board.makeMove(moves.get(index));
            long hash = board.getZobristHash();
            board.unmakeMove();
            return hash;
        }

        Object run() throws Exception {
            Searcher searcher = new Searcher(false, true, false, false, false, false);
            searcher.clockExpired = () -> clock;
            searcher.setEvaluatorStrategy(child -> {
                long hash = child.getZobristHash();
                int[] script = scripts.getOrDefault(hash, new int[] {-10});
                int search = searches.merge(hash, 1, Integer::sum);
                if (hash == stopHash && search == stopSearch) {
                    stop.set(true);
                }
                return -script[Math.min(search, script.length) - 1];
            });
            Method method = Searcher.class.getDeclaredMethod("searchRootWithAspiration", Board.class, int.class,
                    Move.class, int.class, BooleanSupplier.class, int.class, List.class);
            method.setAccessible(true);
            BooleanSupplier stopped = stop::get;
            Object result = method.invoke(searcher, board, 1, moves.get(0), 0, stopped, 0, List.of());
            assertEquals(true, field(result, "aborted"), "the script must cut the iteration");
            return result;
        }
    }

    private static Answer search(Cut cut, SearchSwitches switches) {
        return search(cut, searcher(cut, switches));
    }

    private static Answer search(Cut cut, Searcher searcher) {
        searcher.setNodeBudget(SearchNodeBudget.unshared(cut.budget()));
        List<IterationInfo> infos = new ArrayList<>();
        SearchResult result = searcher.iterativeDeepening(new Board(cut.fen()), 100, () -> false, () -> false, infos::add);
        // In the first pass of a depth no fail high can stand yet. Without this a cut that a change of the tree has moved
        // there passes every test that expects the answer from before the rule, and tests nothing.
        assertTrue(searcher.timeStats().abortedInResearch, "the tree has changed, the cut is not in a later pass: " + cut);
        return new Answer(result, infos);
    }

    private static NnueNetwork network() {
        try {
            return NnueNetwork.load(Path.of(System.getProperty("basedir", "."), "..", "networks", "empyrean-1",
                    "empyrean-1.nnue"));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
