# Local Syzygy tables: survey, proof of concept and recommendation

2026-12-29, for #524. Vex lists the option `SyzygyPath` and ignores it. This record says what it takes to make it work, what a bounded proof of concept shows, and what is recommended. Nothing here is merged and no match was played.

**Two stages, decided by the owner on 2026-12-29.** Acceptance for production is split:

| Stage | What | Where |
|---|---|---|
| 1 | the decoder, `SyzygyPath` and the ranking of the root moves | this branch, `feat/local-syzygy-root`. Its own checks are under [Stage 1](#stage-1-the-root-alone) |
| 2 | probing inside the search | `feat/local-syzygy-probing` (#621), with its code, tests and evidence. Not part of this change |

The sections after "Stage 1" were written for the proof of concept, which has both. What they say about probing inside the search holds for that branch only.

## Stage 1: the root alone

### What a user gets

- `SyzygyPath` opens the folders (`;` between them on Windows, `:` elsewhere) and answers with one `info string` that counts the files. An empty value closes them. A path with distance files alone, without any win, draw and loss file, is not used.
- **In a position the tables hold, without castling rights, only the moves of the best rank are searched.** With distance files (DTZ) every move that still wins under the fifty-move rule ranks alike, until a position has repeated. From then on only the fastest are left. With win, draw and loss files alone the result is kept and progress is not promised. `Syzygy50MoveRule` off does not change the ranking when distance files are there.
- **The score shown is the one of the search and not the one of the tables.** A drawn root can show a number other than 0, and a won one an ordinary number. Mate scores stay what the search proves. No table score enters the transposition table or the search.
- `searchmoves` is ranked among the moves it lists. `go mate` is not ranked at all. MultiPV shows only the moves that are left.
- **Outside the tables nothing changes.** The best capture into a won table position is not seen as such before it is played. That is stage 2.
- With the option empty the search is the one of develop.

### What was checked again for this stage

| Check | Result |
|---|---|
| Suites | engine-core 1,228 and engine-uci 232 tests on develop `1a05a684` with #619, no failure |
| Bench at depth 13, option empty | 4,119,334 nodes (Classical) and 4,010,286 (Empyrean I), equal to develop |
| Eleven planted faults | ten are caught by a named test. That helper threads get their own prober is caught by none, because helpers only feed the shared table and no output depends on it |
| Translation against the C source, by a second reader with separate programs | constants and index tables equal by value; the encoding equal for all 3,002 materials of 3 to 7 men (450,300 cases); the bit decoder with codes of up to 32 bits (800,000 probes). Read on the proof of concept `2671db3f` |
| **The packaged engine of this stage** (`c596e5e0`, jar `f04a7857`) against Fathom `c9c6fef0`, by the same programs | every legal position of the five 3-man fixtures (3,891,168), every en passant position of KPvKP and the ones before them (179,696), 156,076 more of KPvKP, and 885,188 random positions of the 40 official tables of 3 to 5 men. Values and about 5 million root rankings at clocks of 0, 1, 4, 50, 98, 99 and 100, with and without a repetition, with the rule on and off. **No difference** ([programs and result](2026-12-29-local-syzygy-probing-data/stage1/fathom)) |
| 4,000 damaged table sets | nothing thrown, nothing hung |

### Windows and Linux, both evaluators

One script ran the packaged engine over the same 40 official files of 3 to 5 men (48 MB, [hashes](2026-12-29-local-syzygy-probing-data/stage1/tables.sha256)) on native Windows and on Linux (WSL2). The 1,010 positions are errors of the [endgame census](2026-12-29-endgame-error-census.md) with their game history, and the tables say which moves keep the result. **All checks pass on both, and the 4,050 recorded lines of answers are the same on both.** Outputs: [Windows](2026-12-29-local-syzygy-probing-data/stage1/windows.txt), [Linux](2026-12-29-local-syzygy-probing-data/stage1/linux.txt).

| | Windows | Linux |
|---|---|---|
| Moves that keep the result at depth 6, without tables, Classical and Empyrean I | 280 and 828 of 1,010 | the same |
| The same with tables | 1,010 and 1,010 | the same |
| Start to `uciok`, median of 20 | 174 ms | 286 ms |
| `setoption name SyzygyPath` to `readyok`, 40 files | 11.6 ms | 11.5 ms |
| Memory resident, Classical, without and with tables | 448 and 465 MiB | 354 and 362 MiB |
| Memory resident, Empyrean I, without and with tables | 482 and 493 MiB | 361 and 410 MiB |

The positions are errors, so the share without tables says nothing about play in general. The check also covers `searchmoves` with a losing move alone, `go mate`, `go movetime`, a won ending that must not repeat a third time, two folders with spaces in their names, a missing folder, one without tables, damaged files, and the closing of the tables.

**Cost, native Windows:**

- **Ranking a root:** median 40 microseconds and at most 1 ms over 1,013 roots with 14 moves on average, once the files are open. The first root after the start took 9.8 ms. Only a root that the tables hold pays this, once a move.
- **An ordinary search with the tables open** gives the same moves, scores and nodes in all 28 bench positions with more than 5 men. The median paired time ratio over seven rounds is 0.985 (Classical, 0.979 to 0.987) and 1.009 (Empyrean I, 1.002 to 1.016). Each side is one process, so a small constant difference like these belongs to the two processes and not to the tables.
- **With the option empty,** time to depth 13 against develop `1a05a684` is 0.986 (Classical) and 1.011 (Empyrean I) in the regression gate, with equal nodes: PASS. It was measured with the final build `c596e5e0`. The first build of the stage had 0.991 and 1.004 against `da1ae749`.

**Repeated with the final build** (`c596e5e0`, which has the fixes below, the bounded online request of #619 and the draw rules of #625): all 22 checks pass on both systems, the answers are again the same on both, and all 1,010 positions keep their result with tables ([Windows](2026-12-29-local-syzygy-probing-data/stage1/windows-final.txt), [Linux](2026-12-29-local-syzygy-probing-data/stage1/linux-final.txt)). 14 of the 4,050 lines differ from the first build, 8 of them without tables. They belong to four positions with halfmove clocks of 90 to 96, where #625 changes the search. The figures above are those of the first build. With four threads all of 253 positions keep their result with each evaluator (Linux, first build).

### Independent review

Gemini Helium at high effort read the stage without running it and found nothing blocking.

| Finding | Disposition |
|---|---|
| Material: with win, draw and loss files alone, a cursed win that lets the opponent repeat was not ranked down | corrected, with a test that was red |
| Material: `Syzygy50MoveRule` off does not change the ranking when distance files are there | left. Fathom ranks the same way. The rule of the stricter case is used, so a win is kept, and what is dropped is a win that needs more than 100 half moves. Stated above |
| Material: missing tests (clock 99, the losing side, the rule switched off, both options set) and one test that proved nothing | added, and removed |
| Minor: a damaged header could overflow a position or use up the stack | refused now, with tests |
| Minor: stale comments and two gaps in this record | corrected |

A second, focused review covered what changed afterwards and the merge with #619. Nothing blocking or material was found in this stage. It confirms that neither of the two new bounds can refuse a sound table, and that open local tables never ask the network, also for a position they do not hold. One needless search for a repetition behind a failed probe is gone.

### Found and fixed

- **The fastest win could walk into a repetition.** Once a position has occurred twice, the ranking of Fathom and Stockfish leaves only the fastest wins. The tables know no history, so that move can lead back into the shuffle, where the opponent completes the third occurrence. In 2 of 1,010 real positions from the endgame census the only move left was one of these, and the search itself scored it 0. A winning move that lets the opponent repeat for the third time now ranks just above the draws, so another win is played when there is one. Comparing with Fathom could not show this, because it does the same.
- **A table file that is cut short while the engine has it open ended the search thread** with an `InternalError` of the virtual machine, and every later `go` answered with the first legal move. Now the probe fails and the search goes on. Fathom would crash there. Windows does not let a mapped file be cut short.

### Limits of stage 1

- Files of 2 GiB or more are skipped without a message. No table of up to 5 men is that large. When a distance file is skipped and its win, draw and loss file is not, the ranking promises no progress.
- The checksum of a table is not read, as in Fathom. A damaged byte inside a table can give a wrong value.
- `SyzygyProbeDepth` is listed and does nothing, as on develop. It belongs to stage 2.
- Tables of 6 and 7 men were not run. For them only the encoding was compared.
- The notice of Fathom is in the engine jars, in `licenses/` and in the sources. It is not in the jar of the REST module, which contains no licence file at all today and is not released.

### Qualification

By [the testing policy](../strength-testing-policy.md):

- **With the option empty** the change is tree preserving, kind 1: equal nodes, moves and scores, and the native time to depth gate. No match.
- **With tables** it changes moves only in positions the tables hold, where the kept moves are provably no worse than any other. No match of this project sets `SyzygyPath`, and Vex ships no tables, so no match would exercise it. None is required for acceptance as an option that is off by default. A match would be needed to claim strength, which is not claimed.
- **What binds** is the resource row of the policy (start, memory, time losses, threads) and the owner's decision.

## Recommendation of the proof of concept

Implement it (option 3 of #524), in the size of this proof of concept and in two decisions.

1. **Take the decoder and the ranking of the root moves.** They are exact, they can be checked against two independent programs, and they do nothing while the option is empty. This settles #524: a user who sets the path gets the tables.
2. **Decide on probing inside the search by itself.** It is in the branch because the hook for it already existed in the search and was wrong. It changes the tree only when tables are open. Whether it gains strength was not measured. `LocalSyzygyProber.allowsInteriorProbing` returning `false` turns it off in one line.

If neither is wanted soon, option 1 of #524 (stop listing the option) is the honest state. The present one is not.

Expect correct endings from it, not Elo. In the committed games, play in endings of 5 men or fewer changed the result in less than one percent of the games (`2026-12-29-endgame-error-census.md`, in its own pull request).

## Existing implementations

All of these were read in source. No third-party Java prober was run.

| Candidate | Licence | Why not |
|---|---|---|
| Piazzolla 1.1.4 (Java) | BSD by its pom, no licence file, derived from other code | needs Java 25, keeps the probe state in instance fields, returns a draw for a missing table, reads wide distance maps wrongly |
| JCB 1.16.0 (Java) | MIT, without Fathom's notice | tied to its own board, allocates at every node, needs the distance tables for win, draw and loss |
| syzygy-bridge (JNI) | MIT | last change 2019, cannot load from inside a fat jar |
| Bagatur (JNI) | EPL | licence does not fit a GPL jar, gives up on en passant |
| DroidFish (JNI) | GPL | only a front for native code |
| Fathom through JNI of our own | MIT | works, but adds a C toolchain, a library per platform and changes to the release |
| Fathom through the foreign function interface | MIT | a preview feature in Java 21 |

Fathom itself (C, MIT, 2,715 lines with parts that are not needed) is the reference that most engines use. The proof of concept translates its decoder to Java and lets Vex's own move generator do the captures. If a pure Java decoder is ever unwanted, the JNI route over the same source is the fallback.

## What was built

| Part | Production lines | What it does |
|---|---|---|
| `SyzygyTables`, `SyzygyProbe` | 925 and 214, a large part index tables | open, map and decode the files, one probe object per thread |
| `LocalSyzygyProber` | about 130 | rank the root moves, answer the probe inside the search |
| `Searcher`, `Board`, `SyzygyProber`, `WDLResult`, `UciApplication` | about 180 | the conditions below, `hasRepeated`, the option |

- **At the root** the tables rank the moves as Fathom's `root_probe_dtz` does, with the halfmove clock and the repetitions of the game, and only the best rank is searched. So mate scores, `searchmoves` and the clock work as always. MultiPV shows only the moves that are kept. A `go mate` search is not ranked at all, because the shortest mate can start with a move the ranking drops. Without distance files the root falls back to win, draw and loss, which keeps the result and shows no progress.
- **Inside the search** a position is probed only at a halfmove clock of 0 and without castling rights. A win is a lower bound and a loss an upper bound, both adjusted by the ply, and the table score goes into the transposition table the way a mate score does.
- **The fifty-move rule** makes cursed wins and blessed losses draws, or wins and losses when `Syzygy50MoveRule` is off.
- **A missing, truncated or foreign file is a failed probe.** It is never a draw and never ends the engine. Other tables keep working.
- **The online prober keeps its path.** Local tables win when both are set. The two share only the interface.
- Both evaluators take the same code path. The tables are read before the evaluator is asked.

### Why the old hook could not just be connected

The search has had a probe below the root since early on, and no prober ever used it. With exact answers plugged into it as it stands on develop:

- won endings became draws. King and rook against king ran into a threefold repetition after 78 plies, because every winning move had the same score,
- mates in two were no longer seen,
- positions at clock 98 that are draws were scored as wins.

The root answer of the online prober had four defects of its own. They are fixed on `fix/syzygy-root-answers`, each with a test, because they affect users of `SyzygyOnline` today.

## Checks

**What the acceptance of stage 1 rests on.** The table below was made with the proof of concept. Its nine raw logs were ignored by git at first and are in [`706a5450`](https://github.com/coeusyk/chess-engine/tree/706a5450b32a5065d0febc61ab58f2adc727315e/docs/engineering/investigations/2026-12-29-local-syzygy-probing-data/decoder), with their hashes checked. Five of them (`diff_fake`, `diff_fathom`, `diff_official3`, `diff_python` and `diff_wide_java`) were written before the decoder was committed, and that the measured code equals the first commit was not recorded. So stage 1 does not rest on them. It rests on the comparison of its own packaged engine with Fathom, see [Stage 1](#what-was-checked-again-for-this-stage).

| Check | Reference | Compared | Different |
|---|---|---:|---:|
| Win, draw, loss and distance, 78 tables | python-chess | 177,895 positions | 0 |
| The same | Fathom | 177,895 positions | 0 |
| of these with an en passant capture | | 7,862 | 0 |
| of these cursed wins or blessed losses | | 546 | 0 |
| 10 tables of 5 men with pawns on both sides | python-chess | 64,531 positions, 23,987 with an en passant capture | 0 |
| Second check, own code: every legal position of KPvKP, KPvK, KQvK and KRvK | Fathom | 17,157,580 positions | 0 |
| Second check: random positions, 105 tables | Fathom | 1,575,000 positions | 0 |
| Root moves kept, distance ranking | Fathom | 8,600 positions | 0 |
| The same after a repetition | Fathom | 5,428 positions | 0 |
| Root moves kept, only win, draw and loss files, rule on and off | Fathom | 8,600 each | 0 |
| Wide distance maps, on rewritten tables because no small table has one | the narrow originals | 177,895 positions | 0 |

The second check also found no wrong answer in 1,440,000 comparisons by 8 threads on cold tables, no change to the board in 229,393 probes, no memory allocated by a probe once its tables are open, and no value caused by a truncated file in 10.9 million probes of 21,800 damaged ones. A damaged byte inside a table can give a wrong value, as in Fathom, because the checksum is not read.

For the search it played and scored positions where the full tables know the answer: 1,500 roots with 5 men and only smaller tables, 1,200 with 6 men, and 60 games. No table win or loss was false. One mate claim was, and develop makes it too. It is the fifty-move gap in quiescence that has its own fix (`2026-12-29-quiescence-fifty-move.md`).

The bench at depth 13 has develop's node counts on all 31 positions with both evaluators when the option is empty.

The 200 committed four-man positions, 20,000 nodes a move, against an opponent that plays the longest table defence:

| | Classical | Empyrean I |
|---|---:|---:|
| Won, without tables | 115 of 150 | 109 of 150 |
| Won, with tables | 150 of 150 | 150 of 150 |
| Drawn positions held, without | 48 of 50 | 45 of 50 |
| Drawn positions held, with | 50 of 50 | 50 of 50 |

These do not compare with the committed 128 and 119 wins, which used 200,000 nodes, or with the 34 held draws, where Stockfish attacked. The four failed endings of the pilot of 2026-12-15 are held or won with both evaluators. Bishop and knight against king, which develop converts in 0 of 25 positions, is won in 25 of 25 with both.

All of these start inside the tables, so the root ranking decides them. For probing inside the search the second check played 60 won positions with 5 men and tables of only 3 and 4: 60 were won, against 52 on develop.

## Cost and distribution

- **Files.** Vex ships none. The tables up to 5 men are 378 MB (win, draw, loss) and 561 MB (distance), those with 6 men 68.2 and 81.9 GB, by the generator's own documentation. A tester downloads them.
- **Memory.** Files are mapped when first used. Opening 186 files added less than 1 MB. After six searches 15 files with 31 MiB were mapped.
- **Probes** were rare except in the smallest endings: 30 to 81 per 1,000 nodes entered with 6 and 7 men and below 5 with 8 or more. Nothing was timed on a machine that allows it, and a cold disk was not tried. A table win in the search window switches off forward pruning for the other moves. On 30 positions with such a score, depth 10 took 2.4 times the nodes of develop, at worst 15 times.
- **Platforms.** It is Java and the file mapping of the JDK. It ran on Linux only. On Windows a mapped file stays locked until the memory is collected, so replacing tables while the engine runs can fail.
- **Licence.** Fathom's notice is in the sources, in `licenses/`, in `NOTICE` and in the jar. The fixtures are six tables of 3 and 4 men, 326 KB, from python-chess.
- **6 men** should work and was never run, because no such table was available. Files of 2 GiB or more are refused, which matters for some of them.

## Limits and open points

- **Corrected after the second check:** `go mate` could miss a mate after a repetition, a damaged file could give a distance of 2147483647, and no committed test reached the 16 bit distance maps or the cursed values. Each has a test now.
- **The merge with develop needs care, and it is done here.** The root fallback of #608 has to order the kept moves, and the rule of #609 that a table score is no strength has to start at the ply-adjusted boundary. Git marked only the first. With both resolved wrongly all tests still passed, so each has a test now.

- **No strength and no speed was measured.** With tables the tree changes on purpose, so this is an improvement by the testing policy and needs its decision.
- The score shown is the one of the search. A drawn root can show a number other than 0, and a table win inside the search prints as a very large centipawn value.
- `tbhits` is not reported. `docs/ccrl-submission.md` still says that local files are not read, which is true for the released version.
- A table score in the transposition table is reused at a higher halfmove clock as far as `fiftyMoveSensitive` allows. Stockfish is stricter.
- The code was written and checked by agents of one model family. The references are independent programs, the reading of the code is not. A review by Gemini Helium is outstanding.

## Records

[Data folder](2026-12-29-local-syzygy-probing-data/README.md)
