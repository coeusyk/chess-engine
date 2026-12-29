# Position study of the unscored root fallback: preregistration

**Frozen before the run.** Written on 2026-12-28, committed with the sample and the scripts. When it was committed, neither build had been asked for an answer at any sampled position and no judge had scored one. Nothing below is a result.

Related: the [record of the change](2026-12-28-unscored-root-fallback.md) (PR #608, issue #601). The repository owner authorized this study on 2026-12-28, to be run in the cloud. It plays no game and times nothing.

## Question

A search that ends before it has scored a root move answers with the first generated legal move on develop, and with the root's first ordered move in the change. At positions from games, where that path is taken, is the answer of the change better than the answer of develop, as judged by a different engine?

## Builds and tools

| | Identity |
|---|---|
| Develop (reference build) | `a417664cbb9fcc1c828ae5528f7d7a8ea82a0dec`, UCI jar SHA-256 `f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1` |
| Change (candidate build) | engine sources of `e8e944375766f4d066a24f7c5b94d49d88160e4c`, UCI jar SHA-256 `23a3f6af16f95e546c9ae622ceda9dd2039e0b06d4f1d93dcbf9a673f04f517b` |
| Network | `networks/empyrean-1/empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Judge | Stockfish 17.1, official `stockfish-ubuntu-x86-64-avx2` binary, SHA-256 `7fecbc0b26454b62be5e3b237b58dc5666401b56e520aeb1b0bf8f53fa8f2ef3`, with its built in networks `nn-1c0000000000.nnue` and `nn-37f18f62d772.nnue`. Not committed |
| Java and Python | a JDK 21; python-chess 2.1.0 |

Both jars are built with `mvn -pl engine-core,engine-uci -am package -DskipTests`. The build is reproducible: a rebuild of `a417664c` gave the hash above, which had been recorded before. `Searcher.java` is the only main source in which the two builds differ.

## Sample

The rules are in `study.py sample`, and `study.py sample --check` rebuilds the committed file from the repository and compares it. The file is [positions.tsv.gz](2026-12-28-unscored-root-fallback-data/study/positions.tsv.gz): 1,400 positions, each with its start position and the whole move history.

**Source games.** Every PGN of [exposure-files.tsv](2026-12-28-unscored-root-fallback-data/exposure-files.tsv) marked `current` (builds with develop's clock limits), read by blob id and checked against the SHA-256 in that table. A game is taken when its `TimeControl` is `5+0.05`. A game is identified by its start position and its moves. Further copies of a game are dropped, and every game of `lab/g1/match.pgn` is dropped wherever it occurs (2,000 of them occur again in the record of 2026-12-25). 42,962 games remain, from 15 match records.

Two of the match files, those of the drawish endgame scaling SPRT and of the improving flag SPRT, are not on develop. They are reachable from the tags `archive/drawish-endgame-scaling-469` and `archive/improving-ply2-468`. Rebuilding the sample also needs the tag `archive/lab-g1-clock` (the branch `lab/g1-clock` until 2026-12-29) and `origin/research/no-increment-clock-limits`.

**Positions examined before are excluded**, by placement, side to move, castling rights and an en passant square that can be used, in whatever game they occur. A position counts as examined when it is part of `lab/g1/match.pgn`, on which the change was chosen and tested, or when a study file, test, fixture or tool writes it down:

| Source | Positions |
|---|---|
| Every position of every game of `lab/g1/match.pgn` (blob `299eec53`). This covers the 429 of D4, the exploratory study, the 422 of the separate verification run and the poll counts on that match | 224,556 |
| FEN strings in the record of this change and its data folder, as of `e8e94437` | 202 |
| FEN strings and replayed games of the clock study's data, as of `334f0e09` | 6,564 |
| FEN strings of the two test files of the change, and the start position | 5 |
| [excluded-outside-repository.epd](2026-12-28-unscored-root-fallback-data/study/excluded-outside-repository.epd): files that were never committed, namely the verification run, the position sets behind the other poll counts, and the case and fuzz files of later reviews that hold a position the draw could have taken. The file lists them with their hashes | 45,646 |
| [excluded-committed.epd](2026-12-28-unscored-root-fallback-data/study/excluded-committed.epd): the study files, tests and tools of the repository on every branch and tag | 66,175 |
| In all (the sources overlap) | 335,147 |

**The last row** is written by `study.py examined`. It reads the history of the commits in [examined-commits.txt](2026-12-28-unscored-root-fallback-data/study/examined-commits.txt), which were every branch and tag on the remote on 2026-12-28. It takes every file that is not a PGN game record, through gzip and zip, and in it every FEN or EPD and every position reached by the UCI moves on the same line. Of those it lists the ones that occur at an eligible move of a source game, since no other can change the draw: 66,175 of 325,920 such positions. Most of them are in the two PGN diagnostics files of the drawish endgame scaling SPRT and of the improving flag SPRT. Those files are annotations taken from the PGN comments, and as far as they were read no engine was asked about them. They are excluded with the rest, so that no judgement about which file counts is needed. Commits that were not yet published when the file was written held no further position.

**What the exclusion does not catch:** a position a study named only by game and move number, apart from those of `lab/g1/match.pgn`; moves written on another line than their position; positions written in SAN or in a picture; positions played in a match, which every sampled position is; and work that was never committed and is not among the files listed.

**Eligible move.** A Vex engine is to move, at least two half moves have been played, the clock of the side to move is below 400 ms, there are at least two legal moves (a forced move cannot change), and the position is not excluded. The clock is rebuilt from the printed move times: it starts at 5,050 ms (Cute Chess adds the increment before the first move), and each move takes off its printed time and adds 50 ms. A move without a printed time is charged 1 ms, a book move nothing. The printed times are rounded, so this clock is approximate. It only selects positions.

**Draw.** Every order is the order of SHA-256 over the salt `vex-608-position-study-2026-12-28` and the item. Match records are ordered that way and visited in turn, one position per visit. In its visit a record goes down its games, in hash order, to the first game whose opening (start position) has not been drawn yet and that has an eligible move; of that game's eligible moves the one with the lowest hash is taken. A position is taken once. A record with no such game left drops out of the rotation, and the others go on, so no match dominates and a short one gives what it has. Only if the records run out before 1,400 does a second pass allow an opening again. It did not come to that.

**What came out.** 1,400 positions from 1,400 games and 1,400 distinct openings. Records give 102 or 103 each, except the three that ran short of openings or games: the SPSA defect confirmation (16), the segmented SPRT drill (72) and the SPSA end match (87). Rebuilt clocks run from 84 to 399 ms with a median of 308, and positions come after 106 to 457 half moves (median 155). [sample-report.txt](2026-12-28-unscored-root-fallback-data/study/sample-report.txt) has the counts per record.

**Other uses of these games.** They are the games of SPRTs, screens and tuning runs of other changes: the PV node table change, the SPSA runs, drawish endgame scaling, the improving flag, the evaluation candidates, the v0.8.1 release, the segmented SPRT drill, the preCLOP stage, the two network matches and the mate verification screen. The clock study read move times from the two screens of the last of these, and this record counted unscored moves in all of them. A study that asked a build about a position and wrote the position down is covered by the exclusion above. The change was chosen and tested on `lab/g1/match.pgn` only. The games were played by builds close to develop, which is the kind of position the question is about.

## Answers

Each build answers in one process per evaluator (Classical and Empyrean I) and per budget N of the earlier search (2,000 and 50,000 nodes). These are the four cells.

Options, fixed: Hash 16 (as in the matches), Threads 1, PawnHashSize 1, MultiPV 1, Ponder, OwnBook and SyzygyOnline false, no SyzygyPath, Contempt 0, NnueDebug false. For Empyrean I: EvalFile set to the network above, EvalType NNUE, StrictNnue true. The JVM runs with `-Xmx512m -XX:ActiveProcessorCount=1 --add-modules jdk.incubator.vector`.

For each position:

1. `ucinewgame`, `isready`.
2. `position fen <start> moves <all but the last two>`, then `go nodes N`. This leaves in the table what an earlier search of the same side would leave. A position with one legal move there is answered without a search, as in a game.
3. `position fen <start> moves <all>`, then `go nodes 1`. A budget of one node ends the search inside the first root move, before anything is scored. The `bestmove` is the answer.

**The case is exercised** when step 3 prints no `info` line with a score. A search with a score would by construction answer alike in both builds, since the change touches only searches without one. Such a position would stay in the denominator with a paired difference of zero and, for the share of large losses, with develop's loss for both builds, and the number of them would be reported. None is expected. If the two builds answered differently in such a case, the run would contradict D3 of the record and give no verdict.

**Table held a root move.** UCI does not say this. `TableProbe.java` repeats the two searches through the public API of each jar, with the same table size, generation steps, quiet history, evaluator and node budgets, and reads the table between them. Its answers and earlier moves are compared with those of the UCI run, and the report counts every difference, and also every case where the probes of the two jars disagree about the table. It serves a report and no criterion.

## Judge

Stockfish 17.1, one process per worker, `Threads 1`, `Hash 64`, no tablebases, other options at their defaults. Before every search: `ucinewgame` and `isready`, which clear the table and the histories. The position is given with its whole game history. The budget is **`go nodes 1000000`** for every search.

For each position, every distinct move among its eight answers (two builds, two evaluators, two values of N, with equal moves counted once) is searched on its own with `searchmoves`, and one free search gives the reference. The judge is given the position and the moves. It does not know which build or cell a move came from. Its searches run one move at a time in the order of the move names.

The score of a search is that of the last `info` line with `multipv 1` that is not a bound; if every one is a bound the last is taken and counted. It is capped at **1,000 cp** either way, and a mate score is put at the cap with the sign of the side that mates. The reason: the cap limits what one position can add to the mean to 2,000 cp, and it keeps differences among moves that both win or both lose by far (a mate against +15, say) out of the verdict. Sensitivity to the cap is reported.

### How the budget was chosen

A pilot on 120 positions of D4, which were examined before, on which develop and the change had answered differently in D4. It scored both moves and a free search at five budgets and at 5,000,000 nodes as the reference. `study.py pilot` repeats it; its output is [pilot.txt](2026-12-28-unscored-root-fallback-data/study/pilot.txt), its scores [pilot-scores.tsv](2026-12-28-unscored-root-fallback-data/study/pilot-scores.tsv).

| Judge nodes | Mean difference | Mean absolute error against 5,000,000 | Correlation with 5,000,000 | Severe class agrees | Large loss class agrees | Mean depth |
|---|---|---|---|---|---|---|
| 100,000 | 93.9 | 66.0 | 0.958 | 119 of 120 | 237 of 240 | 23.6 |
| 250,000 | 105.0 | 58.4 | 0.952 | 119 of 120 | 238 of 240 | 27.8 |
| 500,000 | 112.4 | 47.4 | 0.957 | 120 of 120 | 238 of 240 | 32.1 |
| 1,000,000 | 120.6 | 28.1 | 0.975 | 120 of 120 | 239 of 240 | 38.5 |
| 2,000,000 | 122.9 | 14.6 | 0.989 | 120 of 120 | 240 of 240 | 45.7 |
| 5,000,000 | 133.8 | | | | | 56.8 |

Errors are of the paired difference, in cp. Severe class: whether the difference is 300 or more either way. Large loss class: whether an answer loses 300 or more against the free search.

1,000,000 was chosen. At that budget the severe class agreed with the reference on all 120 positions and the large loss class on 239 of 240 answers. The judge's error in the paired difference had a standard deviation of 97 cp against a spread between positions of 432 cp at the reference budget, so it adds about 5 percent to the variance of the mean. Twice the budget would halve the mean absolute error and take twice the time. The mean difference grew with the budget, from 120.6 at 1,000,000 to 133.8 at 5,000,000: the chosen budget understates a gain on these positions rather than overstating it. The spread of the difference on these 120 positions, about 400 cp at 1,000,000, puts the standard error of the mean over 1,400 positions near 11 cp. All of this is from old positions on which the two builds had differed, so it says nothing certain about the sample.

## Analysis

`study.py run` computes all of it. For each position and cell, with c the capped score:

- paired difference d = c(move of the change) minus c(move of develop); zero when the moves are equal;
- loss of an answer = max(0, c(free search) minus c(move)).

### Primary, in each of the four cells

1. The mean of d over the 1,400 positions, with its **one sided 95 percent lower bound**: mean minus t(0.95, G-1) times the standard error clustered by opening, where G is the number of openings. With one position per opening, as drawn, this is the ordinary t bound. It was chosen over a bootstrap because it has no random part, and because with 1,400 positions and values bounded by the cap the mean is close to normal. A cluster bootstrap (10,000 replicates, seed 608) is printed beside it and decides nothing.
2. The share of answers that lose **300 cp or more** against the free search, for both builds.

**PASS** only if in every one of the four cells the lower bound of the mean difference is above zero and the change's share is not larger than develop's. All four have to hold, so no correction for four looks is made.

**FAIL** in any other case. It means that this sample and this judge do not show the ordered answer to be better at these positions in every cell. The result is recorded with its numbers. **No second sample is drawn**, and no rule, budget, cap or threshold is changed after an answer has been seen. The change stays unmerged and what happens to it is the owner's decision.

**No verdict** (INVALID) if an answer or a judge score is missing, if develop gives an illegal answer, or if a scored search answers differently in the two builds. A step that fails for a technical reason (an engine hangs and is killed after 900 s, a process dies) is run again with the same frozen files: every search has a node budget and one thread, so it gives the same answer. An illegal answer of the change is a FAIL, without figures. A change to a frozen file after any answer at a sampled position has been seen voids the study.

### Reports that decide nothing

For each cell:

- the number of equal moves, and of positions where the change scores better, equal and worse, and quantiles of d;
- **severe regressions**, positions where the change's move is 300 cp or more below develop's: count, exact (Clopper and Pearson) 95 percent interval and the list, and the same for severe improvements;
- the difference of the two shares of large losses, with a 95 percent interval;
- positions where the table held a root move, and where it did not;
- positions already decided (the free search at 500 cp or more either way) and not decided;
- the caps 500, 2,000 and 3,000;
- the mean difference by match record.

And for the run: all severe regressions and severe improvements are searched again at **4,000,000 nodes** (the free search and the two moves of each severe case), with the number that stay severe and the number that change sign. Also the number of single move searches that score more than 100 cp above the free search, the number of bound scores and the number of probe rows that differ from the UCI run.

## Limits, written before the run

The study shows the quality of the answer when the path is exercised, as judged by Stockfish at a fixed node count, on positions from Vex's own games at 5+0.05 with less than 400 ms on the clock.

- It gives **no Elo** and no expected score.
- It gives **no frequency**: how often a game reaches this answer is not studied here.
- It says **nothing about games lost on time**, and it times nothing. Node budgets stand in for time.
- It **does not satisfy the match policy**. The [testing policy](../strength-testing-policy.md) binds a search improvement to a match, and no result here changes that.
- It **does not cover the cold first move** of a process, the one case of an unscored answer seen in the committed games with an increment. Here the table holds an earlier search and the positions are late ones.
- No game without an increment is behind these positions. No such game has been committed.
- The judge is one engine at one budget, not the truth about a position. A capped difference of two searches of 1,000,000 nodes is a noisy measure of one position; it is meant for the mean and the shares.

## Running it

One command, from a checkout that holds the published frozen commit, with develop's and the change's jars and the Stockfish binary at hand:

```
python3 docs/engineering/investigations/2026-12-28-unscored-root-fallback-data/study/study.py run \
    --frozen-commit <commit that added this file> \
    --stockfish <stockfish-ubuntu-x86-64-avx2> \
    --reference-jar <develop jar> --candidate-jar <change jar> \
    --out <new directory outside the repository>
```

Before anything runs it refuses unless every file of [SHA256SUMS](2026-12-28-unscored-root-fallback-data/study/SHA256SUMS) is unchanged, the two jars, the network and Stockfish have the hashes above, python-chess and Java are the versions above, the frozen files equal those of the given commit and that commit is on `origin/fix/unscored-root-fallback`. It runs at most three processes at a time. The result is `result.txt` in the output directory.

Expected run time on the 4 core container used to prepare it, with three processes and other work on the machine: about an hour and a half. The judge takes roughly half an hour (about 6,200 searches of 1,000,000 nodes), the answers and the table probe under half an hour together, and the repeat about half an hour if a third of the positions have a severe case, as 8 of the 24 old positions of the check did. These are estimates from the pilot and the check, not a measurement of the study. A run that stops can be started again with the same command: finished parts are kept.

The command needs python-chess 2.1.0 and a JDK 21. The branches and tags named under "Sample" are needed only for `sample --check`, and the commits of `examined-commits.txt` only for `examined --check`.

## Checks of the scripts

`study.py test` was run on the frozen scripts before the commit, on D4 positions and planted cases only. No sampled position was given to an engine or a judge.

- Planted cases on made-up scores: identical answers give a difference of zero; an illegal answer of the change fails and one of develop gives no verdict; a missing answer, a missing judge score and a missing free search give no verdict; mate scores are put at the cap with the right sign; a scored answer stays in the denominator with difference zero; a larger share of large losses fails although the mean is better; no difference fails; the clustered standard error, the t quantiles and the exact intervals match reference values.
- The whole pipeline on 24 positions of D4 with the two jars and a judge budget of 100,000 nodes: it ran from answers to verdict; no `go nodes 1` search printed a score; the probe's answers and earlier moves equalled the engine's in all 192 rows; the same rows came out in the reverse order and from a fresh process per position; the judge gave the same rows in another order and with another split into files; a mate score of the judge was read.
- Refusals: the registered inputs are accepted, a jar with one byte appended is refused, and so is a file that differs from `SHA256SUMS`.

The planted cases also cover the reading of positions and moves from a file.

The verdict of the 24 position check is not evidence about the change and is not reported as such. The pass rule, the cap and the thresholds were in the script before any judge had scored anything for this study. After the first run of the checks, and before the freeze, the following changed: the report labels; one reference value of a check, which was wrong; an illegal answer of the change became a failure instead of no verdict; the repeat now searches the two moves of each severe case instead of every answer of the position; the pilot table gained its two spread columns; the refusal checks were extended; the sources in the exclusion file are named differently (its positions are the same); and the pilot's reference budget was set to 5,000,000 nodes.

## A first draw that was replaced

A first version of this registration (commit `7730c0e3`, never published) excluded less: the files of this record, of the clock study and of the uncommitted work of that time. A review of it, before any run, found that its sample still held positions that earlier studies had written down and searched. The rule above replaced that one, and the draw was repeated with the same salt. 1,306 positions are the same and 94 are not. No build had been asked for an answer at any position of either draw and no judge had scored one, so nothing about the result of the study was known when the rule changed. Pass rule, cap, budget and thresholds did not change.
