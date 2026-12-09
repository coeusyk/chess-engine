# Isolated and doubled pawn terms as production parameters, the remaining #411 checks, and the production/tuner residual

Evidence only. No game was played, no parameter is promoted and no engine default changed. The work follows `2026-12-08-texel-selection-checkpoints.md`, which re-scored 828 of the 832 tuner parameters in the production evaluator because `ISOLATED_MG`, `ISOLATED_EG`, `DOUBLED_MG` and `DOUBLED_EG` were compile-time constants of `PawnStructure`, and which left a small production/tuner difference unexplained. Code: branch `feat/pawn-structure-params` from `develop` 9007e11 (the merge of #458). Records are in `2026-12-08-pawn-structure-parameters-data/`, with SHA-256 values in its `MANIFEST.md`.

## 1. Code change

- `EvalParams` (engine-core) gets four public static fields, `ISOLATED_MG = 14`, `ISOLATED_EG = 7`, `DOUBLED_MG = 0` and `DOUBLED_EG = 13`, and the four matching override specs (`ISOLATED_MG`, `ISOLATED_EG`, `DOUBLED_MG`, `DOUBLED_EG`, range -1000 to 1000 like the other pawn scalars). This is the same route the passed pawn bonuses already use: a mutable static in `EvalParams`, read by `PawnStructure`, written by `loadOverrides` before the search starts, and read per `Evaluator` through the pawn hash. The defaults are the former constants. `PawnStructure.evaluate` reads the four fields instead of its private constants, and the arithmetic is unchanged. No allocation was added, and the mirror symmetry of the pawn term is unchanged (white minus black counts).
- `EvalParams.extractFromCurrentEval` (engine-tuner) reads the four values from production instead of writing 14, 7, 0 and 13.
- `SelectionProtocol.overrideKey` names the four keys, so `productionMse` carries all 832 parameters. `productionCanCarry`, `onProductionBasis` and `notCarried` are removed, together with the report fields that existed only for them (`tuner_selection_mse_all_parameters`, `changed_parameters_production_cannot_carry`). The report line now reads `production_selection_mse`, `tuner_selection_mse` and `production_minus_tuner` of the same candidate. The body of `productionMse` became `withCandidateLoaded`, which loads a candidate, runs a supplier and restores the live state; `productionMse` is that with the MSE as the supplier. The probe of section 4 uses it to read single positions.
- `tools/apply-tuned-params.ps1` now writes the four values into engine-core `EvalParams.java` (negative values allowed) and no longer edits `PawnStructure.java`. `tools/tests/test_apply_tuned_params.py` gets a test for the pawn structure group.
- Tests: `EvalParamsOverrideTest` gains one position with an isolated and a doubled pawn imbalance, so the four new keys are covered by the existing per-key tests (the key writes the field it names, and moving it across its range changes a score). `SelectionProtocolTest` replaces the test that named the four constants as not carried with one that moves all four (one of them below zero) and requires tuner and production to agree to 1e-12, that the four matter to the score, and that the live values are restored. A second test pins the tuner baseline values to 14, 7, 0 and 13.

## 2. Equivalence with develop

Reference: `develop` 9007e11 built in its own worktree (jar SHA-256 `55de2be9595fd54be8e8c2d4d516561af6815e1a86d67e3d8109e3d1009f6291`). Candidate: the branch head (jar SHA-256 `93489a6eddfa6645735486666739c68e42d874d152e8f6ff81d925434da78f13`).

| Check | Result |
|---|---|
| `mvn -o -B -pl engine-core,engine-uci,chess-engine-api,engine-tuner -am test` | BUILD SUCCESS. engine-core 887 run, 0 failures, 6 skipped; engine-uci 156 run, 0 failures, 8 skipped; chess-engine-api 44 run; engine-tuner 202 run, 0 failures, 1 skipped. The run includes the perft tests, `EvalMirrorSymmetryPropertyTest` (1 run, 0 failures) and `EvalParamsOverrideTest` (71 run, 0 failures). After the `withCandidateLoaded` refactor the engine-tuner tests were run again: 202 run, 0 failures, 1 skipped. `python3 -m unittest tools.tests.test_apply_tuned_params`: 3 tests OK. |
| `--bench` node count | 4,439,253 for both builds. |
| 31 position signature, `ReleaseComparisonHarness` on the bench corpus, depth 13, hash 16 | Columns index, depth, move, score, nodes, qnodes, tt_hits and pv are identical for all 31 positions (the elapsed column and CRLF ignored). TOTAL nodes 4,439,253 for both. |
| `uci` reply | Identical (the same SHA-256 for both replies). |
| `--verify-production-eval` | Exists in `TunerMain` and checks the tuner against the compiled evaluator of the class path. It gave identical values for the develop and branch evaluators, section 3. |

Time to depth (native Windows, `native-bench-pairs.ps1`, 7 pairs, depth 13, `-MinFreeMiB 4096`, preflight mean CPU 5.5 percent, 5,829 MiB free, judged by `tools/bench_gate.py` with the candidate named `pawn`): per pair candidate/reference time ratios 1.018, 1.016, 1.009, 1.016, 1.004, 1.016 and 0.989, median 1.0156, node counts equal (4,439,253), NPS ratio 0.9936. Verdict PASS (the fail threshold is a median above 1.05, the warn threshold 1.03). Six of seven pairs are above 1.0, so the mutable statics may cost about 1.6 percent on this host. The measurement does not separate that from noise at 7 pairs, and it is below the warn line. The session folder was the benchmark session `pawn-params-411` of the native host; its records (without the raw run text, which names local paths) are in `gate/`.

## 3. Remaining #411 checks

Corpora, all read only: `data/quiet-labeled.epd` (725,000 lines, 703,755 parsed) and the 2026-12-02 self-play corpus `train.epd` (303,332 parsed) and `confirmation.epd` (112,136 parsed), the three corpora of section 4.2 of the assessment. They exist locally; no substitute was used.

**Parity including mop-up positions** (`SelectionProtocol.parity`, the tuner's own gate, driven by a seeded random sample of 100,000 positions per corpus, seed 411, at the production parameters, K calibrated on the sample):

| Corpus | Parsed | Mop-up active in the sample | Compared | Differing | Max abs difference | Static MSE | Production MSE |
|---|---|---|---|---|---|---|---|
| `data/quiet-labeled.epd` | 703,755 | 14,124 (14.12 percent) | 100,000 | 0 | 0 cp | 0.0581790788 | 0.0581790788 |
| self-play train | 303,332 | 150 (0.15 percent) | 100,000 | 0 | 0 cp | 0.1280222084 | 0.1280222084 |
| self-play confirmation | 112,136 | 123 (0.12 percent) | 100,000 | 0 | 0 cp | 0.1305119060 | 0.1305119060 |

The residual at the production parameters is exactly zero on all three, mop-up positions included. The earlier scratch probe (+1.26e-5 on the first corpus) predates the carried mop-up term.

**`--verify-production-eval` against the published v0.7.0 build.** `engine-uci-0.7.0.jar`, downloaded with `gh release download v0.7.0`, SHA-256 verified as `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`. The jar supplies the production `Evaluator`, `PawnStructure` and `MopUp` classes (it is first on the class path, the engine-core classes are not), and the tuner classes of develop 9007e11 run on top of it. Only the validation partition is read (no `--eval-test`). Three evaluators were run on both corpora: v0.7.0, develop and the branch.

| Corpus | K | v0.7.0 production val MSE | v0.7.0 static tuner val MSE | develop | branch |
|---|---|---|---|---|---|
| self-play train | 1.166802 | 0.12752700 | 0.12752700 | identical | identical |
| `data/quiet-labeled.epd` | 1.496194 | 0.05772901 | 0.05772901 | identical | identical |

The primary corpus SHA-256 and the split ids are in `verify/` and are equal across the three evaluators. The three evaluators therefore score the same positions identically on these validation partitions, and the tuner agrees with each of them to the eighth decimal.

## 4. The residual on moved parameters

The #458 selection run was repeated with its exact terms (corpus `classical-2026-12-08`, read only; Adam, 400 iterations, `--min-iterations 400`, selection seed 411, 10 percent, `--skip-smoke`) with the 832 parameter re-score. It took 41 seconds; the parameter files have the same SHA-256 as in the earlier run (`tuned_params.txt` `86a250d0...55a4`, `final_iterate_params.txt` `a7477260...551b`), so the optimizer path is unchanged. The re-score now gives:

| Candidate | Production MSE | Tuner MSE | Production minus tuner | Earlier note (four terms held back) |
|---|---|---|---|---|
| selected (checkpoint-25) | 0.12563140 | 0.12563152 | -1.229e-07 | -1.159e-07 |
| final iterate (400) | 0.12628812 | 0.12629291 | -4.784e-06 | -4.815e-06 |

Carrying the four pawn terms therefore did not remove the residual. Its size is unchanged, and the production MSE of the candidates exactly as exported is now available.

**Isolation** (`ResidualProbe.java`, kept in the data folder; same selection set of 29,750 positions, same K). For each candidate the probe scores every position with the production evaluator loaded with the candidate, with the tuner as the tuner scores it, and with the tuner scored while the candidate is loaded in production. It then repeats the first two with one parameter group moved from production to the candidate: material, piece-square tables, passed pawns, isolated and doubled, king safety, mobility, tempo, the `EvalConfig` terms, and hanging, scale and piece-attacked-by-pawn.

- Selected candidate, all parameters: 3 of 29,750 positions differ between production and the tuner, by 50 cp on average (maximum 52). Final iterate: 240 differ, mean 49.1 cp, maximum 96.
- With one group moved, only the material group reproduces any difference (3 and 240 positions, production minus tuner -1.788e-07 and -9.344e-06). The other eight groups give 0 differing positions and a production minus tuner of exactly 0. The four pawn terms are among those eight.
- Every differing position is a mop-up position. The examples are `5k2/p7/1p1N3p/1Pr2pp1/7n/6K1/4R3/8 w` (production -470, tuner -423) and `1B6/8/p3k3/1pK4p/1P6/P5P1/8/8 w` (production 632, tuner 581).
- Mechanism: `MopUp.evaluate` decides whether it applies from the endgame material difference (`Evaluator.egMaterialValue`, threshold 400 cp, phase at most 8). The tuner carries the mop-up term frozen at the production material values (commit 0368d80). The production re-score loads the candidate's endgame material first, so for a candidate that moves piece values the mop-up term switches on or off in a few positions near the threshold in production and not in the tuner. This is the freeze described in the `TunerEvaluator` class comment, now measured.
- Confirmation: when the tuner is scored while the candidate is loaded in production, so that its mop-up reads the candidate material, it agrees with production on all 29,750 positions for both candidates and the two MSEs are equal to ten decimals (0.1256314001 and 0.1262881233). No other source of difference was found.

The unit tests that move material agreed exactly, so their position sets contain no position where the moved piece values cross the 400 cp threshold with phase at most 8. Nothing was changed to remove the difference: the frozen offset is what keeps the feature objective's gradient exact (the offset is a constant), and the differences are small beside the gaps that decide the selection (1.2e-04 and 6.6e-04). A candidate that moves endgame material is therefore scored by the tuner with the production mop-up, and by production with its own. The final iterate's difference is 40 times the selected candidate's, because it moved material further.

## 5. Status of #411

Against the five acceptance criteria:

1. Mop-up handling chosen, implemented and tested (carried and frozen at production material, `CoreTunerParityTest`), and parity including mop-up positions shown on all three sampled corpora with the residual measured (section 3): met.
2. Candidate selection uses the production evaluator MSE, with a test: met under the owner's decision of 2026-12-08, with a qualification. Candidates are ranked on the parity-gated static integer score (`selection_metric=static integer evaluator MSE` in the report), and the production evaluator re-scores the selected candidate and the final iterate afterwards, over all 832 parameters, with tests in `SelectionProtocolTest`. The two scores agree exactly at the production parameters. For candidates that move endgame material they differ by the frozen mop-up material (section 4). On this run both bases rank the selected candidate and the final iterate the same way (0.12563 against 0.12629 static, 0.12563 against 0.12629 production). Whether that reading of the criterion is sufficient is for the owner to decide.
3. A `--verify-production-eval` result against the v0.7.0 build stored with the evidence (section 3, `verify/`): met.
4. The assessment section updated to state which conditions are met and which are open: done in section 4.2 of `2026-12-06-v070-parameter-quality-assessment.md`; the label audit stays open there.
5. Existing parity and optimizer tests still pass and the default tuner output is unchanged where mop-up is not active: met (section 2; the tuner baseline equals the former hard-coded values and the three evaluators score identically).

Criteria 1, 3, 4 and 5 are met on this evidence, and criterion 2 is met under the stated qualification. The label audit (condition 4 of the assessment) belongs to the Signal initiative and is not a #411 criterion. Closing #411 is left to the owner, and whether the frozen mop-up material is acceptable for tuning candidates that move endgame material is an open decision.

## Limits

- The equivalence of develop and the branch covers the bench corpus at depth 13 and the 31 position signature at one hash size, with one thread. The pawn terms are evaluated for the same positions as before, so the parity runs (700k, 300k and 112k parsed positions) are the broader evidence for the evaluator.
- The time to depth result is one host and 7 pairs, and the median ratio is 1.0156.
- The `--verify-production-eval` runs read the validation partition of each corpus only. The v0.7.0 runs use the develop tuner classes with the v0.7.0 evaluator classes, because the branch tuner reads the new engine-core fields, which v0.7.0 does not have.
- The residual isolation is for the two candidates of one run on one corpus.
