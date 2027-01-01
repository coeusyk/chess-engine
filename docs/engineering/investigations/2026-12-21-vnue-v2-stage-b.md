# VNUE v2 output head, stage B: engine support, qualification and the match against `s512_base`

Date: 2026-12-21. Plan: `docs/superpowers/plans/2026-12-21-vnue-v2-output-head.md`, revision 2, Tasks 4 to 8. Tracking: #563, under #405.
Protocol, committed before the first gate search and the first native timing: `2026-12-21-vnue-v2-output-head-data/stage-b/protocol.md`.
Stage A, which selected the network: `2026-12-21-vnue-v2-output-head.md`.

**Status:** the match is played and valid, and the verdict is **rejected**: a gain of 10 Elo of `s_screlu_ob8` over `s512_base` is rejected at 5+0.05, one thread, Hash 16. The validity rests on one disclosed addition to the registered evaluator check (section 11, deviation 1). Sections 11 to 13 have the result. Every registered gate before the match had passed. `s512_base` stays the research incumbent. The engine change is an open PR and is not merged. The owner accepted the result on 2026-12-22, on the condition that the work of another session on the host breaks no invalidation rule of the frozen protocol. None is broken, but a rule about the conduct of the match was not fully kept (section 11, deviation 2). Stage B is completed with a rejected challenger.

**What sections 1 to 10 show:** the engine computes the selected network exactly, at a small cost per evaluation, and no registered disqualifier fired. They were written before the match and say nothing about playing strength. That is measured in section 11 only.

## 1. Identities

| Item | SHA-256 |
|---|---|
| Candidate `s_screlu_ob8.nnue` (H=256, SCReLU, 8 buckets, scale 450, seed 20261222, 402,035 bytes) | `37e38957bbe71bda1b5dd951d81e4586e2941b7b9d3189770c8071048135827d` |
| made from `quantised.bin` | `f79b1d440c6eb6ef69c2f98b7cfbad9a0cfe8c987c50c1aa90df3d7b8ed74bea` |
| whose `raw.bin` is | `8e166ec8335829c605826a1e07902193a9023c50f2f8deeeb96810d14643ff70` |
| Opponent `s512_base.nnue` | `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` |
| Cost reference, Empyrean I | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Engine under test, commit `1a8822d6` on `feat/vnue-v2-output-head` | `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda` |
| Reference engine, sources identical to develop `d0dc2fee` | `2ce46f239f22c4f420608eec27e51644e5b1f6542379ec175a75c94cde89ac90` |

All hashes were checked against the retained files before use. The converter gave the same bytes twice, and so did two builds of the engine from the same commit. No network was trained, and the second stage A seed was not used.

## 2. The engine change

The design is that of section 3 of the plan. Version 2 of the file format adds an activation and a bucket count to the header, and one output layer per bucket. The bucket is read from the board at evaluation time. The accumulators and their update code are unchanged.

Two points were open in the plan and are settled as follows:

- The version 2 loader requires `quantVersion` 1. Version 1 files keep ignoring that field.
- A position set through UCI can hold more than 32 pieces. The bucket is limited to the last one, so such a position is evaluated and does not end in an array error.

The check that allows `int` lanes is now made per half of each bucket, as the plan registered it. For version 1 networks this lets some files use the vector kernel that ran on the scalar loop before. The result is the same integer in both cases.

## 3. Correctness

| Check | Result |
|---|---|
| Unit and integration tests | `engine-core` 1,035 run, 6 skipped; `engine-uci` 176 run, 9 skipped; no failure. The skipped tests were skipped before this change too |
| Integer parity, 200 positions, 25 per bucket | 200 of 200 exact for each of `s0a`, `s_screlu`, `s_ob8` and `s_screlu_ob8`, with the vector module and again without it |
| Truncation toward zero | 59 to 67 of the 200 scores per head are negative with an inexact division, where rounding down would give another number |
| `NnueDebug` accumulators, candidate | 100 searches, each completed to depth 11, 5,300,995 nodes, 0 desync reports |
| Depth 13 bench of the candidate, twice | 4,477,358 and 4,477,358 nodes |
| Empyrean I, version 1 file | 4,511,289 nodes, as registered |
| Empyrean I as version 2 with 8 identical buckets | 4,511,289 nodes |
| Classical | 4,393,349 nodes, equal to the reference engine |
| `s512_base` | 4,931,216 nodes, as recorded in #562 |

