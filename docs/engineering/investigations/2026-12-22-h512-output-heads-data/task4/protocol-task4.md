# Task 4: engine qualification of `h512_s8_a` and `h512_s1_a`, points fixed before the first candidate search

The owner accepted the offline result and authorized Task 4 for both networks on 2026-12-23. No match is authorized. The gates and limits are those of section 5 of the plan, frozen in `c9cb7ae6`. This file changes none of them. It records the checks made before the start and settles what the plan leaves open, so that nothing is decided after a result is known. Tracking: #575.

## 1. Checks before the start

| Check | Result |
|---|---|
| CI of #576 at `30fa79df` | passed |
| Frozen files against `c9cb7ae6` | plan sections 2 to 10, protocol, sets, rule and tools are identical. Added since: results and `describe.py`, which decides nothing |
| Both candidates, `raw.bin` and `quantised.bin` | equal the training records, `results/final.json` and the copy on the second drive. The other five new networks and `s512_base` as well |
| `h512-general.jsonl`, `h512-games.jsonl` and the three committed sets | equal `sets/SHA256SUMS`. With this and the row above, the two identities that the review of the offline part could not check are confirmed from the files |
| Engine `4d7e7a8d...` (commit `1a8822d6`), `s512_base.nnue` `177ec9ae...`, opening book `2011193b...` | unchanged, in WSL and on the Windows drive |

**The mates in 5.** The set complies with the frozen requirement and is used as it is. Section 3 of the plan names its composition in the frozen text: 1,000 mates in 2 to 5 from bucket 18, 288 each in 2, 3 and 4 and all 136 usable ones in 5. The gate counts solved positions of the whole set, and `qual_gates.py` has no quota for a length. Revision 1 of the plan named the same number and source and no split. 250 of each was the split of #562 and of stage B.

The number is a limit of the source. Bucket 18 has 294 puzzles tagged as mate in 5. In 72 the line has another length, and in 86 of the remaining 222 a position of the line is in an exclusion list. 136 are left. Nothing was replaced, and no exposed position was used.

What the split changes: in #562 and stage B, 13 of the 16 mates that a candidate missed were mates in 5. With 136 instead of 250 of them, a loss that shows only at this length is harder to see. Ten lost positions are 7 percent of them and not 4. For mates in 2 and 3, where one confirmed loss is enough to fail, the set is stricter than before (576 positions and not 500). The solved mates are therefore reported by length for all three networks.

**The other work on the machine during block A.** Another development session ran tests without using the lock. The trainer's speed shows when: all of `h512_s8_a` ran at 3.3 to 3.8 million positions per second, against 3.6 to 4.0 for the same head in block B, and the first three superbatches of `h512_c8_a` were slower than the rest. `h512_s1_a` shows nothing.
- The reservation rule was kept on this side: every run held the exclusive lock. The other session did not follow the contract.
- The data cannot depend on speed. One thread reads the file in order and passes the batches on in order, four threads fill separate parts of one batch, and the learning rate follows the batch count (`crates/trainer/src/run.rs`, `reader.rs` and `model/inputs.rs` of the pinned bullet).
- The records show the full number of batches in every superbatch, an unchanged hash of the training file after each half, finite losses, and a loss curve of `h512_s8_a` within 0.3 percent of that of `h512_s8_b` in every superbatch.
- What cannot be shown is that a run on a quiet machine would give the same bytes. GPU runs are not repeatable to the bit in any case, and this is part of the seed noise. There is no sign of a validity problem, so nothing is trained again.

## 2. Files made for this task

`run_task4.py convert` makes them with the converters of stage B, twice, and compares the bytes. Their hashes are committed before the first gate search and the first native timing.

| File | Made from | Scale |
|---|---|---:|
| `h512_s8_a.nnue`, version 2 | `quantised.bin` `3ff00214...`, SCReLU, 8 outputs | 451, fitted in the offline part |
| `h512_s1_a.nnue`, version 2 | `quantised.bin` `ce4be9f7...`, SCReLU, 1 output | 452, fitted in the offline part |
| `s512_base-v2-ob8.nnue`, version 2 | `s512_base.nnue`, eight equal output layers | 448, unchanged |

## 3. How each gate is read

Each candidate is judged alone, against `s512_base` on the same engine. A failed gate takes out that candidate and not the other. The gates run once.

| Gate | Tool and input | Limit from the plan |
|---|---|---|
| Integer parity, vector and scalar | `parity_v2.py`, the 200 positions of stage B, 25 per bucket | 200 of 200 in both paths |
| Accumulators | `accumulator_depths.py`, 100 positions, depth 11 | 100 completed, no desync |
| Bench, depth 13 | each candidate twice, `s512_base`, and `s512_base` as version 2 | equal counts, and 4,931,216 for both files of `s512_base` |
| Cost of the format | native, 7 pairs at depth 13, `bench_gate.py`, `s512_base-v2-ob8` against `s512_base` | same nodes, median time ratio at most 1.03 |
| Cost of the head | (time per `networkScore` call of the candidate - that of `s512_base`) * E / T | at most 5 percent |
| Memory | `native-memory.ps1`, Hash 16, depth 13, 3 runs each, medians | at most 16 MiB above `s512_base`, peak working set and private |
| False mates, mates solved, short mates | `mate_budgets.py` at 1,000,000 nodes, Hash 64, `h512-mates.jsonl`, judged by `qual_gates.py` | as in the plan |
| Endgame results, KPK | `outcome_moves.py` at 50,000 nodes, `h512-endgame.jsonl`, judged by `qual_gates.py` | as in the plan |

- **E** is the number of `networkScore` calls in the depth 13 bench of `s512_base`. It is counted as in stage B, with the committed patch. Only the patched class is compiled and put in front of the qualified jar, so the engine is not built again. The run counts only if it searches 4,931,216 nodes.
- **T** is the median bench time of `s512_base` (version 1) in the same native session.
- **Time per call:** `NnueScoreBenchmark` on the positions of stage B, one process for each candidate beside `s512_base`.
- As in stage B, the mate gate reads the last score of each search.

**For information only:** the bench of both candidates in the same session (nodes, time, time per node, node ratios per position), a third benchmark process with `h512_s1_a` beside `h512_s8_a`, the solved mates by length and the endgame results by class. The time of a whole bench contains another search tree and is not a measure of inference.

## 4. Native session

One session under one exclusive reservation: paired bench of `s512_base`, `s512_base-v2-ob8`, `h512_s8_a` and `h512_s1_a`, then the three benchmark processes, then memory. The script is `native_session_h512.sh`.

- It starts only after the owner has confirmed the window and that other development sessions are closed.
- `quiet_host.py check` comes first, then the host gate of `run_with_monitor.py`, which also takes the samples. `quiet_host.py judge` reads them. Above 5 percent disturbed samples the session is invalid.
- The session that starts it does nothing else until it has ended.
- **A second session is allowed only when the first one is invalid or incomplete.** A failed gate or a value close to a limit is no reason for one.

If the cost of the head is above 5 percent, the numbers are reported and the owner decides (stopping condition 5).

## 5. Budget

Processor time counts against the 4 hours of the plan, of which 1.18 were used at this point. `reserve.py` keeps the ledger.
