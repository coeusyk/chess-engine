# Output heads at H=512: activation, material buckets and their interaction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to carry out this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** revision 2, 2026-12-22. Approved in principle by the owner on 2026-12-22 with four corrections, which this revision contains (section 14). That approval covers Tasks 1 to 3, which are done. The owner authorized Task 4 on 2026-12-23, without a match. Task 4 is done: both networks pass every gate. The owner approved the first match on 2026-12-23, and `h512_s8_a` was accepted against `s512_base`. The owner accepted the evidence on the same day: `h512_s8_a` is the research incumbent, and this plan is complete (section 13). Phase 25, under Synapse (#405), tracked in #575. It follows #563, whose challenger was rejected.

**Goal:** Find out whether SCReLU, eight material-count output buckets, or both make a 512-wide network stronger than `s512_base`, with the width held constant.

**Approach:** Train the missing cells of a 2 x 2 factorial in two blocks, and stop after the first block when no head helps. Select offline, qualify at most two networks in the engine, and let a match at equal clock time decide about strength.

**Uses, without changes to them:** the trainer and `run_r3.py` of stage A, the version 2 tools and gate scripts of stage B, the engine of #572 as already built and qualified, and the match tools on develop.

## 1. What is known, and what is not

| Evidence | Result | Source |
|---|---|---|
| Width, offline | H=512 lowers the holdout error by 6.9 percent against H=256, one seed | direction study |
| Heads at H=256, offline, two seeds each | SCReLU -2.7, buckets -1.8, both -4.1 percent. The two effects overlap by 0.4 points | #563, stage A |
| Width, in play | `s512_base` beat Empyrean I, +104 Elo (70 to 140, descriptive) | #562 |
| Head and width together, in play | the H=256 network with both changes was rejected against `s512_base`, -24 Elo (-43 to -4, descriptive) | #563, stage B |

The rejection compared a narrow network with the new head to a wide one with the old head. It says nothing about the head at equal width, which has never been trained or measured.

**Hypotheses.** At H=512, with data, schedule and everything else fixed:
1. SCReLU lowers the holdout error by at least 1 percent against CReLU.
2. Eight buckets lower it by at least 1 percent against one output.
3. Both together lower it more than either alone.
4. The selected network is stronger than `s512_base` at equal clock time. Only a match can show this.

The competing explanation is that the wider layer already supplies what the head added at H=256, so that nothing is left to gain.