The reference of the parity check is `parity_v2.py`. It was written from the format description alone, without access to the Java code, and it reads the trainer's `quantised.bin` instead of the converted file. An error in the converter would therefore show up as a difference as well. To see that it does, the candidate's file was damaged in three ways. Transposed output weights, swapped halves and buckets shifted by one each gave 0 of 200 exact.

The label `vector` in the parity files says that the vector module was loaded. That the vector kernel is really used on this host follows from the unit test that compares both kernels: it is skipped when the kernel is not available, and here it ran.

## 4. Native cost

One session of the three allowed, `2026-12-21T19:11:51Z` to `2026-12-21T19:21:47Z`, under one exclusive reservation. Preflight: mean CPU 3.5 percent, 10,232 MiB free.

| Gate | Median | Limit | Result |
|---|---:|---:|---|
| 1. Empyrean I, new engine against develop, identical tree | 1.0132 (pairs 0.976 to 1.038) | 1.03 | pass |
| 2. Empyrean I, version 2 against version 1, identical tree | 1.0029 (pairs 0.961 to 1.024) | 1.03 | pass |
| 3. Classical, new engine against develop, identical tree | 0.9918 (pairs 0.984 to 1.008) | 1.03 | pass |
| 4. SCReLU, projected share of the bench of Empyrean I | 0.65 percent | 10 percent | pass |
| 5. Memory against Empyrean I, peak working set and private | +0.56 and -0.39 MiB | 16 MiB | pass |

Gates 1 to 3 are the cost of the code, because both sides search the same nodes. The spread between pairs is larger than the measured differences, so the 1.3 percent of gate 1 is not a demonstrated slowdown, and it is not excluded either.

**The head itself.** One `networkScore` call takes 39.44 ns with the candidate and 35.73 ns with Empyrean I, 10.4 percent more. The bench of Empyrean I makes 18,730,461 such calls (`results/native/count-network-evaluations.txt`) in 10,768 ms, so the difference is worth about 70 ms there. In a second process `s512_base` took 59.57 ns against 36.18 ns.

**Whole searches, for information.** These rows contain different search trees and decide nothing.

| Network, new engine | Nodes | Median time | Time per node | Peak working set | Private memory |
|---|---:|---:|---:|---:|---:|
| Empyrean I | 4,511,289 | 10,768 ms | 2.39 us | 250.85 MiB | 658.94 MiB |
| candidate | 4,477,358 | 10,618 ms | 2.37 us | 251.41 MiB | 658.55 MiB |
| `s512_base` | 4,931,216 | 13,223 ms | 2.68 us | 246.27 MiB | 654.15 MiB |

The candidate finished the bench in 0.80 times the time of `s512_base`. A factor of 0.91 comes from the smaller number of nodes, which is a property of these 31 positions (per position the ratio runs from 0.11 to 3.81, median 0.97). The other factor of 0.88 is time per node. It is close to the width cost of about 10 percent that #562 measured on an identical tree.

This session ran slower than that of #562: the same reference jar with Empyrean I took 10,721 ms against 10,015 ms. The gates compare runs within one session, so this does not enter them, but times from the two sessions should not be mixed.

## 5. Tactical and endgame gates

Baseline `s512_base`, both networks on the engine under test, new positions (`stage-b-mates.jsonl` `29829f4b...`, `stage-b-endgame.jsonl` `6da10486...`). The searches ran once.

