# Verified mating moves: what the tactical screen can prove about the move a build selects

2026-12-28. The tool is `tools/mate_moves.py` with `tools/MateProver.java`. The protocol it serves is the section ["Tactical screen"](../search-development.md#tactical-screen). External independent verification (Gemini Helium) is pending.

## Why

The known-mate screen counted reported mates. A report needs the iteration that finds the mate to finish inside the node budget, so the totals measured the cost of proving a mate as much as the choice of the move ([where the search effort goes](https://github.com/coeusyk/chess-engine/blob/61a5e797/docs/engineering/investigations/2026-12-28-where-the-search-effort-goes.md#what-the-known-mate-screen-measures)). The count of "moves played" proposed there is not a verification: it accepts a mate line that replays to checkmate, which is no proof that the mate is forced, or a Stockfish score capped by a node count. A feasibility study on the same day found that an exhaustive search of the returned move decides nearly all of these positions, and that the screen's file has wrong distances.

## What was decided

The design is the owner's. For each known mate and each build, the move the build selected is put in one of these categories, reported separately for reference and candidate:

1. shortest mating move selected,
2. longer forced mating move selected,
3. winning move without a proven mate (and beside it the moves judged not winning),
4. false mate announcement,
5. unresolved proof.

The primary paired comparison is category 1, with no extra moves accepted. A tolerance of two moves was considered after its effect on data was known, and was not adopted, by the owner's decision. The effect it was weighed on is in the table under [the label bounds](#the-label-bounds-of-the-study) below: on the razoring ablation, a count of "mates within the file's distance" gives a net gain with p near 0.00001, and the same count with two moves more gives p = 0.09, which the unresolved positions can put anywhere from 0.0002 to 1. Comparisons that accept 1 to 4 extra moves are printed as sensitivity analyses and decide nothing. On the ablation all four of them read as undetermined once the unresolved positions are counted both ways, the one with 1 extra move included (p from 0.00002 to 0.04).

The protocol applies from its merge on, to candidates registered after it. Existing registrations (#591, #598, #599, #602) and the successors #609 and #612 keep their rules, and no finished experiment changes its disposition. #608 had no registration at the merge, so it falls under the new rules.

The exploration bound and the threshold of the judge are operating defaults, accepted by the owner on 2026-12-28. They prove nothing: the bound was set by the prover's cost and the threshold by the judge's win model, not by a measurement on candidates. What the exploration leaves unresolved stays unresolved.

A false report of the candidate blocks it also when develop makes the same one, and the tool says where it comes from: inherited, new, or of unresolved origin. It is inherited when the reference's report on the same row (position and evaluator) is false in the same direction. The move and the distance may differ, and both reports are printed with theirs. A false report of being mated beside a false winning report is not the same defect and counts as new.

## Method

### The rules of a forced mate

A forced mate has to hold against a defender who claims every draw available.

- A checkmate wins, also when the move that gives it brings the halfmove clock to 100.
- Any other position with a halfmove clock of 100 or more is drawn. A claim made by announcing that move comes to the same.
- A position that occurs for the third time is drawn, counting the game given by the row's FEN and moves. Positions repeat by placement, side to move, castling rights and a legal en passant capture.
- Stalemate is no mate. A dead position needs no rule of its own, since no checkmate can follow from it.

Vex's search treats repetition differently: it scores a position that occurs a second time inside the search as a draw. The proof uses the rules of chess, because "this move forces mate" is a claim about the game and not about a search.

The prover does not track repetition along the line it searches, only the game history. A draw only takes proofs away, so a refutation stays valid without it. A proof stays valid because the mating side can always play a shortest mate, and a line of shortest mates does not return to a position it has passed. Its table is cleared for every query, and its key holds the position, the half moves left and, when the fifty-move rule can reach into them, the halfmove clock. A key without the clock was caught by a control: in `8/7k/1R6/6K1/8/8/8/8 w - - 94 1` it carries a proof from a shallower iteration across and reports a mate that the rule forbids.

### What is checked, and what rests on trust

The prover is one Java file. It takes its move generator from the reference jar, never from the candidate, and the tool refuses a candidate jar that is the reference jar.

- Every mate report is checked, for reference and candidate. A report of mate in k moves claims that the mate comes within k, so a winning report is false only when the returned move does not force mate within k, a report of being mated only when some legal defence is not mated within k, and a mate that comes sooner than k makes neither of them false. A false report of the candidate blocks, and one that the budget does not decide leaves the run unresolved. The same in the reference is printed and does not change the exit status.
- Where a build reports being mated in k and the returned move is mated in fewer than k, the case is listed as "mated sooner than reported", with the position, the move, the reported distance and the proved one. A proof that stays unresolved is listed as unresolved. Neither changes the exit status. The line of the report is checked separately, and a line that plays out a mate after another number of plies than the report says still blocks, for winning reports too. An early mate alone does not make the report false: where every other defence is also mated within k, the report is true and loose. The rule that this screen replaces listed a longer mate proved first as selectivity, and the protocol still says that a different depth is never a reason to reject. The [mated window correction](https://github.com/coeusyk/chess-engine/pull/605) draws the same line between a false claim and a true loose one. None of the row files used here holds a report of being mated, so the check and the listing of these reports are covered by the controls only.
- Both sides of a row must have been searched at the same node limit, or the run has no verdict.
- Every proof comes with its tree. python-chess checks all of it: the set of defender replies at every node, the legality of each move, checkmate at every leaf, and the halfmove clock and repetition before every move with the game history replayed.
- Every refutation is decided again by python-chess up to 3 moves. At 4 moves this costs too much for the screen (17 seconds a position on average over 7 positions here).
- A refutation of a longer mate rests on the prover and on the reference jar's move generator. So does a shortest distance above 4.

The distance of the shortest mate is proved too: it is above the largest bound refuted for the position and at most the smallest mate proved in it, by the search of the position or by the search of a selected move. Where the two do not meet, the position says so and no move in it is counted as shortest.

### The exploration bound

A selected move is searched for a mate up to the shortest distance plus 4 moves. The number is set by cost. It is not a tolerance and not a threshold, and a longer mate falls into category 3. On the runs below, the proved longer mates were distributed like this, counted from the smallest mate proved in the position:

| Run and side | +1 | +2 | +3 | +4 |
|---|---|---|---|---|
| develop, Classical | 49 | 18 | 5 | 1 |
| develop, Empyrean I | 49 | 15 | 6 | 3 |
| razoring on (old reference), Empyrean I | 67 | 29 | 11 | 2 |
| razoring off (old candidate), Empyrean I | 53 | 17 | 8 | 1 |

### The judge

A move with no mate proved within the bound is scored by Stockfish 17.1 (binary SHA-256 `7fecbc0b26454b62be5e3b237b58dc5666401b56e520aeb1b0bf8f53fa8f2ef3`, from the release tarball with SHA-256 `09e953222dbe80aaea5c33dab265413b295cb8376418445c877708c61e31987d`), at 1,000,000 nodes, one thread, with its hash cleared before every move. The binary is not committed.

A move is winning with a mate score or at least +200 centipawns. Stockfish scales its centipawns so that +100 is an even chance of winning, which is not "winning". At +200 its own win model gives a win in more than nine games of ten: a few positions checked here with `UCI_ShowWDL` at 100,000 nodes gave 14% for +49, 93% for +171, 96% for +188 and 98% for +206. The tool prints the counts at +100 and +500 as well, and none of them changes in any run below.

This verdict is an engine's evaluation. It proves nothing.

## Runs

All searches ran at 1,000,000 nodes with Classical and with Empyrean I, in a cloud container. The screen's positions are those of `step1.py tactics`: 1,070 per evaluator, 1,050 of them with a mate distance in the file.

| Item | SHA-256 |
|---|---|
| Reference jar, built from develop `a417664c` | `f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1` |
| Empyrean I network | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| `mates.tsv` (first 1,000 rows of the registered list) | `34b62389a52f22a2fe29e532519fd034d3978da9cccd3f7ae9c8d1b0ca10cf03` |
| `tactics-develop.jsonl`, committed rows of 2026-12-18 | `823ea14c37b31e4c982573aeb6622260667238d56c661407b619b4d95ad0d4b3` |
| `reg-norazor.jsonl`, committed rows of 2026-12-19 | `442fb0cd64a9acd418afacabfe5fecb299e442c703815fdc53ad1b00ba4be275` |

The registered `mates.tsv` hash (`4074329b...`) is of the longer file that the list was cut from. The positions and distances of the new rows equal those of the committed rows of the registered run, compared row by row.

Three comparisons:

1. **develop against itself.** The same rows as both sides.
2. **develop with `-Dvex.off=mate_verify`**, the candidate side searched with that switch, against develop.
3. **The razoring ablation**, re-read from the committed rows: `tactics-develop.jsonl` of the [Empyrean I qualification](2026-12-18-empyrean-1-qualification.md) (Empyrean I rows) as reference and `reg-norazor.jsonl` of the [razoring ablation](2026-12-19-empyrean-1-razoring-ablation.md) as candidate. Those rows come from an older jar. This is a re-reading, not a new decision.

### develop against itself, and without mate verification

| develop a417664c | Classical | Empyrean I |
|---|---|---|
| 1. shortest mating move selected | 890 | 905 |
| 2. longer forced mating move selected | 73 | 73 |
| 3. winning move without a proven mate | 3 | 2 |
| judged not winning (tactical losses) | 3 | 4 |
| 5. unresolved at the shortest distance | 42 | 41 |
| 5. unresolved at a longer bound | 39 | 25 |
| 4. false mate announcement | 0 | 0 |
| reported mates (diagnostic) | 728 | 768 |

Against itself nothing differs, no finding blocks and the primary verdict is "no significant difference" for both evaluators.

Without mate verification the tool blocks, with exit status 1, on two reports:

- Classical, `mates-670`: `c8b8` reports mate in 4. No move mates that fast. The move mates in 5.
- Empyrean I, `src-37`: `g6f8` reports mate in 3. The position has a mate in 3 (`c6c5`), so a check of the announced distance against the position would pass. The returned move does not mate in 3.

Its moves differ from develop's on two rows, and the category counts are unchanged. Reported mates rise by 1 (Classical) and 3 (Empyrean I).

### The razoring ablation

| Empyrean I, 1,050 positions | razoring on | razoring off |
|---|---|---|
| 1. shortest mating move selected | 860 | 899 |
| 2. longer forced mating move selected | 109 | 79 |
| 3. winning move without a proven mate | 2 | 2 |
| judged not winning (tactical losses) | 4 | 3 |
| 5. unresolved at the shortest distance | 43 | 41 |
| 5. unresolved at a longer bound | 32 | 26 |
| 4. false mate announcement | 1 | 1 |
| reported mates (diagnostic) | 708 | 773 |

Primary comparison: on the 1,007 positions resolved on both sides, 16 lost and 54 gained, p = 5.9e-6. Over every way the 43 unresolved positions can turn out, p lies between 9.7e-7 (16 lost, 58 gained) and 9.6e-5 (20 lost, 54 gained). The verdict is a significant net gain.

The two false announcements are the `src-37` report of mate in 3 by `g6f8`, on both sides: those jars predate mate verification. The tool lists two short mates that the reference reports and the candidate does not (`mates-421`, `mates-740`), which the protocol would have searched again at 10,000,000 nodes.

The sensitivity analyses do not agree with the primary comparison. With 1 extra move accepted: 8 lost, 28 gained, p = 0.0012, and with the unresolved positions p runs from 0.00002 to 0.04. With 2: 3 lost, 10 gained, p = 0.09, from 0.0002 to 1. With 3 and 4 the difference is 1 lost and 3 gained, then 0 and 1, and p runs from 0.0001 to 1 and from 0.00002 to 1. All four read as undetermined. A tolerance would decide the result here, and none is adopted.

### The label bounds of the study

The feasibility study counted a move when it forced mate within the file's distance, plus a tolerance. `label_bounds.py` in the data folder computes that from the same verdicts:

| Razoring ablation | Tool | Study |
|---|---|---|
| within the file's distance | lost 17, gained 54, p = 1.3e-5, 10 unresolved (p from 5.3e-6 to 9.6e-5) | lost 17, gained 55, p = 8e-6, 9 unresolved |
| within the distance + 2 | lost 3, gained 10, p = 0.092, 35 unresolved (p from 0.0002 to 1) | lost 3, gained 10, p = 0.09, 20 unresolved |

The one pair of difference in the first line is `mates-470`: the study refuted the reference's move at the file's distance with 18.6 million moves, and the tool's budget ran out one move short of it. The second line has more unresolved positions than the study's because the two search differently: the study searched each move once at the distance it asked about, and the tool deepens move by move to find the smallest distance, which leaves some longer mates unfound. The primary comparison is not affected by that, since a move is known not to be shortest once every shorter bound is refuted. A larger `--budget` resolves more of them.

On the 1,601 verdicts that both decided, the study's solver and this prover agree, 622 of them at distances of 5 or more. This is a consistency check and not an independent one: the prover grew out of the study's solver.

## Two wrong distances, and two more

The tool names positions whose file distance is wrong, and the fixture files are not edited.

| Position | File | Proved |
|---|---|---|
| `mates-181-row562178` | mate in 6 | mate in 5 |
| `mates-293-row88577` | mate in 6 | mate in 5 |
| `mirror-2-of-ChestUCI_23102018.epd-L6` | mate in 2 | mate in 3 |
| `mirror-10-of-ChestUCI_23102018.epd-L14` | mate in 2 | mate in 3 |

The two mirrored positions are lines 47 and 55 of `tactical/mate_2_3_50.epd`. Their mirroring kept a castling field that does not fit the position.

## Controls

`tools/tests/test_mate_moves.py` plants each kind of error and names the expected category. To check that the controls bite, `mutate.py` disables one check of the tool or of the prover at a time and records the first test that fails. Every mutation in `mutations.txt` fails at least one test. Two checks that could not change any outcome were removed: a bound test at the defender's node of the tree checker, which the mating side's node already made, and a test of the prover's exit status after its last answer.

The label of the origin was added on 2026-12-28 with its own controls and eight mutations, and the whole list was run again on that version: all 107 mutations failed a test, and a control that disables nothing passed. The control is needed because one test reads the protocol's text, which the scratch copy has to contain. On the two known false reports of the build with `mate_verify` off, `mates-670` and `src-37`, the tool prints new in the candidate when develop `a417664c` is the reference, and inherited when the same build is on both sides. Both runs exit with 1.

An independent review of the integrated tool on the same day (Gemini Helium, high effort) returned nothing blocking and three material findings. All three are corrected, and with the four mutations that came with them all 111 mutations fail a test:

- The checker took an answer that no search move by move can give, for example a true mate in 2 with nothing refuted where a mate in 1 exists. That would have read as a longer mate. An answer now has to prove the bound right above the refuted one, or nothing, inside the bound asked. The prover always answers like that, so no recorded verdict changes.
- A false mate 0 and a false report of being mated counted as one direction for the origin. They are two now, and a missing move is no longer called inherited from an illegal one. The exit status was right before.
- The protocol said that an unresolved report gives exit status 3 without saying that only a report of the candidate does.

Its minor findings are left: an illegal move hides a further finding on the same row, a game history of several hundred plies would stop the prover without a verdict, and promotions, en passant and castling have no mutation of their own. The first two cannot turn a defect into a pass, because the illegal move blocks by itself and a stopped prover gives no verdict. The third is a gap in the controls. A wrong promotion inside a proof is caught by python-chess, which replays every proof, but a wrong refutation above 3 moves would not be.

One part is not covered by a mutation. The prover builds a proof tree from any proved move, not a shortest one, which costs far less. A line of such a tree could in principle pass a position a third time. python-chess would then reject the tree and the run would give no verdict, which fails safe. It did not happen in the 2,342 proofs of these runs.

A review of the first version raised four points. Three were gaps and are closed, two of them with a control that fails against that version. The first is now a diagnostic:

- A report of being mated was checked over every defence only. In `1k6/8/1K6/8/8/8/8/7R b - - 0 1`, `b8a8` returned with mate -2 passed without a word, although `h1h8` then mates at once. The report is true, so it still passes, and it is now listed as "mated sooner than reported". The controls hold this for mate -2 and -9, hold that `b8c8` with mate -2 is not listed, and hold that a report which some defence refutes still blocks.
- The rewritten protocol no longer had the lost positions of a significant net loss searched again at 10,000,000 nodes. That was not intended and the rule is back. This one is a gap in the text and has no control.
- Rows searched at different node limits were compared without a word.
- A cache kept the verdicts of an older `mate_moves.py`.

The review also broke behaviour that no test covered, such as ignoring the game history of a row. Controls were added for those, and for the mark on a short mate whose proof is unresolved.

While the tool was built, python-chess and the prover also agreed on 176 of 176 positions at the edge of the fifty-move rule at a bound of 4 moves, 18 of them mates. Those positions are not committed.

## What this cannot see

- The screen's positions have a halfmove clock of 0 and no game history. Handling of repetition and the fifty-move rule is tested by the controls, not by the screen.
- "Winning" is Stockfish's evaluation.
- Above 3 moves a refutation is not checked by a second implementation.
- A mate beyond the exploration bound counts as no mate proved.
- A mate report is checked for the announced distance. Its line has to start with the returned move, be legal, not go on after a draw, and mate after exactly the reported number of plies if it is that long or mates. A truncated line is a diagnostic.
- Cached verdicts are not checked again. A cache file is taken at its word when it names the same prover file, checker file and jar.
- The runs are at one node budget on one host. No strength, time or speed claim follows from them.
- The shortest distance stayed open in 42 (Classical) and 41 (Empyrean I) of 1,050 positions with develop. A larger budget would settle more of them.

## Data

[`2026-12-28-verified-mating-moves-data`](2026-12-28-verified-mating-moves-data/) with `SHA256SUMS`:

| File | Content |
|---|---|
| `develop-self.txt`, `mate-verify-off.txt`, `razoring-off.txt` | the tool's output for the three comparisons |
| | these three were written before the label of the origin was added, so their blocking lines read `BLOCKING:` without it. The verdicts do not depend on the label |
| `label-bounds.txt`, `label_bounds.py` | the lines under the study's definitions |
| `mutations.txt`, `mutate.py` | the disabled checks and the test that fails for each, run again with the label of the origin |
| `evidence.zip` | the new rows (`develop.jsonl`, `noverify.jsonl`) and the prover's verdicts (`verdicts.jsonl`) |

To repeat a comparison independently, unzip `evidence.zip` and run, with the reference jar built from `a417664c`:

```
python tools/mate_moves.py develop.jsonl noverify.jsonl --reference-jar REFERENCE.jar --judge STOCKFISH
```

`--cache verdicts.jsonl` reuses the stored verdicts and saves the proving. It checks no proof: a cached verdict is read as it stands. The cache is read only for the same prover file, `mate_moves.py` and jar, so a rebuilt jar or a changed checker does the proofs again. With two threads in the shared cloud container, the first comparison took between ten and fourteen minutes from an empty cache.
