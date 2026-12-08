# Reference-label audit of the TEMPO effect: result (2026-12-08)

Refs #413 (part of #404, Signal). The preregistration is `2026-12-07-adjudicated-label-audit-preregistration.md`. This note records the labelling run it authorised and the one application of its decision rule. Records and a hash manifest are in `2026-12-08-reference-label-audit-data/`.

## What was run

- Sample: the preregistered frame (76,673 positions, `frame.tsv` sha256 368d87cd...) and `select --per-cell 1686`, which gives 41,045 positions over the 52 cells. 1,686 per cell is the value the pilot size rule produced (`2026-12-08-reference-label-pilot-data/`). The first 207 rows of the sample are the pilot probe, and its labels were reused.
- Reference label: Stockfish 19 (sha256 45bc8e49...), fixed depth 16, 1 thread, Hash 64 MB, `ucinewgame` before every position, no tablebases, a mate score read as 3,200 cp. Every position was labelled at depth 16.
- Execution: native Windows under the shared lock at Idle priority, four resumable chunks (three of 1,200 s and one of 602 s) with the native preflight before each. 40,838 positions were labelled in the chunks, 4,202 s in total, 0.1029 s per position. The pilot predicted 0.1039 s per position and 1.19 h; the labelling took 1.17 h of engine time.
- Two earlier attempts of this run were stopped by the preflight (22.6 percent CPU with 1,654 MiB free, then 20.5 percent with 2,555 MiB free) and labelled nothing. The chunks that labelled ran at 6.7 to 8.0 percent CPU and 7,667 to 8,335 MiB free.
- Analysis: `analyze`, run once, with the 2,000 resample game clustered bootstrap, seed 22.

## Result

The statistic is MSE(TEMPO 30) minus MSE(TEMPO 17) with K refit per variant in the stratum, positive meaning TEMPO 30 is worse. Each stratum is weighted to the frame.

| Stratum | Positions | Games | Reference difference | 95% interval | Same stratum on game labels (A0) |
|---|---|---|---|---|---|
| All positions | 41,045 | 7,255 | +0.000265 | 0.000142 to 0.000390 | +0.000888 |
| E1, adjudicated (early, balanced) | 5,652 | 3,049 | +0.000050 | -0.000187 to 0.000314 | +0.001573 |
| E2, adjudicated (far from the end, balanced) | 2,423 | 1,168 | -0.000049 | -0.000341 to 0.000250 | +0.000081 |

Other strata, reported and not part of the rule: all adjudicated +0.000306 (0.000108 to 0.000500) against +0.001716 on game labels; all natural +0.000096 (-0.000013 to 0.000215) against +0.000008.

## Decision rule, applied once

1. Overall effect on the reference labels: the interval excludes zero on the positive side, so the effect has the sign of A0's and is present (+0.000265, about 30 percent of A0's +0.000888). Step 2 applies with D_all = 0.000265, whose quarter is 0.000066.
2. E1, adjudicated: the interval includes zero and its upper end, 0.000314, is above 0.000066. The outcome is inconclusive.
3. E2, adjudicated: the interval includes zero and its upper end, 0.000250, is above 0.000066. The outcome is inconclusive. The point estimate is also negative.

Outcome: **present overall, E1 and E2 inconclusive**. By the preregistered reading, the effect exists on reference labels but is not shown in either primary cell. It is reported cell by cell and neither supports nor rejects the adjudication bias hypothesis. No other outcome is claimed.

## Limits

- The intervals of E1 (half width about 0.00025) and E2 (about 0.00030) are wider than the 0.000222 the size rule aimed at. The rule counted positions as independent and the bootstrap clusters by game (3,049 and 1,168 clusters for 5,652 and 2,423 positions), which the preregistration anticipated. The rule was applied once as written and the sample was not extended.
- The reference difference is smaller than the game label difference in the overall and in the E1 stratum and has the opposite sign in E2. The preregistration does not turn that comparison into a conclusion, and none is drawn here.
- The reference is a depth 16 search of one engine. The sample is the validation and test splits of the 2026-12-02 corpus, with positions from Vex builds that predate v0.7.0. It tests the TEMPO scalar on this corpus only.
- No parameter, corpus or default changes under any outcome.
- Criteria of #413: the audit it asks for was run and its rule applied. Whether the issue is complete is left to the owner. The primary cells did not reach a decision, so the outcome is not a closure of the underlying hypothesis.
