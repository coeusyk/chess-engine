# Next release candidate: remaining work before a new freeze

> **Status: approved by the owner on 2026-12-31** as five work packages. **Revision 2** of the same day adds package F, within the owner's instruction to weigh the fallback against its regression and to judge whether a narrow correction is justified. Execution in one session with superpowers:executing-plans. It continues [the study of the endgames](2026-12-30-bare-king-and-retained-table.md) and repeats none of its experiments. Its [record](../../engineering/investigations/2026-12-31-retained-table-and-rook-ending.md) holds the evidence this plan starts from.

**Goal:** decide with evidence which corrections go into the next v0.10.0 candidate and which network it carries, and propose its registration.

**Not part of this:** merges, a release, exceptions, formal qualification runs, matches, native timing, training, and any change to the frozen candidate `80d662dc`, its registration `e7f3d45e` or their results.

**Limits:** two logical CPUs, lowest priority, no GPU, node limits everywhere except the registered check with four threads.

## State at the start

| Item | State |
|---|---|
| #640, features off at bare-king roots | draft, CI passes, registered endgames with Classical played: 7 of 9 wins |
| #641, deeper old scores set aside at bare-king roots | draft, CI passes, narrow held-out pass, not yet through the registered endgames or several threads |
| First move of `imbalance-rook-bishop`, Empyrean I, 20,000,000 nodes | fails in every build. The last known blocker |
| `h512_s8_a` | diagnostic stage 1 would pass the optional level. Speed and memory never measured |

## A. The bare-king correction

- [x] Registered endgames on the jar of #641, Classical and Empyrean I, judged by the rule of the registration against the recorded v0.9.0 results. A diagnostic, no qualification
- [x] Score and bound semantics: old lower and upper bounds, and that mate scores are untouched (`applyTtBound` never uses a stored mate score)
- [x] Transitions: into the class with a kept table (40 games exist), and a root outside it after one inside
- [x] Several threads: the registered 50 searches with four threads, and 20 bare-king games with two threads. No fault, no lost win
- [x] Cost: equal trees outside the class are shown. Processor time of the bench against the candidate as a diagnostic. The native time to depth belongs to the qualification
- [x] Comparison with #640 and a recommendation. The held-out games are not repeated

## B. Classical's score for rook and bishop against rook

**Reason:** with the same search Classical finds 6.7 points more of the saving moves than Empyrean I at 20,000,000 nodes and 8.0 more than `h512_s8_a`, on positions that have nothing to do with the release check.

**Change,** on `feat/rook-bishop-classical-score`, stacked on #641:
- `NnueEvaluator.classicalOwns` is also true for exactly one rook each and one bishop, without pawns or anything else. No routing framework, no new option.
- **The bare-king test becomes a method of its own.** `Searcher` asks `classicalOwns` for it today. Without the split the rule of #641 would start to act on this class, which nobody tested.

**Known risk.** Classical orders these positions better and overrates them: on 1,000 drawn positions it gives the lone rook -348 cp on average and Empyrean I -94. A search one capture away compares this score with scores of the network. That can make it trade into a draw or run from one, so the positions before the class are tested by themselves.

| Test in the suite | What it pins |
|---|---|
| membership | both colours and both sides to move. Not with a pawn, a second bishop, a knight or a queen in place of the bishop, or a bishop on both sides |
| score | equal to Classical inside, equal to the network outside, equal for a position and its mirror image |
| transitions | captures and promotions into and out of the class: the accumulators equal a rebuild afterwards |
| bare-king rule | a root of this class still uses deeper old scores |

**Experiments.** Positions never used, exact tables as judge, Empyrean I and `h512_s8_a`, each with and without the change.

