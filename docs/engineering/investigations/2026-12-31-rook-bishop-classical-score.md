# Rook and bishop against rook for the networks, and the checks of #641

Continues [the study of the retained table and the rook ending](2026-12-31-retained-table-and-rook-ending.md) under [this plan](../../superpowers/plans/2026-12-31-release-candidate-readiness.md). All of it is diagnostic. The frozen candidate `80d662dc`, its registration and their results are unchanged, and nothing here is a formal qualification.

- **#641 had a defect, which is corrected.** Entries that its rule sets aside kept new results out of the table and cost 2 to 4.6 plies of depth on a warm table. With the correction it reaches the depth of an empty table, passes the registered endgames with Classical and shows no fault with two and four threads.
- **#641 does not touch the last known blocker.** With Empyrean I the first move of `imbalance-rook-bishop` still fails.
- **Letting Classical score rook and bishop against rook helps the networks inside that ending** and in its first form harmed them one capture before it. The final form acts only when the search starts inside the ending and empties the table when a game enters or leaves it.
- **The final form misses the primary rule by the smallest margin.** At 20,000,000 nodes it finds 280 of 300 saving moves against 270, +3.3 points with an interval of -0.1 to +6.8. The rule asked for an interval above 0. The change was nevertheless included, as a named departure from that rule (section 4).
- **Against a strong attacker the effect is large.** Stockfish 19 beats Empyrean I in 20 of 40 drawn endings without the change and in 3 with it. These games were not the primary test.
- **In play it is worth about half an Elo.** The ending comes up in about one game of 200.

## 1. The checks of #641

| Check | Result |
|---|---|
| Registered endgames, Classical, final version | 7 of 9 wins, 8 of 9 draws, all first moves right. v0.9.0 has 8 and 8, one win fewer is allowed: would pass |
| Registered endgames, Empyrean I (before the correction of the storing) | 7 of 9 and 8 of 9, one first move wrong at 20,000,000 nodes (`imbalance-rook-bishop`): would fail |
| `mate-kbbk` | won in 35 plies in the final version, 59 before the correction, 45 with #640 and v0.9.0. One game, and no evidence for any side |
| Four threads, the 50 registered searches of 5 seconds (before the correction) | no failure with Empyrean I and with `h512_s8_a`. Only 2 of the 50 positions have a bare king |
| Bare-king games with several threads, final version | 20 of 20 with two bishops (2 threads) and 20 of 20 with a rook (4 threads) won |
| Bounds in the table | old lower and upper bounds are set aside like exact scores. The same bounds of the running search still count. Stored mate scores were never used for a cutoff. A deeper old one no longer starts a singular extension test at a bare-king root either |
| Everywhere else | 800 ordinary searches with Classical and Empyrean I equal those before the correction |
| Tests | 16 cases in `OldScoresAtBareKingRootTest`. Eleven wrong versions of the change are each caught |

### Old entries shut new results out

The table refuses a shallower result for a position while the deeper entry is less than four searches old. The rule of #641 does not use such an entry, and before the correction it stayed all the same, so the position was searched again at every visit. The second review found this in the code. The tests had missed it, because they planted entries four searches old.

Depth reached with 2,000,000 nodes in the second and third search of a game, 50 positions each:

| | Two bishops | Rook |
|---|---:|---:|
| Candidate `80d662dc` | 17.0, 16.8 | 16.7, 15.7 |
| #640 | 16.2, 16.2 | 16.4, 16.0 |
| #641 before | **14.2, 14.6** | **12.8, 12.7** |
| #641 before, table emptied each time | 16.7, 16.5 | 17.4, 16.4 |
| **#641 corrected** | 16.8, 16.7 | 17.5, 16.4 |

**Correction:** at a bare-king root a result of the running search replaces an entry of an earlier one whatever its depth. The mates of seed 101 were played with it. These starts had been used, so this is exploratory, and the plan allowed one conclusion only, that the corrected version is the smaller defect:

| Mean plies, corrected against | before | #640 |
|---|---:|---:|
| Two bishops, 160 | -0.6 (-1.5 to 0.3) | -4.8 (-6.7 to -2.8) |
| Rook, 60 | -1.0 (-1.7 to -0.3) | -2.1 (-3.3 to -0.9) |
| Queen, 60 | -2.2 (-3.0 to -1.4) | -2.0 (-3.1 to -1.0) |
| Bishop and knight, 40, closest distance | -0.1 (-0.7 to 0.5) | -0.4 (-1.2 to 0.4) |

