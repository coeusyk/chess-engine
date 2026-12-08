package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Candidate selection of #411: the carve by game, the parity gate, the checkpoints, the choice and the production re-score. */
class SelectionProtocolTest {

    static List<LabelledPosition> positions(int count, long seed, java.util.function.ToDoubleFunction<String> label) {
        List<LabelledPosition> out = new ArrayList<>();
        for (String fen : CoreTunerParityTest.seededPositions(count, seed)) {
            out.add(new LabelledPosition(TunerPosition.from(new Board(fen), fen), label.applyAsDouble(fen)));
        }
        return out;
    }

    static List<LabelledPosition> plain(int count, long seed) {
        return positions(count, seed, fen -> 0.5);
    }

    /** Position i is in game g(i % games), and every fifth position also in a second game, so some positions are in two games. */
    static Map<String, String[]> provenance(List<LabelledPosition> train, int games) {
        Map<String, String[]> out = new HashMap<>();
        for (int i = 0; i < train.size(); i++) {
            String key = PositionLoader.positionKey(train.get(i).pos().fen());
            out.put(key, i % 5 == 0 ? new String[]{"g" + (i % games), "g" + ((i + 7) % games)} : new String[]{"g" + (i % games)});
        }
        return out;
    }

    @Test
    void theGameRuleIsTheDocumentedHashAndMatchesAnIndependentComputation() {
        // Values computed outside Java: int.from_bytes(sha256(f"411:{uid}")[:8], "big") % 100
        assertTrue(SelectionProtocol.isSelectionGame("a", 411, 23));   // 22
        assertFalse(SelectionProtocol.isSelectionGame("a", 411, 22));
        assertTrue(SelectionProtocol.isSelectionGame("g9", 411, 10));  // 2
        assertFalse(SelectionProtocol.isSelectionGame("g8", 411, 37)); // 37 is not below 37
        assertTrue(SelectionProtocol.isSelectionGame("g8", 411, 38));
        assertFalse(SelectionProtocol.isSelectionGame("mate-tt-sprt-2026-11-28/match.pgn#game-36", 411, 74)); // 74
    }

    @Test
    void noGameLandsOnBothSidesAndPositionsInMixedGamesAreDropped() {
        List<LabelledPosition> train = plain(400, 11);
        Map<String, String[]> games = provenance(train, 40);
        SelectionProtocol.Carve carve = SelectionProtocol.carve(train, games, 411, 25);

        Set<String> selectionGames = new HashSet<>(), fitGames = new HashSet<>();
        for (LabelledPosition lp : carve.selection()) selectionGames.addAll(List.of(games.get(PositionLoader.positionKey(lp.pos().fen()))));
        for (LabelledPosition lp : carve.fit()) fitGames.addAll(List.of(games.get(PositionLoader.positionKey(lp.pos().fen()))));
        assertFalse(selectionGames.isEmpty());
        assertFalse(fitGames.isEmpty());
        assertTrue(java.util.Collections.disjoint(selectionGames, fitGames));
        for (String g : selectionGames) assertTrue(SelectionProtocol.isSelectionGame(g, 411, 25));
        for (String g : fitGames) assertFalse(SelectionProtocol.isSelectionGame(g, 411, 25));

        SelectionProtocol.Manifest m = carve.manifest();
        assertTrue(m.droppedMixed() > 0, "some positions sit in games on both sides of the rule");
        assertEquals(400, m.fitPositions() + m.selectionPositions() + m.droppedMixed() + m.droppedNoProvenance());
        assertEquals(selectionGames.size(), m.selectionGames());
        assertEquals(fitGames.size(), m.fitGames());
    }

    @Test
    void theCarveIsDeterministicAndDependsOnTheSeed() {
        List<LabelledPosition> train = plain(300, 12);
        Map<String, String[]> games = provenance(train, 30);
        SelectionProtocol.Carve a = SelectionProtocol.carve(train, games, 411, 20);
        SelectionProtocol.Carve b = SelectionProtocol.carve(train, games, 411, 20);
        SelectionProtocol.Carve other = SelectionProtocol.carve(train, games, 412, 20);
        assertEquals(a.manifest(), b.manifest());
        assertEquals(a.manifest().selectionSha256(), b.manifest().selectionSha256());
        assertNotEquals(a.manifest().selectionSha256(), other.manifest().selectionSha256());
        assertTrue(a.manifest().toText().contains("selection_sha256=" + a.manifest().selectionSha256()));
        assertTrue(a.manifest().toText().contains("rule="));
    }

    @Test
    void aPositionTheProvenanceDoesNotKnowIsDroppedAndCounted() {
        List<LabelledPosition> train = plain(50, 13);
        Map<String, String[]> games = provenance(train, 10);
        games.remove(PositionLoader.positionKey(train.get(3).pos().fen()));
        SelectionProtocol.Carve carve = SelectionProtocol.carve(train, games, 411, 30);
        assertEquals(1, carve.manifest().droppedNoProvenance());
    }

