# Results of the default network assessment (Phase 26)

The rules are in [the plan](../../../superpowers/plans/2027-01-01-strength-cycle-after-v0100.md), section 4. Stage 1 searched at commit `168da0de457c876d676e626e423588ec59206ee7`. It was closed, and stage 2 was run, at `3d635c732c0d7b735dc15ca9316c768a8a549b30`. Stage 4 played at the same commit as stage 2. All three evaluators run on the released v0.10.0 jar.

| Stage | Result | Consequence |
|---|---|---|
| 1, screening | both networks pass | stage 2 |
| 2, native session | **`h512_s8_a` misses the memory ceiling with four threads.** Empyrean I keeps every limit | the assessment of `h512_s8_a` ends, and Empyrean I stays the bundled network |
| Owner's decision on the measured memory | all three figures accepted, 2027-01-01 | stage 4 without `h512_s8_a` |
| 4, external games | **Empyrean I meets the external criterion.** 1,100 games, all eight blocks valid | Empyrean I is the candidate for the default. The matches of section 5 of the plan decide the rest |

## Stage 4, external games, 2027-01-01

1,100 games at 10+0.1, one thread, Hash 64, six at once, without books, tables in the engines or adjudication. All eight blocks were valid at the first attempt.

### The criterion for the default

Both evaluators played the same 50 openings against chess22k 1.14, each opening with both colours. Empyrean I has to score more there, with a 95 percent interval above 0.

| | Score on the 50 openings |
|---|---:|
| Empyrean I | 65.0 % |
| Classical | 8.0 % |
| Difference per game | **0.570 (0.470 to 0.671), met** |

Empyrean I scored more on 44 openings, the same on 4 and less on 2.

### Every score

| Evaluator | Opponent | Games | Won | Drawn | Lost | Score | 95 percent interval | Elo difference in these games |
|---|---|---:|---:|---:|---:|---:|---|---|
| Empyrean I | chess22k 1.14 | 300 | 142 | 64 | 94 | 58.0 % | 52.9 to 63.1 | +56 (20 to 93) |
| Empyrean I | Stockfish 4 | 300 | 146 | 46 | 108 | 56.3 % | 50.9 to 61.8 | +44 (6 to 83) |
| Empyrean I | Stockfish 8 | 300 | 24 | 51 | 225 | 16.5 % | 12.9 to 20.1 | -282 (-332 to -240) |
| Classical | chess22k 1.14 | 100 | 1 | 14 | 85 | 8.0 % | 4.1 to 11.9 | -424 (-548 to -348) |
| Classical | Carballo 1.8 | 100 | 50 | 21 | 29 | 60.5 % | 51.5 to 69.5 | +74 (11 to 143) |

The intervals treat an opening with its two games as one unit. **These are results against single opponents at one time control and on one machine. They are no rating, and the differences must not be added to an opponent's rating of some list.** Apart from the criterion they decide nothing.

The large gap against chess22k is no surprise. Classical of v0.8.1 had scored 9 percent there and 53 percent against Carballo, and a build before v0.9.0 with Empyrean I 59.5 percent against chess22k.

### Checks

- A second count from the game files alone, with its own code, gives the same wins, draws and losses, the same difference, and intervals that agree to 0.001.
- Who played: 50 searches of each block were repeated. The registered evaluator gave the recorded moves and scores in all eight blocks. This check is needed, because the game files call the engine "Vex" with either evaluator.
- Every opening was played twice with the colours changed. All 1,100 games ended on the board. No loss on time, stall, lost connection or illegal move by any engine.
- The frozen files, the evidence hashes of every block and the jar were intact after the last game.

### Host and deviations

- 1 of 181 host samples was disturbed: in the second block against chess22k the load of the WSL machine was 0.53 once, limit 0.5. Work in the repository caused it. The block allows 5 percent and had 4.
- A browser stayed open by the owner's choice, as in stage 2, although the plan asks for closed desktop applications. The processor was at 38 to 39 percent on average and at most 51, limit 70. At least 11,106 MiB of memory stayed free.
- From 19:24 to 21:19 UTC, 1 hour 55 minutes.

## Stage 2, native session, 2027-01-01

