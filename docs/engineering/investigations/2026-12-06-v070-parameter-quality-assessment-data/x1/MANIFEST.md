# External-loss diagnostic replay: evidence manifest

This is the evidence for the replay of 34 positions from the external losses (Parallax, issue #397), run on 2026-12-06. The write-up is section 8 of `docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment.md` ("X1 results"). The run was a diagnostic replay, not a match: no game was played and nothing in the engine changed.

## What was run

- Vex v0.7.0 jar, SHA-256 `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`, one thread, Hash 64 MB, Classical evaluation, fixed depths 12, 16, 20 and 24, a 180 s cap per search, and a fresh process per search.
- Stockfish 19 (pinned in `tools/external-engines.json`), depth 24, 60 s cap.
- Only finished iterations count as depth evidence. A search that hit its cap is recorded as incomplete, and a deeper depth is skipped when a shallower one hit the cap. The engine prints an aborted iteration like a finished one, so the summarizer drops the last iteration line of every incomplete search (`finished()` in `x1_summarize.py`).
- Depth 28 was not run.

## Committed here

| File | Bytes | SHA-256 |
|---|---|---|
| `x1-positions.tsv` | 11,052 | `f82a6522c6222e6bc72b9aa51f98c15a1bf1c17944621ed1f16c3c92809c313e` |
| `x1-summary.json` | 182,630 | `36729d51354b9e95b03f048da57a6e5f4e03b7922ffef7739ca5b7e112a7d6e0` |

`x1-positions.tsv` holds the 34 positions with their complete move histories from the start position. `x1-summary.json` is the structured summary produced by `x1_summarize.py` from the raw records.

## Retained raw outputs (not committed)

The raw records are kept locally under `tools/output/x1-2026-12-06/`, which is git-ignored. They are the input to `x1_summarize.py` and `x1_report.py`. They are the only copy of the per-iteration records (depth, score, bounds, nodes, time, best move and principal variation for every search), so anything that must be rechecked needs the file itself, checked against the hash below. Because the generated artifacts depend on it, they are reproducible only where that file is available.

| File | Bytes | SHA-256 |
|---|---|---|
| `tools/output/x1-2026-12-06/x1-results.jsonl` | 978,780 | `25a419eebdd4b0ae59d454c1281b2b382d794cb104ee26487dc2602f0fd9533b` |
| `tools/output/x1-2026-12-06/x1-run.log` | 12,583 | `9d2560ba195300a3599b3159e34073128860c75619b558470a08271c57e8ff7c` |

`x1-run.log` covers only the second of the two run starts in `x1-results.jsonl`. The first run produced position `lolli-m5` before the skip rule existed (depth 24 ran although depth 20 had hit the cap, and the search restricted to Stockfish's move ran at depth 24 and hit the cap), under a slightly different preflight (5.5% host CPU, 12,718 MiB free). Nothing retained records that first run's log, so its 559.5 s cannot be checked against a log.

## Superseded outputs (kept, not used)

The first summary and artifacts counted the last line of every capped search as a finished iteration. They are kept locally for traceability and are not evidence:

| File | SHA-256 |
|---|---|
| `tools/output/x1-2026-12-06/x1-summary-superseded.json` | `614f5c5a633d783d123d980029b89a85e5963c19c776d7e8122394562dff0062` |
| `tools/output/x1-2026-12-06/artifacts-superseded/x1-findings.md` | `be65320db4c9741c59d855ba672cbd90b0792dfa89945b8b69421f966502eaa9` |
| `tools/output/x1-2026-12-06/artifacts-superseded/x1-overview.html` | `ac55d7d8d96157e1ae341285070b72860c8988db6f798c991982ccdb03c12025` |

## Generated presentation artifacts

`x1_report.py` generates both issue artifacts on #397 from the raw records and the summary. Regenerating them reproduces them exactly:

| Artifact | SHA-256 |
|---|---|
| `x1-findings.md` (Markdown artifact) | `3e2431ca83372f3ce1994001321c3fcc047696838eb318346173737d0e7fbf73` |
| `x1-overview.html` (HTML artifact) | `da228de6110c904d51dd395cbeb6071da2c72eddb58a7a3c42d1d3aefd404d3c` |

## Reproduce

From the repository root, with `tools/external-engines.json` present and the pinned jar and Stockfish binary installed (the driver checks both against their hashes). `D` is the folder that contains this `x1` folder:

```
D=docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment-data
python $D/x1_probe.py --positions $D/x1/x1-positions.tsv --out x1-results.jsonl --vex-jar <jar> --java <java> --stockfish <stockfish>
python $D/x1_summarize.py --results x1-results.jsonl --positions $D/x1/x1-positions.tsv --out x1-summary.json
python $D/x1_report.py --results x1-results.jsonl --summary x1-summary.json --out-dir <folder>
```

The probe applies the resource gates before it starts (mean host CPU at most 15 percent over 30 s, at least 8 GiB of free host memory, Cute Chess closed) and, before each search, rechecks that Cute Chess is closed, that VM available memory is at least 8,192 MiB and that no swap is in use. It does not recheck host memory or host CPU per search. It stops if the first position takes longer than 600 s. See the script headers for the full argument lists.

## Known limits of this evidence

- The 34 positions come from five games Vex lost, so Vex's mistakes are over-represented by construction.
- The driver records only the preflight reading of the host gates, not a reading per search.
- Determinism, which the skip rule assumes, was checked on one position only.
- The probe hashes the jar and the Stockfish executable. It does not hash the Java runtime or any network file Stockfish may load.
- 16 of 358 finished iterations at depth 10 or more score exactly 0, in 7 positions. The cause is not established and is tracked in #287. A follow-up probe (section 8, point 7 of the assessment) found that the zero reproduces without game history. By its written rule 2 cases are draw-derived, 1 is not and 13 are unclear. Read post hoc, changing the repetition draw value somewhere in the searched tree changes the root score in 15 of 16 cases, which does not show that the zero itself is a repetition score.
- No confidence intervals are attached, and cross-engine score differences are not evidence of an evaluation defect.
