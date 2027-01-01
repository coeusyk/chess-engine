# Position study of the unscored root fallback: result

Date: 2026-12-28. **Verdict: PASS under the frozen rule, in all four cells.**

The rule, the sample, the judge, its budget and the analysis are in the [preregistration](2026-12-28-unscored-root-fallback-study.md). None of them changed after the freeze. The change under test is described in the [record of the change](2026-12-28-unscored-root-fallback.md) (PR #608, issue #601).

## What ran

The study ran once, on 2026-12-28 from 10:47 to about 11:38 UTC, on the 4 core container, from the published frozen commit `374ae5ac`. It compared the jar of develop `a417664c` with the jar of the change's engine sources (`e8e94437`) on 1,400 positions from 1,400 games of committed 5+0.05 matches, each with less than 400 ms of rebuilt clock. Stockfish 17.1 scored every distinct answer of a position at 1,000,000 nodes. No game was played and nothing about the engine was timed.

The first registered sample was replaced before any run. It claimed to hold no position examined before, and it did (commit `7730c0e3`). The frozen sample differs from it in 94 of 1,400 positions. No build had been asked for an answer at any position of either draw, and no judge had scored one.

Two sentences of the preregistration need a correction. It stays as frozen.

- It calls `7730c0e3` "never published". It was written before that commit was pushed, and the words no longer hold. `7730c0e3` is the parent of `374ae5ac` and reached the branch with it, in one push, before the run. GitHub records that push at 10:47:25 UTC, and the run's manifest gives 10:47:33 as its start.
- Its run command asks for the "commit that added this file". That commit is `7730c0e3`, whose frozen files are those of the replaced draw. The run named `374ae5ac`, the commit that revised them.

## The four cells

A cell is an evaluator and a node budget of the earlier search, two plies before. A difference is the score of the change's move minus the score of develop's move, capped at 1,000 cp either way before the subtraction. A large loss is an answer 300 cp or more below the judge's free search. A severe regression is a position where the change's move scores 300 cp or more below develop's, and a severe improvement is the reverse. Intervals of the severe shares are exact 95 percent intervals.

| | Classical, 2,000 | Classical, 50,000 | Empyrean I, 2,000 | Empyrean I, 50,000 |
|---|---|---|---|---|
| Mean paired difference, cp | 113.87 | 157.67 | 109.96 | 145.36 |
| One sided 95 percent lower bound, cp | 97.68 | 141.73 | 93.69 | 129.00 |
| Large losses, develop | 350 (25.00%) | 350 (25.00%) | 350 (25.00%) | 350 (25.00%) |
| Large losses, change | 161 (11.50%) | 75 (5.36%) | 162 (11.57%) | 99 (7.07%) |
| Severe regressions | 72, 5.14% (4.05 to 6.43) | 37, 2.64% (1.87 to 3.62) | 66, 4.71% (3.66 to 5.96) | 45, 3.21% (2.35 to 4.28) |
| Severe improvements | 261, 18.64% (16.63 to 20.78) | 311, 22.21% (20.06 to 24.48) | 264, 18.86% (16.84 to 21.01) | 296, 21.14% (19.03 to 23.38) |
| Positions where the change's move scores worse | 217 | 182 | 224 | 204 |
| Better | 518 | 579 | 502 | 566 |
| Equal score | 665 | 639 | 674 | 630 |
| Cell | passes | passes | passes | passes |

The rule asked for a lower bound above zero and a share of large losses no larger than develop's, in every cell. Both hold in every cell.

The change's move is not better everywhere. In each cell it scores worse than develop's in 182 to 224 of the 1,400 positions, and 300 cp or more worse in 37 to 72 of them. The severe cases are listed by position in [result.txt](2026-12-28-unscored-root-fallback-data/study-result/result.txt).

The four cells are not four independent samples. They share the positions, and develop's answer is the same in all four, since the first generated legal move depends on neither the evaluator nor the earlier search.

## The repeat at 4,000,000 nodes

All severe cases were searched again at four times the budget, the free search and both moves, at 476 positions. This decides nothing under the rule.

| Cell | Severe regressions that still differ by 300 cp or more | Severe improvements that still differ by 300 cp or more |
|---|---|---|
| Classical, 2,000 | 57 of 72 | 240 of 261 |
| Classical, 50,000 | 28 of 37, and 1 turned the other way | 285 of 311 |
| Empyrean I, 2,000 | 55 of 66 | 241 of 264 |
| Empyrean I, 50,000 | 34 of 45 | 267 of 296 |

No other case changed sign. So most severe cases of both kinds hold at the larger budget. 17 to 24 percent of the regressions and 8 to 10 percent of the improvements no longer reach 300 cp in their direction. The repeat covers only positions that were severe at 1,000,000 nodes. It cannot show a severe case that the smaller budget missed, and it gives no new mean.

## Where the gain is small

Where the earlier search left no root move in the table, the change answers from the move ordering alone, and the gain is much smaller. These rows are reports of the frozen script and decide nothing.

| Cell | Table held a root move: positions, mean difference (lower bound), large losses develop and change | Table held none |
|---|---|---|
| Classical, 2,000 | 978, 148.17 (128.85), 261 and 85 | 422, 34.38 (5.59), 89 and 76 |
| Classical, 50,000 | 1,181, 178.24 (160.56), 321 and 60 | 219, 46.73 (13.15), 29 and 15 |
| Empyrean I, 2,000 | 874, 141.18 (120.14), 240 and 84 | 526, 58.07 (32.90), 110 and 78 |
| Empyrean I, 50,000 | 1,105, 169.19 (150.72), 297 and 67 | 295, 56.07 (22.11), 53 and 32 |

Severe regressions are also more frequent there. This was counted after the run from the stored rows, with a script that is not committed, and is not one of the registered reports.

| Cell | Severe regressions, table held none | Severe regressions, table held a root move |
|---|---|---|
| Classical, 2,000 | 38 of 422 (9.0%) | 34 of 978 (3.5%) |
| Classical, 50,000 | 10 of 219 (4.6%) | 27 of 1,181 (2.3%) |
| Empyrean I, 2,000 | 37 of 526 (7.0%) | 29 of 874 (3.3%) |
| Empyrean I, 50,000 | 21 of 295 (7.1%) | 24 of 1,105 (2.2%) |

Severe improvements are less frequent without a table move: 56, 23, 79 and 40 positions in the same order, 10.5 to 15.0 percent of that group against 21.0 to 24.4 percent of the other.

## Other reports

- At caps of 500, 2,000 and 3,000 cp the lower bound stays above zero in every cell. The means move with the cap, from 67.68 to 368.46 cp over the four cells, so the size of the mean is partly a choice of cap.
- The cluster bootstrap's fifth percentiles are 97.57, 141.47, 93.57 and 129.00 cp.
- Positions already decided (517) and not decided (883) both show a positive mean with a positive lower bound in every cell.
- The mean difference is positive in all 15 match records in every cell, from 22.8 to 330.1 cp. The largest comes from the record that gave only 16 positions.

## Validity

- The run refuses to start unless the frozen files match their checksums and the published frozen commit, and the jars, the network and Stockfish have the registered hashes. Its manifest names commit `374ae5ac`. After the run the frozen files still matched `SHA256SUMS`.
- No answer was illegal, and no answer or judge score was missing.
- The path was exercised at every position: no `go nodes 1` search of either build printed a score, in any cell.
- The table probe agreed with the engines: 0 of 11,200 probe rows differ from the UCI run in the answer or the earlier search's move. A forced move counts as no search: in 16 rows, from two positions with one legal move two plies earlier, the probe records `-` and the UCI run the forced move. The probes of the two jars did not disagree about the table. The depth of the earlier search is not compared. In 3,574 rows the UCI run records one ply more than the probe, and why was not looked into.
- No judge score was a bound. 32 of 4,463 single move searches scored more than 100 cp above the free search of their position.
- A judge score is that of the last line that is not a bound, as registered, so it can come from well before the end of the search. 1,052 of the 5,863 scores come from a line printed before 900,000 nodes. 291 of those are at depth 245, the highest in the rows, and 761 are not.
- The container adds JVM options through environment variables (a truststore, proxy settings and the disabling of two base64 intrinsics), which the preregistration does not mention. By what they set, they do not reach the search. That was not tested.
- After the run, [recompute.py](2026-12-28-unscored-root-fallback-data/study-result/recompute.py) rebuilt `result.txt` byte for byte from the stored rows with the frozen `study.py`. A separate script, not committed, recounted the means, standard errors, large losses, severe cases and repeat counts from the rows and got the same figures.

## What the verdict says, and what it does not

The record of the change said this about a pass, before the study was registered:

> A pass would show that the answer given when nothing was scored is better than before, on games no earlier test of this change used and by an independent judge. It would not show playing strength, how often a game reaches the answer, or anything about games lost on time.

"Better" is meant as the rule measures it: on average, and in the share of large losses. It does not hold at every position, as shown above. The games of the sample had been read by the count of unscored moves in that record, which asked no build about their positions. The preregistration says what follows from a FAIL and states no consequence of a PASS for the merge. The owner decided its class on 2026-12-28, a behavioural search improvement and not a correctness correction. Which match it gets is still the owner's decision.

The limits, in the words of the preregistration:

> The study shows the quality of the answer when the path is exercised, as judged by Stockfish at a fixed node count, on positions from Vex's own games at 5+0.05 with less than 400 ms on the clock.
>
> - It gives **no Elo** and no expected score.
> - It gives **no frequency**: how often a game reaches this answer is not studied here.
> - It says **nothing about games lost on time**, and it times nothing. Node budgets stand in for time.
> - It **does not satisfy the match policy**. The [testing policy](../strength-testing-policy.md) binds a search improvement to a match, and no result here changes that.
> - It **does not cover the cold first move** of a process, the one case of an unscored answer seen in the committed games with an increment. Here the table holds an earlier search and the positions are late ones.
> - No game without an increment is behind these positions. No such game has been committed.
> - The judge is one engine at one budget, not the truth about a position. A capped difference of two searches of 1,000,000 nodes is a noisy measure of one position; it is meant for the mean and the shares.

Also:

- **Not measured on a later develop.** Develop has since moved to `7b347c2b`, with the merge of #602 (continuation history), which changes the search and the move ordering code. The earlier search, the table and the quiet history can differ there, and so can the answers. The study was not repeated on it. The checks that were repeated are in the [main record](2026-12-28-unscored-root-fallback.md#repeated-on-the-develop-of-the-match).
- What the exclusion of examined positions does not catch is listed in the preregistration. These 1,400 positions are now examined, so a later test cannot treat them as unseen.
- An independent review by Gemini Helium at high effort (2026-12-28) recomputed all four cells from the stored rows without `recompute.py` and got the figures of `result.txt`. It found 1,400 different positions, games and openings and no overlap with the two exclusion lists.

## Data

[study-result/](2026-12-28-unscored-root-fallback-data/study-result/) holds, with its own `SHA256SUMS`:

- `result.txt`, the output of the run.
- `rows.tar.gz`: the answers of the eight build, evaluator and budget processes, the eight probe files, and the judge's rows of the run and of the repeat (96 files). The positions are in the frozen `study/positions.tsv.gz`.
- `manifest.json` of the run, with one line removed: the `JAVA_TOOL_OPTIONS` message of the JVM, which held system paths and proxy settings of the container. The log of the run is missing: the repository ignores `*.log`, so it was never committed although its checksum was, and no copy is known. No figure depends on it.
- `raw-files.sha256`: checksums of the files as the run wrote them. `manifest.json` there is the unedited one.
- `recompute.py`, added after the run: `python3 recompute.py` unpacks the rows into a temporary directory and calls the frozen `study.pipeline`, which keeps the parts that exist and so starts no engine. It needs python-chess (2.1.0 was used).

## Running the study again

`study.py` checks that the frozen commit `374ae5ac` is on `origin/fix/unscored-root-fallback`. That branch was deleted on 2026-12-29 after its merge. Its tip `46c4103c` is the tag `archive/unscored-root-fallback-608`. The script belongs to the frozen set and is not edited. The tag is fetched under the name the script asks for, in a separate clone:

```
git clone https://github.com/coeusyk/chess-engine.git rerun
cd rerun
git checkout --detach archive/unscored-root-fallback-608
git fetch origin refs/tags/archive/unscored-root-fallback-608:refs/remotes/origin/fix/unscored-root-fallback
```

Without the last line the check refuses, with it the check of the hashes and of the published commit pass (tried on 2026-12-29, the study itself was not run again). `git fetch --prune` removes the name, and the line is then run again. Rebuilding the sample also needs two commits that were on branches: `origin/lab/g1-clock` is the tag `archive/lab-g1-clock`, and `origin/research/no-increment-clock-limits` is `archive/no-increment-clock-limits-607`.