**Offline error is a filter and not a measure of strength.** Four facts shape this plan:
- A lower offline error has already approved a change that gained nothing in games (#469, Classical evaluation).
- In the two matches between Empyrean networks, the one with the lower holdout error scored better, by 8 and 15 Elo per point of error. Both matches contain `s512_base`, so this is one weak pattern and not a conversion rate. It is used only to choose the 1.0-point limit, which is near the 10 Elo that the match is built to detect.
- The general set of stage A could not do its job. With 3,000 positions its sampling error is about 1.5 percent of the error it measures. `s512_base` itself scores 0.4 percent worse on it than the H=256 reference, so the second gate of stage A would have thrown out the network that later won by a wide margin. That gate is also the only reason why CReLU with eight buckets failed in stage A.
- The endgame classification of stage A varies by about 1.1 points between seeds (0.5 to 2.9 between two seeds of a cell). Its limit of 0.5 points would reject one of three equally good heads by chance.

## 2. Design

| | Block A: seed 20261222, `successor/slice2/base/train.bf` | Block B: seed 20261223, `successor/slice2/c1b/train.bf` |
|---|---|---|
| CReLU, 1 output | **`s512_base`, exists** | `h512_c1_b` |
| CReLU, 8 outputs | `h512_c8_a` | `h512_c8_b` |
| SCReLU, 1 output | `h512_s1_a` | `h512_s1_b` |
| SCReLU, 8 outputs | `h512_s8_a` | `h512_s8_b` |

**Run order,** fixed: `h512_s8_a`, `h512_c8_a`, `h512_s1_a`, then the decision, then `h512_c1_b`, `h512_s8_b`, `h512_c8_b`, `h512_s1_b`.

**Unit and response.** The unit is one training run. Positions are not replicates of a head: a million positions measure one network very precisely and say nothing about the next seed. Every comparison is made within a block, as d = 100 * (error / error of the block's CReLU, 1-output network - 1). Negative is better.

**The shared control.** Dividing by the control makes its own d exactly 0 in both blocks, but its noise does not vanish: it enters the three other values of its block. With run noise e, d(head, block) = effect(head) + e(head, block) - e(control, block). Three things follow, and the evaluation uses them:
- The three d of a block are correlated (0.5 at equal noise), and one of them has a standard deviation of 1.41 times that of a run. They are never treated as three independent comparisons.
- The noise of the control is one constant per block. Taking out the blocks takes it out as well, in the zero row too, so the residuals of the 4 x 2 table of d are those of the run noise alone. They have 3 degrees of freedom (8 values, less 4 heads and 1 block difference).
- Every contrast gets its standard error from the weights of all eight runs, the control included: 0.71 times the run noise for a main effect, 1.00 for one head against the control, 1.41 for the interaction.

**Why all four cells.** Three cells cannot separate the interaction from the two single effects. The fourth costs 15 minutes of GPU time per block.

**Why two blocks, and why the second is conditional.** At H=256 the standard deviation of a run was 0.15 points, so one block shows whether a head looks promising, and the second is needed before its size means anything. If no head looks promising, four runs are saved. That is a decision about cost and no proof that the heads are useless: a head that is truly worth 1.0 point misses the limit of block A in 8 percent of cases at that noise and in 24 percent at twice the noise. A third block is not proposed: it would sharpen the interaction, on which no decision here depends.

**`s512_base` is a valid control for block A.** Checked on 2026-12-22:
- Seed, training file (`c4f3daf0...`), 40 superbatches of 6,104 batches of 16,384, optimizer, learning rate, loss and target mapping equal those planned here.
- The trainer source for one output, `Cargo.lock` and `run_r3.py` are identical in the direction study and in stage A. The builds differ only in the function for eight outputs.
- It was trained in two halves with a resume at superbatch 20. The checkpoint restores weights, momentum and velocity, and the loader skips to the batch where the first half ended. The loss shows no jump there. The new runs are split in the same way, so this is not a difference.

It is not enough alone. No second seed exists at H=512, so the seed noise there is unknown. `h512_c1_b` is the one additional control that is needed.

**Confounders that remain:**

| Confounder | Treatment |
|---|---|
| Seed and data order change together between blocks | they form the block. Their separate effects are not estimated |
| GPU runs are not bit-repeatable | part of the seed noise |
| Eight outputs also add 7,175 weights, 1.8 percent | belongs to the change, not separable |
| The schedule was tuned with CReLU and one output | kept. A head that needs another schedule is not detected |
| The output scale is fitted per network and shifts search margins | same procedure for all, value reported |
| `s512_base` was chosen because it won a match, so part of its strength may be luck | makes acceptance harder, not easier. Stated with the result |
| Version 2 networks are limited to 30,000 cp, `s512_base` as version 1 is not | the reachable range of every network is reported |

## 3. Data for validation

| Set | Role | Exposed before |
|---|---|---|
| `full/holdout.bf`, 1,000,000 positions | development: primary measure for the block limit and the ranking | yes, in several selections. Never called independent |
| `h512-general`, 30,000 positions from puzzle games in bucket 19, one per game, Stockfish 18 at 50,000 nodes | confirmation | no |
| `h512-games`, 30,000 positions, one per game, from the seven finished Classical matches listed in `archived_matches.txt` of #562, same labels | confirmation, on positions from Vex's own play that no network has steered | no |
| `h512-endgame-static`, 9,100 positions, 14 classes, seed 2026122301 | confirmation | no |
| `h512-mates`, 1,000 mates in 2 to 5 from bucket 18 (288 each in 2, 3 and 4, and all 136 usable ones in 5), and `h512-endgame`, 9,100 positions, seed 2026122302 | engine gates of Task 4 | no |

**Availability, checked before the freeze.** The seven matches hold 35,634 finished games. Eight are exact repeats, which leaves 35,626, and 35,624 of them give an eligible position after all exclusions. In the trial, 2 of 500 labels were a mate or beyond the limit. So 30,000 positions with one per game are available and nothing was substituted. Bucket 19 gives 38,835 candidates, with 10 of 500 labels of that kind.

**The games are distinct but not independent.** They start from only 14,586 openings: the two games of a pair share one, and some openings were played in more than one match. One position per game therefore still puts about two positions on each opening. Every row names its opening, and every interval on this set adds up the positions of an opening before it is computed, so that the opening and not the game is the unit.

**Eligible** is a position that is legal, not the end of the game, and labelled with neither a mate nor a score beyond 10,000 cp, as in stage A. In a match it follows at least one move of the engines. The plies of a game are tried in random order until one is free of duplicates. Positions in check and with a tactical best move are kept, as in stage A, and the result on the quiet ones alone is reported beside the full one.

**Exclusions.** No new position has the canonical key (colours and files mirrored) of a position in the training list, the holdout, the two mixed training files of the successor research, the earlier sets and their neighbours, or the sets of the direction study, #562, stage A and stage B, and no key occurs twice in the new sets. Both training files are covered by the training list: `base/train.bf` is the first training file without 127 records, and `c1b/train.bf` is a permutation of it. This is checked on 200,000 random records of each file and on the whole holdout, with keys computed anew from the records.

All sets are hashed and committed (the two large ones as manifest, hash and script) before the first training run. The confirmation sets are evaluated once, after all networks of both blocks exist, and the evaluation script refuses a second time. After that they are exposed as well. The earlier sets of stages A and B, of #562 and of the study decide nothing here. Scaled from stage A, 30,000 positions give a sampling error of about 0.5 percent per set and 0.35 percent for the two together. For the set from games this is an assumption, and the measured value is reported.

Buckets 18 and 19 are the last unused ones of 20. A later experiment needs another source or another split.

## 4. Offline selection rule

**After block A.** Block B is trained only when at least one new network has d of -0.7 or lower on the holdout. The standard deviation of d within one block is about 0.2 points at the noise of H=256, so the limit lies 1.4 of them short of 1.0. Section 2 says how often a useful head is lost here.

**Noise check after block B.** The run noise is the root of the residual sum of squares of the 4 x 2 table of d, after removing heads and blocks, divided by 3. It must be at most 0.35 points. Above that the 1.0-point limit cannot be resolved, and nothing is selected. With 3 degrees of freedom this is a coarse check: at a true noise of 0.5 it would still pass in about 3 of 10 cases.

**A head passes** when all of these hold. Two blocks speak for the head, and block A speaks for the network that would play, which has to stand on its own:

| | Both blocks | The network of block A against `s512_base` |
|---|---|---|
| 1. Holdout | the mean d is -1.0 or lower | d is negative, and so is that of block B |
| 2. Confirmation, `h512-general` and `h512-games` with equal weight | the mean d is below 0, and on neither set does the 95 percent interval lie entirely above 0 | the same two conditions |
| 3. Endgame, classification on `h512-endgame-static` | at most 2.5 points below the control | at most 2.5 points below `s512_base` |
| 4. Integer range | the largest sum of any half of any bucket fits into 32 bits: 65,025 * sum(\|w\|) for SCReLU, 255 * sum(\|w\|) for CReLU. For scale: H=256 used at most 23 percent | the same |

The intervals of row 2 come from the positions. They say nothing about seeds. At the seed noise of H=256 (1.1 points per network) an equally good head fails the endgame limit by chance in 1.2 percent of cases for both blocks and in 5.6 percent for the single network. The second figure is the price of looking at the network that plays.

**Nomination.** The first candidate is the passing head with the lowest mean d. Heads within 0.3 points of it count as equal, and then the cheaper one is taken: CReLU with 8, SCReLU with 1, SCReLU with 8. The second candidate is the next passing head by the same rule. There are never more than two. When the network of block A fails a condition, its head is out. The network of block B never takes its place.

**Changes against stage A, approved with this plan:** the general set is ten times larger and is joined by a set from games, the endgame limit accounts for the seed noise, and the combination no longer has to beat the single changes by 1.0 point. That margin was the price of engine work which #572 has since done.

**The network that plays is the one of block A,** fixed now. It shares seed and data order with `s512_base`. Stage A named the better of two seeds, which gives a candidate a choice that the control never had.

**Simulated behavior** of the holdout part of the rule (`rule_sim.py`, 40,000 repetitions, output in `rule_sim.txt`). The errors of all eight runs are drawn, those of the control included, and the rule code of the evaluation decides. Effects are in the order buckets, SCReLU, both. The confirmation sets, the endgame limit and the integer range are left out, because their agreement with the holdout is not known.

| True effect | Run noise | Block B is trained | Noise check stops | A head is nominated | First choice: buckets, SCReLU, both |
|---|---:|---:|---:|---:|---|
| none (0, 0, 0) | 0.15 / 0.30 | 0.1 / 11 percent | 0 / 5 | 0 / 0.1 | |
| as at H=256 (-1.8, -2.7, -4.1) | 0.15 / 0.30 | 100 / 100 | 0.1 / 23 | 99.9 / 77 | both in 99.9 / 77 |
| half of that | 0.15 / 0.30 | 100 / 100 | 0.1 / 24 | 99.9 / 76 | both in 99.6 / 69 |
| only SCReLU helps (0, -2, -2) | 0.15 / 0.30 | 100 / 100 | 0.1 / 25 | 99.9 / 75 | SCReLU in 98 / 64 |
| one head worth exactly 1.0 (0, -1, 0) | 0.15 / 0.30 | 92 / 77 | 0.1 / 18 | 50 / 37 | SCReLU in 50 / 37 |
| just below the limit (-0.5, -0.5, -0.8) | 0.15 / 0.30 | 71 / 70 | 0.1 / 18 | 9 / 21 | both in 9 / 15 |

**Reported in any case when both blocks exist:** both main effects, the interaction and each head against the control, with 95 percent intervals (3 degrees of freedom). At a run noise of 0.15 these are about 0.34 points wide on each side for a main effect, 0.48 for one head and 0.68 for the interaction. An interaction as small as the 0.4 points of H=256 cannot be confirmed, and the report says so.

**These intervals are exploratory.** They hold the true main effect in 95 percent of all simulated experiments, but only when block B is always run and every outcome is counted. Among the experiments in which a head is nominated, they hold it in 95 percent when the effects are large and in 87 to 90 percent near the limit. Neither case is a confirmatory statement, and none is made. The values of block B are the ones that the decision after block A did not select, so the report shows both blocks apart.

## 5. Engine qualification of the nominated networks

Engine: the jar of commit `1a8822d6`, SHA-256 `4d7e7a8d...`, already qualified in stage B. No engine code changes and no merge. Reference for every gate is `s512_base` on the same jar.

| Check | Limit |
|---|---|
| Integer parity, vector and scalar | 200 of 200, 25 per bucket |
| `NnueDebug` accumulators | 100 searches completed to depth 11, no desync |
| Bench twice, and `s512_base` | equal counts, and 4,931,216 nodes for `s512_base` |
| Cost of the format on an identical tree: `s512_base` as version 2 with eight equal buckets against version 1 | time ratio at most 1.03 |
| Cost of the head per node: time per `networkScore` call against `s512_base`, times the calls in the bench of `s512_base`, as a share of its time | at most 5 percent, about 4 Elo at the usual 60 per doubling |
| Memory | at most 16 MiB above `s512_base`, peak working set and private |
| False mates | none among the final scores |
| Mates solved, 1,000,000 nodes | not 10 fewer with one-sided p < 0.05, and no lost mate in 2 or 3 at 10,000,000 nodes |
| Endgame results kept, 50,000 nodes | not 15 fewer with one-sided p < 0.05 |
| KPK | none lost |

The two cost rows compare equal trees or single calls, so they measure cost per node. The whole bench of each network is reported beside them with nodes, time and time per node. It contains another search tree and decides nothing. The gates are run once, on the new sets. They disqualify, and passing them is no evidence of strength.

## 6. Match

SPRT of the candidate (NEW, block A network) against `s512_base` (OLD), same jar on both sides, 0 against 10 Elo, cap 10,000 games, 8 hours, 5+0.05, Hash 16, one thread, concurrency 6, two-sided resign rule, native Windows. Opening seeds 2026122303 and 2026122304.

- **Error rates.** alpha = beta = 0.05 / M, where M is the number of nominated networks (1 or 2) and is fixed before the first game. For M = 2 the bounds are +-3.664, and the corrected LLR has to reach 2.944. For M = 1 they are +-2.944 and 2.197.
- **Order.** The first candidate plays first. The second plays only when the first ended as rejected or undecided. After an acceptance the question is answered.
- **Expected length** for M = 2: 4,700 to 5,300 games at a true 0 or +10, about 3.5 hours at 1,480 games an hour. A true 0 is accepted in 2.3 percent of runs, +10 in 86 to 89, +5 in 28 to 32.
- **Validity** as in stage B, with one correction: `evaluator_check.py` runs over the whole PGN, because it searches one move per game. Each side needs 360 verifiable searches, or 90 percent of its games when it has fewer than 400.
- **Before the start** the launch note states a predicted Elo range from the offline result. This builds a record of how well offline error predicts play.
- A match is never extended, repeated with another seed or pooled.

**Quiet host.** Stage B showed that the lock does not keep out work that ignores it. For every match and native timing session:
1. The approval names the time window and confirms that sessions of other projects are closed until the end is announced.
2. `quiet_host.py check` refuses the start when, within 60 seconds, a process working in another project folder used more than 1 second of processor time. The existing host gate follows.
3. The session that started the match only watches it.
4. A sample of `run_with_monitor.py` counts as disturbed when the one-minute load of the WSL machine is above 0.5 or the host CPU is above 70 percent. In stage B the 24 samples before the other session began had a load of at most 0.12 and at most 67 percent CPU.
5. **Up to 5 percent disturbed samples are disclosed. Above 5 percent the match is invalid,** and the owner decides about a new one with a new seed.

How the samples are counted, by `quiet_host.py judge`:

| Point | Definition |
|---|---|
| Interval | the monitor waits 30 s after each sample and takes 2 s for one, so the step is 32 s (31 to 33 in stage B) |
| Window | from the start to the end of the monitored command. The start and the end of the match count like every other minute: nothing is exempt. In stage B neither would have been counted as disturbed |
| Reading that failed | a sample without a host CPU value is disturbed |
| Sample that is missing | a gap of more than 48 s, also before the first or after the last sample, has lost samples. Their number is the gap divided by 32 s, less one and at least one, and each counts as disturbed |
| No sample at all | the match is invalid |

**What the two numbers are, and what they miss.** The load average is not a utilisation. It is a decaying one-minute average of the tasks in the WSL machine that run or wait, so a burst stays visible for a minute or two and a short one is diluted: one busy thread needs 42 seconds to reach 0.5, and after 25 seconds it stands at 0.34. Windows programs do not appear in it at all. In a trial with foreign work on the machine, the measured busy threads fell from 8.6 to 3.6 within 40 seconds while the load rose from 7.4 to 8.8. The host CPU value is a utilisation, but it covers 2 of every 32 seconds and contains the match itself. Neither measures the processor time that other work took. Together they are a proxy with known gaps: a Windows program that keeps fewer than about 4 of the 16 threads busy stays below both limits, and a burst between two samples can be missed. `quiet_host.py record` therefore also measures the busy time of the WSL machine from `/proc/stat`, without gaps. That value is reported beside the verdict and does not change it.

Stage B had 5 disturbed samples of 57, 8.8 percent, which the script reproduces from the recorded file. It keeps its verdict, because this rule did not exist then.

## 7. What each outcome tells

| Outcome | What is learned | What follows |
|---|---|---|
| Block A shows no d of -0.7 | no head looked promising with one seed. This does not show that a useful effect is absent (section 2 has the odds) | stop after about 50 minutes of GPU time. `s512_base` stays, and #572 has no user |
| The noise check fails | seeds at H=512 vary too much for two blocks | no selection. More seeds would be a new decision |
| Cells pass, first candidate accepted | this network is stronger than `s512_base` at 5+0.05 and one thread, at equal width | proposed as research incumbent. The merge of #572 becomes a real question, decided separately |
| Cells pass, all matches rejected | a clear offline gain did not turn into 10 Elo. Holdout error is then not good enough to select heads | `s512_base` stays. No further head on this recipe without new evidence |
| Undecided | no demonstrated gain, and no proof of equality | `s512_base` stays. No extension |
| A match is invalid | nothing about strength | the evidence is kept and the cause named. A new match with a new seed needs the owner's word |
| A gate fails | that network has a defect the offline measures miss | it is out. The second candidate may be qualified in its place |

When both blocks exist, the two main effects at H=512 have been estimated once, from two seeds. The estimates are exploratory: block B exists only when block A looked good, which favors the values of block A, and the intervals below have their nominal coverage only without that condition. No outcome is a statement about other widths, data, schedules or time controls. One network per head plays, so a result in play is about that network.

## 8. Budgets

| Item | Planned | Stop at |
|---|---:|---:|
| GPU, 7 runs of about 15 minutes (`s512_base` took 898 s), one smoke run | 1.8 hours | 2.5 hours, one repeated run included |
| Processor time in WSL, added over all processes: labels, sets, tests, simulation, evaluation. The loader threads of the trainer are reported apart | 1.5 hours | 4 hours |
| Native timing sessions of about 15 minutes | 1 | 2 |
| Matches | 1, about 3.5 hours | 2, 8 hours and 10,000 games each |
| Disk in WSL (661 GB free), and on the Windows drive (176 GB free) | 1 GB, 0.2 GB | 5 GB, 1 GB |

Each half of a training run takes its own exclusive reservation of at most 15 minutes. The times are measured or scaled from measured runs. A trial with 1,000 positions put the labels at 0.7 processor hours for both large sets. They took 0.99, the search for candidates included. `reserve.py` adds up every reservation and starts nothing once a budget is used up. GPU time is the whole wall time of a reservation, loading and hashing included. Tasks 1 to 3 also end within six hours of the approval.

## 9. Tasks

Data folder: `docs/engineering/investigations/2026-12-22-h512-output-heads-data/`. Large files: `../vex-nnue-work/h512-heads/`. Below, `R3` is `r3_tools/run_r3.py` of stage A, `BIN` its built trainer (`73c36960...`), `BASE` is `../vex-nnue-work/successor/slice2/base` (block B uses `c1b` beside it), `HOLDOUT` is `../vex-nnue-work/full/holdout.bf`, `OUT` is `../vex-nnue-work/h512-heads/runs`, and `VEX_LOCK` is the lock file of `host-reservation.md`. `reserve.py x gpu NAME --` takes the exclusive reservation of `flock -x` and writes its cost to the ledger.

### Task 1: freeze (no GPU, no match)

- [x] `evaluate_h512.py`, with the exact scores of `compare_vnue_v2.py` for any width, the paired intervals and the rule of section 4. `test_h512.py` covers every branch of the rule, each limit from both sides, and the noise and interval formulas against drawn errors of all eight runs. `rule_sim.py` calls the same rule code.
- [x] Known answer: it reproduces the recorded holdout errors of `s512_base` (0.006738) and of all eight networks of stage A.
- [x] `cut_h512_sets.py`, with the generators of stages A and B. `verify` reads the written files and finds no duplicate with any exclusion list. Commit manifests and hashes.
- [x] `quiet_host.py`, and `stop_windows.py`, which marks a stop only after it succeeded. Both are tested on harmless processes, and the first on the monitor file of stage B.
- [x] `protocol.md`, which adopts sections 2 to 10 and adds all hashes and the run order. Commit before the first training run. Nothing in it changes afterwards.

### Task 2: block A

- [ ] Smoke run, SCReLU, 8 outputs, H=512, 200 batches. The layout check agrees with bullet's own evaluations within 0.05 cp.
- [ ] `h512_s8_a`, `h512_c8_a`, `h512_s1_a`, each in two halves, with the environment of `../vex-nnue-work/env.sh`:

```bash
python3 reserve.py x gpu "h512_s8_a" -- python3 "$R3" scratch "$BIN" "$BASE/train.bf" "$HOLDOUT" "$OUT/h512_s8_a" h512_s8_a 512 screlu 8 mse 20261222 1 20 6104 10 none 0.25
python3 reserve.py x gpu "h512_s8_a" -- python3 "$R3" scratch "$BIN" "$BASE/train.bf" "$HOLDOUT" "$OUT/h512_s8_a" h512_s8_a 512 screlu 8 mse 20261222 21 40 6104 10 "$OUT/h512_s8_a/h512_s8_a-20" 0.25
```

- [ ] Evaluate on the holdout only. Apply the limit of -0.7. Record the decision before anything else is trained.

### Task 3: block B and selection

- [ ] `h512_c1_b`, `h512_s8_b`, `h512_c8_b`, `h512_s1_b` with seed 20261223 and `successor/slice2/c1b/train.bf` (`fa247e79...`).
- [ ] Holdout, noise check, then the confirmation sets once, then the rule. Report every head, both blocks, the endgame result by seed and by class, the main effects and the interaction.
- [ ] Record, journal entry and one independent read-only review of the offline evidence (Gemini Helium at high effort through `agy`, a new session with the primary files). **Stop and report to the owner.**

### Task 4: qualification of the nominated networks

- [ ] Convert, check and run the gates of section 5. Correctness first, then the searches in WSL, then one native session.
- [ ] Launch note, manifest and prediction for the first match. **Stop. Each match needs the owner's word.**

### Task 5: match and record

- [ ] Play, validate, recompute with `recompute_match.py` and `replay_games.py` of stage B, and judge by section 6.
- [ ] Record, journal, roadmap and one independent review of the match evidence. **Stop.**

## 10. Stopping conditions

1. A hash differs, or the known answers of Task 1 are not reproduced.
2. Block A gives no d of -0.7 or lower, or no head passes after block B, or the noise check fails.
3. A run fails twice, or a budget of section 8 is used up. No budget is raised.
4. A correctness check fails. The candidate is out, and the cause is found before anything else is tried.
5. The cost of the head per node is above 5 percent. The numbers are reported, and the owner decides.
6. A match is accepted or invalid, or both have ended.
7. Anything is needed that this plan does not cover: another schedule, width, seed, data mix, format or engine change.

## 11. Authorization

| Step | Covered by the approval of this plan | Needs its own word |
|---|---|---|
| Tasks 1 to 3: tools, sets, at most 2.5 GPU hours, offline selection | yes | |
| Task 4: gates and native sessions on the nominated networks | | yes, after the offline report |
| Each match | | yes, for each one |
| Merge of #572, a new research incumbent, a network name, a release, a change of the default | | yes, none of it is part of this plan |

Research advancement is not production qualification. Even an accepted network leaves these open, unchanged and unweakened: strength at longer time controls and with several threads, strength against Classical and other engines, the tactical gate of #533, the memory rule for a default, and packaging, provenance and licence of the weights.

## 12. Issue and PR updates

- **New issue** under #405: "Synapse: output heads at H=512, activation and material buckets", labels `research`, `area:nnue`, `priority:P2`, with the arms, the budgets and a link to this plan.
- **#563:** close, with a link to the new issue. It already records stage B as completed with a rejected challenger (#573, `70a2eb92`). Its remaining open part, the merge of the engine change, moves to #572.
- **#572:** stays a draft and unmerged. A note says that its built jar is the engine of this experiment, so branch and jar are kept.
- **#405:** one status line for each of the two.
- **This plan:** a pull request that touches only `docs/` and `dev-entries/`, with the active work of Phase 25 updated in the same change. The frozen tools, the manifests and the results of Tasks 1 to 3 follow on the same branch.

## 13. Execution record

- **Approved revision and approval reference:** revision 2, on the owner's approval of 2026-12-22 (in principle, with the corrections of section 14). Tasks 1 to 3 only, at most seven full training runs, 2.5 GPU hours, 4 processor hours and six hours of wall-clock time.
- **Slice progress and verification evidence:** sections 2 to 10 are unchanged since the freeze in `c9cb7ae6`, so the boxes of Tasks 2 and 3 are not ticked there.
  - Task 1, done: `protocol.md`, section 3.
  - Task 2, done: three runs, best d -4.26 against the limit of -0.7, so block B was trained (`b8f2961b`).
  - Task 3, done: four runs, noise 0.12, `h512_s8_a` and `h512_s1_a` nominated. Record: `docs/engineering/investigations/2026-12-22-h512-output-heads.md`.
  - Task 4, done: every gate passed for both networks, one native session, valid (method `19b4e890`, search results `9430ee23`, record section 13). The first match is prepared in `task4/match-1/`.
  - First match, done: accepted and valid, 637-532-782, LLR +3.703 recorded and +3.716 corrected (record section 14). The second match is not played, by the rule of section 6.
- **Outstanding work and next action:** none in this plan. `h512_s8_a` is the research incumbent since 2026-12-23. The merge of #572 and the production qualification are decisions of their own.
- **Integrated verification and final review status:** the match evidence had one independent review of `5afc1be1` (Gemini Helium, high effort): nothing blocking or material, three minor findings, resolved. Task 4 had one independent review of `919324a3` (Gemini Helium, high effort): nothing blocking, one material finding in a match script and five minor ones, resolved. For the offline part, one independent review of `3fd0fbce` (Gemini Helium, high effort), nothing blocking and nothing material, seven minor findings resolved in the record.

## 14. What revision 2 changed

| Point | Revision 1 | Revision 2 |
|---|---|---|
| Set from games | one position per game, availability not checked | availability checked (section 3). The games share 14,586 openings, so intervals are computed by opening |
| Statistics | noise check and intervals without their derivation | the shared control is written out and tested against drawn errors. The registered limits -0.7, -1.0 and 0.35 are unchanged: no defect was found that would move them |
| Block A | "a head that is worth 1.0 is rarely lost to noise" | it is lost in 8 to 24 percent of cases, and a stop after block A shows no absence of an effect. Everything from two blocks is called exploratory |
| Network that plays | judged only through the mean of both blocks | has to pass confirmation, endgame and integer range on its own as well |
| Quiet host | 5 percent limit without counting rules | interval, window, failed and missing samples are defined, and the limits of the proxy are written down |
| Review | not named | Gemini Helium, high effort |