| Set | Size | Rule, set before the run |
|---|---|---|
| Defence, one saving move, seed 221, 20,000,000 nodes | 300 | **primary, for each network:** the 95 percent interval of the gain lies above 0 |
| The same at 2,000,000 nodes | 300 | reported |
| Attack, won, at most two winning moves, seed 222, 2,000,000 nodes | 300 | not worse: lower end above -5 points |
| One capture before the class (six men), seed 223, 2,000,000 nodes, judged by the online tables | 150 | harm when the interval lies below 0, or the difference is -3 points or worse |
| Defended for 40 moves with the table kept, the 40 starts of seed 202 | 40 | no fewer draws held, by more than 2 |
| The four other endings of seed 211 | 800 | same move, except where the class can be reached |
| 200 ordinary positions and 10 sequences | 800 searches | identical where no bishop or rook that the class needs is left. Others are counted |

**Added on 2026-12-31 after the first results, before its own run.** In the set one capture before the class Empyrean I lost 3 of 150 correct moves and gained none. In all three the lone rook had to take the last pawn to reach a drawn ending of rook and bishop against rook, which Classical scores at about -380. That is the risk named above. The set was found to be too easy to weigh it (150 of 150 without the change), and only half of it has the lone rook to move. Two more sets, judged by the online tables:

| Set | Size | Rule |
|---|---|---|
| Rook, bishop and pawn against rook, the lone rook to move, drawn, the only saving move takes the pawn, seed 224, both budgets | 150 | the change is **not** recommended as it is when, at 20,000,000 nodes with the network that ships, the interval lies below 0 and the loss is larger than the gain inside the class at the same budget (3.7 points for Empyrean I, 3.3 for `h512_s8_a`) |
| The same material, the side with the pawn to move, won, at most half of the moves win, seed 225, 2,000,000 nodes | 150 | harm as for the set before it |

- [x] `imbalance-rook-bishop` keeps its draw at both registered budgets, with both networks. Reported last and not used to shape the change
- [x] Registered endgames with the change, both networks, as a diagnostic

**The change is recommended** only when the primary rule holds for the network that ships, no rule of harm is met and the registered position holds.

## F. Is the change for rook and bishop against rook worth it, and in which form

**Known when this was written:** inside the ending the change finds 3.7 points more of the saving moves with Empyrean I at 20,000,000 nodes (interval 0.2 to 7.2). One capture before it, where only that capture saves the game, it loses 2.7 points (0.1 to 5.2). The rule of rejection is not met. That shows no gain in playing strength, because neither figure says how often the situation comes up.

**F1. How often.** `freq.py` reads the recorded matches, runs no engine and asks the exact tables: games that reach the ending, results given away inside it, and drawn captures into it by the lone rook, taken or not. Only complete match files are read. No threshold: the counts are the weights for the two figures above.

**F2. A narrower form.** Classical scores the ending only when the root of the search is already in it. `NnueEvaluator.reset` receives every new root, so one field there is enough, `classicalOwns` goes back to its old meaning, and `Searcher` stays as in #641. Positions before the ending are then judged as without the change.

| Check, empty table unless stated | Rule |
|---|---|
| Roots outside the class: the sets `take-224`, `won-225`, `before-223`, and 200 ordinary positions with 10 sequences, both networks | every search equal to #641 in move, score, depth and nodes |
| Roots inside it: `defence-221` and `attack-222` at 2,000,000 nodes | equal to the first form, or, where razoring makes them differ, judged by the rules of package B again, at 20,000,000 nodes for the defence |
| Games that enter the ending with the table kept: the first 60 positions of `take-224`, defended for 40 moves, Empyrean I | no more than 2 draws fewer held than with #641 |
| The registered position and the registered endgames, both networks | as in package B |

**Invalid result, 2026-12-31.** The set "Defended for 40 moves" of package B was played with the attacker of `rook.py hold`: 39 and 40 of 40 held with Empyrean I without and with the first form, 40 and 40 with `h512_s8_a`. **These figures are void.** The attacker took the move that leaves the fewest saving moves, which is mostly a check that gives its rook away. The games lasted 4.5 to 5.0 half-moves on average and none reached 20. They are kept in the data and used for nothing. The attacker of `enter.py` does not leave a piece to be taken while it has another move that keeps the pressure.

