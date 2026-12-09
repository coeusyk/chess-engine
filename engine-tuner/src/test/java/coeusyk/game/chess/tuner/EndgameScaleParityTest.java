package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.eval.EndgameScale;
import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The production endgame scaling (#403, {@link EndgameScale}) is mirrored in the tuner: the static evaluator applies the
 * same factor, and the feature objective carries it as a constant multiplier. The scaled endings are the documented
 * cases (K+N+N v K, K+B+B v K+B, K+R+B v K+R, opposite-coloured bishops) in hand-picked and random placements, plus
 * positions the scaling must leave alone.
 */
class EndgameScaleParityTest {

    private static final String[] HAND_PICKED = {
            "k7/8/1K6/3N4/8/8/8/3N4 b - - 0 1",
            "8/8/4k3/8/8/2N5/3N4/4K3 w - - 0 1",
            "7k/8/8/8/8/1b6/8/2B1KB2 w - - 0 1",
            "4k3/8/8/2b5/8/8/8/2B1KB2 b - - 0 1",
            "8/8/4k3/8/r7/8/8/4KB1R w - - 0 1",
            "7k/7P/6P1/8/5p2/8/7B/K4b2 w - - 0 1",
            "4k3/8/8/4p3/8/4P3/3P4/3BK1b1 w - - 0 1",
            "4k3/8/8/8/8/PPP5/8/3BK1b1 w - - 0 1",
            "8/8/4k3/8/8/8/8/2B1KN2 w - - 0 1",
            "8/8/4k3/8/8/8/8/R2BK3 w - - 0 1",
            // legally dead material (factor 0), the rook trade example, and two far-apart passers (not scaled)
            "8/8/4k3/8/8/8/8/4K3 w - - 0 1",
            "8/8/4k3/8/8/8/8/3NK3 b - - 0 1",
            "8/8/4k3/8/8/8/8/3BK3 w - - 0 1",
            "4k3/8/8/8/8/1b6/8/3BK3 w - - 0 1",
            "8/8/8/8/8/4k3/R3r3/1B4K1 w - - 0 1",
            "8/8/8/8/8/8/4k3/1B4K1 w - - 0 1",
            "4k3/8/8/8/8/8/P6P/2B2K1b w - - 0 1",
    };

    private static List<String> scaledEndingPositions() {
        List<String> positions = new ArrayList<>(List.of(HAND_PICKED));
        positions.addAll(CoreTunerParityTest.lopsided("NN", "", 40, 403));
        positions.addAll(CoreTunerParityTest.lopsided("BB", "b", 80, 404));
        positions.addAll(CoreTunerParityTest.lopsided("RB", "r", 80, 405));
        positions.addAll(CoreTunerParityTest.lopsided("B", "b", 60, 406));
        positions.addAll(CoreTunerParityTest.lopsided("BPP", "bp", 80, 407));
        positions.addAll(CoreTunerParityTest.lopsided("BP", "bpp", 80, 408));
        positions.addAll(CoreTunerParityTest.lopsided("BPPP", "b", 40, 409));
        positions.addAll(CoreTunerParityTest.lopsided("BB", "n", 40, 410));
        positions.addAll(CoreTunerParityTest.lopsided("N", "", 20, 411));
        positions.addAll(CoreTunerParityTest.lopsided("PB", "pb", 40, 413));
        return positions;
    }

    @Test
    void legallyDeadMaterialIsExactlyZeroInTheTunerAndTheFeatureObjective() {
        double[] params = EvalParams.extractFromCurrentEval();
        int dead = 0;
        for (String fen : scaledEndingPositions()) {
            Board board = new Board(fen);
            if (!board.isInsufficientMaterial()) continue;
            assertEquals(0, TunerEvaluator.evaluateStatic(board, params), fen);
            PositionFeatures pf = TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f);
            assertEquals(0.0f, pf.scale, fen);
            assertEquals(0.0, pf.eval(params), 0.0, fen);
            dead++;
        }
        assertTrue(dead >= 20, "only " + dead + " dead positions");
    }

    private static int factorOf(String fen) {
        return EndgameScale.factor(new Board(fen));
    }

    @Test
    void theStaticEvaluatorMatchesTheProductionEvaluatorOnScaledEndings() {
        double[] params = EvalParams.extractFromCurrentEval();
        Evaluator evaluator = new Evaluator();
        var seen = new HashSet<String>();
        int scaled = 0;
        int differing = 0;
        String first = null;
        for (String fen : scaledEndingPositions()) {
            if (!seen.add(fen.substring(0, fen.indexOf(' ', fen.indexOf(' ') + 1)))) continue;
            if (factorOf(fen) != EndgameScale.NONE) scaled++;
            int core = CoreTunerParityTest.coreWhitePov(evaluator, fen);
            int tuner = CoreTunerParityTest.tunerWhitePov(params, fen);
            if (core != tuner) {
                differing++;
                if (first == null) first = "core=" + core + " tuner=" + tuner + " " + fen;
            }
        }
        assertTrue(scaled >= 100, "only " + scaled + " of " + seen.size() + " positions are in a scaled ending");
        assertEquals(0, differing, differing + " positions differ, first: " + first);
    }

    @Test
    void theFeatureObjectiveCarriesTheFactorAndStaysCloseToTheStaticScore() {
        double[] params = EvalParams.extractFromCurrentEval();
        int scaled = 0;
        for (String fen : scaledEndingPositions()) {
            Board board = new Board(fen);
            int factor = EndgameScale.factor(board);
            PositionFeatures pf = TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f);
            assertEquals((float) factor / EndgameScale.NONE, pf.scale, 0.0f, fen);
            assertEquals(TunerEvaluator.evaluateStatic(board, params), pf.eval(params), 25.0, fen);
            if (factor != EndgameScale.NONE) scaled++;
        }
        assertTrue(scaled >= 100);
    }

    @Test
    void theFeatureGradientAndCurvatureCarryTheConstantMultiplier() {
        double[] params = EvalParams.extractFromCurrentEval();
        int checked = 0;
        for (String fen : HAND_PICKED) {
            Board board = new Board(fen);
            PositionFeatures pf = TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f);
            if (pf.scale == 1.0f) continue;
            // The same features with no scale: the scaled position must be exactly that, times the scale.
            PositionFeatures plain = new PositionFeatures(pf.outcome, pf.phase, pf.indices, pf.weights,
                    pf.wN, pf.wB, pf.wR, pf.wQ, pf.bN, pf.bB, pf.bR, pf.bQ,
                    pf.oppMgTaper, pf.wS2, pf.wS3, pf.bS2, pf.bS3, pf.fixedOffset);
            assertEquals(pf.scale * plain.eval(params), pf.eval(params), 1e-3, fen);

            double[] gScaled = new double[EvalParams.TOTAL_PARAMS];
            double[] gPlain = new double[EvalParams.TOTAL_PARAMS];
            pf.accumulateGradient(gScaled, params, 1.0);
            plain.accumulateGradient(gPlain, params, 1.0);
            double[] hScaled = new double[EvalParams.TOTAL_PARAMS];
            double[] hPlain = new double[EvalParams.TOTAL_PARAMS];
            pf.accumulateGaussNewtonDiag(hScaled, params, 1.0);
            plain.accumulateGaussNewtonDiag(hPlain, params, 1.0);
            for (int i = 0; i < gScaled.length; i++) {
                assertEquals(pf.scale * gPlain[i], gScaled[i], 1e-6, "gradient " + i + " " + fen);
                assertEquals((double) pf.scale * pf.scale * hPlain[i], hScaled[i], 1e-6, "curvature " + i + " " + fen);
            }
            checked++;
        }
        assertTrue(checked >= 6, "only " + checked + " scaled positions checked");
    }

    @Test
    void positionsOutsideTheScaledEndingsHaveNoScale() {
        for (String fen : CoreTunerParityTest.seededPositions(100, 403)) {
            Board board = new Board(fen);
            if (EndgameScale.factor(board) != EndgameScale.NONE) continue;
            assertEquals(1.0f, TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f).scale, fen);
        }
    }
}
