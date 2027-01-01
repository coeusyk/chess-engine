# Results of the default network assessment (Phase 26)

Registration: `168da0de457c876d676e626e423588ec59206ee7`, with the rules in [the plan](../../../superpowers/plans/2027-01-01-strength-cycle-after-v0100.md), section 4. All three evaluators run on the released v0.10.0 jar.

## Stage 1, screening, 2027-01-01

**Both networks pass every rule of stage 1 that decides. One part is not formally closed:** its last step crashed on a fault of the analysis script, and its result comes from the repaired script on a copy of the same rows.

| Part | Result | State |
|---|---|---|
| Registered suite, `h512_s8_a`, 1,100 searches | optional level passed, no severe miss, correctness `pass` | rows complete, **verdict from the repaired script** |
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

### What it means

| Question | After stage 1 |
|---|---|
| `h512_s8_a` as the replacement of Empyrean I | still eligible. Stage 2 and the match of stage 3 decide |
| `h512_s8_a` as a default candidate | passes the tactical, thread and endgame rules. Memory and start-up are open |
| Empyrean I as a default candidate | the same |

Passing the screening shows no gain in strength.

## Files

| File | Content |
|---|---|
| `stage1.zip` | `run/`: everything stage 1 wrote in the run folder, except the saved results of v0.10.0 and the folder of a local path in two files. `repaired-analysis/`: the verdict of the first part on the copy. `console/`: the times of each part and the error of the first one |
| `SHA256SUMS` | the files of `stage1.zip` as they are in it, and the originals of the two changed ones |
