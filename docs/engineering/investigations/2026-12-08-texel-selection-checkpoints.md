# Texel held-out selection reaching the later checkpoints, with a production re-score (#411)

Evidence only. No game was played, no engine search was run, and no parameter is promoted. The run follows the one recorded in `2026-12-08-texel-selection-verification.md`, which stopped at iteration 25 on the default convergence rule. This one uses the same corpus and terms and an experiment-specific option that lets Adam run to the 400 iteration cap.

## Code changes

- `--min-iterations N` (TunerMain, `TunerRunMetrics.minIterationsBeforeConvergence`, one condition in `GradientDescent.tuneWithFeatures`). The Adam convergence rule (`MSE delta < 5.0e-04 for 10 consecutive iters`) may not stop the run before iteration N. The default is 0, which leaves the rule as written. The option is refused for the other optimizers. A test compares a run with the default, a run without a metrics object and a run with a minimum, so the default is pinned: the three agree on the parameters, and the default stops at iteration 10 on the test set (the patience window).
- The report now re-scores the selected candidate and the final iterate with the production `Evaluator`, in process. Keyed scalars go in through `EvalParams.loadOverrides` of engine-core, the route `--param-overrides` uses. Material, piece-square and mobility values are written into the evaluator's own arrays by reflection. The bishop pair, rook, outpost and pawn terms are an `EvalConfig` handed to the evaluator instances. The live values are snapshotted first and restored before the call returns, including when it fails, so no engine default changes. No engine-core file was touched. This replaced the earlier override-only route, which refused any candidate that changed a table. It was chosen because the arrays already exist in the process, the parity gate and `--verify-production-eval` already evaluate through `Evaluator` in the same JVM, and a new override key for 800 table entries would have needed engine-core edits.
- Production keeps `ISOLATED_MG/EG` and `DOUBLED_MG/EG` as compile-time constants in `PawnStructure`, so no override or reflection can change them. Carrying them would need an engine-core edit. The re-score therefore holds those four at production values on both sides of the comparison, names them in the report when the candidate moved them, and also prints the tuner score of the full candidate.
- `tuned_params.txt` is now written by `writeSelectionReport` next to `final_iterate_params.txt`, so that a test can assert that an earlier checkpoint with a lower selection MSE is the exported file and that the report names it.

Tests added or changed in `SelectionProtocolTest`: the minimum iterations case, the earlier checkpoint export (checkpoint-50 of 5, 50, 200, 400, byte equality of `tuned_params.txt` with a file written from that checkpoint, report naming it, final iterate beside it), tuner and production agreement to 1e-12 for a candidate that moves material, piece-square, mobility and `EvalConfig` values, the same for the keyed scalars, naming of the four constants, and restoration of the live state after a refused candidate and after a failure in the middle of a re-score. `mvn -o -B -pl engine-core,engine-tuner -am test`: engine-core 878 tests, 0 failures, 6 skipped; engine-tuner 201 tests, 0 failures, 1 skipped (23 of them in `SelectionProtocolTest`).

## Terms of the run

Same as the earlier run: corpus `classical-2026-12-08` (read only: `train.epd`, `train.provenance.jsonl`, `validation.epd`; `test.epd` and the confirmation set were not read, `test_positions_read=0`), selection seed 411, 10 percent of train games carved by game, K calibrated on the corpus's own `validation.epd` at the production parameters and used for every candidate, checkpoints 5, 10, 25, 50, 100, 200 and 400, Adam, cap 400, `--skip-smoke`. The addition is `--min-iterations 400`. Code: `develop` at 6bce67d plus the commit of this change. Command (class paths abbreviated, run from the repository root):

```
flock /dev/shm/vex-coord/vex.lock tools/run_with_monitor.py --out-dir <out>/monitor -- timeout 5400 java -Xmx6g -cp <engine-core classes>:<engine-tuner classes>:<slf4j and logback jars> \
  coeusyk.game.chess.tuner.TunerMain <corpus>/train.epd 2000000 400 --optimizer adam --corpus-format epd \
  --validation-corpus <corpus>/validation.epd --selection-provenance <corpus>/train.provenance.jsonl \
  --selection-percent 10 --selection-seed 411 --skip-smoke --min-iterations 400 --out-dir <out>
```

Host: preflight (30 one-second samples) mean CPU 5.9 percent, minimum free host RAM 6,092 MiB, passed. The run lasted 41 seconds (14:23:21Z to 14:24:02Z), far inside the 90 minute budget. During it the monitor took two samples: host CPU mean 54.2 percent and maximum 95.6, minimum free host RAM 2,959 MiB (below the 4,096 MiB preflight floor, which is checked only at the start), swap used at most 20 kB. Exit code 0.

## Parity

