# Texel held-out selection: one bounded verification run on the rebuilt corpus (#411)

Evidence only. No game was played, no engine search was run, and no parameter is promoted. The run exercises the selection protocol merged in #450 (candidate chosen by selection-set MSE, exported file is the selected checkpoint) on the rebuilt corpus `classical-2026-12-08`, read only.

## Terms

- Code: `develop` at 5ee338a (includes #450 and #447). The tuner was compiled from that tree.
- Corpus: `classical-2026-12-08`. Read: `train.epd` (303,327 positions), `train.provenance.jsonl`, `validation.epd` (37,678 positions). Not read: `test.epd` and the confirmation set (`validation-corpus.txt` records `test_positions_read=0`).
- Selection: seed 411, 10 percent of train games, carved by game. K calibrated on the corpus's own `validation.epd` at the starting (production) parameters and used for every candidate.
- Checkpoints, fixed before the run: iterations 5, 10, 25, 50, 100, 200, 400.
- Optimizer: the default (Adam), iteration cap 400, wall budget 90 minutes. `--skip-smoke` was passed so that no engine game is played by the post-run gate (the convergence, material-bounds and sanity gates ran).
- Host: run under `tools/run_with_monitor.py` and the shared lock. Preflight (30 one-second samples): mean host CPU 6.1 percent, minimum free host RAM 7,472 MiB, passed. During the run (one 30 s sample): host CPU 18.1 percent, minimum free host RAM 5,690 MiB, no swap activity (`monitor-summary.json`).
- Command (run from the repository root, class paths abbreviated):

```
tools/run_with_monitor.py --out-dir <out>/monitor -- timeout 5400 java -Xmx6g -cp <engine-core classes>:<engine-tuner classes>:<slf4j and logback jars> \
  coeusyk.game.chess.tuner.TunerMain <corpus>/train.epd 2000000 400 --optimizer adam --corpus-format epd \
  --validation-corpus <corpus>/validation.epd --selection-provenance <corpus>/train.provenance.jsonl \
  --selection-percent 10 --selection-seed 411 --skip-smoke --out-dir <out>
```

## Parity gate

| Quantity | Value |
|---|---|
| Positions compared (selection set) | 29,750 |
| Positions differing | 0 |
| Largest absolute difference | 0 cp |

The tuner's integer static evaluator equals the production `Evaluator` exactly on the selection set at the production parameters, so selection by the static score is valid for this corpus. The run passed the gate and went on.

## Carve and overlap

Train positions in: 303,327. Fit set: 273,515 positions in 26,244 games. Selection set: 29,750 positions in 2,885 games. Dropped because a position occurs in games on both sides of the rule: 62. Dropped for missing provenance: 0. Overlap between `validation.epd` and the fit set or the selection set: 0 exact and 0 by colour twin, for both sets. Hashes: selection set `5d9f40d64bd72017c836c1c303a97a50d30913e41b0a119242b82f0655a19a3b`, train file `08021c82461b921a1e165782528deaee2afb75758eb4f611f3a8173f18f21eea`, provenance `16433763722de6079853fe13082e25cbb4be1ad41d92206b3d7c47d9f3aad841`, validation file `d6157652bbf5743310bbc146e45aac5231d188dd5e14b25d64948e3f1a1b07ef`.

## Selection-set MSE (K = 1.128359)

| Candidate | Iteration | Selection-set MSE |
|---|---|---|
| start (production) | 0 | 0.12787198 |
| checkpoint-5 | 5 | 0.12660968 |
| checkpoint-10 | 10 | 0.12589326 |
| checkpoint-25 | 25 | 0.12563152 |
| final iterate | 25 | 0.12563152 |
| checkpoint-50, 100, 200, 400 | | not reached |

Selected: checkpoint-25 (the lowest selection-set MSE; on a tie the earlier iteration wins, and here the checkpoint and the final iterate are the same parameters).

## What the run does and does not show

- The optimizer stopped by its own default convergence rule after 25 iterations (`MSE delta < 5.0e-04 for 10 consecutive iters`, `termination=CONVERGED`, `hitCap=false`), with the whole tuner process taking 13 s against the 90 minute budget and the stop far from the 400 iteration cap. The training MSE was still falling by about 2e-5 per iteration at that point. The checkpoints at 50, 100, 200 and 400 were therefore never reached and are reported as `not reached`.
- Because the run ended at iteration 25, the selected checkpoint and the final iterate are the same parameter set. The run shows the protocol working end to end (carve, parity gate, overlap check, one K for every candidate, report, export), but it does not show a case where selection prefers an earlier checkpoint over the final iterate, so it gives no evidence about overfitting along a longer path. A run that reaches the later checkpoints would need a different stopping rule or threshold, which is a separate decision and was not made here.
- Selection-set MSE drops from 0.12787198 at the start to 0.12563152 at iteration 25 (a decrease of 0.00224, about 1.8 percent). The validation corpus, which is used only for K, gives 0.12310727 (integer evaluator, production parameters) before tuning and 0.12096262 for the exported candidate at the same K; it was not used for selection.
- Production re-score: unavailable. The selected candidate changes parameters that production cannot take through `--param-overrides` (tables and terms with no override key), so only the parity of the selection set at the production parameters supports the selection. The report line is `production_rescore=unavailable: ...`. This remains open in #411.
- The post-run smoke match was skipped by flag, so the candidate has no game-based screen. The convergence, material-bounds and sanity gates passed for the selected candidate (`selected_passes_gates=true`).
- The candidate is not validated for strength and is not promoted.

## Exported file

`tuned_params.txt` (selected checkpoint-25, written at K = 1.128359): SHA-256 `86a250d06d326a15b470687e97332f6e53fdd296c4e91498da57b47fc1bf55a4`. `final_iterate_params.txt` (the final iterate, written at its own final K): SHA-256 `836fc733876c4ac96c2ba4d4c70ec54ff28f88ed8a301827492d98c2ce28ccc9`. The parameter values in the two files are identical; the hashes differ because the header records different K values. The parameter files stay in the untracked run directory and are not committed.

## Files

`texel-selection-verification-2026-12-08/` holds `selection-report.txt`, `selection-manifest.txt`, `selection-parity.txt`, `validation-corpus.txt`, `validator-report.txt`, `preflight.json` and `monitor-summary.json`. `run-provenance.txt` of the run is not committed because it records local absolute paths.

## Status of #411

Done: fixed mop-up offset (#439), selection by production-aligned held-out MSE with parity gate, one K, export of the selected checkpoint (#450), and this verification run. Open: a selection run whose optimizer reaches the later checkpoints, a production re-score for candidates that change table parameters, and any decision to promote parameters.