    @Test
    void theSelectionPercentIsBounded() {
        List<LabelledPosition> train = plain(10, 14);
        assertThrows(IllegalArgumentException.class, () -> SelectionProtocol.carve(train, provenance(train, 3), 1, 0));
        assertThrows(IllegalArgumentException.class, () -> SelectionProtocol.carve(train, provenance(train, 3), 1, 50));
    }

    @Test
    void provenanceLinesAreReadInTheCorpusBuildFormat(@TempDir Path dir) throws Exception {
        Path file = dir.resolve("p.jsonl");
        Files.writeString(file,
                "{\"fen4\": \"1B1R4/1B3ppk/r3b2p/8/p7/6P1/Pb3P1P/6K1 b - -\", \"representative_fen6\": \"x\", \"total\": 1, "
                + "\"game_uids\": [\"mate-tt/match.pgn#game-36\", \"mate-tt/match.pgn#game-37\"], \"splits\": [\"train\"]}\n"
                + "{\"fen4\": \"8/8/8/8/8/8/8/K6k w - -\", \"game_uids\": [\"x#game-1\"], \"splits\": [\"train\"]}\n");
        Map<String, String[]> read = SelectionProtocol.loadProvenance(file);
        assertEquals(2, read.size());
        assertArrayEquals(new String[]{"mate-tt/match.pgn#game-36", "mate-tt/match.pgn#game-37"},
                read.get(PositionLoader.positionKey("1B1R4/1B3ppk/r3b2p/8/p7/6P1/Pb3P1P/6K1 b - - 0 1")));
        Files.writeString(file, "{\"nothing\": 1}\n");
        assertThrows(IllegalArgumentException.class, () -> SelectionProtocol.loadProvenance(file));
    }

    @Test
    void parityIsExactAtProductionParametersAndReportsTheFirstDifferencesOtherwise() {
        List<LabelledPosition> set = plain(250, 15);
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        SelectionProtocol.Parity exact = SelectionProtocol.parity(set, production, 5);
        assertEquals(250, exact.compared());
        assertTrue(exact.exact(), exact.toText());
        assertEquals(0, exact.maxAbsDifference());

        double[] moved = production.clone();
        moved[EvalParams.IDX_TEMPO] += 3;
        SelectionProtocol.Parity off = SelectionProtocol.parity(set, moved, 5);
        assertFalse(off.exact());
        assertEquals(250, off.differing());
        assertEquals(3, off.maxAbsDifference());
        assertEquals(5, off.first().size());
        assertEquals(set.get(0).pos().fen(), off.first().get(0).fen());
        assertTrue(off.toText().contains("first_difference="));
    }

    @Test
    void theOptimizersRecordCheckpointsOnlyAtTheFixedBoundariesAndKeepCopies() {
        List<LabelledPosition> set = positions(120, 16, fen -> 0.6);
        double[] start = EvalParams.extractFromCurrentEval();
        boolean[] mask = new boolean[EvalParams.TOTAL_PARAMS];
        mask[EvalParams.IDX_TEMPO] = true;

        TunerRunMetrics adam = new TunerRunMetrics();
        adam.setCheckpointIterations(2, 4, 1000);
        List<PositionFeatures> features = PositionFeatures.buildList(set);
        double[] adamFinal = GradientDescent.tuneWithFeatures(features, start, 0.0057, 5, false, mask, features, adam);
        assertEquals(java.util.Set.of(2, 4), adam.checkpoints.keySet());
        assertEquals(2, adam.checkpoints.get(2).iteration());
        double[] kept = adam.checkpoints.get(4).params().clone();
        assertNotNull(adamFinal);
        adam.checkpoints.get(4).params()[0] += 1;           // the stored array is the recorder's own
        assertNotEquals(kept[0], adam.checkpoints.get(4).params()[0]);

        TunerRunMetrics coord = new TunerRunMetrics();
        coord.setCheckpointIterations(1, 2);
        CoordinateDescent.tune(set, set, start, 0.0057, 2, false, mask, coord);
        assertTrue(coord.checkpoints.containsKey(1));

        TunerRunMetrics none = new TunerRunMetrics();  // no boundaries fixed: nothing is recorded
        CoordinateDescent.tune(set, set, start, 0.0057, 1, false, mask, none);
        assertTrue(none.checkpoints.isEmpty());
    }

    private static List<LabelledPosition> labelledBy(List<LabelledPosition> base, double[] params, double k) {
        List<LabelledPosition> out = new ArrayList<>();
        for (LabelledPosition lp : base) {
            int eval = TunerEvaluator.evaluateStatic(new Board(lp.pos().fen()), params);
            out.add(new LabelledPosition(lp.pos(), TunerEvaluator.sigmoid(eval, k)));
        }
        return out;
    }