29,750 selection positions compared, 0 differing, largest absolute difference 0 cp. The overlap between `validation.epd` and the fit or selection set is 0 exact and 0 by colour twin. Selection set SHA-256 `5d9f40d64bd72017c836c1c303a97a50d30913e41b0a119242b82f0655a19a3b`, the same as in the earlier run.

## Selection-set MSE (K = 1.128359)

| Candidate | Iteration | Selection-set MSE |
|---|---|---|
| start (production) | 0 | 0.12787198 |
| checkpoint-5 | 5 | 0.12660968 |
| checkpoint-10 | 10 | 0.12589326 |
| checkpoint-25 | 25 | 0.12563152 |
| checkpoint-50 | 50 | 0.12574878 |
| checkpoint-100 | 100 | 0.12574911 |
| checkpoint-200 | 200 | 0.12595086 |
| checkpoint-400 | 400 | 0.12629291 |
| final iterate | 400 | 0.12629291 |

Selected: checkpoint-25. The final iterate scores 0.00066139 higher (worse) on the selection set. This is the case the earlier run could not show: the optimizer kept lowering its own training objective after iteration 25 (the validator report gives a training MSE of 0.124081 at iteration 400), while the held-out selection MSE rose from iteration 50 on. The convergence gate passed at iteration 400 (`termination=CONVERGED`, mean relative delta 1.10e-05), as did the material and sanity gates. The exported `tuned_params.txt` is checkpoint-25 and `final_iterate_params.txt` is the iteration 400 iterate.

## Production re-score on the selection set (K = 1.128359)

| Candidate | Production MSE | Tuner MSE on the same basis | Production minus tuner | Tuner MSE, every parameter |
|---|---|---|---|---|
| selected (checkpoint-25) | 0.12584047 | 0.12584059 | -1.159e-07 | 0.12563152 |
| final iterate (400) | 0.12657062 | 0.12657544 | -4.815e-06 | 0.12629291 |

Both candidates move all four parameters production cannot carry (`ISOLATED_MG`, `ISOLATED_EG`, `DOUBLED_MG`, `DOUBLED_EG`). The first three numeric columns therefore describe the candidate with those four held at their production values on both sides, and the last column is the tuner's score of the candidate as exported. Findings:

- The production evaluator and the tuner's integer evaluator do not agree exactly for these candidates, although they agree exactly at the production parameters (parity above). The difference is small against the gaps that decide the selection (1.2e-04 between checkpoint-25 and checkpoint-50, 6.6e-04 between checkpoint-25 and the final iterate), and the order of the selected candidate and the final iterate is the same on the production basis (0.12584 against 0.12657). The cause of the residual was not isolated in this note.
- Holding the four pawn structure constants at production values raises the tuner score by 2.09e-04 for the selected candidate and 2.83e-04 for the final iterate. The production MSE of the candidates exactly as exported is not available, because production cannot take those four values without an engine-core change. The re-score does not qualify those four parameters.
- The re-score covers 828 of the 832 parameters, and the unit tests show exact agreement (1e-12) for candidates that move tables, material, mobility and `EvalConfig` terms.

## Exported files

`tuned_params.txt` (selected checkpoint-25, K = 1.128359): SHA-256 `86a250d06d326a15b470687e97332f6e53fdd296c4e91498da57b47fc1bf55a4`. This is the same hash as the `tuned_params.txt` of the earlier run, so the first 25 iterations of the two runs and the K of the selection are identical. `final_iterate_params.txt` (iteration 400): SHA-256 `a7477260711e4181ac0409880b3c587ed8d858da37207babdd1e2fd3f743551b`. The parameter files stay in the untracked run directory and are not committed.

## Limits

- One corpus, one seed, one carve. The selected iteration (25) is a property of this run and of the checkpoint grid, which was fixed in advance.
- The selection set is drawn from the train partition, and the candidate has no game-based screen (`--skip-smoke`). It is not validated for strength and is not promoted.
- The residual between the production and tuner scores is reported as found. The four pawn structure constants are outside the re-score.

## Status of #411

Done by this change and run: a run that reaches the later checkpoints and selects an earlier one, a test for the export of an earlier checkpoint, and a production re-score that covers tables. Still open in #411: production values for the four pawn structure constants (an engine-core change), the residual between the two evaluators on moved parameters, a `--verify-production-eval` result against the v0.7.0 build, the update of the assessment section, the parity check including mop-up positions on all three sampled corpora, and the label audit. The issue stays open.

## Files

`texel-selection-checkpoints-2026-12-08/` holds `selection-report.txt`, `selection-manifest.txt`, `selection-parity.txt`, `validation-corpus.txt`, `validator-report.txt`, `preflight.json`, `monitor-summary.json` and `MANIFEST.md` (SHA-256 of each file and of the two parameter files). `run-provenance.txt`, the parameter files, the override scratch files and the run log are not committed because they record local paths or parameter values.