| Gate | `s512_base` | Candidate | Result |
|---|---:|---:|---|
| False mates among the final scores | 0 | 0 | pass |
| Mates solved, 1,000,000 nodes | 992 of 1,000 | 990 of 1,000 | pass: 2 solved by the opponent alone, 0 by the candidate alone, p = 0.25 |
| Mates of length 2 and 3 missed by the candidate only | | 0 | pass, no search at 10,000,000 nodes was needed |
| Endgame results kept, 50,000 nodes | 6,205 of 6,224 | 6,211 of 6,224 | pass: 2 kept by the opponent alone, 8 by the candidate alone, p = 0.99 |
| KPK results kept | 425 of 425 | 425 of 425 | pass |

The first gate reads the last score that each search printed, as in #562, because the tool keeps only that line. A false mate that a search printed at a lower depth and then withdrew would not be seen. The searches were not run again for this, because the gates are registered to run once.

The endgame set has 9,100 positions. 2,548 are lost for the side to move and have no result to keep. Another 328 are KBBK draws with both bishops on one color, where the game is already over. The tool of the study skips both groups, which leaves 6,224. #562 had 326 such draws.

Every mate the candidate solved, it solved with the first move of the puzzle. The ten it missed are one mate in 4 and nine mates in 5, and in none of them could Stockfish 18 prove the played move within the known length. A mate score was printed in 979 positions by the candidate and in 984 by `s512_base`.

A pass means that no disqualifier fired. The two networks are hardly separated by these sets, in either direction. The tactical gate of #533 is a separate requirement for a release, and it was not run.

## 6. Step at a bucket boundary

On 2,000 holdout positions just above a boundary, the score of the position's own bucket and that of the bucket below differ by 19 cp in the median and by 165 cp at the 95th percentile. The step grows toward the endgame: 9 and 31 cp between buckets 7 and 6, and 85 and 299 cp between buckets 1 and 0. So the switch of the output layer at 6 pieces can move the score by a pawn or more, on top of what the capture itself changes. This was measured for information. What it does to the search is unknown.

## 7. The prepared match

`stage-b/match/` holds the launch note, the launch script and the redacted manifest. The script refuses to run when the jar or the opening book does not have the pinned SHA-256, which was tested with a replaced file for each. The note has the procedure for the stop after 8 hours. Every value of section 7 of the protocol was found in the manifest. The two engine blocks differ only in the name and in `EvalFile`. The preflight of `evaluator_check.py` loaded both networks with their pinned hashes, and `adjudication_check.py` passes its self-test with the hash registered in #562.

## 8. Deviations and disclosures

1. The first run of the mate judgement ended with an error before it judged anything, because the path of Stockfish was empty. It was started again with the pinned binary (`65c1e4da...`) on the saved searches. No engine search was repeated.
2. The position sets also exclude the sets of stage A and of #562. The plan asks for new positions and does not name them.
3. The bench of `s512_base` on the new engine, its time per evaluation and its memory were added for information, because the owner's approval makes it the opponent. No gate reads them.
4. The two sides of gate 4 share one process, so the compiler sees both activations. In a match each process sees one.

5. The accumulator check was run a second time. The script of the first run sends the next position after a fixed pause and does not record whether a search was finished, and its node total of 5,371,084 also counted lines with `seldepth 11`. `accumulator_depths.py` waits for every search. The table has its result.

## 9. Independent review

One read-only review by another model (GPT-6.2 Sol, medium effort) had the plan, both diffs and the raw files. It found nothing blocking. It repeated the eight parity comparisons, the conversion of the candidate, the 14 Stockfish checks and the Syzygy judgement of every kept endgame move, and it got the same results. Its material findings and what was done:

| Finding | Outcome |
|---|---|
| The accumulator log did not show 100 completed searches | run again with the depth of each search: 100 of 100 at depth 11, 0 desync reports |
| The mate logs cannot show that no search ever printed a false mate | the statement in section 5 is limited to the final scores |
| The launch note had no procedure for the 8-hour stop | added |
| The launch script did not check the digests of the jar and the book | added and tested |
| A board with more than 32 pieces can overflow an accumulator with a specially built network | not changed, see section 10 |
| UCI reads a whole `EvalFile` into memory before the loader checks it | not changed, see section 10 |