Session 2 is valid: 0 of 35 host samples disturbed. Session 1 was void and none of its figures is used (see below).

### Limits

| Limit | Allowed | Empyrean I | `h512_s8_a` |
|---|---:|---:|---:|
| Peak, 1 thread, largest round | 320 MiB | 272.8 | 254.1 |
| Peak, 4 threads, largest round | 368 MiB | 276.3 | **516.3, missed** |
| Peak in a search of five minutes | 320 MiB | not part of the session | 313.2 |
| Growth of the retained heap, minute 1 to 5 | 5 MiB | not part of the session | below 0.001 |
| Kinds of native memory that rise every minute | 0 | not part of the session | 0 |
| Start-up above Classical | 300 ms | 78 | 96 |
| The same moves searched without the vector module | yes | yes | yes |
| Without the module: peak, 1 thread | 320 MiB | 189.7 | 203.2 |
| Without the module: peak, 4 threads | 368 MiB | 218.3 | 215.9 |
| Without the module: start-up above Classical | 300 ms | 46 | 57.5 |

Empyrean I in this jar had its heap measured on 2026-12-31, with a growth below 0.001 MiB. Classical is the reference of these limits and has none of its own.

**The missed limit.** The five rounds of `h512_s8_a` with four threads and the module peaked at 315, 320, 347, 516 and 352 MiB. The ceiling holds in every round, so one is enough. Empyrean I stayed between 266 and 276 there. Without the module `h512_s8_a` stayed between 213 and 216, so the extra memory comes with the vector code and several threads. The retained heap of one thread is 73 MiB and does not grow, which speaks for short-lived memory and against a leak. What allocates it was not investigated.

### Peak memory against the fixed anchors of v0.9.0

Medians in MiB, of 7 rounds with one thread and 5 with four. "Room" is 5 percent or 10 MiB, whichever is more.

| Evaluator | Configuration | v0.9.0 | v0.10.0 | Above | Room | |
|---|---|---:|---:|---:|---:|---|
| Classical | 1 thread, module | 172.8 | 178.7 | 5.9 | 10.0 | inside |
| | 4 threads, module | 192.7 | 205.1 | 12.4 | 10.0 | **above** |
| | 1 thread, no module | 169.5 | 179.4 | 9.9 | 10.0 | inside |
| | 4 threads, no module | 191.5 | 193.4 | 1.8 | 10.0 | inside |
| Empyrean I | 1 thread, module | 234.4 | 251.6 | 17.1 | 11.7 | **above** |
| | 4 threads, module | 249.2 | 267.8 | 18.6 | 12.5 | **above** |
| | 1 thread, no module | 185.1 | 188.3 | 3.2 | 10.0 | inside |
| | 4 threads, no module | 197.3 | 217.6 | 20.3 | 10.0 | **above** |
| `h512_s8_a`, against Empyrean I | 1 thread, module | 234.4 | 251.9 | 17.5 | 11.7 | above, no decision needed any more |
| | 4 threads, module | 249.2 | 346.7 | 97.4 | 12.5 | above, no decision needed any more |
| | 1 thread, no module | 185.1 | 200.9 | 15.8 | 10.0 | above, no decision needed any more |
| | 4 threads, no module | 197.3 | 213.6 | 16.2 | 10.0 | above, no decision needed any more |

### What a network costs above Classical, as the default

| Medians in MiB | Empyrean I | `h512_s8_a` |
|---|---:|---:|
| 1 thread, module | 72.9 | 73.3 |
| 4 threads, module | 62.7 | 141.5 |
| 1 thread, no module | 8.9 | 21.5 |
| 4 threads, no module | 24.2 | 20.2 |

### Diagnostics, which decide nothing

| | Classical | Empyrean I | `h512_s8_a` |
|---|---:|---:|---:|
| Moves per second with the module | 505,439 | 484,041 | 437,819 |
| share of Classical | | 0.958 | 0.866 |
| Moves per second without the module | 506,745 | 206,216 | 151,613 |
| share of Classical | | 0.407 | 0.299 |
| Start-up with the module, median ms | 243 | 321 | 339 |
| Start-up without the module, median ms | 240.5 | 286.5 | 298 |

