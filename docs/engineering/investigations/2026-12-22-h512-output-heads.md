# Output heads at H=512: offline comparison, engine checks and first match

Date: 2026-12-22. Phase 25, Empyrean, under Synapse (#405), tracked in #575. Plan: `docs/superpowers/plans/2026-12-22-h512-output-heads.md`, revision 2, Tasks 1 to 3. Data: `2026-12-22-h512-output-heads-data/`. Frozen in commit `c9cb7ae6`, before the first training run. Sections 1 to 12 cover the offline part (Tasks 1 to 3), section 13 the engine checks (Task 4), section 14 the first match, which `h512_s8_a` won. The owner accepted the evidence on 2026-12-23: **`h512_s8_a` is the research incumbent**, and `s512_base` is the previous accepted reference.

## 1. Result

**The frozen rule nominates two networks: `h512_s8_a` (SCReLU, eight outputs) first and `h512_s1_a` (SCReLU, one output) second.** CReLU with eight outputs is out, because it fails the confirmation.

The evidence behind the nomination is uneven, and both parts belong to the result:

- **On the holdout the heads are clearly separated.** The error falls by 4.1 percent with both changes, 3.0 with SCReLU and 1.8 with eight outputs, and the two seeds agree within 0.4 points. The holdout has the distribution of the training data and has been used for earlier selections.
- **On fresh positions no head is shown to be better.** The two nominated heads pass because their networks of block A are better than `s512_base`. In block B all three heads are worse than their control on the puzzle set, the nominated ones by 1.2 and 1.3 percent. On both sets together the nominated heads average -0.7 percent, and a single run varies by 1.0.

Nothing here is a statement about playing strength. The offline part ran no engine check, native timing or game. The engine checks that followed are in section 13 and the match in section 14. `s512_base` stays the research incumbent.

## 2. What was run

Four heads (CReLU or SCReLU, one or eight material-count outputs) at H=512 in two blocks. A block is a seed with its data order. Everything else equals the training of `s512_base`, which is the control of block A. All seven new runs finished at the first attempt, in the registered order.

| Run | Head | Seed | Training time | `quantised.bin`, SHA-256 | Error on the holdout | Fitted scale |
|---|---|---:|---:|---|---:|---:|
| `s512_base`, existing | CReLU, 1 | 20261222 | 898.5 s | `11cd77397a35...` | 0.006738 | 448 |
| `h512_s8_a` | SCReLU, 8 | 20261222 | 1,094 s | `3ff002146fa7...` | 0.006451 | 451 |
| `h512_c8_a` | CReLU, 8 | 20261222 | 874 s | `099cac1c58c8...` | 0.006605 | 451 |
| `h512_s1_a` | SCReLU, 1 | 20261222 | 906 s | `ce4be9f71eee...` | 0.006531 | 452 |
| `h512_c1_b` | CReLU, 1 | 20261223 | 813 s | `f1267f6d30e5...` | 0.006715 | 448 |
| `h512_s8_b` | SCReLU, 8 | 20261223 | 1,001 s | `23e0e5f78ad3...` | 0.006453 | 454 |
| `h512_c8_b` | CReLU, 8 | 20261223 | 862 s | `96c44d80ac0a...` | 0.006606 | 453 |
| `h512_s1_b` | SCReLU, 1 | 20261223 | 902 s | `fc899830a419...` | 0.006520 | 451 |

The full hashes, seeds, data hashes and losses are in `results/runs/` and `results/final.json`. The evaluation compared every checkpoint with its record and with the trainer's own evaluations (largest difference 0.0002 cp).

**Decision after block A.** The best head was at -4.26 against the limit of -0.7, so block B was trained. The decision was committed (`b8f2961b`) before block B started.

## 3. Holdout

d is the error against the control of the same block, in percent. Negative is better, and the control is 0 by construction.

| Head | Block A | Block B | Mean |
|---|---:|---:|---:|
| CReLU, 8 outputs | -1.97 | -1.63 | -1.80 |
| SCReLU, 1 output | -3.08 | -2.91 | -2.99 |
| SCReLU, 8 outputs | -4.26 | -3.90 | -4.08 |

The run noise is 0.12 points (limit 0.35).

| Effect on the holdout, exploratory | Points | 95 percent interval, 3 degrees of freedom |
|---|---:|---|
| SCReLU, main effect | -2.64 | -2.90 to -2.37 |
| Eight outputs, main effect | -1.44 | -1.71 to -1.18 |
| Interaction | +0.71 | +0.18 to +1.25 |

The interaction is positive: together the two changes give less than their sum. All sizes are close to those of stage A at H=256, where the heads stood at -1.8, -2.7 and -4.1 against the control, with main effects of -2.5 and -1.6 and an interaction of +0.4. So on this set the wider layer has not made the new head superfluous. Eight outputs help mostly where few pieces are left. For the CReLU network they give -7.7 and -7.1 percent with 2 to 5 pieces, and between -1.3 and +0.4 with 22 or more. SCReLU helps at every piece count.

The formula of the intervals leaves out that the noise of d shrinks with the error itself, which makes them up to 4 percent too wide here.

## 4. Fresh positions

Each cell is d with its 95 percent interval from the positions (by opening for the set from games). This interval leaves out the seeds.

| Head | Set | Both blocks | Block A, against `s512_base` | Block B |
|---|---|---|---|---|
| CReLU, 8 | `h512-general` | +2.09 (+1.35 to +2.84) | +0.44 (-0.55 to +1.42) | +3.75 (+2.70 to +4.80) |
| | `h512-games` | -0.26 (-0.98 to +0.45) | -0.90 (-1.86 to +0.06) | +0.37 (-0.60 to +1.34) |
| SCReLU, 1 | `h512-general` | -1.25 (-1.96 to -0.54) | -3.79 (-4.71 to -2.87) | +1.30 (+0.29 to +2.30) |
| | `h512-games` | -0.21 (-0.94 to +0.53) | -1.07 (-2.02 to -0.12) | +0.65 (-0.37 to +1.68) |
| SCReLU, 8 | `h512-general` | -0.65 (-1.40 to +0.09) | -2.55 (-3.51 to -1.58) | +1.24 (+0.22 to +2.25) |
| | `h512-games` | -0.76 (-1.51 to -0.01) | -1.16 (-2.16 to -0.16) | -0.35 (-1.31 to +0.61) |

**The seeds matter more here than the heads.** The calculation of the noise check, applied to these sets after the result was known (`describe.py`, not part of the rule), gives a run noise of 1.53 points on the puzzle set and 0.52 on the set from games, against 0.12 on the holdout. The two CReLU networks with one output, which differ only in seed and data order, are 2.74 percent apart on the puzzle set. With this noise the interval of every head includes 0 on both sets. For `h512_s8` on both sets together it runs from -3.9 to +2.5.

Two consequences:
- `s512_base` is the weaker of the two controls on the puzzle set. Part of the advantage of the block A networks there comes from the control. For a match this advantage still counts, because `s512_base` is the opponent, but it is no evidence for the head.
- The plan blamed the poor general set of stage A on its size. That was only half right. 30,000 positions brought the sampling error down to about 0.5 percent as expected, but the seed noise on this kind of position is about as large as in stage A (1.5 against 1.4 points). More positions would not help. Only more seeds, or games, can say more.

On the positions of `h512-games` whose best move is quiet, the nominated heads are better than the control in both blocks (-2.3 and -4.0 percent for SCReLU with one output, -2.4 and -4.9 with eight). On the quiet positions of the puzzle set they are better in block A only. These are two of several possible views on the data, chosen among subsets and without an allowance for the seeds. They decide nothing.

## 5. Endgame classification

Percent of 9,100 tablebase positions put into the right class at 100 cp. No head is below its control in either block, so the limit of 2.5 points was never close.

| Head | Block A | Block B | Points against the control, A and B |
|---|---:|---:|---|
| CReLU, 1 | 75.88 | 76.56 | control |
| CReLU, 8 | 77.32 | 77.38 | +1.44, +0.82 |
| SCReLU, 1 | 76.97 | 78.24 | +1.09, +1.68 |
| SCReLU, 8 | 79.49 | 77.88 | +3.62, +1.32 |

| Class | c1 A | c8 A | s1 A | s8 A | c1 B | c8 B | s1 B | s8 B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KPK | 83.8 | 85.8 | 84.2 | 84.3 | 86.8 | 84.3 | 85.7 | 82.6 |
| KPPK | 96.3 | 96.2 | 96.0 | 96.3 | 95.5 | 96.9 | 96.0 | 96.2 |
| KPvKP | 74.0 | 74.6 | 77.5 | 76.2 | 73.5 | 76.5 | 75.2 | 77.7 |
| KRK | 97.1 | 97.1 | 96.9 | 97.1 | 97.1 | 97.1 | 97.1 | 97.1 |
| KRPKR | 60.8 | 65.5 | 62.5 | 65.5 | 63.7 | 64.5 | 62.3 | 65.5 |
| KRKP | 78.8 | 79.4 | 80.2 | 81.1 | 80.5 | 81.1 | 81.8 | 81.4 |
| KQK | 96.0 | 95.8 | 96.0 | 96.0 | 95.8 | 96.0 | 96.0 | 96.0 |
| KQKR | 81.5 | 81.5 | 81.7 | 81.2 | 81.2 | 81.4 | 81.5 | 81.5 |
| KBNK | 90.9 | 90.9 | 89.5 | 91.1 | 90.5 | 90.3 | 90.6 | 91.1 |
| KBBK | 51.8 | 45.5 | 45.4 | 65.2 | 49.8 | 44.5 | 66.0 | 44.9 |
| KRKB | 64.3 | 64.3 | 66.2 | 71.1 | 65.2 | 67.5 | 66.0 | 68.2 |
| KRKN | 50.6 | 62.0 | 60.3 | 55.8 | 58.6 | 56.3 | 58.6 | 59.5 |
| KPPKP | 79.1 | 78.5 | 80.8 | 80.5 | 78.2 | 79.7 | 80.5 | 80.8 |
| KBPKB | 57.2 | 65.2 | 60.5 | 71.5 | 55.4 | 67.4 | 58.0 | 67.8 |

Only one class is worse than the control in both blocks for any head: KBBK with CReLU and eight outputs (-6.3 and -5.4). KBBK moves by up to 21 points between seeds of the same head. Without it `h512_s8_a` leads `s512_base` by 2.9 points instead of 3.6. In the engine, Classical scores KPK and the endings without pawns against a bare king (`NnueEvaluator.classicalOwns`), so KPK, KRK, KQK, KBNK and KBBK say little about play. On the other nine classes the points against the control, A and B, are +2.7 and +2.2 for CReLU with eight outputs, +2.5 and +0.9 for SCReLU with one, and +4.1 and +3.0 for SCReLU with eight. `h512_s1_a` is 6.5 points below `s512_base` in KBBK and at most 1.4 below it in any other class. `h512_s8_a` is at most 0.3 below it in any class.

## 6. The rule, applied

| Condition | CReLU, 8 | SCReLU, 1 | SCReLU, 8 |
|---|---|---|---|
| Noise check: 0.12 of 0.35 | pass | pass | pass |
| Holdout: mean at most -1.0, both blocks below 0 | pass | pass | pass |
| Confirmation, both blocks: mean of the sets below 0, no set worse beyond its interval | **fail** (+0.91, and `h512-general` from +1.35) | pass (-0.73) | pass (-0.71) |
| Confirmation, network of block A | pass (-0.23) | pass (-2.43) | pass (-1.85) |
| Endgame, both blocks and block A: at most 2.5 points below | pass | pass | pass |
| Integer range, largest share of 32 bits | pass (0.001) | pass (0.37) | pass (0.31) |
| Nominated | no | second | first |

The two passing heads are 1.1 points apart on the holdout, more than the 0.3 that count as equal, so the lower one comes first. The networks are those of block A, as fixed before the training.

**Range of the scores.** Version 2 of the format limits scores to 30,000 cp. The largest score on the holdout is 4,451 cp for any of the eight networks. A bound from the weights alone, with every neuron at its maximum and without the output bias, is far higher (up to 173,000 cp), as it is for `s512_base` (116,000).

## 7. Limits

- Two seeds. The intervals of section 3 have 3 degrees of freedom, and block B exists because block A looked good. They are exploratory.
- The holdout is exposed, and the two confirmation sets and the static endgame set are exposed now. The two sets for engine gates have not been used.
- The result is about this width, data and schedule. The schedule was tuned with CReLU and one output.
- A lower holdout error has not always meant stronger play here (#469, and the match of #563).
- The set from games has 30,000 different games from 14,300 openings.

## 8. Deviations and events

1. Another development session ran tests on the machine during part of block A. It does not use the host lock. It took processor time only, not the GPU. `h512_s8_a` trained for 1,094 s, against 1,001 s for the same head in block B. The result of a training run does not depend on its speed. No such work was seen at the start or at the end of block B, and the time between was not watched.
2. `h512-mates` has 288 mates each in 2, 3 and 4 and 136 in 5, because bucket 18 has no more. This was fixed before the freeze. The set has not been used.
3. The labels took 0.99 processor hours instead of the 0.7 of the trial.
4. `describe.py` was written after the result was known. It adds the seed noise on the confirmation sets and changes no decision.

5. The plan gives the endgame noise of H=256 as 1.1 points, the spread between two seeds of a head. The calculation of the noise check gives 1.2. With that value an equally good head fails the limit by chance in 1.8 percent of cases for both blocks and in 7.0 percent for one network, instead of 1.2 and 5.6. The limit stays as registered, and no head came near it.
6. The cutter of the small sets stopped once before the freeze, on the missing mates in 5, and ran again after the change of point 2.

Sections 2 to 10 of the plan, the protocol, the sets and the tools have not changed since `c9cb7ae6`. No training run was repeated.

## 9. Costs

| | Used | Limit |
|---|---:|---:|
| GPU, wall time of all reservations with loading and hashing | 1.89 hours | 2.5 |
| Processor time of labels, sets, tests, simulation and evaluation | 1.17 hours | 4 |
| Processor time of the trainer's loader, reported apart | 1.96 hours | |
| Disk in WSL, and on the backup drive | 0.2 GB, 0.06 GB | 5 GB, 1 GB |

`results/ledger.jsonl` lists every reservation.

## 10. What is kept

Checkpoints, logs and the two large sets are in `../vex-nnue-work/h512-heads/`. The final checkpoints, records, logs and sets have a second copy on another drive, compared by checksum. `results/not-committed.SHA256SUMS` has the hashes of what is not in the repository. No network has been published or named.

## 11. Independent review

One read-only review of commit `3fd0fbce` by Gemini Helium at high effort, in a new session with the primary files. It found nothing blocking and nothing material. By its own calculation it reproduced all holdout figures, the noise, the effects with their intervals, the rule for each head, the comparison with stage A, the budgets, the order of commits and runs, and the uniqueness of the three committed sets. It confirmed that no frozen file changed.

Its seven minor findings were about wording and precision. All are resolved in this record: H=256 values of the wrong kind beside the main effects, the wording for positions with many pieces, the missing word about the bias, the width of the intervals, the note on the quiet positions, the repeated start of the set cutter, and the endgame noise of the plan (point 5 above). The review could not check the two large sets, the training files, the checkpoints and the intervals on the fresh sets from the raw positions, because these are not in the repository. For them the checks of `protocol.md` stand alone.

## 12. Recommended next decision

**Authorize Task 4 for the two nominated networks, and nothing after it.** Offline measurement has reached its limit here: the holdout is clear but exposed, and the fresh sets are dominated by seed noise. Only games can show whether the head is worth anything in play at this width. Task 4 comes before that and is cheap. It checks integer parity, the accumulators, memory, false mates, solved mates and kept endgame results with the engine jar that is already qualified, and it measures the unknown that could make a match pointless: what the SCReLU head costs per node at H=512 (limit 5 percent).

A match is a separate decision after that. Its outcome is open. The offline gain on the holdout is as large as it was at H=256. The network with both changes was rejected there against `s512_base`, but it had half the width, so that rejection does not settle this case.

The requirements for a default evaluator are unchanged and none of them is touched by this result.

The owner authorized Task 4 on 2026-12-23. Section 13 has the result.

## 13. Engine checks (Task 4): both networks pass every gate

The points that the plan leaves open, and the checks made before the start, are in `2026-12-22-h512-output-heads-data/task4/protocol-task4.md`, committed in `19b4e890` before the first candidate search. The results are in `results/task4/`. The engine is the qualified jar of stage B (`4d7e7a8d...`), and `s512_base` on the same jar is the reference for every gate.

| Gate | Limit | `h512_s8_a` | `h512_s1_a` | `s512_base` |
|---|---|---|---|---|
| Integer parity, vector and scalar | 200 of 200 | 200 in both, pass | 200 in both, pass | not part of the gate |
| Accumulators, depth 11 | 100, no desync | 100, none, pass | 100, none, pass | not part of the gate |
| Bench, nodes at depth 13 | equal twice | 4,664,323 twice, pass | 4,033,606 twice, pass | 4,931,216 as version 1 and 2 |
| Cost of the format, equal tree | ratio at most 1.03 | 1.002, pass | the same measurement, pass | the reference |
| Cost of the head | at most 5 percent | 0.82 percent, pass | 0.79 percent, pass | the reference |
| Memory above `s512_base`, peak working set and private | at most 16 MiB each | -5.5 and +6.0 MiB, pass | +3.4 and +4.9 MiB, pass | 264.6 and 656.6 MiB |
| False mates | none | 0, pass | 0, pass | 0 |
| Mates solved, of 1,000 | not 10 fewer with p < 0.05 | 994 (2 lost, 0 gained), pass | 994 (2 lost, 0 gained), pass | 996 |
| Mates in 2 and 3, of 576 | none lost | all solved, pass | all solved, pass | all solved |
| Endgame results kept, of 6,315 | not 15 fewer with p < 0.05 | 6,301 (6 lost, 10 gained), pass | 6,296 (11 lost, 10 gained), pass | 6,297 |
| KPK, of 435 | none lost | none lost, pass | none lost, pass | none lost |

**Both networks stay eligible for a match, in the frozen order: `h512_s8_a` first, `h512_s1_a` second.** Passing disqualifies nothing and is no evidence of strength. `s512_base` stays the research incumbent.

### Cost per evaluation

`NnueScoreBenchmark` measures one `networkScore` call with prepared accumulators, 20 rounds of 1,000,000 calls, median. Every row is one process that runs both networks in turn.

| Pair | Second network | First network | Difference | Share of the bench time of `s512_base` |
|---|---:|---:|---:|---:|
| `h512_s8_a` against `s512_base` | 60.17 ns | 55.79 ns | +4.38 ns | 0.82 percent |
| `h512_s1_a` against `s512_base` | 59.22 ns | 54.99 ns | +4.22 ns | 0.79 percent |
| `h512_s8_a` against `h512_s1_a` (information) | 63.49 ns | 59.70 ns | +3.78 ns | 0.71 percent |

In each row the second network is the one named first in the pair. The share is the difference times the 23,017,560 calls in the bench of `s512_base`, divided by its median time of 12,262 ms in the same session. Even the slowest round of a candidate against the fastest round of `s512_base` gives 1.4 percent.

**Eight outputs against one.** The extra cost is small and not well determined. The two rows against `s512_base` put the networks 0.2 ns apart, and the direct comparison 3.8 ns. The same network differs by up to 3.3 ns between processes (`h512_s8_a` 60.2 and 63.5), so one process per pair cannot settle a difference of this size. Inside the direct comparison the 20 rounds give 2.8 to 5.5 ns, 0.5 to 1.0 percent of the bench time. The data therefore allow anything from nothing to about 1 percent. Neither end matters for a match, where 1 percent is less than 1 Elo at the usual 60 per doubling. The activation is the larger part of the cost in the comparison against `s512_base`, and it is also below 1 percent.

### Cost per node and size of the tree

| Bench at depth 13, medians of 7 | `s512_base` | version 2, eight equal outputs | `h512_s8_a` | `h512_s1_a` |
|---|---:|---:|---:|---:|
| Nodes | 4,931,216 | 4,931,216 | 4,664,323 | 4,033,606 |
| Time | 12,262 ms | 12,257 ms | 11,268 ms | 9,518 ms |
| Time per node on its own tree | 2.487 us | 2.486 us | 2.416 us | 2.360 us |
| Time per node on the tree of `s512_base`, projected from the head cost | 2.487 us | | 2.507 us | 2.506 us |

- **Only the first two columns share a tree.** They show that the version 2 path costs nothing measurable: the ratios of the seven pairs run from 0.988 to 1.025 with a median of 1.002.
- **The candidates are not faster per evaluation.** The head itself costs slightly more, as the projected row shows. Why their time per node is lower on their own trees was not isolated. Fewer evaluations are not the reason: the bench records 2.70 (`h512_s8_a`) and 2.76 (`h512_s1_a`) evaluations per node against 2.50. The share of time spent on accumulator updates is lower (16.0 and 14.3 percent against 17.0), which fits other positions in the tree but proves nothing.
- **The shorter benches come mostly from smaller trees.** `h512_s8_a` needs 0.92 times the time with 0.95 times the nodes, `h512_s1_a` 0.78 with 0.82. Over the 31 positions the node ratio runs from 0.15 to 3.80 and from 0.15 to 1.84, with medians of 1.05 and 0.96. A few positions decide the totals, so this says nothing about strength or about time to depth in games.

### Memory

Three runs for each network at Hash 16 after a depth 13 search. The medians differ by less than the runs of one network do: `s512_base` alone spans 11.9 MiB of peak working set and 11.9 MiB of private memory. No difference between the networks is shown. The open memory question of a default evaluator, which compares with Classical, is not touched by this gate.

### What the searches show

No gate finds a regression. Every missed mate is a mate in 5: 6 of 136 for each candidate and 4 of 136 for `s512_base`. No class of endgames is more than one position worse than with `s512_base`. KRKN holds 10 of the 18 results that `s512_base` loses, and there the candidates lose 6 and 8. These counts are too small to rank the networks. The better endgame classification of the offline part does not appear as a clear gain in kept results, because `s512_base` already keeps 99.7 percent.

The set of mates complies with the frozen text, which names 288 mates each in 2, 3 and 4 and all 136 usable ones in 5. A loss that shows only at this length is harder to see than in #562 and stage B, which had 250 of them.

### Conditions and deviations

- **Native session:** one, on 2026-12-23 from 04:55:55 to 05:03:51 UTC under one exclusive reservation, after the owner had confirmed that the other sessions were closed. Before it, no other process used more than a second of processor time in 60 seconds, the mean host CPU was 3.8 percent and at least 10,453 MiB were free. 0 of 12 monitor samples were disturbed, against a limit of 5 percent. The measured busy time of the WSL machine was 0.02 threads.
- **No second session.** The plan sets one as planned and two as the most. `protocol-task4.md` allowed the second only if the first was invalid or incomplete, and it was neither.
- **Searches in WSL:** processes of other development sessions were seen on the machine right after them. All these searches have a fixed depth or number of nodes, one thread and a table that is cleared for each position, so load changes their duration and not their result.
- **No gate, limit, set or candidate was changed, and every gate ran once.** Task 4 used 0.31 processor hours and one of two native sessions. The total is 1.49 of 4 processor hours.

### Independent review of Task 4

One read-only review of commit `919324a3` by Gemini Helium at high effort, in a new session with the primary files. It found nothing blocking. From the raw rows it reproduced every gate, the McNemar values, the head shares, the memory medians, the quiet-host count and the processor hours. It confirmed that no frozen file changed after `c9cb7ae6` and no method after `19b4e890`, and that the match configuration equals section 6 of the plan.

| Finding | What was done |
|---|---|
| Material: `watch_match.sh` noted a stop before it had succeeded, so a failed stop would not have been tried again, and it searched for a fixed folder name | the stop is noted only after it succeeded and is tried again otherwise, and the path comes from the argument. Tested with a stand-in process |
| Minor: a start refused for a wrong file used up the match | only an existing log or PGN counts as played. Tested |
| Minor: the upper end of the cost of eight outputs ignored the spread of the rounds | corrected above, from 0.7 to about 1 percent |
| Minor: the reasons given for the lower time per node were plausible and not shown, and one of them was wrong in direction | corrected above |
| Minor: the rule for a second session was attributed to the plan | corrected above |
| Minor: a median differs in the last digit between two ways of rounding | no change, 0.0001 ns |

**Limits of the review.** The same model reviewed the offline part of this experiment and took part in earlier Empyrean work, so it is independent of this session but not new to the research line. It could not inspect files outside the repository: the jar, the network files, `arguments.json` with local paths, the raw bench output and the large sets. It did not repeat the Stockfish checks of the unsolved mates. Their identities rest on the checksums of `protocol-task4.md` and `networks.SHA256SUMS`.

### The prepared match

`task4/match-1/` holds the launch note, the scripts and the redacted manifest of the first match, `h512_s8_a` against `s512_base` with alpha = beta = 0.025 and opening seed 2026122303. Nothing had been played at this point. Section 14 has the match.

## 14. The first match: `h512_s8_a` against `s512_base`

The owner approved the match on 2026-12-23. It ran with the committed scripts and manifest of `task4/match-1/` at `35c15875`, under one exclusive reservation from 05:28:35 to 06:49:35 UTC. The monitored command ran from 05:30:06 to 06:49:34 (79 min 28 s). It ended by itself at the upper SPRT bound.

| Item | Result |
|---|---|
| Verdict | **Accepted.** Recorded LLR +3.703 (bound +3.664), LLR after the adjudication check +3.716 (needed: +2.944) |
| Score of `h512_s8_a` | 637 wins, 532 losses, 782 draws in 1,951 finished games, 0.5269 |
| With White and with Black | 335-262-378 and 302-270-404 (wins, losses, draws) |
| Draw rate | 0.4008 |
| Complete opening pairs | 975, with 71, 196, 367, 240 and 101 pairs at 0, 0.5, 1, 1.5 and 2 points |
| Pair variance ratio | 0.9576 |
| Elo, descriptive | +18.7, interval from the pairs +6.9 to +30.3 |
| Prediction of the launch note | -10 to +30, middle +10. The result lies inside |

### Validity

| Check | Result |
|---|---|
| Identities before and after | the jar, both networks, the opening book and `arguments.json` have the SHA-256 of the launch note |
| `match_validation.py` | `COMPLETE_BOUNDARY`, 1,951 finished games, 975 complete pairs, 5 games in flight at the boundary, 1 finished game whose partner was one of those |
| Crashes, disconnects, stalls, illegal moves, losses on time | none |
| Opening pairs | every opening of a complete pair was played once with each colour, and no opening was played more than twice |
| Evaluator identity, `evaluator_check.py` over the whole PGN | pass, 978 searches for each side against the 360 required. `h512_s8_a` reproduced 958 of its 978 scores (98.0 percent), and the other network 29 (3.0 percent). `s512_base` reproduced 960 of 978 (98.2 percent), and the other network 32 (3.3 percent). One of the 978 was unverifiable and counts against it |
| Adjudicated games, `adjudication_check.py` | all 1,265 judged: 1,260 confirmed, 4 wrong, 1 uncertain. Two wrong wins of each side become draws |
| Quiet host | 0 of 149 samples disturbed, limit 5 percent. Measured busy time of the WSL machine 0.02 threads on average |
| Host | before the start: no other process above one second of processor time in 60 s, mean CPU 3.3 percent, 8,446 MiB free (gate 8,192). During the match: mean CPU 44.0 percent, highest sample 69.7 (limit 70), free memory at least 3,233 MiB, nothing swapped out in WSL |

**Two scripts recompute the result without the match tools.** `recompute_match.py` gets the same totals from the PGN and from the log, which agree game by game, and the first crossing of the bound at the 1,951st finished game, the last one (number 1,952 in the PGN, because number 1,951 was still in flight). The LLR was +3.657 one game earlier. `replay_games.py` replays all 1,956 games in the PGN: no illegal move, every opening in the book, and the end of every finished game explained by the rules of chess or by the registered resign and draw rules.

**The adjudications do not carry the verdict.** The corrections in both directions cancel almost completely. If only the two wrong wins of `h512_s8_a` were corrected, the LLR would be +3.613, still above +2.944. The uncertain game is a win of `s512_base`. The time of the stop is another matter: with one wrong win of `h512_s8_a` counted as a draw, the recorded LLR would have been +3.658 and the match would have gone on. The registered rule accounts for this with its second bound for the corrected LLR and not by playing on.

`results/match-1/` has the outputs. The PGN and the log are not committed. Their SHA-256 values are in `not-committed.SHA256SUMS`, and a second copy with verified checksums is on another drive.

### Deviations and disclosures

1. No registered rule was broken, and no value of the manifest was changed. The match was not restarted or extended.
2. Free memory was 254 MiB above the gate at the start and fell to 3,233 MiB. The gate is a condition for the start and was met. No sign of an effect was found: no loss on time, no stall, nothing swapped out in WSL. Paging on the Windows side was not measured.
3. The host was not otherwise unused. A browser and the usual background programs of Windows were open. The quiet-host rule does not see a Windows program that keeps only a few threads busy (section 6 of the plan).
4. `reserve.py` measures durations with the monotonic clock of WSL, which ran 1.3 percent faster than UTC during the match and about 3 percent faster in earlier entries. The times in this section are UTC. Hours counted against a budget are too high by this amount and not too low.

### What the result means

**Established:** at 5+0.05, one thread and Hash 16, the registered test accepts that this network is stronger than `s512_base`. Both have 512 neurons, the same training data, the same seed and data order, the same schedule and the same engine jar. They differ in the output head, which is SCReLU with eight material buckets instead of CReLU with one output. The time per evaluation differs by less than 1 percent of the bench time, so speed does not explain the result.

**Not established:**

- **The size of the gain.** The match stopped because the LLR had reached the upper bound, which pushes the estimate away from zero. The interval has no exact coverage after such a stop. The acceptance is not a proof of 10 Elo.
- **That the head is better with other seeds.** One network was played. On the fresh puzzle positions the same head with the second seed was worse than its control (section 4).
- **Which part of the head matters.** Activation and buckets changed together. `h512_s1_a` has only the new activation and was not played.
- **Longer time controls, more threads, and strength against Empyrean I, Classical or other engines.** The estimates of #562 (`s512_base` against Empyrean I) and of this match must not be added up. Each comes from a match that stopped at a bound, which pushes it away from zero, and a gain in self-play need not carry over to a third opponent. Shown are two separate results at 5+0.05 and one thread: `s512_base` is stronger than Empyrean I, and `h512_s8_a` is stronger than `s512_base`.

**For the method:** play agreed with the holdout here, at equal width and almost equal speed. In #563 the network with the lower holdout error had the better score as well, but there the width differed. Two matches are not a rule, and the fresh sets gave no clear signal.

### Recommendation

1. **`h512_s8_a` as the research incumbent.** The owner accepted this on 2026-12-23. `s512_base` is kept as the previous accepted reference.
2. **Do not play the second match.** The plan ends the question with an acceptance. `h512_s1_a` stays qualified and unplayed. It was not rejected. A match of `h512_s1_a` would answer another one, what the buckets add, and would need a plan of its own.
3. **After an acceptance, decide about #572.** With this result a network that needs version 2 of the format exists for the first time. The merge is a separate decision and changes no default.

The requirements for a default evaluator stay open and unchanged: longer time controls and several threads, direct matches with Classical and other engines, the tactical gate of #533, the memory rule, and a release build with recorded recipe, identity and licence.

### Independent review of the match

One read-only review of commit `5afc1be1` by Gemini Helium at high effort, in a new session, with the raw PGN, log and manifest. It found nothing blocking and nothing material. With code of its own it reproduced the totals, the colours, the pairs, the variance ratio, the Elo interval, the LLR after every finished game with the crossing at the last one, the corrected LLR and its sensitivity, and the count of the host samples. It confirmed that the raw manifest equals section 6 of the plan and that nothing that could influence the result changed after `35c15875`.

Its three minor findings are resolved above: the unverifiable search belongs in the denominator, the number of the last finished game in the PGN is named, and the clock difference is disclosed. The sentence about the time of the stop also comes from the review.

**Limits of the review.** The same model reviewed the offline part and the engine checks of this experiment and took part in earlier Empyrean work. It did not repeat the Stockfish and tablebase judgements or the evaluator searches, and it could not inspect the jar, the network files, the opening book, the process list and the backup.
