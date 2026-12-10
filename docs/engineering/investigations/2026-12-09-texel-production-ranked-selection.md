# Texel selection ranked on production evaluator MSE (#411, 2026-12-09)

Offline only. No game was played and no parameter is promoted.

## What changed

Until this change the selection ranked the start, the reached checkpoints and the final iterate on the tuner's integer static MSE over the held-out selection set. The production evaluator then re-scored two of them, the selected candidate and the final iterate. Criterion 2 of #411 asks for selection on production evaluator MSE, and a ranking that only re-scores the winner afterwards cannot export a candidate that production scores lower.

`SelectionProtocol.select` now computes every tuner-side score first and then scores each candidate with the production evaluator (`SelectionProtocol.productionMse`, all 832 parameters loaded, live values restored afterwards). It selects the lowest production MSE, with ties going to the earlier iteration. The report gives both scores and their difference for every candidate, and the two separate re-score lines are gone. The candidate set, the parity gate, the common K and the validation gates on the selected candidate are as before.

The objective keeps the production mop-up term as a fixed offset at the production material values, by the owner's decision of 2026-12-09. The gradient stays exact, and the residual that offset leaves (section 4 of `2026-12-08-pawn-structure-parameters.md`) now shows in the report as `production_minus_tuner` per candidate. Nothing further was investigated about it.

## Test

`SelectionProtocolTest.theProductionScoreDecidesAndEveryReachedCheckpointIsScored` supplies a production score that ranks checkpoint-25 first and checkpoint-10, the tuner's choice, last. It checks that checkpoint-25 is exported as `tuned_params.txt`, that the start, the three reached checkpoints and the final iterate are each scored once, and that the unreached checkpoint is not scored. With the ranking switched back to the tuner score it fails (`expected: <checkpoint-25> but was: <checkpoint-10>`). The existing selection tests now run through the real production scorer.

## Bounded run

The terms of the #458 and #460 runs, unchanged: corpus `classical-2026-12-08` read only (hashes in the data folder's `MANIFEST.md`; `test.epd` and the confirmation set not read), Adam, 400 iterations with `--min-iterations 400`, checkpoints 5, 10, 25, 50, 100, 200 and 400, selection seed 411, 10 percent of train games, K calibrated on `validation.epd` at the production parameters (1.128359), `--skip-smoke`. Run under `tools/run_with_monitor.py` and the shared lock after the SPSA stage 3 match had ended. Preflight mean CPU 1.5 percent and free host memory 14,212 MiB. The run took 40 s (17:04:04Z to 17:04:44Z), with exit 0, no swap and free host memory at least 10,771 MiB.

Parity on the selection set: 29,750 positions compared, 0 differing.

| Candidate | Production MSE | Tuner MSE | Production minus tuner |
|---|---|---|---|
| start | 0.12787198 | 0.12787198 | 0 |
| checkpoint-5 | 0.12660968 | 0.12660968 | 0 |
| checkpoint-10 | 0.12589326 | 0.12589326 | 0 |
| checkpoint-25 | 0.12563140 | 0.12563152 | -1.229e-07 |
| checkpoint-50 | 0.12574668 | 0.12574878 | -2.102e-06 |
| checkpoint-100 | 0.12575410 | 0.12574911 | 4.995e-06 |
| checkpoint-200 | 0.12594532 | 0.12595086 | -5.536e-06 |
| checkpoint-400 | 0.12628812 | 0.12629291 | -4.784e-06 |
| final (400) | 0.12628812 | 0.12629291 | -4.784e-06 |

The minimum of the production column is checkpoint-25, and the report selects and exports checkpoint-25. Recomputed from the report lines, the production and tuner orderings of all nine candidates are identical on this corpus, so the change did not alter the pick here. `tuned_params.txt` has SHA-256 `86a250d0...55a4` and `final_iterate_params.txt` `a7477260...551b`, the same as in the #458 and #460 runs.

The production scores of checkpoint-50 and checkpoint-100 are now known as well. Before this change they had only tuner scores.

## Status of #411

1. Mop-up handling chosen, implemented and tested, with parity including mop-up positions on three corpora and the residual measured: met (#439, #460).
2. Candidate selection uses the production evaluator MSE, with a test: met by this change, once merged.
3. A `--verify-production-eval` result against the v0.7.0 build stored with the evidence: met (#460, `2026-12-08-pawn-structure-parameters-data/verify/`).
4. The assessment section states which conditions are met and which are still open: updated by this change (section 4.2 of `2026-12-06-v070-parameter-quality-assessment.md`).
5. Existing parity and optimizer tests still pass, and the default tuner output is unchanged where mop-up is not active: the reactor tests pass (see the PR), and the code path without `--selection-provenance` is untouched by this change.