The evaluators search different trees, so these are averages over different positions. The session measures memory with four threads and no speed, so it says nothing about how speed scales with threads.

### Decisions of the owner, 2027-01-01

All three are accepted, for report `b8c160fb6072217d4838db6a381671735c85fb9b95bbb6725e07aa23cbddca1a` and its measured configurations alone. They move no anchor, raise no later allowance and waive no absolute limit.

1. Classical of v0.10.0: 12.4 MiB above its anchor with four threads and the module.
2. Empyrean I of v0.10.0: 17.1, 18.6 and 20.3 MiB above its anchor in three configurations.
3. Empyrean I as a possible default: up to 72.9 MiB above Classical. This does not make it the default.

The failure of `h512_s8_a` is accepted as registered. The network file (SHA-256 `31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585`) and its evidence are kept for possible later research. The cause of its memory use with several threads and the vector module is not established.

`native/acceptance.txt` in the run folder has these decisions in the form that `decide.py` reads (SHA-256 `81b1dc9b5266c78e6f11aab5750701d763491f7e07479a11ebec228b29433ad8`). Its answer is `RUN stage 4 without h512_s8_a`.

### The void session and the host

Session 1 was void, because all 35 samples had a load of the WSL machine above the limit of 0.5. The load stood at 3.0 from a restart of WSL on, while 0.05 threads were busy at most. No visible task was running or waiting. The start check looks at busy threads and passed, and the final check looks at the load. After another restart the load was watched for seven minutes before session 2, with a maximum of 0.31. What caused the constant load is not known.

Session 2 was the one repetition that the rules allow. A browser stayed open in both sessions by the owner's choice, although the plan asks for closed desktop applications. No host sample was disturbed. Session 2 took 20 minutes (15:12 to 15:32 UTC), with at least 14,943 MiB of free host memory.

## Stage 1, screening, 2027-01-01

