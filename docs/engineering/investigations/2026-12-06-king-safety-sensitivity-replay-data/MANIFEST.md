# King-safety sensitivity replay: evidence manifest

Evidence for the replay of 7 external-loss positions under moved king-safety scalars (Gradient, issue #408), run on 2026-12-06. The write-up is section 8 of `docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment.md` and the Phase 23 entry of the same date.

## What was run

- Vex v0.7.0 jar, SHA-256 `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`, one thread, Hash 64 MB, Classical evaluation, fixed depth 16, a 180 s cap per search, a fresh process per search, lowest scheduling priority.
- Positions and Stockfish 19 reference moves come from the X1 outputs (`2026-12-06-v070-parameter-quality-assessment-data/x1/`). No reference search was started.
- Settings: production values, the ten king-safety scalars of `--param-overrides` up by 50 percent, and down by 50 percent. `OPPOSITE_FLANK_SHIELD_SCALE` is clamped at 100 on load and `ATK_WEIGHT_QUEEN` is 0 in production.
- Stages: `apply` (static breakdown, no search), `search` (MultiPV 1 for the leader, MultiPV 5 for ranking), `pairs` (Stockfish's move and the played move searched alone, for `lolli-m7` and `lolli-m9`, whose 5-line search was too slow) and `report`.
- The decision rule is fixed in `classify()` of `gradient_replay.py` before any search. Result: mixed.
- Cute Chess was closed. Host checks stayed inside the resource gates (lowest free memory seen 9,979 MiB, highest mean CPU 7.0 percent).

## Retained raw outputs (not committed)

Kept locally under `tools/output/gradient-2026-12-06/`, which is git-ignored. The records file is the only copy of the per-search lines and is the input to the `report` stage.

| File | Bytes | SHA-256 |
|---|---|---|
| `gradient-records.jsonl` | 79,396 | `2b3ab70de33014c788fee8c48bb993b4365c04fdeec54f801fb8085d652fcb94` |
| `gradient-report.md` | 3,743 | `78cd81e04fa57d007e88ef3f633a3d18c07e390f71441c56e2461902966c86e1` |
| `gradient-run.log` | 3,816 | `59edac2701fa21b48113b2027661e667f82b31b8a770ab19932e9d755bb960d7` |

The run log covers the resumed part of the search stage and the pairs stage. The search stage was stopped once to add the cost-based skip for the 5-line ranking and resumed from the saved records, so the records file holds two `run` records for it and a third for the pairs stage.

## Reproduce

From the repository root, with `tools/external-engines.json` present, the pinned jar and a qualified Java 21 available:

```
python3 -I docs/engineering/investigations/2026-12-06-king-safety-sensitivity-replay-data/gradient_replay.py apply  --positions <x1-positions.tsv> --out <records> --work-dir <dir> --vex-jar <jar> --java <java>
python3 -I docs/engineering/investigations/2026-12-06-king-safety-sensitivity-replay-data/gradient_replay.py search --positions <x1-positions.tsv> --out <records> --work-dir <dir> --vex-jar <jar> --java <java>
python3 -I docs/engineering/investigations/2026-12-06-king-safety-sensitivity-replay-data/gradient_replay.py pairs  --positions <x1-positions.tsv> --x1-results <x1-results.jsonl> --out <records> --work-dir <dir> --vex-jar <jar> --java <java>
python3 -I docs/engineering/investigations/2026-12-06-king-safety-sensitivity-replay-data/gradient_replay.py report --positions <x1-positions.tsv> --x1-results <x1-results.jsonl> --out <records>
```

`report` writes `gradient-report.md` into the working directory by default (`--report` changes it).

## Limits

Seven positions from lost games, one depth, one run per setting, no interval. In the production 5-line searches the gap from the leader to the next best score is 8 to 79 cp. The leader changes in `sf4_attack-m12` and `m14` under the raised weights appear in the single-line searches and not in the 5-line searches. `lolli-m9` up has no completed search, and the baseline 5-line search of `lolli-m7` hit the cap.