Of the minor findings, three tests were made stricter (commit `1a756eb9`), and each was seen to fail on the mistake it is meant for. The skipped KBBK draws and the raw output of the call counter were added to this record. The engine code did not change after the qualification: a clean build of `1a756eb9` has the same SHA-256 as the engine under test.

## 10. Limits

- One seed of one network was qualified. The result says nothing about SCReLU or buckets in general.
- The new head was chosen on offline error. The holdout error of the candidate is 4.0 percent below that of `s0a`, and that of `s512_base` is 6.9 percent below. #562 has shown that offline gains of this kind can go with a large gain in games, and one case is not a rule for converting one into the other.
- Everything here is one thread. Lazy SMP was not measured.
- Three weaknesses of develop also apply to version 2 files and were left alone, because they lie outside the approved plan. The loader proves the accumulator range for 32 pieces, but UCI accepts boards with more. For the candidate, `s512_base` and Empyrean I the largest value that any 64 pieces could give is 22,442, 16,457 and 14,836, so none of them can pass the limit of 32,767. The loader that takes an `InputStream` does not notice bytes after the end of the network. UCI reads the file named by `EvalFile` completely before the length is checked, so a very large file can exhaust the memory.

## 11. The match

The owner approved the match on 2026-12-22. It was started with the registered command of the launch note, under one exclusive reservation of `vex-host.lock` from `2026-12-22T16:53:13Z` to `2026-12-22T17:23:51Z` (30 min 38 s, host preflight included). It ended by itself at the lower SPRT bound.

| Item | Result |
|---|---|
| Verdict | **Rejected.** Recorded LLR -2.971 (bound -2.944), LLR after the adjudication check -3.026 (needed: -2.197) |
| Score of `s_screlu_ob8` | 197 wins, 248 losses, 297 draws in 742 finished games, 0.4656 |
| With White and with Black | 106-117-149 and 91-131-148 (wins, losses, draws) |
| Draw rate | 0.4003 |
| Complete opening pairs | 370, with 37, 107, 124, 73 and 29 pairs at 0, 0.5, 1, 1.5 and 2 points |
| Pair variance ratio | 0.9944, against 1.0854 in #562. A value near 1 means that the measured variance of the pairs is close to that of independent games. It does not prove independence |
| Elo, descriptive | -23.9, interval from the pairs -43.0 to -4.2 |

### Validity

| Check | Result |
|---|---|
| Identities before the start | the jar, both networks, the opening book and `arguments.json` have the SHA-256 of the launch note. The manifest equals the committed one in every argument, and the match tools equal those of develop |
| Identities after the end | the same five files, unchanged |
| `match_validation.py` | `COMPLETE_BOUNDARY`, 742 finished games, 370 complete pairs, 5 games in flight at the boundary, 2 finished games whose partner was one of those |
| Crashes, disconnects, stalls, illegal moves, losses on time | 0, 0, 0, 0, 0 |
| Opening pairs | every opening of a complete pair was played once with each colour, and no opening was played more than twice |
| Evaluator identity, `evaluator_check.py` over the whole PGN (deviation 1) | pass. `s_screlu_ob8` reproduced 369 of its 374 scores (98.7 percent), and the other network 7 of them (1.9 percent). `s512_base` reproduced 368 of 373 (98.7 percent), and the other network 8 (2.1 percent). None was unverifiable |
| Adjudicated games, `adjudication_check.py` | 475: 474 confirmed, 0 uncertain, 1 wrong. The wrong one is a win given to `s_screlu_ob8` in a position with 9 men that Stockfish 18 scores at -10 cp. As a draw it moves the LLR further down |
| Host | before the start: mean CPU 1.5 percent, 16,386 MiB free. During the match: mean CPU 43.7 percent, highest sample 67.1, free memory at least 8,624 MiB, no swapping |

