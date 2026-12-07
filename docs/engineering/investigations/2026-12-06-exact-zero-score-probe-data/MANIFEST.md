# Exact-zero score probe: evidence manifest

Evidence for the follow-up probe on the exact-zero iterations of the external-loss replay (Invariant, issue #287), run on 2026-12-06. The write-up is point 7 of the X1 findings in `docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment.md`.

## What was run

- The 16 (position, depth) cases with a finished iteration at depth 10 or more that scores exactly 0, taken from the X1 raw records with aborted iterations excluded.
- Vex v0.7.0 jar, SHA-256 `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`, one thread, Hash 64 MB, Classical evaluation, fixed depth equal to the case, a 180 s cap, a fresh process per search, lowest scheduling priority.
- Four variants per case: the replay's own setting (`reference`), the position as a bare FEN (`history`), Contempt 100 with `CONTEMPT_THRESHOLD` 0 (`draws`) and Contempt 100 with the default threshold (`control`). 64 searches, 361 s of search time, none incomplete.
- The classification rule is written in the header of `zero_probe.py` before the run. Result by that rule: 2 draw-derived, 1 not draw-derived, 13 unclear. The post hoc reading and its limits are in the assessment.
- Cute Chess was closed. Preflight: 10,296 MiB host free, 7.9 percent mean CPU over 30 s.

## Retained raw outputs (not committed)

Kept locally under `tools/output/zero-probe-2026-12-06/`, which is git-ignored.

| File | Bytes | SHA-256 |
|---|---|---|
| `zero-records.jsonl` | 21,913 | `37f05a13f60a0799c73383ec213eccfab60e1f426175de152b8a5196b672f5a3` |
| `zero-run.log` | 5,646 | `8b5e07aaec95c9cc1ecbec5515df7bd68b88c345f791ddfdb547efd00eee2e93` |

## Reproduce

From the repository root, with `tools/external-engines.json` present, the pinned jar and a qualified Java 21 available:

```
python3 -I docs/engineering/investigations/2026-12-06-exact-zero-score-probe-data/zero_probe.py --positions <x1-positions.tsv> --x1-results <x1-results.jsonl> --out <records> --work-dir <dir> --vex-jar <jar> --java <java>
```

## Limits

Read post hoc, outside the written rule: in 15 of 16 cases (2 draw-derived plus 13 unclear) changing the repetition draw value somewhere in the searched tree changes the root score. That does not show that the zero itself is a repetition score, since node counts changed in all 16 cases, including the one whose score stayed 0. The probe also cannot show whether a repetition-derived score stored in the transposition table is reused on a path where the repetition does not occur. The second contempt variant also changed most scores, so the written rule separated draw nodes from the contempt effect less cleanly than intended.
