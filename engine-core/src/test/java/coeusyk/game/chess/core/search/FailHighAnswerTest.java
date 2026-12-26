package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.notation.SanConverter;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The answer after a fail high: when the first line's iteration is cut and a root move failed high in an earlier pass of
 * that depth and was not searched to the end again, that move is played. Every case is a node budget cut of a position
 * from the study in docs/engineering/investigations/2026-12-26-answer-after-a-fail-high.md, so the fail high is the
 * search's own. The moves and budgets come from the study's logs, not from this code.
 */
class FailHighAnswerTest {

    private static final NnueNetwork NETWORK = network();

    /** A cut: where it is, the move that failed high, and the move the search answered with before this rule. */
    private record Cut(boolean nnue, String fen, long budget, String failHigh, String before) {
    }

    private static final Cut PLAIN_CLASSICAL = new Cut(false,
            "8/8/8/6k1/1bN2p1p/3BpK2/6P1/8 b - - 3 57", 749, "b4f8", "b4c3");
    private static final Cut PLAIN_NNUE = new Cut(true,
            "8/4r1p1/P1Pk3p/P6P/4B3/5K2/6P1/8 b - - 5 35", 655, "e7a7", "d6c5");
    private static final Cut OVER_AN_EXACT_THIRD_CLASSICAL = new Cut(false,
            "r3r1k1/1pqn1pp1/1n1p2p1/1PpP4/p1Pb4/P1N4P/1BQ1BPP1/3RR1K1 w - - 1 18", 10_000, "d1b1", "c3b1");
    private static final Cut OVER_AN_EXACT_THIRD_NNUE = new Cut(true,
            "8/8/8/KP3q2/8/8/1Q4k1/8 b - - 22 108", 10_000, "g2f1", "g2f3");
    private static final Cut DEPTH_TEN = new Cut(false, "8/8/4kp1p/6p1/6P1/4K1P1/8/8 b - - 0 94", 33_000, "e6d5", "e6e5");
    private static final Cut DEPTH_NINE_NNUE = new Cut(true, "8/2B2K2/8/p5kp/Pb6/7P/8/8 w - - 4 74", 15_000, "f7g7", "c7b6");
    private static final Cut FAIL_LOW_PASS_NOT_THERE_YET = new Cut(false,
            "8/p7/Pk2bp2/2p5/4p1p1/2K1P1Pp/4BP1P/8 b - - 1 45", 870, "e6c8", "f6f5");

    private static final List<Cut> STANDING = List.of(PLAIN_CLASSICAL, PLAIN_NNUE, OVER_AN_EXACT_THIRD_CLASSICAL,
            OVER_AN_EXACT_THIRD_NNUE, DEPTH_TEN, DEPTH_NINE_NNUE, FAIL_LOW_PASS_NOT_THERE_YET);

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
        assertFailHighAnswer(DEPTH_TEN);
        assertFailHighAnswer(DEPTH_NINE_NNUE);
    }

    @Test
    void aFailLowPassThatHasNotReachedTheMoveLeavesItStanding() {
        assertFailHighAnswer(FAIL_LOW_PASS_NOT_THERE_YET);
    }

    /** The same kind of cut, later: a later pass has searched the move to the end again without it failing high. */
    @Test
    void aMoveSearchedToTheEndAgainIsNoLongerTheAnswer() {
        for (Cut cut : List.of(
                new Cut(false, PLAIN_CLASSICAL.fen(), 1076, "b4f8", "b4c3"),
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
        Cut cut = new Cut(true, "k7/3QNpp1/4p3/p3P3/1pr2P2/2P5/q1PR3P/2RK4 w - - 0 36", 178_039, "d7d8", "c3b4");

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
        for (Cut cut : List.of(
                new Cut(false, "8/5k2/1p2r2p/p7/P3p1p1/1P1p2P1/5P2/3R1K2 b - - 3 53", 10_000, "e6c6", "e6c6"),
                new Cut(true, "8/1r6/7k/p7/P5pP/1PR5/5PK1/8 b - - 1 51", 10_000, "b7b4", "b7b4"))) {
            assertEquals(report(search(cut, SearchSwitches.parse(off))), report(search(cut, SearchSwitches.production())),
                    cut.toString());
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

    private static void assertFailHighAnswer(Cut cut) {
        Answer answer = search(cut, SearchSwitches.production());
        SearchResult result = answer.result();
        IterationInfo last = answer.last();
        assertEquals(cut.failHigh(), SanConverter.toUci(result.bestMove()), cut.toString());
        assertEquals(cut.failHigh(), SanConverter.toUci(result.principalVariation().get(0)), cut.toString());
        assertEquals(cut.failHigh(), SanConverter.toUci(last.pv().get(0)), cut.toString());
        assertTrue(last.lowerBound(), cut.toString());
        assertFalse(last.completed(), cut.toString());
        assertFalse(last.discarded(), cut.toString());
        assertEquals(result.scoreCp(), last.scoreCp(), cut.toString());
        assertEquals(result.depthReached() + 1, last.depth(), "the depth of the cut iteration: " + cut);
        assertTrue(result.aborted(), cut.toString());
    }

    private static void assertBefore(Cut cut, Answer answer) {
        assertEquals(cut.before(), SanConverter.toUci(answer.result().bestMove()), cut.toString());
        assertTrue(answer.infos().stream().noneMatch(IterationInfo::lowerBound), cut.toString());
    }

    /** The settings of the study's harness, so that a budget cuts where it cut there. */
    private static Answer search(Cut cut, SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setContempt(0);
        searcher.setTranspositionTableSizeMb(16);
        searcher.setPawnHashSizeMb(1);
        if (cut.nnue()) {
            searcher.setEvaluatorStrategy(new NnueEvaluator(NETWORK));
        }
        searcher.setNodeBudget(SearchNodeBudget.unshared(cut.budget()));
        List<IterationInfo> infos = new ArrayList<>();
        SearchResult result = searcher.iterativeDeepening(new Board(cut.fen()), 100, () -> false, () -> false, infos::add);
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