### Recomputed without the match tools

Two scripts read the PGN and the log and use nothing from `tools/`. Both were tried on the finished match of #562 first, where `recompute_match.py` gave the recorded result (137-53-98, LLR 3.691, variance ratio 1.0854, +104.4 Elo, interval 70.5 to 140.2).

- `recompute_match.py` gets the same totals from the PGN and from the log, which agree game by game, an LLR of -2.9705, and the first crossing of a bound at finished game 742, the last one. The match therefore stopped at the right place. An LLR from the pair results by a normal approximation is -2.945. That value is not registered and decides nothing.
- `replay_games.py` replays all 747 games in the PGN. No move is illegal, every opening is in the book, and the final position explains every game that ended by the rules of chess. Applied to the printed scores, the registered resign and draw rules fire at the last ply of all 475 adjudicated games and at no earlier ply of any game. Clocks rebuilt from the printed times, which have two digits, do not fall below -0.03 s, which is within rounding.

`stage-b/results/match/` has the outputs. The PGN and the log are not committed. Their SHA-256 values are in `not-committed.SHA256SUMS`, and a second copy with verified checksums is kept beside the networks of stage B.

### Deviations and disclosures

1. The registered command of the evaluator check reads 400 games. The tool searches one move per game, so it gives 200 searches per side, and the 360 per side that the plan asks for cannot be reached that way. The registered command alone could therefore never meet the requirement. The remaining 347 games were checked as well, in three parts, and the table has the sum. Each of the four runs passes the limits of 90 and 20 percent on its own. The registered run was repeated later to keep its transcript, with the same counts.
2. The host was reserved for Vex, but it was not otherwise unused. A browser and a music player were open, the session that started the match read and wrote files, and from `17:06:06Z` until the end another development session, which does not use the lock, ran in WSL. It made web searches and ran short scripts, and no build, test suite or game. `host_windows.py` compares the match before and after that time (`host-windows.json`). Mean host CPU was 43.7 percent in both parts, and the highest one-minute load of the WSL machine rose from 0.12 to 1.01, on a processor with 8 cores and 6 games at a time. In the first 40 plies of a game both sides searched as deep after that time as before (11.5 against 11.3 plies for `s_screlu_ob8`, 11.4 against 11.2 for `s512_base`) in the same time per move. No effect on the games is visible, and a load on the host meets both sides alike. Free memory fell to 8,624 MiB in that part, while the WSL machine grew by about 2 GB. The floor of 8,192 MiB applies to the start only and was not reached.

   Measured against the rules as they were frozen: section 7 of the protocol adopts sections 3 to 6 of the plan of #562. There, stopping condition 5 and Task 6 say what makes a match invalid: a crash, an illegal move, a disconnect, a missing game, more than 10 losses on time, or a failed check of completion, evaluators or pairs. Other work on the host is not among them, and none of them applied. The host gate is a condition for the start and was met. The match is therefore not invalid under these rules. What may run beside a match is a separate rule, in section 2 of the plan of #562, to which the plan of stage B refers: only "work without a lock that leaves the processor idle". The scripts of the other session used the processor for seconds at a time. The one-minute load of the WSL machine was 0.26 on average in that part and above 0.5 in 5 of 33 samples, against 0.03 and none before. That rule was not fully kept. This is a deviation from the registered conduct, for which the frozen rules name no consequence, and it stays on record as one. The missing consequence is a gap that the next match protocol has to close before its first game.
3. A local script watched the log every 20 seconds for faults and for the 8-hour limit, without printing the score. The review found that its stop could have failed without a second attempt. Neither stop was needed. The script is not committed, and the procedure in the launch note stays the reference.
4. The first version of the two scripts misread comments that Cute Chess wraps over two lines and moves without a comment. This showed up in the adjudication replay and was corrected before any number was recorded.

## 12. What the result means

