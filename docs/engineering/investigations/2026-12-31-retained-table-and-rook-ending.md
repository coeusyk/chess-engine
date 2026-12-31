# Kept table scores in bare-king endings, and the rook ending of v0.10.0

2026-12-30 and 2026-12-31, on the v0.10.0 candidate `80d662dc`. It follows [the diagnosis of the four failed endgames](https://github.com/coeusyk/chess-engine/blob/docs/release-readiness-v0.10.0/docs/engineering/investigations/2026-12-30-endgame-regression-diagnosis.md). Rules, margins and predictions were fixed in [the plan](../../superpowers/plans/2026-12-30-bare-king-and-retained-table.md) before the runs they apply to. Every search had a node limit, except the check with four threads, which has a time limit and judges correctness only. All of it ran on two processors, so the load of the host changed no comparison. No match, timing, training or qualification run was made. Data: [README](2026-12-31-retained-table-and-rook-ending-data/README.md).

## Result

- **Bare-king endings.** A kept transposition table slows these mates, and one property of its entries carries the effect: scores of earlier searches that went deeper than the node asks for. Setting them aside at bare-king roots passes the held-out comparison against the correction in #640, narrowly on the main condition. It is ready for review as #641. #640 is unchanged.
- **The rook ending is a weakness of the networks' evaluation in one material class.** With the same search, Classical finds 6.7 points more of the saving moves than Empyrean I at the 20,000,000 nodes of the release check. It has no such advantage in four other endings, and is worse in rook and pawn against rook. The training data point to a likely reason: decided positions of this class are rare and mostly labelled as level.
- **That late quiet pruning amplifies it is not shown.** Its cost at the release budget is 2.7 points with an interval from -0.1 to 5.4.
- **`h512_s8_a` passes most of the registered screen on the current search,** as a diagnostic. It finds `mates-60`, the severe miss of 2026-12-23, and passes the played endgames and four threads. It still misses `mirror-4`, which the default level does not allow.
- **On random positions this network is not shown to be better than Empyrean I in small endings.** The better result on the 20 registered positions is therefore no proof of better endgame play.

## Words

*Demonstrated*: an intervention inside the tree changes the outcome and a matched control does not. *Supported*: switching a property off changes the outcome on positions that did not suggest it. *Observed*: seen once, or on the data that suggested it. An interval across 0 is undecided and is not called equal.

## 1. The kept table

**Which entries.** Two bishops against a king, 40 starts, seed 1. The candidate needs 47.8 plies.

| Entries of earlier searches | Plies | Against the candidate |
|---|---:|---|
| emptied before each search | 33.0 | -14.7 |
| **no score from a deeper search than asked for** | **33.2** | **-14.5, p 0.0002** |
| no score at all, moves kept | 34.4 | -13.3 |
| no score from three plies below the root on | 35.8 | -12.0 |
| no exact score | 39.5 | -8.2, p 0.04 |
| table kept, quiet history cleared | 40.2 | -7.5, p 0.03 |
| no upper bound | 43.1 | -4.6, p 0.27 |
| always replaced by the running search | 43.4, one win lost | -4.9, p 0.31 |
| none for a position that already occurred | 43.8 | -4.0, p 0.36 |
| no old move | 45.4, one win lost | -1.1, p 0.82 |
| no lower bound | 46.1 | -1.6, p 0.71 |
| no old move at the root | 46.2, one win lost | -0.3, p 0.89 |
| none older than one search | 47.1 | -0.7, p 0.88 |
| none within two plies of the root | 49.4 | +1.6, p 0.73 |
| no score from exactly the depth asked for (matched control) | 50.1, one win lost | +2.4, p 0.59 |

In the four rows with a lost win that game is left out of the mean and of the difference. Counted with 101 plies, as in the held-out table, they read 44.9 (-2.9, p 0.55) for always replaced, 46.8 (-1.0, p 0.81) for no old move, 47.6 (-0.2, p 0.93) for no old move at the root and 51.4 (+3.6, p 0.41) for the control. No reading changes.

So hash moves, age, repetition and the root itself are not where the effect sits. The fifty-move clock is no part of it either: the distance lost for each move is already double while the clock is at 30 or below (1.14 against 0.54 plies).

**Held out,** seed 101, all configurations frozen before the first game. Plies, 101 for a win that is not converted.

| | Candidate | #640 | #641 | #641 minus #640, 95 percent interval | Limit |
|---|---:|---:|---:|---|---|
| Two bishops, 160 | 43.3 | 37.0 | 32.8 | -4.19 (-6.18 to -2.19) | mean -4, upper end -2 |
| above 60 plies, the two lost wins included | 25 | 9 | 0 | | half of #640 |
| Queen, 60 | 17.4 | 17.1 | 17.3 | +0.17 (-0.98 to 1.32) | upper end +2 |
| Rook, 60 | 30.8 | 26.0 | 24.9 | -1.13 (-2.37 to 0.10) | upper end +2 |
| Bishop and knight, 40, closest distance | | | | -0.30 (-1.05 to 0.45) | upper end +4 |

- Every win of #640 is kept. Nobody wins with bishop and knight. The candidate loses two of the 160.
- The gain is in the long games. The median difference is 0. The longest game takes 57 plies against 89.
- The pass is narrow. If the true difference is the measured one, a second sample of this size has a chance of about 43 percent to miss one of the two limits.
- The candidate is also slower than #640 in the rook mate, by 4.8 plies (1.5 to 8.2). The diagnosis had not looked at that.
- From an empty table #641 equals the candidate. In 40 games that start with a black pawn on the board all three builds win every game, #641 in 27.6 plies, #640 in 30.2 and the candidate in 30.1.

**How it works inside the tree.**

| Prediction | Test | Result |
|---|---|---|
| Old scores below the better move hide it | rule below that move only, 60 positions of seed 1 | **failed**: restored in 9, below a control move in 14 |
| Old scores below the played move keep it in favour | rule below that move only, 60 new positions of seed 2, written down before | **supported**: given up in 59, below a control move in 42, 18 against 1, p 0.0001 |
| Deeper old scores are higher for the attacker than a search of the asked depth | 400 sampled entries | **not tested**, the script failed and the time was over |

This is less than the word *demonstrated* asks for. The control changes the move in 42 of 60 positions as well, so much of the effect is what any disturbance of the tree does. The control is also the same rule below another move, and the rule for entries of exactly the asked depth below the played move was not tried. The result says that setting aside deeper old scores below the played move makes the search leave it more often than doing so elsewhere.

The move that replaces the given-up one is not shown to be better in that one search (21.2 plies left against 21.5 with the control). With the rule in the whole tree of one search the win is 0.63 plies nearer than with the matched control (two standard errors 0.43). The gain of whole games is larger than what any single search shows.

**Evaluation is not the cause here.** Classical's static score follows the nearness of mate (rank correlation 0.71 over 2,000 positions). With an evaluator that knows the exact distance the kept table still costs 12.5 plies, 85 percent of the 14.7 without that knowledge. The mop-up term was not studied again.

## 2. Rook against rook and bishop

Random drawn positions in which one quiet move holds the draw, judged by exact tables.

| Saving move found | Empyrean I | Without late quiet pruning | Classical | `h512_s8_a` | v0.9.0, Empyrean I |
|---|---:|---:|---:|---:|---:|
| 2,000,000 nodes, 300 positions | 251 | 261 | 272 | 249 | |
| **20,000,000 nodes, the same** | **264** | **272** | **284** | **260** | **270** |
| 2,000,000 nodes, 500 fresh positions | 417 | | 467 | | |

| Difference in points | 2,000,000 | 20,000,000 | Fresh set |
|---|---|---|---|
| Classical minus Empyrean I | +7.0 (2.5 to 11.5) | +6.7 (2.8 to 10.5), p 0.001 | +10.0 (6.7 to 13.3) |
| Classical minus `h512_s8_a` | +7.7 (3.4 to 12.0) | +8.0 (4.3 to 11.7) | |
| Without late quiet pruning minus with it | +3.3 (0.0 to 6.6) | +2.7 (-0.1 to 5.4), p 0.10 | |
| v0.9.0 minus candidate | | +2.0 (-1.3 to 5.3) | |

- Ten times the nodes give Empyrean I 4.3 points and Classical 4.0. So more search does not close the distance.
- With 100 cp of exact knowledge added, Empyrean I finds 284 at 2,000,000 nodes, and the pruning costs nothing (283 without it). With 25 cp it finds 260. The error that matters is large.
- In the 49 failures of Empyrean I the saving and the played move, searched alone, lie within 25 cp of each other in 38. It cannot tell them apart.
- Late quiet pruning costs nothing with Classical and perhaps 3 points with Empyrean I. That fits an interaction and is undecided at both budgets. A regression from v0.9.0 is not shown.
- The disagreement was 6 to 12 percent at 20,000,000 nodes, as assumed for the sample size. Between evaluators at 2,000,000 it was 15 to 16 percent, more than assumed.

**It does not generalize.** 200 positions of the same kind in each ending, 2,000,000 nodes:

| Defence against | Empyrean I | Classical | `h512_s8_a` | Classical minus Empyrean I |
|---|---:|---:|---:|---|
| rook and knight, with a rook | 193 | 190 | 192 | -1.5 (-4.4 to 1.4) |
| rook and pawn, with a rook | 193 | 179 | 195 | **-7.0 (-10.5 to -3.5)** |
| rook, with a bishop (197 different positions) | 190 | 189 | 188 | -0.5 (-3.5 to 2.5) |
| rook, with a knight | 196 | 190 | 197 | -3.0 (-6.1 to 0.1) |

The rule in the plan asked for Classical to lead in at least two of these. It leads in none.

**A likely reason: the training data.** `h512_s8_a` and Empyrean I were trained on the same 254 million Lichess evaluations, with the score as the only target and positions removed whose best move captures or that are in check. Checked against exact tables (two independent readers of the file, the second on every tenth block):

| Class | In the file | Decided positions labelled below 100 cp for the winner | Median label of a win |
|---|---:|---:|---:|
| rook and bishop against rook | 115,370 | 58 percent | +60 |
| rook and knight against rook | 75,630 | 21 percent | +3,150 |
| rook and pawn against rook | 1,129,981 | below 1 percent | +627 |
| queen against rook | 211,044 | 3 percent | +250 |
| queen against pawn | 31,777 | 2 percent | +7,658 |

About 2,750 decided positions of rook and bishop against rook are in the whole file, and in about 1,200 of them the lone rook is to move. The class in which the labels fail is the class in which the networks fail, and the static scores agree: 1,000 drawn and 1,000 lost positions are told apart with an area under the curve of 0.55 by Empyrean I and 0.84 by Classical. This is an observation across five classes and no intervention. The number of positions alone does not explain it: rook and knight against rook has fewer decided positions (about 510 in the file), a fifth of them labelled as level, and the networks do well there. A network trained with corrected labels would be the test and was not made.

**The release position.** `imbalance-rook-bishop` is one position of this class. #640 and #641 leave it as it is, because they do not act there. Its failure with Empyrean I at 20,000,000 nodes stands.

**A correction that could be tried.** Classical could score this class for the networks, as it already does for bare kings. The class with everything it can turn into (rook against rook, rook against bishop, bare kings) is closed, so the columns above already show the effect: the Classical column. No build was made. The owner closed a wider rule of this kind for four men on 2026-12-23, so it needs a decision.

## 3. `h512_s8_a`

The registered stage 1 was run on the build of #640 with the registered tools and limits. It is a diagnostic beside the verdict of 2026-12-23 and does not replace it. The four threads shared two processors.

| Requirement | 2026-12-23 | Now | Belongs to |
|---|---|---|---|
| Correctness, 1,100 searches | pass | pass | |
| Four threads, 50 searches | pass | pass | |
| Mates found, of 1,049 | 775 against 729 | 778 against 732 | |
| `mates-60`, gives the win away | missed | **found**, mate in 3 at 1,000,000 nodes | search. The network is the same, the search changed |
| `mirror-4` | missed | missed, same move `d2e4` | search, by the switches of 2026-12-23. Not studied again |
| Won endgames kept, of 9 | 6 against 8 | 7 against 7 | see below |
| Drawn endgames kept, of 9 | 8 against 8 | 9 against 8 | |
| First moves, at both budgets | 18 of 18 (18 of 18) | 18 of 18 (18 of 18) | |

- **Default level: fails** on `mirror-4`.
- **Optional level: would pass.** The move in `mirror-4` was judged not severe on 2026-12-23, because it still mates. The plan wanted the judge to run again. It was not run, and position and move are the same.
- With #640 Classical wins `mate-kbbk` in 45 plies and keeps 7 of 9 wins. v0.9.0 kept 8, and the rule for the release allows one fewer.
- Each position is one deterministic game, and any change of the tree can turn it. The random sets say what to expect. In queen endings the network keeps 34 of 60 wins and Empyrean I 38. In the rook ending both are equally weak.

**Do kept scores cost the queen endings?** 60 starts, seed 301, table defence.

| Wins kept | Empyrean I, kept | emptied | `h512_s8_a`, kept | emptied |
|---|---:|---:|---:|---:|
| queen against rook, 30 | 15 | 10 | 13 | 7 |
| queen against pawn, 30 | 23 | 27 | 21 | 28 |
| Together | 38 | 37 | 34 | 35 |

By the rule set in advance this is **undecided**: the sums do not move, and about 37 percent of the lost wins come back while others go. The two endings move in opposite directions. Against a pawn an emptied table wins 7 more and loses none with `h512_s8_a` (p 0.016), and 4 and none with Empyrean I (p 0.125, undecided by itself). Against a rook it loses 9 and wins 3 or 4. The split was seen after the fact and is a lead. It also says that the rule of #641 must not be widened to all small endings without a test in each.

| Failure | Cause | Evidence |
|---|---|---|
| `mates-60` of `h512_s8_a` | search | gone with the same network on the current search. Which change did it was not traced |
| `mirror-4` | search | record of 2026-12-23 |
| rook against rook and bishop, both networks | evaluation | section 2 |
| queen against pawn, both networks | kept table in part | the split above, observed |
| queen against rook, both networks | undecided | the labels put most wins at +250 with little slope (rank correlation with distance -0.20 below 1,000 cp). An emptied table makes it worse |

## 4. Limits

- One seed for each exploration. Section 1's table suggested the rule, and only the held-out sets judge it.
- The held-out pass is narrow, and the claim that deeper scores are inflated was not tested.
- 20,000,000 nodes were run on one set of 300 positions. The four other endings have 2,000,000 only.
- The registered screen and `mate-kbbk` were run on #640. #641 has not been through them. Its built jar was compared with the frozen version in 60 of the 160 games with two bishops and in all 60 with a rook.
- The reason for the rook ending rests on a comparison between classes.
- Not run: #641 with several threads, the native time to depth, any match.
- The runs ended at 06:29 IST. A waiting script hung on the failed step, so the last two and a half hours of the window were not used.

## 5. What follows

1. **Choose the bare-king correction.** #641 is recommended. It acts on the property that the tests single out and removes the long games. It needs about as many lines as #640, but it reaches into the table probe and relies on every caller to count up the generation between searches, and it has been checked less from end to end. The registered endgames would have to be played with it first. #640 is the conservative choice: it leaves the table alone and plays these endings exactly as v0.9.0 does.
2. **The rook ending still blocks v0.10.0** with Empyrean I. A new candidate needs a decision on it: the Classical rule for this class, or an exception.
3. **A fresh, registered screen of `h512_s8_a`** at the optional level on the next candidate is worth its 50 minutes. It decides whether the native stage follows.
4. **For a next network,** labels from exact tables for positions with five men or fewer are the cheapest improvement of the data that this study points to.

**What followed on the same day:** #641 had a defect that this study did not see. It kept new results out of the table. It was corrected and merged as `79b04c58`, and #640 was closed. The rook ending and the rest are continued in [the next record](2026-12-31-rook-bishop-classical-score.md).

## 6. Review

One independent review on 2026-12-31 (Gemini Helium, high effort) recomputed the comparisons from the raw records. Nothing blocking. Four material findings, all accepted: the label *demonstrated* for the played move, a wrong figure for the gain of Classical with ten times the nodes, the strength of the statement on the training data, and missing limits of #641. They are corrected above, with six minor points. The review could not run the engine, the training file or the tablebases.
