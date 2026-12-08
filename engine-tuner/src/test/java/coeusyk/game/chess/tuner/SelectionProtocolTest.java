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
        SelectionProtocol.Selection s = SelectionProtocol.select(production, cps, Set.of(5, 10, 25), worse, 30, set, k);
        assertTrue(s.notReached().isEmpty());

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
        SelectionProtocol.Selection s = SelectionProtocol.select(production, cps, Set.of(5), production.clone(), 9, set, k);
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
        double viaProduction = SelectionProtocol.productionMseWithOverrides(set, overrides, k, dir);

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
        metrics.setCheckpointIterations(10, 25, 400);   // 400 is never reached
        metrics.offerCheckpoint(10, better, k);
        metrics.offerCheckpoint(25, worse, k);
        metrics.recordIteration(30, 1.0e-3, 0.99999e-3);   // a converged run, so the gates can pass
        metrics.recordTermination(true);

        SelectionProtocol.Candidate exported = TunerMain.writeSelectionReport(dir, carve, production, worse, metrics, k, 0.0058,
                TunerPostRunValidator.ValidatorConfig.defaults());

        // The export is the selected checkpoint, and the final iterate is written beside it under its own name.
        assertNotNull(exported);
        assertEquals("checkpoint-10", exported.label());
        assertArrayEquals(better, exported.rounded());
        String finalFile = Files.readString(dir.resolve("final_iterate_params.txt"));
        assertTrue(finalFile.contains("0.0058") || finalFile.contains("0.005800"), "the final iterate carries its own K");
        assertFalse(Files.exists(dir.resolve("selected_params.txt")));
        String report = Files.readString(dir.resolve("selection-report.txt"));
        assertTrue(report.contains("exported=tuned_params.txt is the selected candidate (checkpoint-10)"), report);
        assertTrue(report.contains("final_iterate=final_iterate_params.txt is the final iterate (iteration 30)"), report);
        assertTrue(report.contains("selected=checkpoint-10"), report);
        assertTrue(report.contains("final_iterate selection_mse="), report);
        assertTrue(report.contains("checkpoint_iterations_fixed_in_advance=[10, 25, 400]"), report);
        assertTrue(report.contains("candidate=checkpoint-400 iteration=400 not reached"), report);
        assertFalse(report.contains("candidate=checkpoint-10 iteration=10 not reached"), report);
        assertTrue(report.contains("k_basis="), report);
        assertTrue(report.contains("final_iterate selection_mse="), report);
        // the selected checkpoint is not the final iterate, which is reported on its own line (the order of the two
        // scores is asserted on the unrounded values in theLowestSelectionMseWinsAndTheFinalIterateIsReportedBeside)
        assertTrue(report.contains("candidate=final iteration=30"), report);
        assertFalse(report.contains("selected=final"), report);
        assertTrue(report.contains("production_rescore_overrides={TEMPO="), report);
        assertTrue(report.contains("production_minus_tuner="), report);
        double diff = Double.parseDouble(report.lines().filter(l -> l.startsWith("production_minus_tuner=")).findFirst().get().split("=")[1]);
        assertEquals(0.0, diff, 1e-12);
    }

    @Test
    void aSelectedCandidateThatFailsTheGatesExportsNothingButTheFinalIterateStillSitsBesideTheReport(@TempDir Path dir) throws Exception {
        double k = 0.0057;
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        double[] better = production.clone();
        better[EvalParams.IDX_TEMPO] += 4;
        SelectionProtocol.Carve carve = new SelectionProtocol.Carve(List.of(), labelledBy(plain(100, 25), better, k),
                new SelectionProtocol.Manifest(1, 10, 0, 0, 100, 0, 0, 5, 0, "x"));
        TunerRunMetrics noEvidence = new TunerRunMetrics();   // no iteration recorded: the convergence gate has nothing to pass on
        noEvidence.setCheckpointIterations(10);
        noEvidence.offerCheckpoint(10, better, k);
        assertEquals(null, TunerMain.writeSelectionReport(dir, carve, production, production, noEvidence, k, k,
                TunerPostRunValidator.ValidatorConfig.defaults()));
        assertTrue(Files.readString(dir.resolve("selection-report.txt")).contains("exported=none"));
        assertTrue(Files.exists(dir.resolve("final_iterate_params.txt")));
    }

    @Test
    void aKeyOnSeveralProvenanceLinesKeepsTheUnionOfItsGames(@TempDir Path dir) throws Exception {
        Path file = dir.resolve("p.jsonl");
        Files.writeString(file,
                "{\"fen4\": \"8/8/8/8/8/8/8/K6k w - -\", \"game_uids\": [\"a#game-1\", \"a#game-2\"]}\n"
                + "{\"fen4\": \"8/8/8/8/8/8/8/K6k w - -\", \"game_uids\": [\"a#game-2\", \"b#game-9\"]}\n");
        Map<String, String[]> read = SelectionProtocol.loadProvenance(file);
        assertEquals(1, read.size());
        assertArrayEquals(new String[]{"a#game-1", "a#game-2", "b#game-9"}, read.get(PositionLoader.positionKey("8/8/8/8/8/8/8/K6k w - - 0 1")));
    }

    @Test
    void selectionNeedsAValidationCorpusAndRefusesAugmentedOrBalancedInputs() {
        Path provenance = Path.of("p.jsonl"), validation = Path.of("v.epd"), augment = Path.of("a.epd");
        SelectionProtocol.checkOptions(null, null, augment, true);                 // not a selection run: nothing to refuse
        SelectionProtocol.checkOptions(provenance, validation, null, false);       // the one accepted combination
        assertTrue(assertThrows(IllegalArgumentException.class, () -> SelectionProtocol.checkOptions(provenance, null, null, false))
                .getMessage().contains("--validation-corpus"));
        assertTrue(assertThrows(IllegalArgumentException.class, () -> SelectionProtocol.checkOptions(provenance, validation, augment, false))
                .getMessage().contains("--augment-corpus"));
        assertTrue(assertThrows(IllegalArgumentException.class, () -> SelectionProtocol.checkOptions(provenance, validation, null, true))
                .getMessage().contains("--balanced-corpus"));
    }

    @Test
    void aValidationPositionInTheFitOrTheSelectionSetRefusesTheRunAndLeavesItsEvidence(@TempDir Path dir) throws Exception {
        List<LabelledPosition> train = plain(300, 21);
        Map<String, String[]> games = provenance(train, 40);
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        SelectionProtocol.Carve carve = SelectionProtocol.carve(train, games, 411, 25);
        List<LabelledPosition> clean = new ArrayList<>(positions(40, 22, fen -> 0.5));
        Set<String> used = new HashSet<>();
        carve.fit().forEach(lp -> used.add(PositionLoader.positionKey(lp.pos().fen())));
        carve.selection().forEach(lp -> used.add(PositionLoader.positionKey(lp.pos().fen())));
        clean.removeIf(lp -> used.contains(PositionLoader.positionKey(lp.pos().fen())));

        SelectionProtocol.Prepared ok = SelectionProtocol.prepare(train, clean, games, 411, 25, production, dir.resolve("ok"), "extra=1\n");
        assertTrue(ok.parity().exact());
        assertFalse(ok.overlap().any());
        String manifest = Files.readString(dir.resolve("ok").resolve("selection-manifest.txt"));
        assertTrue(manifest.contains("extra=1") && manifest.contains("validation_overlap_fit_exact=0"), manifest);

        for (LabelledPosition shared : List.of(carve.fit().get(0), carve.selection().get(0))) {
            List<LabelledPosition> overlapping = new ArrayList<>(clean);
            overlapping.add(shared);
            Path out = dir.resolve("overlap-" + overlapping.size());
            var refused = assertThrows(SelectionProtocol.SelectionRefused.class,
                    () -> SelectionProtocol.prepare(train, overlapping, games, 411, 25, production, out, ""));
            assertEquals(SelectionProtocol.SelectionRefused.OVERLAP, refused.exitCode);
            assertTrue(Files.readString(out.resolve("selection-manifest.txt")).contains("validation_overlap_"));
            assertFalse(Files.exists(out.resolve("selection-parity.txt")), "no parity or selection after an overlap");
        }
    }

    @Test
    void aParityMismatchRefusesTheRunWithExitCodeThreeAndTheFirstDifferingPositions(@TempDir Path dir) throws Exception {
        List<LabelledPosition> train = plain(300, 23);
        Map<String, String[]> games = provenance(train, 40);
        double[] moved = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        moved[EvalParams.IDX_TEMPO] += 3;   // the tuner side now differs from production on every position
        var refused = assertThrows(SelectionProtocol.SelectionRefused.class,
                () -> SelectionProtocol.prepare(train, List.of(), games, 411, 25, moved, dir, ""));
        assertEquals(3, refused.exitCode);
        assertTrue(refused.getMessage().contains("No selection is made"), refused.getMessage());
        String parity = Files.readString(dir.resolve("selection-parity.txt"));
        assertTrue(parity.contains("positions_differing=") && !parity.contains("positions_differing=0"), parity);
        assertTrue(parity.contains("first_difference="), parity);
        assertTrue(Files.exists(dir.resolve("selection-manifest.txt")));
        assertFalse(Files.exists(dir.resolve("selection-report.txt")));
    }

    @Test
    void theTunerMainWiringCarvesChecksParityReadsTheValidationCorpusAndNeverTheTest(@TempDir Path dir) throws Exception {
        List<String> fens = CoreTunerParityTest.seededPositions(400, 31);
        Set<String> keys = new HashSet<>();
        StringBuilder epd = new StringBuilder(), prov = new StringBuilder(), val = new StringBuilder();
        int n = 0;
        for (String fen : fens) {
            String fen4 = String.join(" ", java.util.Arrays.copyOf(fen.split(" "), 4));
            if (!keys.add(PositionLoader.positionKey(fen))) continue;
            epd.append(fen4).append(" c9 \"").append(new String[]{"1-0", "0-1", "1/2-1/2"}[n % 3]).append("\";\n");
            prov.append("{\"fen4\": \"").append(fen4).append("\", \"game_uids\": [\"g#game-").append(n % 40).append("\"]}\n");
            n++;
        }
        for (String fen : CoreTunerParityTest.seededPositions(60, 32)) {
            if (keys.contains(PositionLoader.positionKey(fen))) continue;
            val.append(String.join(" ", java.util.Arrays.copyOf(fen.split(" "), 4))).append(" c9 \"1/2-1/2\";\n");
        }
        Path corpus = Files.writeString(dir.resolve("train.epd"), epd.toString());
        Path provenance = Files.writeString(dir.resolve("train.provenance.jsonl"), prov.toString());
        Path validation = Files.writeString(dir.resolve("validation.epd"), val.toString());
        Path out = dir.resolve("out");

        TunerMain.main(new String[]{corpus.toString(), "--corpus-format", "epd", "--validation-corpus", validation.toString(),
                "--selection-provenance", provenance.toString(), "--selection-percent", "25", "--selection-parity-only",
                "--out-dir", out.toString()});

        String v = Files.readString(out.resolve("validation-corpus.txt"));
        assertTrue(v.contains("validation_corpus_sha256=") && v.contains("test_positions_read=0"), v);
        String manifest = Files.readString(out.resolve("selection-manifest.txt"));
        assertTrue(manifest.contains("provenance_sha256=") && manifest.contains("corpus_sha256=") && manifest.contains("validation_overlap_fit_exact=0"), manifest);
        String parity = Files.readString(out.resolve("selection-parity.txt"));
        assertTrue(parity.contains("positions_differing=0") && parity.contains("max_abs_difference_cp=0"), parity);
        int selection = Integer.parseInt(manifest.lines().filter(l -> l.startsWith("selection_positions=")).findFirst().get().split("=")[1]);
        assertTrue(selection > 0 && parity.contains("positions_compared=" + selection), parity);
        assertFalse(Files.exists(out.resolve("selection-report.txt")), "parity-only stops before any optimizer run");
    }

    @Test
    void aFailedRescoreKeepsItsOwnExceptionAndRestoresTheLiveProductionValues(@TempDir Path dir) throws Exception {
        double[] live = EvalParams.extractFromCurrentEval();
        int tempo = (int) live[EvalParams.IDX_TEMPO];
        List<LabelledPosition> set = plain(60, 24);
        double before = TunerMain.computeProductionEvaluatorMse(set, 0.0057);
        try {
            // a live state that is not the production default: the restore must bring back this one, not a constant
            coeusyk.game.chess.core.eval.EvalParams.loadOverrides(SelectionProtocol.write(dir.resolve("live.txt"), Map.of("TEMPO", tempo + 7)));
            double mseLive = TunerMain.computeProductionEvaluatorMse(set, 0.0057);
            assertThrows(RuntimeException.class, () -> SelectionProtocol.productionMseWithOverrides(
                    set, Map.of("NOT_A_PARAMETER", 1), 0.0057, dir));
            assertEquals(tempo + 7, (int) EvalParams.extractFromCurrentEval()[EvalParams.IDX_TEMPO]);
            assertEquals(mseLive, TunerMain.computeProductionEvaluatorMse(set, 0.0057), 0.0);
            SelectionProtocol.productionMseWithOverrides(set, Map.of("HANGING_PENALTY", (int) live[EvalParams.IDX_HANGING_PENALTY] + 3), 0.0057, dir);
            assertEquals(tempo + 7, (int) EvalParams.extractFromCurrentEval()[EvalParams.IDX_TEMPO]);
            assertEquals(live[EvalParams.IDX_HANGING_PENALTY], EvalParams.extractFromCurrentEval()[EvalParams.IDX_HANGING_PENALTY]);
        } finally {
            coeusyk.game.chess.core.eval.EvalParams.loadOverrides(SelectionProtocol.write(dir.resolve("back.txt"), Map.of("TEMPO", tempo)));
        }
        assertEquals(before, TunerMain.computeProductionEvaluatorMse(set, 0.0057), 0.0);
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
