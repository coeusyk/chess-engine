package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * The linear feature path of the tuner for a blocked passed pawn: a pawn whose stop square holds an enemy piece
 * counts for half in its PASSED_MG and PASSED_EG feature, a free one counts in full, and Black carries the opposite
 * sign. {@code TunerEvaluator.evaluateStatic} has its own integer copy of the rule, pinned by
 * {@code CoreTunerParityTest}; this test pins the float weights the gradient uses, so a wrong index, a wrong sign or
 * a lost 0.5 fails here.
 */
class BlockedPasserFeatureTest {

    // Phase 1 of 24 in all four positions (one knight), so the tapers are 1/24 and 23/24.
    private static final float MG_TAPER = 1.0f / 24;
    private static final float EG_TAPER = 1.0f - MG_TAPER;
    private static final float EPS = 1e-6f;

    // White passer on e5 (index 4) with the black knight on e6 (blocked) or on a6 (free), and the color-flipped pair.
    private static final String WHITE_BLOCKED = "4k3/8/4n3/4P3/8/8/8/4K3 w - - 0 1";
    private static final String WHITE_FREE = "4k3/8/n7/4P3/8/8/8/4K3 w - - 0 1";
    private static final String BLACK_BLOCKED = "4k3/8/8/8/4p3/4N3/8/4K3 b - - 0 1";
    private static final String BLACK_FREE = "4k3/8/8/8/4p3/N7/8/4K3 b - - 0 1";

    private static final int IDX = 4;

    private static PositionFeatures features(String fen) {
        List<PositionFeatures> list = PositionFeatures.buildList(
                List.of(new LabelledPosition(TunerPosition.from(new Board(fen)), 0.5)));
        return list.get(0);
    }

    private static float weight(PositionFeatures f, int paramIndex) {
        for (int k = 0; k < f.indices.length; k++) {
            if (f.indices[k] == paramIndex) return f.weights[k];
        }
        return 0.0f;
    }

    private static void assertPassedWeights(String fen, float share) {
        PositionFeatures f = features(fen);
        assertEquals(share * MG_TAPER, weight(f, EvalParams.IDX_PASSED_MG_START + IDX - 1), EPS, "PASSED_MG, " + fen);
        assertEquals(share * EG_TAPER, weight(f, EvalParams.IDX_PASSED_EG_START + IDX - 1), EPS, "PASSED_EG, " + fen);
        for (int r = 1; r <= 6; r++) {
            if (r == IDX) continue;
            assertEquals(0.0f, weight(f, EvalParams.IDX_PASSED_MG_START + r - 1), EPS, "other MG rank " + r + ", " + fen);
            assertEquals(0.0f, weight(f, EvalParams.IDX_PASSED_EG_START + r - 1), EPS, "other EG rank " + r + ", " + fen);
        }
    }

    @Test
    void whiteBlockedPasserCountsForHalfAndFreeOneInFull() {
        assertPassedWeights(WHITE_BLOCKED, 0.5f);
        assertPassedWeights(WHITE_FREE, 1.0f);
    }

    @Test
    void blackBlockedPasserCountsForHalfAndFreeOneInFullWithTheOppositeSign() {
        assertPassedWeights(BLACK_BLOCKED, -0.5f);
        assertPassedWeights(BLACK_FREE, -1.0f);
    }
}
