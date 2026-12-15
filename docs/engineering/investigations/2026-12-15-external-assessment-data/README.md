# External assessment of Vex v0.8.1 (#414)

[Protocol](../../2026-12-15-external-assessment-plan.md) · [Phase 23 record](../../../../dev-entries/phase-23.md)

## Results

Vex was competitive with Carballo at 10+0.1. Its interval includes parity. The result against chess22k shows a large deficit. These matches give no absolute rating and do not establish a lower bracket with confidence.

| Opponent | W/D/L | Score (paired 95% interval) | Relative Elo (95% interval) | White / Black | Seconds | Games/hour |
|---|---|---|---|---|---:|---:|
| chess22k 1.14 | 3/12/85 | 9% (4.86–13.14%) | −402 (−517 to −328) | 7% / 11% | 518 | 695 |
| Carballo 1.8 | 42/22/36 | 53% (44.64–61.36%) | +21 (−37 to +80) | 55% / 51% | 523 | 688 |

Each stage reached `COMPLETE_CAP` with 50 verified colour pairs, zero unknown openings and no overlap between stages. All 200 games replayed. Neither archive had a time forfeit, illegal move, disconnect, adjudication, duplicate, skipped game or quarantine. The draws were by repetition, fifty moves or insufficient material (5/5/2 and 15/5/2 respectively). Rates use launcher start to finish, excluding preflight and post-processing.

| Opponent | Losses | Seen | Eligible (unseen) | Unresolved | Selected | Middlegame among eligible |
|---|---:|---:|---:|---:|---:|---:|
| chess22k 1.14 | 85 | 46 | 38 | 1 | 15 | 35 |
| Carballo 1.8 | 36 | 18 | 15 | 3 | 15 | 14 |

The four unresolved losses never met the sustained score threshold with usable annotations. The screen first triggered in the middlegame for 49 of 53 eligible losses and 27 of 30 selected decisions. The threshold can lag the mistake, and this sample has no denominator for how often Vex faced difficult decisions in each phase. It cannot establish a phase-specific weakness.

## Diagnostic proposal, pending approval

Use [X1](../2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py) with the recorded EPD root and subsequent UCI moves in place of its start-position assumption. Check the reconstructed decision FEN before search. Use one fresh process per search, one thread, Hash 64, the existing host gates and no concurrent match. Keep the published jar and pinned Stockfish 19.

Allow two hours total, including a first-position cost check (stop if over 600 seconds). Compare the reference best and played move at depth 24, up to 60 seconds per search. For losses of at least 50 cp on that scale, replay Vex at recorded depth (8–14, median 12) and six plies deeper, up to 180 seconds per search. Check a distinct deeper alternative with the same reference budget. Count only completed iterations. Preserve capped, unstable, non-reproducing or unvisited decisions in the denominator. The time cap takes precedence over finishing all 30. No diagnostic searches have run.

## Reproduction

| Archive | SHA-256 |
|---|---|
| `stage1-chess22k-1.14.zip` | `4f8cc07db53e5f824e34f410cefff36a6c9331e89e07607d0d6157fdced2643c` |
| `stage2-carballo-1.8.zip` | `46fe1670f363db81f333f27732a8e7386ff3b64df4c793912e5cf42f81f4dfbe` |
| [selected.json](selected.json) | `866bb4cc58bc2aafdb042d0169ea289db058266caf8daf50f3879d18471b037e` |

Extract each archive into its own directory (`s1`, `s2`). From the repository root use the published jar and the tools at `ef683bf`. This runs legal PGN replay only.

```sh
python3 tools/external_assessment.py --vex engine-uci-0.8.1.jar --stage s1/match.pgn s1/match.log s1/provenance.json --stage s2/match.pgn s2/match.log s2/provenance.json > combined.json
```

Compare the `selected` array in `combined.json` with `selected.json`. The combined list supersedes both per-stage selections. It contains 30 distinct openings and was unchanged when I reversed the input rows.

Each archive preserves the raw PGN, log, provenance, light pass and aggregate monitor records. `result.json` includes that stage's selection. The registration omits the local directory and privacy note. In `arguments-portable.json`, replace `{TOOLS}` with `C:\Tools` in the decoded strings before checking `sprt_linux.arguments_sha256` against provenance. Private process samples stay local.

To check the random openings, verify the SHA-256 of `noob_3moves.epd` against provenance, then use `read_pgn` and `reconcile_openings` from `tools/release-sprt-analyze.py`. Require 50 distinct keys, zero unknown and exactly two games per key. The assessment checks colour reversal. The release analyzer's sequential prefix test does not apply to random order.