**Both networks pass every rule of stage 1 that decides. The stage is closed.** The last step of one part had crashed on a fault of the analysis script. After the repair (#655) the three analysis commands of that part ran on its complete rows, checked by hash, in a run folder of the repaired commit. No position was searched again: the rule to start a part anew is for interrupted searches, and these had ended. The other three parts were carried over by hash.

| Part | Result | State |
|---|---|---|
| Registered suite, `h512_s8_a`, 1,100 searches | optional level passed, no severe miss, correctness `pass` | closed by the repaired analysis |
| Four threads, `h512_s8_a` | 50 searches, no failure | closed |
| Played endgames, `h512_s8_a` | 7 of 9 wins and 9 of 9 draws, against Classical's 7 and 8. No illegal move, no missing answer | closed |
| Fresh suite, all three evaluators, 4,610 searches | both networks pass all rules, correctness `pass` for all three | closed |

### Fresh suite: 1,500 mates

| | Classical | Empyrean I | `h512_s8_a` |
|---|---:|---:|---:|
| Solved at 1,000,000 moves | 1,468 | 1,478 | 1,478 |
| of them proved | 1,457 | 1,467 | 1,466 |
| of them adjudicated by Stockfish 19 | 11 | 11 | 12 |
| Not solved: refuted by proof | 1 | 1 | 3 |
| Not solved: unresolved | 31 | 21 | 19 |
| Mates in 2 and 3 (1,000), solved after the second search | 998 | 997 | 998 |
| of them proved | 997 | 997 | 997 |
| of them adjudicated | 1 | 0 | 1 |
| Severe misses among these 1,000 | 0 | 0 | 0 |
| Illegal moves, false mate reports, desyncs, searches without an answer, open mate reports | 0 | 0 | 0 |

"Unresolved" is about the move that was played: neither the prover nor Stockfish found a mate within the distance. It counts as a miss. No *report* of a mate stayed unresolved.

| Solved at first, by distance | Classical | Empyrean I | `h512_s8_a` |
|---|---:|---:|---:|
| Mate in 2 (602) | 600 | 600 | 600 |
| Mate in 3 (398) | 392 | 393 | 394 |
| Mate in 4 (221) | 212 | 213 | 214 |
| Mate in 5 (164) | 154 | 161 | 159 |
| Mate in 6 (115) | 110 | 111 | 111 |

| Rule against Classical | Limit | Empyrean I | `h512_s8_a` |
|---|---:|---|---|
| Aggregate: only Classical / only the network | | 5 / 15 | 10 / 20 |
| upper limit of the loss | below 1.5 % | -0.19 %, **pass** | -0.07 %, **pass** |
| Short mates: only Classical / only the network | | 1 / 0 | 2 / 2 |
| upper limit of the loss | below 1.0 % | 0.45 %, **pass** | 0.43 %, **pass** |
| Severe misses that Classical does not share | at most 3 | 0, **pass** | 0, **pass** |
| Severe misses that Empyrean I does not share | at most 3 | | 0, **pass** |

**Influence of the adjudication:** none of these results changes when only proved moves count. The upper limits are then -0.07 and 0.45 percent for Empyrean I, and 0.07 and 0.51 percent for `h512_s8_a`.

**Between the networks:** each solves 9 positions that the other does not. This suite shows no tactical difference between them.

**Reported and not deciding:** among the longer mates, Classical misses two severely (`fresh-0041`, `fresh-0142`), and both networks miss `fresh-0142`. With at most seven men (342 positions), Classical solves one position that `h512_s8_a` misses, and Empyrean I solves one that Classical misses.

The suite is used up. A later candidate needs a new one.

### Registered suite: 1,070 positions

Reported mates, by the rules of 2026-12-23. Classical's rows are the saved ones of the v0.10.0 qualification.

| | Classical | `h512_s8_a` |
|---|---:|---:|
| Known mates found, of 1,049 that decide | 732 | 778 |
| Found by this side alone | 29 | 75 |

- `h512_s8_a` still misses one short mate at 10,000,000 moves that decides, `mirror-4`. Its move wins by force, a mate in 3 by Stockfish 19, so the miss is not severe.
- `mates-60`, the severe miss of December in the build before v0.10.0, is found now. That failed verdict is about that build and stays as it is.
- `mates-438` is missed too. It is proven unreachable and was classed `diagnostic` in December, so it decides nothing.
- The level "default" of these older rules fails, as it did in December, because it allows no missed short mate. The fresh suite replaced it for this batch (section 4.2), and the old verdict stands as it is.

### The fault in the first part

The step that asks Stockfish about missed short mates ended with a broken pipe. Stockfish 19 refuses `mates-438` ("Unsupported position. Too many pieces for WHITE.") and ends itself. The script asked about every missed position, also about those that cannot decide. It does so every time, so a repetition of the part would stop at the same place.

The searches of `h512_s8_a` were complete by then. The repaired script leaves positions out that decide nothing. It was run once on a copy of the rows, and the rows were not searched again. Stockfish loads all 1,500 positions of the fresh suite.

A second fault is only in a printed table: `verdict.json` shows 997 proved short mates and zero for every other kind, because a counter was used up after the first kind. The tables above count `records.jsonl`. No rule reads that table.

### Time

From 12:38 to 13:29 UTC, 51 minutes, against an expected 1.5 to 2 hours and a limit of 4. Registered suite 2.5 minutes, four threads 4, endgames 25, fresh suite 18.

Passing the screening shows no gain in strength.

## Files

| File | Content |
|---|---|
| `stage1.zip` | `run/`: everything stage 1 wrote in the run folder, except the saved results of v0.10.0 and the folder of a local path in two files. `repaired-analysis/`: the verdict of the first part on the copy. `console/`: the times of each part and the error of the first one |
| `SHA256SUMS` | the files of `stage1.zip` as they are in it, and the originals of the two changed ones |
| `stage2.zip` | `session-2/`: the whole valid session. `session-1-void/`: the host record and verdict of the void one. `stage1-closure/`: the formal verdict of the first part with its provenance. `host/`: the state before both starts. The folder of a local path is left out |
| `SHA256SUMS-stage2` | the same for `stage2.zip` |
| `stage4.zip` | `blocks/`: games, logs, arguments, host records and checks of the eight blocks. `run/`: the verdict, the accepted memory and the frozen hash list. `host/`: two observations before the start. `recount/`: a second count from the game files alone. `campaign.txt`: the log of the campaign |
| `SHA256SUMS-stage4` | the files of `stage4.zip`. The process lists of the host are left out and named by hash |