**F2a. Does the new attacker test anything?** Written before the run. The same starts (`hold-202`, 40) defended by a player that makes random legal moves, and by Vex with 2,000 nodes a move. The attacker counts as meaningful opposition when the random player loses at least 36 of 40, and when in the games of the real builds at least 5 half-moves per game leave Vex a single saving move. Otherwise its games are reported as weak evidence and decide nothing.

**Outcome of F2a: the second attacker fails its control.** The random player lost 40 of 40, but in the games of #641 only 0.5 half-moves per game left Vex a single saving move, and 51 of 60 ended with a traded piece. Its games are weak evidence and decide nothing. **One replacement and no further one:** Stockfish 19 with 200,000 nodes a move and one thread attacks, on the 40 starts of `hold-202` and the first 60 of `take-224`. It is meaningful opposition when the random player loses at least 36 of the 40 and Vex with 2,000 nodes a move at least 8. When it passes, the rule of 2 draws applies to its games. When it fails, no conclusion is drawn from defended games.

**F2b. Scores of another evaluator in the table.** An entry holds a score, a bound, a depth and an age. It does not say which evaluator the score comes from. With the narrower form the first search inside the ending meets scores of the network for the same positions.

| Test, Empyrean I and `h512_s8_a`, 2,000,000 nodes | Rule |
|---|---|
| **Into the ending:** 200 positions of rook, bishop and pawn against rook (seed 227), in which the lone rook can take the pawn and draw, are searched. The capture and a quiet reply that leaves one saving move are played, and the new position is searched. (First written for the starts of `take-224`, which give only 12 such positions. Changed before the runs.) Arms: narrower form with the table kept, the same with the table emptied, #641 with the table kept. | the kept table is harmful when the narrower form finds significantly fewer saving moves than #641 does (interval below 0). Its distance to the emptied table is reported as the part of the gain that old scores delay |
| **Out of the ending,** which no game can do and an analysis without `ucinewgame` can: a position inside is searched first, then a `take-224` position it comes from with the table kept | reported, with the count of refused captures next to that of the first form. A loss is a limit to be named, and no reason to reject |

**F2c. Added after the independent review, before its build.** The review found a way out of the ending inside a game: a ponder search of an expected capture writes Classical's scores, and another reply of the opponent makes the next root one before the ending. `UciApplication` already empties the table and the quiet histories when the evaluator changes, because entries do not say which evaluator they come from (#259). The narrower form changes the evaluator without telling it. **Correction:** the identity that this check compares also says whether the root is this ending. Nothing else changes.

| Check | Rule |
|---|---|
| Test: the table is emptied once on the way in and once on the way out, not between two roots of the same kind, and never with `EvalType=Classical` | passes, and fails without the correction |
| Out of the ending, 150 positions, both networks | every search equal to one of #641 from an empty table, in move, score, depth and nodes |
| Into the ending, 200 positions, both networks | no significant loss against the narrower form with the table kept (interval not below 0) |
| 60 games against Stockfish that enter the ending, Empyrean I | no more than 2 draws fewer than the 53 without the correction |
| 20 games of the 60 with two threads | no fault |

When a check fails, the correction is dropped and the open paths are named as limits.

**F2d. Added after a second independent review, before its runs.** `enter.py` ended a game as held as soon as the attacker had a legal move that would repeat a position for the third time, although the attacker might have played another. That ended 13 games of the changed build and 5 of #641 early among the 40. It also counted a table win as lost without looking at the fifty-move clock, which goes against #641. **All games against Stockfish are therefore played again with the ending corrected:** a draw is a repetition or a fifty-move draw that has happened, and a loss is a win of the tables within the clock. The results before are superseded. Arms: both controls, #641 and the final form inside the ending with both networks, and in the 60 games that enter it with Empyrean I, and 20 of these with two threads.

- The controls keep their bars (36 and 8 of 40 lost). The rule stays: no more than 2 draws fewer than #641.
- The comparison of the first and the corrected table handling (53 and 51) is not repeated. Its figures were scored wrongly too, and are withdrawn.

