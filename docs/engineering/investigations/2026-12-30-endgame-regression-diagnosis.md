# Why v0.10.0 failed the played endgames

2026-12-30. Refs #632. A diagnosis of the frozen candidate `80d662dc` against v0.9.0 `d6e7c94d`. Nothing in the engine was changed, no qualification check was repeated and no match was played. The failed check stands as recorded in [its results](2026-12-30-release-0100-qualification-results/README.md).

## Answer

Two features produce all four failures together: late quiet pruning on the static value (#588) and continuation history (#602). With both switched off, the candidate searches the tree of v0.9.0.

One failure is a regression of the engine. The other three are older weaknesses where v0.9.0 was on the right side of a close call.

| Failure | What it is | Evidence on many positions | Correction |
|---|---|---|---|
| `mate-kbbk`, both evaluators | **Search-quality regression** on top of an older weakness | 120 random starts: 39.5 plies to mate with v0.9.0, 49.0 with the candidate, p = 0.0001. Both win all 120 | A narrow one exists and restores the games of v0.9.0 exactly |
| `queen-knight-pawn`, Classical | Older limitation. No regression shown | 40 starts: v0.9.0 wins 32, the candidate 37, p = 0.06 | None justified |
| `imbalance-saavedra`, Empyrean I | Older limitation. No regression shown | 40 queen against rook starts: 14 and 21, p = 0.17. The corpus position at 20 nearby budgets: 12 and 13 wins | None justified |
| `imbalance-rook-bishop`, Empyrean I | Older limitation. No regression shown | Draw held in 124 and 124 of 150 random positions at 2,000,000 nodes, 130 and 133 of 150 at 10,000,000, 73 and 73 of 80 at 20,000,000 | None justified |

The failures do not share one cause beyond the two features, and none of them is a correctness defect.

## How it was measured

The registered tool starts a new engine for each position and limits every move to 2,000,000 nodes, so its games can be repeated search by search. All 207 searches of the six games concerned (three failures, both builds) came back with the same move, score, depth and node count.

A single game says little here. Any change of the tree gives another game, and in the first ablations most switches turned a loss into a win. The pilot of December 15 had drawn a wrong conclusion from exactly that ([record](2026-12-15-retained-state-endgames.md)). So each question was put to random positions of the same material, the same ones for every build, played against exact tables. For KBBK, a second seed followed the one that had suggested the finding.

Two engine processes ran at a time on low priority. Every search has a node limit, so the load of the host changes no result. Two investigators traced KBBK and the rook ending separately, and a second pair tried to refute their reports. Their objections are included below.

## Which changes matter

- **#588 and #602 only.** Without both, the games of the candidate have the 45, 43 and 97 plies of v0.9.0, and the rook ending has the same iterations, scores and node counts. The other changes since v0.9.0 therefore add nothing to these failures by themselves. Mate verification (#584) changes one of the saavedra games when it is switched off, and none of the others.
- **#609 cannot act.** Its rule needs an expired clock.
- **KBBK counts once.** `NnueEvaluator.classicalOwns` hands every ending with a bare king and no pawns to Classical, so both evaluators run the same search.

## The four failures

### Two bishops against a king

- **First divergence:** ply 1, `f1e2` against `c1h6`. Both win.
- **Where it goes wrong:** from ply 13 on. The candidate gets to a distance of about 20 plies and shuffles there while the score stays near 970. In 35 moves it gives away 68 plies of distance in 22 small steps, against 12 plies in 5 steps for v0.9.0. The last step, `h5g4` at ply 69, only exceeds the fifty-move limit.
- **Attribution:** without continuation history the candidate is 8.3 plies faster (p = 0.0005, and about 8 on each of the two seeds). Without late quiet pruning it is 5.6 plies faster (p = 0.04), nearly all of it from the second seed, and it loses 3 of the 120 wins to the fifty-move rule. The two together are the smallest established set, and continuation history is the more consistent part.
- **Mechanism:** the harm needs the transposition table that is kept from one move of the game to the next. When it is emptied before every search, v0.9.0 needs 32.8 and 34.2 plies on 40 starts of each seed and the candidate 33.0 and 35.0, so the difference is gone. v0.9.0 has the same weakness in a weaker form, and the two features amplify it (interaction 11.7 plies, p = 0.00015).
- **Ruled out:** mate scores play no part, because none appears during the shuffling and the game is the same without #584. The draw rules of #625 play no part, because the build with both features off contains them and plays the games of v0.9.0. Worse ordering on average is not supported either: in 3,921 sampled nodes continuation history puts the best move slightly earlier. The effect of ordering together with late quiet pruning was not measured.
- **Not known:** which kind of table entry does the harm.

### Queen against a pawn on the seventh rank

- **First divergence:** ply 3, `a4d4`, which costs 6 plies. v0.9.0 plays `e7f6`, the best move.
- **Where it goes wrong:** ply 31, `c3d3`, 12 plies from the win. It costs 10 plies and the queen starts again. The candidate gives away 84 plies in 21 steps, v0.9.0 21 plies in 6.
- **Attribution:** in this one game either feature is enough: with one of them off, the game is won. On random positions there is no loss to attribute. The corpus position at 20 nearby budgets is won 20 times by v0.9.0 and 18 times by the candidate, which is no established difference.

### Saavedra

- **First divergence:** ply 13, `e6e2` against `e6e1`. Both are best moves. The position is queen against rook by then.
- **Where it goes wrong:** ply 17, `e1e3`, which costs 6 plies, and again at ply 25. v0.9.0 gives away 42 plies and still wins.
- **Attribution:** from the queen against rook position both games reach, v0.9.0 wins at 12 of 20 nearby budgets and the candidate at 13. The result of the check was close to a coin toss for either build.

### Rook against rook and bishop

- **The budget is 20,000,000 nodes.** The results first said 10,000,000, which was an error of the report. The candidate gives the same move at both.
- **First divergence:** depth 17. Up to depth 16 the candidate plays `b2b7`, the only drawing move, and it does so in the played game at 2,000,000 nodes. At depth 17 `b2b7` falls to -206 and `b2d2` stands at -199. `b2d2` loses, 27 plies from the next capture or mate.
- **Why the draw is rejected:** no build can tell the two apart. Every score lies near -200. Searches of 5,000,000 nodes along the exact line after `b2d2` show no mate until ply 21. The choice rests on 7 centipawns.
- **Attribution:** at 20,000,000 nodes and above the wrong move needs late quiet pruning. With continuation history off it is another losing move, `b2c2`.
- **v0.9.0 is right without knowing why.** It loses the draw in one of 16 mirrored and rotated copies of the position, the candidate in two. It also lost this draw in its own registered game, at ply 47.
- **Not known:** which skipped move causes the last 8 centipawns. In the 16 copies, builds with late quiet pruning fail more often (11 of 96 against 4 of 96 over three budgets). Random positions show no such cost.

## A narrow correction for KBBK

An ending with a bare king and no pawns never leaves that class. The decision can therefore be taken once, at the root of a search: when the position is such an ending, both features stay off for that search. Every other search remains that of the candidate.

A prototype in a diagnostic worktree did what this predicts:

| | Prototype |
|---|---|
| 40 KBBK games | equal to v0.9.0 in every move, score and depth |
| `mate-kbbk`, both evaluators | won in 45 plies, as with v0.9.0 |
| Bench at depth 13 | 4,119,334 and 4,010,286 nodes, equal to the candidate |
| 15 queen against pawn and 10 queen against rook games | equal to the candidate, except for one that differs once the rook is taken |
| The other three failures | unchanged |

- **Two wider forms were tried and are not recommended.** The same gate at every node also acts inside queen endings. It won 15 of 40 queen against rook games against 21 for the candidate (p = 0.11), and it plays `b2d2` in the rook ending already at 2,000,000 nodes. A mop-up term four times as large gave 41.5 plies and lost one win of 40.
- **Switching both features off everywhere** would give up measured gains of +9.8 and +21.8 Elo with Empyrean I.
- **Risk:** small. Play in bare-king endings goes back to v0.9.0, which also means that its failure in `mate-knbk` stays. There is one test for each search and none for each node. A search that starts in another ending and reaches a bare king is not affected.
- **How to verify it:** a test that such a root uses neither feature and any other root uses both, equality of bench and fixed-depth searches with the candidate outside the class, equality with v0.9.0 on both KBBK seeds, and then the full qualification, because it is a new candidate.

## What follows for the release

**The correction does not make the candidate pass.** By construction Classical would convert 7 wins against 8, which the rule allows, if nothing else changes. Empyrean I would also be at 7 against 8, and would still fail on the first move of `imbalance-rook-bishop` at 20,000,000 nodes, where all first moves have to be right. That is a prediction. No such candidate was checked.

No correction for that position is justified by the evidence. A change that makes it pass would be fitted to one position. The rule stands, so what happens there is the owner's decision.

The weakness behind KBBK, the table kept between moves, is older and costs v0.9.0 about 5 to 7 plies as well. It deserves its own investigation after the release.

## Files

[2026-12-30-endgame-regression-diagnosis-data](2026-12-30-endgame-regression-diagnosis-data/README.md) has the scripts, every game and search, and the patches of the diagnostic builds.
