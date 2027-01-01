# VNUE v2 stage B: protocol, fixed before the first gate search and the first native timing

Plan: `docs/superpowers/plans/2026-12-21-vnue-v2-output-head.md`, revision 2, Tasks 4 to 8. Tracking: #563, under #405.

This file changes no gate, limit, budget or rule of the plan. It records the approval of stage B, names the opponent as the plan requires, and settles the points the plan leaves open, so that none of them is decided after a result is known.

## 1. Approval

The owner approved stage B on 2026-12-21: engine support, and the qualification before a match. The condition of section 1 of the plan is met: `s512_base` was accepted against Empyrean I in #562 (#570, `d0dc2fee`). The approval names `s512_base` as the opponent. The match needs a separate word. The engine change is not merged without a separate approval.

## 2. Identities

| Item | Value |
|---|---|
| Candidate | `s_screlu_ob8`, H=256, SCReLU, 8 output buckets, seed 20261222 |
| Candidate `raw.bin` | `8e166ec8335829c605826a1e07902193a9023c50f2f8deeeb96810d14643ff70` |
| Candidate `quantised.bin` | `f79b1d440c6eb6ef69c2f98b7cfbad9a0cfe8c987c50c1aa90df3d7b8ed74bea` |
| Candidate output scale | 450, the `scale_b10` that stage A fitted and recorded in `results/comparison.json` |
| Candidate `.nnue` file | made by `convert_vnue_v2.py`. Its SHA-256 is committed before the first native timing and the first gate search, and the file does not change afterwards |
| Opponent | `s512_base.nnue`, version 1, H=512, `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` |
| Cost reference | Empyrean I, version 1, `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Reference engine ("develop") | `engine-960071cb.jar`, `2ce46f239f22c4f420608eec27e51644e5b1f6542379ec175a75c94cde89ac90`. `engine-core`, `engine-uci` and the root `pom.xml` are identical at `960071cb` and at develop `d0dc2fee` |
| Engine under test | the fat jar built from the head of the engine branch `feat/vnue-v2-output-head`. Its commit and SHA-256 are recorded before the first gate |

The other stage A seed (`s_screlu_ob8_b`) is not measured, and neither network is trained again.

## 3. What each comparison is made against

- Correctness is absolute: exact integers, zero desyncs, equal node counts.
- The cost limits of Task 7 keep the references the plan gives them: develop and Empyrean I. The opponent does not replace them, because section 5 of the plan changes the opponent only for the gates, the launch note and the outcome table.
- The tactical and endgame gates compare the candidate with `s512_base`, both on the engine under test.

## 4. Correctness (Task 6 and Task 3 of the candidate qualification plan)

1. Integer parity of the four heads (`s0a`, `s_screlu`, `s_ob8`, `s_screlu_ob8`, all converted to version 2) with `parity_v2.py` on 200 positions, 25 per bucket. All exact. Each head runs twice, with the vector module and without it.
2. `NnueDebug` accumulators for the candidate: 100 searches to depth 11, 0 desync reports.
3. Depth 13 bench of the candidate twice, equal node counts.
4. Empyrean I on the engine under test: 4,511,289 nodes. Classical: the node count of the reference engine.
5. `s512_base` on the engine under test: 4,931,216 nodes, the count recorded in #562.

Item 5 is an addition. The opponent has to be the same player that #562 accepted.

## 5. Native cost (Task 7)

One exclusive reservation is one session, and there are at most three. One session holds the paired bench, the time per evaluation and the memory runs.

Paired bench: `tools/native-bench-pairs.ps1`, 7 pairs, depth 13, `-MinFreeMiB 4096`, seven variants in rotation.

| Variant | Engine | Evaluator | Use |
|---|---|---|---|
| `dev-e1` | reference | Empyrean I | gate 1 reference |
| `new-e1` | under test | Empyrean I | gate 1 candidate, gate 2 reference, `T` |
| `new-e1v2` | under test | Empyrean I as version 2 with 8 identical buckets | gate 2 candidate |
| `dev-classical` | reference | Classical | gate 3 reference |
| `new-classical` | under test | Classical | gate 3 candidate |
| `new-cand` | under test | the candidate | information |
| `new-s512` | under test | `s512_base` | information |

Gates 1 to 3: equal node counts, and `median_time_ratio` at most 1.03.

Gate 4, the cost of SCReLU per evaluation: projected share = (median time per `networkScore` call of the candidate - that of Empyrean I) * E / T, at most 10 percent. The two times come from `NnueScoreBenchmark` (64 positions, 8 per bucket, 10 warmup rounds, 20 measured rounds of 1,000,000 calls, alternating). `s512_base` is measured in a separate process with the same reference network, so that it does not change the process that the gate reads. That run is information.

- E is the number of `evaluate` calls that reach `networkScore` in the depth 13 bench of Empyrean I. It is counted in WSL with a throwaway build that adds one counter. That build must search 4,511,289 nodes, its patch is committed, and it is not used for anything else.
- T is the median time of `new-e1` in the same session.

Gate 5, memory: `new-e1`, `new-cand` and `new-s512`, Hash 16, a depth 13 search, 3 runs each. The gate compares the medians of peak working set and of private memory of the candidate with those of Empyrean I on the same engine. A difference above 16 MiB in either stops the task.

**Two kinds of cost are kept apart.** Gates 1 to 3 compare identical trees, so their ratio is the cost of the code. Gate 4 is the cost of the head per evaluation. The total times of `new-cand` and `new-s512` contain a different search tree, so they are reported with their node counts and the per-position node ratios, and they decide nothing.

If a cost limit is exceeded, one round of improvement to the kernel is allowed and the affected gates are measured once more in a new session. After that the numbers are reported and the work stops (stopping condition 3).

## 6. Tactical and endgame gates (Task 8)

Position sets, cut by `cut_stage_b_sets.py` and committed with their hashes before the first search:

- 1,000 attacker mates, 250 each of exact length 2 to 5, from puzzle game buckets 14 to 17.
- 9,100 endgame positions, 14 classes of 650, seed 2026122105, Syzygy labels.
- Free of canonical duplicates with the exclusion lists of the study and its V3 sets, and also with the sets of stage A and of #562, on which one of the two networks has been measured or selected.

Searches with `mate_budgets.py` (1,000,000 nodes, Hash 64) and `outcome_moves.py` (50,000 nodes, Hash 16, as shipped), judged by `qual_gates.py` of #562 without changes, with `s512_base` as the baseline. The candidate is out when any of these holds:

| Check | The candidate is out when |
|---|---|
| Reported mates | any printed mate is false: shorter than the shortest mate, or for the wrong side |
| Mates solved | at least 10 fewer than `s512_base` and one-sided exact McNemar p < 0.05 |
| Short mates | a mate of length 2 or 3 that `s512_base` solves is still unsolved at 10,000,000 nodes |
| Endgame results kept | at least 15 fewer than `s512_base` and one-sided exact McNemar p < 0.05 |
| KPK | any KPK position loses its result |

The gates are run once. A failed gate ends stage B (stopping condition 4). A pass means that no disqualifier fired. It is not evidence of strength or of equal reliability, and the tactical gate of #533 is a separate, unchanged requirement for a release.

## 7. Match rule, prepared and not started

SPRT of the candidate (NEW) against `s512_base` (OLD), both on the engine under test: 0 against 10 Elo, alpha = beta = 0.05, bounds -2.944 and +2.944, cap 10,000 games, 5+0.05, Hash 16, one thread, concurrency 6, opening seed 2026122103, two-sided resign rule, at most 8 hours. The corrected LLR of `adjudication_check.py --alpha 0.05` has to reach 2.197. Everything else follows sections 3 to 6 of the candidate qualification plan.

The result would be a statement about these two networks at this time control. #562 measured `s512_base` against Empyrean I, and the difference between the candidate and Empyrean I cannot be calculated from the two matches.

## 8. Step at a bucket boundary

`bucket_step.py`, 2,000 holdout positions, median and 95th percentile of the difference between neighbouring buckets. For information only.