No win was lost against either, and no game with two bishops took more than 60 plies (9 with #640).

With the [held-out comparison](2026-12-31-retained-table-and-rook-ending.md#1-the-kept-table), which was not repeated for the version before the correction, nothing is left that outweighs the shorter mates of #641: no win lost, equal searches wherever no king is bare, no fault with several threads. Two costs remain. It reads the table's age and so relies on callers to count it up between searches. Its native time to depth has not been measured.

### Processor time

The bench (31 positions, depth 13) on WSL, eight rounds in turn on one physical core with no other work on the host. All builds search the same nodes, 4,119,334 with Classical and 4,010,286 with Empyrean I. Median ratio to the candidate:

| | Classical | Empyrean I |
|---|---:|---:|
| #640 | 1.000 (0.982 to 1.034) | 1.012 (0.998 to 1.031) |
| #641 corrected | 0.997 (0.961 to 1.019) | 1.001 (0.984 to 1.027) |
| #641 with the change of section 2 | 0.989 (0.969 to 1.027) | 1.003 (0.989 to 1.040) |

No cost is seen. The ranges are those of single rounds, so a difference of one percent would not show.

**Outcome:** #641 was merged into develop as `79b04c58` on 2026-12-31, and #640 closed as superseded.

## 2. Classical's score for rook and bishop against rook

Two forms were built on #641 and measured. Neither is on the remote as a branch. Both patches are in the data folder.

- **First form:** Classical scores the ending wherever a search meets it.
- **Narrower form:** only when the root of the search is in the ending. `NnueEvaluator.reset`, which receives every new root, notes it. One engine file, about 15 lines, and no change to `Searcher`. **Final form** below means the narrower form that also tells the table about the change of evaluator (see "Scores of another evaluator in the table"). Its patch is `narrower-form.patch`.

### One step before the ending

150 random positions of rook, bishop and pawn against rook in which the lone rook must take the pawn to draw. Exact tables judge.

| | #641 | first form | narrower form |
|---|---:|---:|---:|
| Empyrean I, 20,000,000 nodes | 150 | **146** (-2.7 points, -5.2 to -0.1) | not run, see below |
| Empyrean I, 2,000,000 nodes | 149 | 144 | 149 |
| `h512_s8_a`, 20,000,000 nodes | 150 | 147 | not run |
| `h512_s8_a`, 2,000,000 nodes | 150 | 146 | 150 |

**Reason:** Classical calls the drawn ending lost for the lone rook, by about 380 centipawns. Next to the scores of the network the saving capture looks worse than moves that lose. The first set for this risk (150 positions, 3 lost) was too easy to weigh it, so this one was added, with its rule written first. The rule rejected the first form only for a loss larger than the gain inside the ending, and it was not met. That is no proof of a net gain. Two more sets of 150 fit the picture: in won positions with the pawn the first form found 148 (Empyrean I) and 150 against 150 and 150, in the easy set 147 and 149 against 150 and 150. Classical itself finds 141 of the 150 saving captures.

**The narrower form searches these positions exactly as #641 does:** 900 searches on three sets with both networks and 800 of ordinary play, every move, score, depth and node count equal. The node limit does not enter that argument, so the larger budget was not repeated.

### Inside the ending

| Empty table | #641 | first form | narrower form |
|---|---:|---:|---|
| Saving moves of 300, 20,000,000 nodes, Empyrean I (primary) | 270 | 281: +3.7 (0.2 to 7.2), rule met | 280: +3.3 (-0.1 to 6.8), **rule missed** |
| the same, `h512_s8_a` | 273 | 283: +3.3 (0.0 to 6.6), rule met at its edge | 283: +3.3 (-0.1 to 6.8), **rule missed** |
| Saving moves, 2,000,000 nodes, Empyrean I | 254 | 279 | 275: +7.0 (3.0 to 11.0) |
| the same, `h512_s8_a` | 254 | 277 | 274 |
| Winning moves of 300, 2,000,000 nodes, Empyrean I | 284 | 293 | 293: +3.0 (0.9 to 5.1) |
| the same, `h512_s8_a` | 286 | 293 | 292 |

The two forms are not told apart by these figures: at 20,000,000 nodes they differ in whether the saving move is found in 5 of 300 positions with Empyrean I and in 8 with `h512_s8_a`. The exact sign tests do not reach 0.05 for either form (p 0.06 to 0.09), so the interval of the first form is no firm pass either. They are not identical because razoring stays off for the networks in the narrower form. The gain is about half of the 6.7 points that the earlier study measured for Classical as a whole. No second sample was drawn to turn the missed rule around.

### Defended games

**Three sets of results are void or superseded.** Interim reports quoted figures of the first and the third before their faults were found.

1. **First attacker, void.** 39 and 40 of 40 held with Empyrean I without and with the first form, 40 and 40 with `h512_s8_a`. It chose the move that leaves the fewest saving moves, which is mostly a check that gives its rook away. The games lasted 4.5 to 5.0 half-moves on average and none reached 20.
2. **Second attacker, failed its control.** It no longer offered pieces, but left Vex a single saving move only 0.5 times a game, where the plan asked for 5. Its games decide nothing.
3. **Stockfish with a wrong end of the game, superseded.** A game counted as held as soon as the attacker had a legal move that would repeat a position for the third time, although it might have played another. That ended 13 games of the changed build and 5 of #641 early among the first 40. A win of the tables also counted without the fifty-move clock, which went against #641. The second review found both.

**All games were played again with correct endings.** Stockfish 19 attacks with 200,000 nodes a move and no tables. Its control was set before: a player of random moves loses at least 36 of 40, and Vex with 2,000 nodes a move at least 8.

| Defender, 2,000,000 nodes a move, table kept, 40 moves | #641 | with the final form | |
|---|---:|---:|---|
| Control: random moves | | 1 of 40 | |
| Control: Vex with 2,000 nodes | | 11 of 40 | |
| **Empyrean I, 40 drawn starts** | 20 | **37** | +18, -1, p below 0.0001 |
| **`h512_s8_a`, the same starts** | 24 | **38** | +14, -0, p 0.0001 |
| **Empyrean I, 60 games that start one capture before the ending** | 27 | **56** | +30, -1, p below 0.0001 |
| Empyrean I, 20 of these with two threads | 11 (one thread) | 18 | no fault |

A single search errs in one position of ten or less, and a defence needs dozens of them. So a few points per move decide many games. The rule for these games was no more than 2 draws fewer. The size of the gain was not predicted, and the games were not the primary test.

### Scores of another evaluator in the table

An entry holds a score, a bound, a depth and an age. Nothing says which evaluator the score comes from. The engine therefore empties the table when the evaluator changes (#259). The narrower form changes the evaluator when the root enters the ending, and at first it did not say so. Four ways were open:

| Way | What was reused | Now |
|---|---|---|
| Into the ending, in every game that reaches it | scores of the network, in cutoffs, bounds and singular extensions, and through them the first aspiration windows. The quiet and continuation histories too | table and histories emptied |
| A ponder search of an expected capture, then another reply of the opponent | Classical's scores, in a search before the ending | the same |
| Stepping back in an analysis without `ucinewgame` | the same | the same |
| Leaving the ending by a capture | nothing: positions with five men do not come back, and what follows was scored by the same evaluator before and after | the same |

The second way was missing from the first version of this record, which said that no game can lead back. The independent review found it.

**The correction is one condition** in the check of #259: the identity of the evaluator also says whether the root is this ending. It applies to all threads, because it runs before the helper threads start and each of them resets its evaluator with the same root. Its checks were written before it was built:

| Check | Without the correction | With it |
|---|---|---|
| Tests in `UciEvaluatorSwitchTest`: the table is emptied once on the way in and once on the way out, never with Classical. After a ponder search inside the ending the next search before it equals a cold one in score and nodes | fail | pass |
| Out of the ending, 150 positions, refused captures | 4 and 4 (Empyrean I, `h512_s8_a`) | 1 and 0. All 300 searches equal those of #641 from an empty table |
| Into the ending, 200 positions, saving moves | 190 and 191 | 193 and 190, no significant difference |

On the way in #641 finds 185 and 188. So the gain at the first move inside is +4.0 (0.4 to 7.6) with Empyrean I and not shown with `h512_s8_a`, +1.0 (-2.4 to 4.4). An arm that emptied the table and kept the quiet histories found 193 and 195. The difference of 5 with `h512_s8_a` is not significant (p 0.13).

**What stays open:** emptying costs time on the clock. The loop alone took the second reviewer about 14 ms with 64 MB and 55 ms with 256 MB, the largest size the table grows to. It happens once in a game, and again for each ponder search of a capture into the ending that is not played. Then the table and the quiet histories are lost for the next search. Code that uses `Searcher` without the UCI layer has to do the same itself. Two older gaps of #259 are outside this work: a network file replaced under the same path is not noticed, and `EvalFile` can change between two reads when a GUI sends options during a search, which UCI forbids.

### Everything else

- **Registered endgames, final version with the corrected #641:** Empyrean I 7 of 9 wins and 9 of 9 draws, `h512_s8_a` 7 and 9, all first moves right with both. Both would pass. `imbalance-rook-bishop` is held at both registered budgets.
- **Drawn positions look lost.** On the 300 drawn defences the median score of the defender goes from -170 to -413 with Empyrean I and from -85 to -412 with `h512_s8_a`, as Classical always scored them. A rule that resigns for one side alone at 400 would lose held draws. The matches of the project need both sides to agree (`twosided=true`).
- **Four other endings,** 797 positions: the first form changed one result, for the worse (`h512_s8_a`, rook and pawn against rook). The narrower form cannot change them, because their searches do not start in the ending.
- **Suites, final version:** engine-core 1,273 tests (6 skipped) and engine-uci 241 (9 skipped), no failure.

### How often it matters

`freq.py` read 64,346 recorded games of 22 matches between Vex builds.

| | Count | Share of games |
|---|---:|---:|
| Games that reach the ending | 349 | 0.54 percent |
| Moves inside it that gave a result away (several can fall in one game) | 126 | at most 0.20 percent |
| Positions where the lone rook could draw by capturing into it | 50 | 0.08 percent |
| of these, capture not played | 12 | 0.02 percent |

Preventing all 126 at half a point each would be worth 0.7 Elo, and about half of that for one side, because both sides made these errors. By the names of the folders, 9 of the 22 matches used a network. There the ending came up in 0.74 percent of the games, and the same estimate gives 1.0 Elo and 0.5 for one side. The matches end some games early by agreement of the scores, so the counts are low. A match of affordable length cannot measure an effect of this size.

## 3. `h512_s8_a`

- **Known:** two accepted matches in sequence place it above the network that beat Empyrean I. On #640, stage 1 of its screen would pass the optional level. With the narrower form it passes the registered endgames.
- **Not known:** speed, start-up and memory on native Windows, and any game against Empyrean I, Classical or another engine. Its screen has not been run on #641.
- **In the ending of this study it is not shown to be better than Empyrean I** (273 and 270 saving moves, 24 and 20 of 40 games).

## 4. The decision on rook and bishop against rook

**The preregistered diagnostic failed.** The primary rule of the plan asked for an interval above 0 at 20,000,000 nodes, and the final form gave -0.1 to +6.8 with both networks. By the order written in the plan (F3) this means defer. The result stands, and nothing below changes it or replaces it.

### What was fixed in advance, and what was not

| Finding on the final form | Status |
|---|---|
| Saving moves at 20,000,000 nodes: +3.3 points (-0.1 to 6.8), both networks | **primary rule, failed** |
| Winning moves inside the ending: +3.0 (0.9 to 5.1) and +2.0 (-0.1 to 4.1) | rule against harm, met |
| Every search outside the ending equal to #641 from an empty table: 900 positions before it, 800 ordinary searches, 300 after leaving it | rule, met |
| Stockfish as attacker is meaningful: a random player loses 39 of 40, Vex with 2,000 nodes 29 of 40 | control set in advance, met |
| No more than 2 draws fewer held than #641 | rule against harm, met |
| Registered position and registered endgames, both networks | rule, met as a diagnostic |
| **The size of the gain in the games:** 37 against 20, 38 against 24, 56 against 27 | **exploratory.** The rule for the games asked for no harm. That they would show a gain, and one of this size, was not predicted |
| Saving moves at 2,000,000 nodes: +7.0 (3.0 to 11.0) and +6.7 (2.4 to 10.9) | reported, no rule |

### Are the games sound evidence

- **Pairs:** the same starts for both builds, drawn by the tables, chosen before the change existed (`hold-202`) or by its preset rule (`take-224`). None of the 40 is in the primary set. Of the starts where the builds differ, 62 go to the change and 2 against it. The two networks share the 40 starts, so these are not three independent samples.
- **Endings:** `verdict_games.py` replays every game. All that count as held were still drawn by the tables when they stopped.
- **Weakest point:** many of them stopped at the cap of 40 moves, 11, 10 and 24 with the change against 3, 5 and 8. If every capped game counted as lost for both, the gain stays (26 against 17, 28 against 19, 32 against 19, p 0.04, 0.02 and 0.01). If they counted against the change only, it would no longer be significant. That reading is not plausible. The change loses the draw in 0.24 to 0.33 of 100 moves, #641 in 2.6 to 3.4. At these rates playing the capped games out to the fifty-move rule would add about 1 loss with the change and 5 without.
- **Budget:** the games used 2,000,000 nodes a move, the primary test 20,000,000. The gain per move is larger at the smaller budget. A move at 5+0.05 or 20+0.2 usually has fewer than 2,000,000 nodes, so the games lie closer to play than the primary test. They do not show the gain at 20,000,000 nodes.
- **History:** the games were scored wrongly twice, and the second fault favoured the change. The final ones were run once after the correction, under rules written before.
- **One attacker,** without tables. The winning side was tested on positions and not in games.

### Change of the evaluator and other risks

- Kept scores cannot cross in either direction through the engine's commands. The table is emptied, the tests compare the next search with a cold one, and both reviews traced the paths.
- Emptying costs 14 to 55 ms, once in a game that reaches the ending.
- A drawn position reads -4 pawns for the defender. A GUI that resigns for one side alone at that score would lose half a point.
- One more special case in the evaluator. It is to be tested against every new network and removed when it no longer helps.

### The options

| | A. Include it, on the strength of the games | B. Confirm first with 900 positions | C. Leave it out |
|---|---|---|---|
| What it means | departs from the plan's rule, stated in the release notes and in the registration | independent, judged alone, under the failed rule | keeps the rule and the blocker |
| Cost | none | about half an hour on a free host | an exception for `imbalance-rook-bishop`, or no release |
| What could go wrong | the gain at large budgets is smaller than hoped, and could be nothing | 10 percent chance to fail although the gain is real. A failure would leave the games as they are | a known weakness ships, or nothing does |
| What it would settle | | whether the gain exists at 20,000,000 nodes. The question for the release is whether the change helps and harms nothing in play | |

**Recommendation: A.** The confirmation would answer a narrower question than the one the release asks. A pass would change nothing, and a failure would not outweigh games in which the ending is held 1.6 to 2.1 times as often, and searches elsewhere that are identical. The formal qualification tests the change again in any case, on the registered position, in the registered endgames and in match C.

The departure has to be named as one: **the change was selected although its preregistered primary diagnostic failed, on exploratory evidence from games and on rules against harm that it met.** An earlier version of this section recommended B.

**Decision:** the owner approved option A on 2026-12-31. The change was merged with #643 as `c09f9463`, and the confirmation on 900 positions was not run. No further work on the change follows.

## 5. Unattended runs

- **Fault of the night before:** the queue script read an exit code after another command had replaced it, and a waiting script had no limit. `lane.sh` keeps the code and its `wait` ends when all is done, when a step failed, when the runner is gone, or at a clock time. `lane_test.sh` shows each end in 10 seconds and reproduces the old fault. The review found further ways to end wrongly, which are closed and tested as well: a queue that does not exist, a wrong call, a queue read while it was being written, and a failure hidden in a pipe.
- **It paid off the same day.** The first jar of the narrower form was wrong. A deliberately wrong version had been compiled for a check of the tests, and the restored source carried an older time stamp, so Maven kept the wrong class. The first comparison failed after two minutes and stopped the wait. The jar was built again from clean, its bytecode checked and the results of the wrong jar deleted.

## 6. Limits

- Native time to depth is not measured. The WSL figures of section 1 are a diagnostic and pass no gate.
- Everything was searched with one thread and fixed node counts, except where threads are named.
- 20,000,000 nodes were run for the defence only, and before the table was emptied on entry. Those searches start from an empty table, so the emptying does not touch them.
- The defended games use one attacker at one budget. The 40 starts are random drawn positions and not typical of play. Games that enter the ending were played with Empyrean I only.
- The count of games comes from matches between Vex builds. A large part of them used Classical.
- Neither correction was run through the tactical screen in its final version.
- The checks with four threads ran partly on two logical processors.

## 7. Reviews

- **First review (Gemini Helium, high effort),** on the narrower form before the correction of the table. It recomputed the results and named two blocking findings: the ponder search that leads out of the ending, and ways in which the waiting script could still end wrongly.
- **Second review (Claude Opus 5.6, high effort, without any context of the work),** on the version after that. Nothing blocking. It found the wrong end of the games, the ignored fifty-move clock, the entries that shut new results out in #641, and two overstated sentences. It advises to merge #641 and not to merge the change for rook and bishop against rook yet, and proposed the confirmation.
- **Third review (Claude Sonnet 5.6, high effort),** of the correction of the storing alone (`0e6d5dd4`). The code is safe to merge. It covered the replacement across the wrap of the generation, scores and bounds, and several threads. One gap in the tests: nothing pinned that a deeper result of the running search is kept. `d01448bc` closes it, and three wrong versions that had passed are now caught.
- All findings are resolved above. The games replayed after the second review, and section 4, have not been read by a third party.