    @Test
    void theLowestSelectionMseWinsAndTheFinalIterateIsReportedBeside() {
        double k = 0.0057;
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        double[] better = production.clone();
        better[EvalParams.IDX_TEMPO] += 4;
        double[] worse = production.clone();
        worse[EvalParams.IDX_TEMPO] -= 4;
        List<LabelledPosition> base = plain(200, 17);
        List<LabelledPosition> set = labelledBy(base, better, k);   // labels the 'better' candidate reproduces exactly

        Map<Integer, TunerRunMetrics.Checkpoint> cps = new java.util.TreeMap<>();
        cps.put(5, new TunerRunMetrics.Checkpoint(5, worse, k));
        cps.put(10, new TunerRunMetrics.Checkpoint(10, better, k));
        cps.put(25, new TunerRunMetrics.Checkpoint(25, worse, k));
        SelectionProtocol.Selection s = SelectionProtocol.select(production, cps, worse, 30, set, k);

        assertEquals("checkpoint-10", s.selected().label());
        assertEquals(0.0, s.selected().selectionMse(), 1e-12);
        assertEquals("final", s.finalIterate().label());
        assertTrue(s.finalIterate().selectionMse() > s.selected().selectionMse());
        assertEquals(5, s.candidates().size());   // start, three checkpoints, final
        assertTrue(s.toText().contains("selected=checkpoint-10"));
        assertTrue(s.toText().contains("final_iterate selection_mse="));
    }

    @Test
    void aTieGoesToTheEarlierIteration() {
        double k = 0.0057;
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        List<LabelledPosition> set = labelledBy(plain(100, 18), production, k);
        Map<Integer, TunerRunMetrics.Checkpoint> cps = new java.util.TreeMap<>();
        cps.put(5, new TunerRunMetrics.Checkpoint(5, production.clone(), k));
        SelectionProtocol.Selection s = SelectionProtocol.select(production, cps, production.clone(), 9, set, k);
        assertEquals("start", s.selected().label());
    }

    @Test
    void theProductionEvaluatorGivesTheTunersScoreForACandidateItCanTakeAsOverrides(@TempDir Path dir) throws Exception {
        double k = 0.0057;
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        double[] candidate = production.clone();
        candidate[EvalParams.IDX_TEMPO] += 4;
        candidate[EvalParams.IDX_ATK_ROOK] += 2;
        candidate[EvalParams.IDX_PASSED_MG_START + 3] += 5;
        candidate[EvalParams.IDX_HANGING_PENALTY] -= 6;
        List<LabelledPosition> set = positions(300, 19, fen -> 0.5 + 0.3 * Math.sin(fen.hashCode()));

        Map<String, Integer> overrides = SelectionProtocol.overridesFor(candidate, production);
        assertNotNull(overrides);
        assertEquals(4, overrides.size());
        double productionBefore = TunerMain.computeProductionEvaluatorMse(set, k);
        double tuner = TunerEvaluator.computeStaticMse(set, candidate, k);
        double viaProduction = SelectionProtocol.productionMseWithOverrides(set, overrides, production, k, dir);

        assertEquals(tuner, viaProduction, 1e-12);
        assertNotEquals(productionBefore, viaProduction, 1e-9);                     // the overrides did change the evaluation
        assertEquals(productionBefore, TunerMain.computeProductionEvaluatorMse(set, k), 0.0);   // and the process was restored
    }

    @Test
    void theReportRecordsTheSelectedCheckpointBesideTheFinalIterateAndTheProductionRescore(@TempDir Path dir) throws Exception {
        double k = 0.0057;
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        double[] better = production.clone();
        better[EvalParams.IDX_TEMPO] += 4;
        double[] worse = production.clone();
        worse[EvalParams.IDX_TEMPO] -= 4;
        List<LabelledPosition> base = plain(200, 20);
        SelectionProtocol.Carve carve = new SelectionProtocol.Carve(List.of(), labelledBy(base, better, k),
                new SelectionProtocol.Manifest(1, 10, 0, 0, 200, 0, 0, 5, 0, "x"));
        TunerRunMetrics metrics = new TunerRunMetrics();
        metrics.setCheckpointIterations(10, 25);
        metrics.offerCheckpoint(10, better, k);
        metrics.offerCheckpoint(25, worse, k);
        metrics.itersCompleted = 30;

        TunerMain.writeSelectionReport(dir, carve, production, worse, metrics, k, TunerPostRunValidator.ValidatorConfig.defaults());

        String report = Files.readString(dir.resolve("selection-report.txt"));
        assertTrue(report.contains("selected=checkpoint-10"), report);
        assertTrue(report.contains("final_iterate selection_mse="), report);
        assertTrue(report.contains("checkpoint_iterations_fixed_in_advance=[10, 25]"), report);
        assertTrue(report.contains("production_rescore_overrides={TEMPO="), report);
        assertTrue(report.contains("production_minus_tuner="), report);
        double diff = Double.parseDouble(report.lines().filter(l -> l.startsWith("production_minus_tuner=")).findFirst().get().split("=")[1]);
        assertEquals(0.0, diff, 1e-12);
    }

    @Test
    void aCandidateThatChangesATableHasNoProductionOverrideRoute() {
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        double[] candidate = production.clone();
        candidate[EvalParams.IDX_PST_START + 10] += 3;
        assertNull(SelectionProtocol.overridesFor(candidate, production));
        double[] identical = production.clone();
        assertEquals(0, SelectionProtocol.overridesFor(identical, production).size());
    }
}
