package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.EvalParams;
import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.function.Executable;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Issue #477: an iterative-deepening search with the production pruning reports a shallow root score that pure
 * alpha-beta and a fresh search of the child position do not support.
 *
 * <p>Position: 1.e4 e5 2.Bc4 Nc6 3.Nc3, Black to move. At ATK_WEIGHT_QUEEN 4 and depth 4 the search below reports
 * 3...b5 at +223 for Black (PV b7b5 c4f7 e8f7 c3b5), while pure alpha-beta gives +5 and a fresh depth 3 search from
 * the position after 3...b5 gives White +86, so the overestimate is about 300 cp.
 *
 * <p>Mechanism, from a trace of the ply 1 node after 3...b5 (see the investigation write-up). Both good White replies
 * are refuted only because the node three plies below the root, a non-PV node with one ply left, prunes the move that
 * saves the attacked piece. After 4.Nxb5 a6 late move pruning keeps two quiet moves (the killers d2d3 and a2a3) and
 * drops every knight retreat. After 4.Bxb5 a6 the same pruning drops every bishop retreat, and SEE pruning drops 5.Bxc6
 * because the bishop (330) takes a knight (320) that a pawn recaptures, which SEE rates -10. Quiescence then takes the
 * piece for free, ply 2 reports a win for Black and the ply 1 node returns that as an exact value.
 *
 * <p>The search flags are those of the former {@code SearcherTest.moveOrderingReducesNodesComparedToDisabledOrdering}
 * (aspiration, null move, LMR, futility/razoring and check extensions off). With every flag on, develop reports +6 for
 * this position at depth 4, so the shipped search does not show this exact number. The pruning rules are the same.
 */
class RootScoreSoundnessTest {

    private static final String FEN = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3";
    private static final int DEPTH = 4;
    /** About half of the 218 cp gap seen on develop. It is a soundness bound, not a tuned value. */
    private static final int MARGIN_CP = 150;

    private static int scoreWith(SearchSwitches switches) {
        int saved = EvalParams.ATK_WEIGHT_QUEEN;
        EvalParams.ATK_WEIGHT_QUEEN = 4;
        try {
            Searcher searcher = new Searcher(true, false, false, false, false, false, switches);
            return searcher.searchDepth(new Board(FEN), DEPTH).scoreCp();
        } finally {
            EvalParams.ATK_WEIGHT_QUEEN = saved;
        }
    }

    private static int pureAlphaBetaScore() {
        return scoreWith(SearchSwitches.withOff(SearchSwitches.Feature.values()));
    }

    @Test
    void productionPruningStaysWithinMarginOfPureAlphaBeta() {
        int pure = pureAlphaBetaScore();
        int production = scoreWith(SearchSwitches.production());

        assertTrue(Math.abs(production - pure) <= MARGIN_CP,
                "production score " + production + " is more than " + MARGIN_CP + " cp from pure alpha-beta " + pure);
    }

    /** Attribution: each of the four features the issue names, switched off alone, brings the score back inside the margin. */
    @Test
    void switchingOffAnyOneOfTheFourNamedFeaturesRestoresTheScore() {
        int pure = pureAlphaBetaScore();
        assertAll(Stream.of(SearchSwitches.Feature.LMP, SearchSwitches.Feature.SEE_PRUNE,
                        SearchSwitches.Feature.CORR_HIST, SearchSwitches.Feature.Q_SEE)
                .map(feature -> (Executable) () -> {
                    int score = scoreWith(SearchSwitches.withOff(feature));
                    assertTrue(Math.abs(score - pure) <= MARGIN_CP, feature + " off: score " + score
                            + " is more than " + MARGIN_CP + " cp from pure alpha-beta " + pure);
                }));
    }
}