**Two checks named by the same review:**
- **#641 and old entries that are set aside.** They stay in the table for three more searches, because a shallower result does not replace them. 100 positions with a bare king (two bishops and a rook, seed 228), each searched after two searches earlier in the same game: the depth reached with 2,000,000 nodes for the candidate, #640 and #641. It is a concern when #641 is on average more than 1 ply behind #640.
- **A ponder search of a capture that is not played,** through `go ponder` and `stop`: the next search equals a cold one in score and nodes. A test in the suite.

**A6. #641 loses depth on a warm table. Added before its runs.** The check above gives a concern: with 2,000,000 nodes #641 reaches 14.2 and 14.6 plies in the second and third search with two bishops, #640 16.2 and 16.2. With a rook it is 12.8 and 12.7 against 16.4 and 16.0. A lower depth is partly wanted, because old deep scores make iterations cheap without new search. The part that is not wanted: an entry that is set aside still keeps a shallower result of the running search out of the table.

- **Measured on the same 100 positions:** #641 with the table emptied before each search, and a diagnostic build in which, at a bare-king root, a result of the running search replaces an entry of an earlier one whatever its depth.
- **Reading:** the side effect is real when #641 with the kept table stays more than 1 ply behind the emptied table, and it is the storing when the diagnostic build closes at least half of that distance.
- **If so,** the diagnostic build plays the 160 mates with two bishops and the 60 with a rook of seed 101 against the recorded games of #641 and #640. These starts were used before, so the comparison is exploratory. The build is preferred to #641 only when no win is lost and the mates are not longer than those of #641 (upper end of the interval at most +2 plies), as the smaller defect. No new claim on the length of the mates follows from it.

**F3. The decision.** In this order:
1. **Defer** when the narrower form fails a check, and state what that means for the registered position.
2. **The narrower form** when it passes, because it keeps the measured gain without the measured loss and is no larger than the first form.
3. **The first form** only when the narrower one fails and F1 shows that its gain outweighs its loss.

A match cannot settle this. An ending reached in about one game of 200 moves the score by far less than a match of any affordable length resolves.

**Processor time** is deferred: a game runs on the host, and a comparison under that load is no evidence. It is measured when the host is free, as a diagnostic, and the native gate belongs to the qualification.

## C. Proposal for the candidate

**Decisions of the owner, 2026-12-31, evening:** #641 is merged after one narrow review of its last correction, and #640 is closed as superseded. Empyrean I stays the optional network of v0.10.0 and Classical the default. The qualification of `h512_s8_a` waits until after the release, as a replacement for Empyrean I and not as a second network. The confirmation on 900 positions is not started.

**Composition**

| Part | State |
|---|---|
| Base | develop at `79b04c58`, with #641 as corrected. #640 is closed |
| Rook and bishop against rook | included, merged with #643 as `c09f9463`. The preregistered diagnostic failed and stays failed. The owner approved the change on 2026-12-31 as a named departure from the rule of F3 ([section 4 of the record](../../engineering/investigations/2026-12-31-rook-bishop-classical-score.md#4-the-decision-on-rook-and-bishop-against-rook)). It is no exception from a gate of the qualification |
| Networks | Classical by default, Empyrean I as the option |
| Not part of it | `h512_s8_a`, #621 |

**Path to the release.** The owner authorized steps 1 to 4 on 2026-12-31, each only when the one before it has passed. A failure stops the run by the registered rules, and nothing is repeated for a better result.