**Established:** the registered test rejected a gain of 10 Elo over `s512_base` for this network, with 256 neurons, SCReLU, eight buckets, seed 20261222 and the data and recipe of stage A, at this time control. That is the decision of a test and not a proof that the true difference is below 10 Elo. Its nominal error rates are 5 percent for each side. The real ones of a capped match with paired openings and the adjudication rule were not measured. The launch note had named a rejection as the more likely outcome.

**Not established:**

- That it is weaker. The score and the whole interval are below zero, which points that way. But the match stopped because the LLR had reached the lower bound, and stopping there pushes the estimate away from zero. The interval has no exact coverage after such a stop, and the test had no hypothesis for "weaker".
- Anything about SCReLU or output buckets in general. The two networks differ in width, activation and buckets at the same time, and one seed of one network was played. The match does not say what the new head is worth at equal width.
- Its strength against Empyrean I. That match was not played, and it cannot be calculated from this one and #562.

**For the architecture:** the smaller network needs 0.88 times the time per node (section 4), and its holdout error is 4.0 percent below that of `s0a`, against 6.9 percent for `s512_base`. The lower cost did not turn into a demonstrated gain. In both matches so far, #562 and this one, `s512_base` had the better score, and it has the lowest holdout error of the networks compared here. Two matches with the same winner are not a rule for predicting Elo from offline error.

### Recommendation

1. Keep `s512_base` as the research incumbent. No second seed, no extension and no other head follows from this plan (stopping condition 5).
2. The next question is the new head at H=512, as an offline comparison against `s512_base` with a protocol of its own. It separates the head from the width, which this match could not do. Section 6 of the plan allows such a proposal, because `s512_base` was accepted. The engine of #572 can already run such a network. For the candidate the largest weight sum of one half of a bucket is 5,980 against a limit of 33,025, so there is room in this file. A network trained at H=512 needs its own check, which the loader makes for every file. The comparison needs training runs and therefore a separate approval. A match should follow only when the offline margin over `s512_base` meets a limit set before the training.
3. Leave #572 open until that comparison is decided. The change is correct and fast enough by every registered gate, and the rejection does not count against it. But no accepted network uses version 2 of the format at the moment. Whether the format support is worth merging for its own sake was not measured. This is a recommendation about the order of the work.

### Open before any network can be the default

`s512_base` is a research incumbent and nothing more. Measured against the exit criteria of Phase 25, these points are open for it: strength at longer time controls and with several threads, a direct comparison with Classical and with other engines, the tactical gate of #533, the memory rule for a default, and a release build with a recorded recipe, identity and licence for its weights. The adoption itself is a separate decision of the owner.

## 13. Independent review of the match evidence

One read-only review by another model (GPT-6.2 Sol, medium effort, both confirmed from its session log) had the registered files at `9d1d0ccf`, the raw files of the run folder, the new scripts and the text above. It worked with code of its own and had no blocking finding.

It reproduced the five hashes and all 60 arguments, the totals, the LLR (-2.923935 after 741 finished games and -2.970502 after 742), the pair results, the variance ratio and the interval. It judged all 475 adjudicated games again, with the same single wrong one, and replayed the first move of all 747 games with both networks, with the same counts in all four parts.

| Finding | Outcome |
|---|---|
| Material: section 12 called it established that the network is below +10 Elo, and gave the nominal error rates as real ones | corrected in section 12 and in the table of section 11 |
| Material: the pass of the evaluator check depends on the three additional runs, which only the deviations said | now also in the status, in the table and in the plan |
| Material: the script that watched the match could have suppressed a second stop attempt after a failed one | not used in this match, removed from the change, disclosed in section 11 |
| Material: the architecture record did not pin this record, called #562 and #563 facts without a record, and its PDF was older than its deck since the update for #562 | the record, that of #562 and the match summary are pinned, the numbers are read from the summary, and the PDF was printed again |
| Minor: the comparison of log and PGN looked at totals only | now game by game |
| Minor: the journal gave the time of the lock request as the start of the match | both times are given |

The other session on the host (deviation 2) was found after the review, so the review did not judge it.