- [x] 1. #643 merged with CI passing on the merged tree. The engine code is byte for byte what Claude Opus 5.6 had reviewed
- [x] 2. Freeze: develop `c09f94633f968105ed5928c070fc5430258b3693`, version 0.10.0, because the first candidate was never published
- [x] 3. A fresh registration as a document of its own, `docs/releases/v0.10.0-readiness-2.md`. The registration of the first candidate, its head `e7f3d45e` and its failed result in #632 stay as they are. New: commit, jar and hashes, match seeds, the reason for the second candidate and the departure above. The same: every rule, limit and count. A reader without part in the work compares it with the first one and with the code
- [x] 4. **The peak memory with Empyrean I failed on 2026-12-31, 15.1 MiB above v0.9.0 where 10 are allowed. The owner made an exception for this figure alone, and the run goes on** ([results](../../engineering/investigations/2026-12-31-release-0100-second-qualification-results/README.md)). CI, the tactical screen, the played endgames, four threads, start-up and growth passed. The registered checks in their order, about 2 hours on WSL and 6.25 hours native, then matches A, B and C
  - [x] Root tables, clock, time to depth
  - [x] Match A: pass, +48.6 Elo (38.4 to 58.8)
  - [x] Match B: pass, +79.5 Elo (66.1 to 93.0). The first attempt is void, stopped at the word of the owner before a game had finished. Replayed on 2027-01-01 with the same artifacts, settings and seed
  - [x] Match C: pass, +67.2 Elo (57.9 to 76.5)
- [x] 5. The report, in the record of the results, with the statistics checked against the game records. Drafts of the changelog, the release notes and the card in a pull request of their own
- [x] 6. Release preparation: #644, #645 and the record of the first candidate (#632) merged, README and CCRL guide brought to v0.10.0, develop built with the Java of the release workflow to the qualified jar
- [x] 7. The release by [the procedure](../../releases/v0.10.0-checklist.md): promotion to master, tag, workflow, comparison of its jar with the qualified one, publication. [Published on 2027-01-01](https://github.com/coeusyk/chess-engine/releases/tag/v0.10.0)

**Dropped from step 3:** two further checks that this plan had named, bare-king games with several threads and the depth on a warm table. The owner asked for the established procedure. Both were measured as diagnostics, and their results are in the record.

**After the release, `h512_s8_a`:** the registered optional-level screen (about 50 minutes on WSL), the native session for speed, start-up and memory (about 25 minutes), a match against Empyrean I under its own registration, then packaging. Its evidence so far is in the two records of 2026-12-31 and in that of 2026-12-23.

## D. Unattended runs

**Fault:** the queue script read the exit code after another command had replaced it, so a failed step counted as a success. The coordinator waited for a file that only a successful step writes, without a limit.

- [x] The existing `lane.sh` keeps the true exit code and gets a `wait` call that ends when the queue is done, when a step failed, when the runner is gone, or at a clock time
- [x] `lane_test.sh` shows each of the four ends within seconds, and that the old form hangs
- [x] The runs of this plan use it

## E. Research directions for the next network

- [x] Recorded in [the NNUE research folder](../../architecture/research/nnue/next-cycle-endgame-supervision.md): exact labels for positions with five men or fewer, and a better composition of the endgame data. The measured weakness and the assumed cause stay apart. No training

## Review and record

- [x] One independent review, Gemini Helium at high effort through `agy`, of the new code and the new evidence
- [x] Record `docs/engineering/investigations/2026-12-31-rook-bishop-classical-score.md` with data, entry in `dev-entries/misc.md`

## Execution record

- **Approved revision and reference:** this file as first committed. Approval of the owner on 2026-12-31
- **Progress, 2026-12-31:**
  - A done. #641 corrected in `0e6d5dd4` after the depth check (A6), reviewed, its tests completed in `d01448bc`, and merged as `79b04c58` with CI passing on the merged tree. Registered endgames with Classical would pass
  - B done. The first form met the primary rule at its edge and lost saving captures before the ending
  - F done. The final form misses the primary rule (+3.3, -0.1 to 6.8), passes every other check. By F3 this means defer
  - C written above. D done, `lane_test.sh` 14 of 14. E recorded
  - Results and faults: [record](../../engineering/investigations/2026-12-31-rook-bishop-classical-score.md)
- **Branches:** both changes are on develop. The first form of the change for the ending is on the local branch `feat/rook-bishop-classical-score`, and its patch is in the data of the record
- **Next action:** none, the plan is complete
- **Final review:** three done on 2026-12-31. Gemini Helium and Claude Opus 5.6 on the whole, Claude Sonnet 5.6 on the correction of the storing in #641, all at high effort. Findings resolved
