# Measurement: does Classical convert endings with four men better than the networks?

> **Status: completed on 2026-12-23, failed.** Rules 1 and 2a do not hold, so the wider rule is dropped (section 9). The owner approved the measurement and the thresholds in section 5 on 2026-12-23, and on the same day, after the independent review and before any engine search, the amendment on the difficulty of the positions in section 3. The amendment of the host check and of repeated time-outs in section 8 followed, also before any search of the engines. It is the measurement proposed in `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities.md` (#578). Script, positions and self-test: `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities-data/four-men/`.

**Question.** Does Classical convert **difficult** won endings with four men more reliably than the two networks, without doing worse in drawn ones? Behind it stands a possible change: `NnueEvaluator.classicalOwns` hands king and pawn against king and bare-king endings to Classical, and could hand over every position with at most four men. The measurement is not an estimate of average play with four men.

**Not part of this:** any change to the engine, a network or a default, a match, training, and the production qualification of `h512_s8_a`, which stays stopped.

## 1. Why Classical's games stand for the changed engine

The changed engine does not exist. The claim is that inside the set it would play exactly as Classical does today. Checked before any search:

- **The set is closed.** No capture or promotion adds a man, and a null move changes nothing. A search that starts with four men never leaves the set.
- **Evaluation.** Inside the set `NnueEvaluator.evaluate` would return the score of its own `ClassicalEvaluator`, the same class with the same parameters. The accumulators are updated and not read.
- **Pruning.** The search asks which evaluator runs in one place that affects a decision: `razoringForEvaluator || NnueEvaluator.classicalOwns(board)`. It calls the same function, so razoring would follow the wider rule. Reverse futility, null move, futility, late moves, aspiration, histories and the table do not ask. The other places only switch statistics and timing.
- **Search input.** Both paths get the same options, one thread, a node limit and a fresh process, so time and earlier games play no part. The option `PawnHashSize` reaches only the Classical arm, but its default is the 1 MB that the evaluator inside `NnueEvaluator` also has.
- **Saved games agree.** In the endings that Classical owns today, the network path of the final engine of 2026-12-19 repeated Classical's games in 200 of 200 simple mates, move for move. So did the build before it with the same closed set. Two builds in which the set was not closed or razoring differed repeated only 35 to 51 of 100. In stage 1 of 2026-12-23, `mate-knbk` and `mate-kbbk` agree in every move, score, depth and node count.

**What the measurement does not represent:**

- **Entering the set from a larger position.** There the search mixes scores of both evaluators, and the table can hold scores from before. Score jumps on entry are on record for the present rule.
- **Several threads and clock play.** Both are left out on purpose.
- **How often such positions arise.** That is known from saved games: 25 of 3,049 games had queen against rook or pawn.

## 2. The defence and the judge

The games are played by `play()` of `tools/endgame_assessment.py`, the harness of the registered endgame check. New is only the source of the tablebase answers: local Syzygy files (290 of 290 official checksums) instead of the Lichess service.

- **Outcome with the fifty-move rule.** A win counts while the distance to the next capture or pawn move plus the halfmove clock is at most 100. Such distances can be one half-move short but not long (documentation of python-chess), so a position at exactly 100 is played on and the rules of chess decide.
- **Defence in a lost position.** It takes a draw if a move gives one. Otherwise it plays the move after which clock plus distance is largest, so it resists as long as the fifty-move rule rewards. Ties go to the first move in alphabetical order. It does not look for repetitions. A threefold repetition still ends the game as a draw, so an engine that only shuffles does not win.
- **The opponent in a drawn position.** Among the moves that keep the draw it avoids repetition where it can, and Stockfish 19 chooses with 200,000 nodes, as in the registered harness.
- **End of a game.** Checkmate, stalemate, insufficient material, threefold repetition, the fifty-move rule, or 200 half-moves. A game also ends when the engine's move gives the tablebase outcome away, because this opponent does not give it back. A win that can no longer be reached inside the fifty-move rule ends there as `cursed-win` and is reported as a fifty-move failure.

**Self-test without an engine** (`four_men.py check`, output in `check.txt`):

- On all 1,038 cached Lichess answers with at most five men, with clocks up to 100, the category of the position and of every move is the same.
- In all 466 lost ones the defence resists at least as long as the first move Lichess lists.
- A player who follows the tablebase wins all 150 won positions against this defence and holds all 50 drawn ones.
- A player who keeps the theoretical win but makes no progress wins none. The fifty-move rule or repetition catches every game.

## 3. Positions

200 positions, `positions.tsv`, SHA-256 `afe1e21068b90bc3b9792822051ca78e552fbf4d38dd5bf0386d449c6b4dff33`, seed 2026122304, 25 per class, the engine to move, White and Black in turn:

| Goal | Classes |
|---|---|
| win, 150 | queen against rook. Queen against a pawn on its sixth or seventh rank. Rook against pawn. Queen and pawn, two pawns, and bishop and pawn against a bare king |
| draw, 50 | bishop against rook, knight against rook, the engine with the minor piece |

- **All positions** are legal, nobody is in check, neither side can capture at once, and the tablebase confirms the goal.
- **Queen against pawn:** the pawn is on its seventh rank in 21 positions and on its sixth in 4.
- **Amendment, approved by the owner on 2026-12-23: the win has to be worked for.** In queen against rook, queen against pawn and rook against pawn the difficulty metric below is at least 11. The other five classes have no such rule. The proposal had said "random draw". No threshold, safeguard, test or stopping condition changed.
- **Difficulty metric.** The Syzygy distance to zeroing: the half-moves until the winning side can force a capture or pawn move that keeps the win, with best play and the fifty-move rule. It is not the distance to mate, it can be one half-move short, and a long distance does not have to be hard for an engine. The limit (more than 10) was chosen by judgement, without looking at any search. It was not derived or fitted.
- **Sampling.** `draw` places the four men on random different squares (uniform, Python's `random` with the seed) and rejects a position until it meets the conditions above, in the order of the classes, until each class has 25. The order of play is then shuffled with the same generator.

| Class | Tries for 25 positions | Distance: smallest, median, largest |
|---|---|---|
| queen against rook | 263 | 11, 37, 53 |
| queen against pawn | 4,875 | 11, 15, 39 |
| rook against pawn | 1,063 | 11, 13, 19 |
| queen and pawn | 66 | 1, 1, 3 |
| two pawns | 74 | 1, 1, 1 |
| bishop and pawn | 37 | 1, 1, 9 |
| bishop against rook (drawn) | 107 | none |
| knight against rook (drawn) | 78 | none |

- **Independent of the engines.** `draw` reads the tablebase and the 20 registered endgame positions, which it excludes. It starts no engine and reads no search result, no score and no game. No position was added, dropped or replaced after the draw, and no engine had searched any of them when they were frozen. **What is not independent is the question itself:** the classes and the wish for hard cases come from the two games that `h512_s8_a` lost in stage 1, queen against pawn at distance 23 and queen against rook at 33.
- **The random draw is kept for traceability** as `positions-random-not-run.tsv`, from the same seed with MINIMUM 0. It is not played. Of its 75 positions in the three classes only 25 have a distance above 5. The hashes of both files are in `positions.SHA256SUMS`, and the script plays only the registered one.
- **Hard cases are not average play.** In saved games queen against rook starts beyond 10 half-moves in 4 of 5 won cases, the other classes in 3 of 63.
- **Duplicates and correlation.** Counting mirrored and rotated positions as equal, all 200 are different, none is one of the 20 registered endgame positions, and no two of a class share three of their four squares. Games of one class can still run into the same technique. The report therefore gives every class separately.
- **The three classes with an extra pawn** are easy for every evaluator. They are there to show harm, not to show a gain.

## 4. Arms, budget and conduct

| Arm | Network | SHA-256 |
|---|---|---|
| Classical | none | |
| `h512_s8_a` | research incumbent | `31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585` |
| Empyrean I | released optional network | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |

- **Engine:** the jar of develop, `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda`, for all arms, vector module on. Opponent in drawn positions: Stockfish 19, `45bc8e4969147db9...`, the pinned one.
- **Search:** `go nodes 200000`, one thread, Hash 64, no book, no tablebases, Contempt 0, as in the registered simple mates. A fresh process per game.
- **Pairing:** every position is played by all three arms, one after the other. The order of the positions is shuffled with the seed, so an interrupted run stays paired and balanced.
- **Cap:** 60 minutes on WSL under the exclusive host reservation, four games at a time. No GPU, no download. The time per move in stage 1 suggests about half an hour, which is an estimate.
- **Identities:** the script checks the hashes of the positions, the jar, both networks and Stockfish and does not start with another file.
- **Conduct:** `run.sh`. Before the run Windows needs at least 4,096 MiB of free memory, the WSL machine at least 4,096 MiB of available memory and a load average of at most 8 over one minute, and no engine may be running (section 8). Load and memory are recorded every 30 seconds during the run. The searches are limited by nodes, so load costs time and does not change a move.
- **Start-up test:** each arm plays one position outside the set, rook against rook, before the run. It is no evidence.
- **One run.** No repeat, no other seed, no added positions.

**Unfinished games and faults:**

- Reaching 200 half-moves counts as not won in a won position and as held in a drawn one.
- An engine that fails to start, crashes, gives no move within 60 seconds or an illegal one is a fault. The game is repeated once. If the second attempt has no answer either, for whatever reason, the game is unfinished. Only an illegal move in the second attempt counts as not won or not held. Every fault is reported.
- **If any of the 600 games stays unfinished, for example because the cap ends the run or prevents a repeat, there is no verdict.** The finished part is reported as incomplete.

## 5. Rules

| Rule | Limit | Origin |
|---|---|---|
| 1 | Classical wins at least 135 of the 150 won positions | approved |
| 2a | Classical wins at least 15 more than `h512_s8_a` | approved |
| 2b | exact one-sided sign test over the positions that only one of the two wins, p below 0.05 (McNemar's exact test) | approved |
| 2c | Classical wins no fewer than Empyrean I | approved |
| 3a | in none of the six classes of won positions does Classical win more than 2 fewer than either network | #578, unchanged |
| 3b | Classical holds at most 1 fewer of the 50 drawn positions than either network | #578, unchanged |

All six must hold. Rules 3a and 3b are the exact form of "no real harm".

**These are simulations and not measurements.** The conversion rates in the table are assumed, and no evaluator was measured to get them. The power is conditional on them.

**How the rules behave** on `positions.tsv` (`odds.txt`, 99 percent in the easy classes, positions treated as independent). The reviewer reproduced all six rows. With strongly correlated results the third row rises to 87 percent and the second falls to 15:

| Won in the three hard classes: Classical, `h512_s8_a`, Empyrean I | Rules 1 to 3a hold |
|---|---|
| 95, 95, 95 percent | 0 percent |
| 95, 80, 90 | 20 |
| 95, 70, 85 | 81 |
| 95, 60, 80 | 98 |
| 80, 50, 70 | 46 |

So a pass by chance is practically excluded, and a small real advantage would usually fail. That is intended: a small advantage would not justify the change. Rule 3a can also fail by chance when two evaluators are equally good in a class. It errs on the side of leaving the engine as it is.

## 6. What follows

| Outcome | Consequence |
|---|---|
| All rules hold | the smallest implementation and its validation are proposed. Nothing is implemented |
| Rule 1 fails | Classical's knowledge is not enough. The wider rule is dropped |
| Rule 1 holds, another fails | an advantage large enough to justify the change is not shown, or the change would do harm. The direction is closed. This does not prove that the networks are as good as Classical |
| Incomplete | reported as such, no verdict |

**A pass is evidence about the sampled difficult endings only.** It does not prove that Classical is better in every ending with four men, and it says nothing about playing strength, and it does not reopen the qualification of `h512_s8_a`. That this network would win `queen-knight-pawn` and `imbalance-saavedra` after the change is certain by construction and is no evidence.

## 7. Execution record

- **Independent review of the protocol, 2026-12-23** (Gemini Helium, high effort, read-only, of `d7121868`). The same model reviewed earlier parts of #575 and #577, so it is not a fresh pair of eyes. It had no python-chess and could not check the distances or the redraw. **Nothing blocking, two material findings:**
  1. The rule on the distance is a change in substance and not a correction. Accepted: it is put to the owner, see section 3.
  2. `verdict()` took a run as complete when the cap prevented the repeat of a faulty game. Accepted and fixed. The same defect had shown up in a parallel test with invented results. After the fix all 17 such cases give the expected verdict, including each limit from both sides.
- **Minor findings:** adopted are the hash checks, the separation of faults of the opponent, the pawn ranks, the pawn table, the wording on repetition and on what a failure means. Not adopted: a distance rounded up, which the documentation of python-chess rules out.
- **Decision on the distance rule:** approved by the owner on 2026-12-23, before any engine search. The review and the fix of the interrupted run were accepted, and no further review was required before the run.
- **Closed by the owner on 2026-12-23.** The failed result is accepted. The policy is not implemented, not repeated, not narrowed to single classes, and no threshold is relaxed.
- **Run:** once, 2026-12-23, 09:58 to 10:06 UTC, protocol `ad7f0c3d`, complete. Before that the first host check refused three attempts on 2026-12-23 (09:34, 09:44 and 09:46 UTC). Other work in the WSL machine used about half a core in the first, and 1.17 and 1.37 seconds of processor time in 60 seconds in the other two, with 1.0 allowed. No engine was started, not even for the start-up test. Further automatic attempts were cancelled.
- **Operational deviation, one digit of a hash.** The first start with the amended check (09:55 UTC) passed the start-up test and was then stopped by the script's own identity check: the last digit of the hash of Empyrean I had been copied wrongly into this protocol and the script, 9 instead of 8. The file is the released network. Its hash equals `networks/empyrean-1/SHA256SUMS`, `BundledNetwork.java` and the records of v0.9.0, and the file is unchanged since that release. The digit was corrected. No registered position had been searched, and the measured network did not change. The output of the stopped start is kept beside that of the run.

## 8. Amendment of the host check, approved by the owner on 2026-12-23 for this run only

**Finding.** The quiet check protects nothing in this experiment. It was written for matches and native timing sessions and was copied into `run.sh` with the last amendment, without a reason of its own and after the independent review. The reviewed protocol asked only for the exclusive reservation.

**Validity.** Load on the machine cannot change a move:
- Every search has a fixed budget of 200,000 nodes. For `go nodes` the engine creates no time manager, and the search stops on the node count or on a `stop`, which the harness never sends. One thread and a fresh process per game leave no other source of variation. The opponent in drawn positions also gets a node budget. Its source was not checked, but it meets all three evaluators alike.
- Stage 1 of 2026-12-23 shows it. Classical played `mate-knbk` and `mate-kbbk` while the tactical gate searched on the same machine, and the network path, which hands both endings to Classical, played them after that load had ended. All 52 searches agree in move, score, depth and node count. All 76 searches that were repeated in a fresh process agree as well.
- Time enters in two places only. A search without an answer after 60 seconds is a fault, and such a search takes about a quarter of a second (estimated from the records with 2,000,000 nodes). The run ends after 60 minutes, and then there is no verdict.

**Duration.** Load makes the run longer. Light work on one or two of the 16 threads hardly matters beside four games. Heavy work could push the run into the cap and waste the one run. This is a question of available resources and not of a quiet machine.

**In force for this run only:**

| | Before | Now |
|---|---|---|
| Exclusive host reservation for the whole run | yes | unchanged |
| No engine or match running | yes | unchanged |
| Free Windows memory | at least 4,096 MiB | unchanged |
| `quiet_host.py check` | at most 1 second of foreign processor time in 60 seconds | **dropped** |
| Load average of the WSL machine over one minute | not checked | **at most 8 of 16 threads** at the start |
| Available WSL memory | not checked | **at least 4,096 MiB** at the start. Four engines need about 1.2 GiB (peak of 245 to 300 MiB each at Hash 64) |
| Load during the run | recorded and reported | unchanged |
| A search that gives no answer twice | counts against the evaluator | **the game is unfinished, so there is no verdict** |

The last line closes the only way in which load could count against an evaluator. After it, load can prevent a verdict but cannot change one. The same holds for an engine that does not start or that ends without an answer, because the harness cannot tell the machine from the engine there. `test_faults.py` plays such games through the real harness with a script in place of the engines: silent twice, silent once, not starting, an illegal move, and a silent opponent. It fails with the previous rule.

**Not touched:** positions, budgets, thresholds, safeguards, the paired test, the cap and the single run. `quiet_host.py`, `docs/engineering/host-reservation.md` and the isolation rules for SPRTs, matches and native timing stay as they are. There, time decides the result.

## 9. Result

**The measurement failed.** Classical does not convert difficult endings with four men reliably enough, and its lead over `h512_s8_a` is smaller than required. By section 6 the wider rule is dropped.

| Class, 25 positions each | Classical | `h512_s8_a` | Empyrean I |
|---|---|---|---|
| queen against rook | 10 | 3 | 6 |
| queen against pawn | 18 | 14 | 14 |
| rook against pawn | 25 | 25 | 24 |
| queen and pawn | 25 | 25 | 25 |
| two pawns | 25 | 25 | 25 |
| bishop and pawn | 25 | 25 | 25 |
| **Won, of 150** | **128 (85.3 percent)** | **117 (78.0)** | **119 (79.3)** |
| bishop against rook, held | 13 | 10 | 13 |
| knight against rook, held | 21 | 22 | 21 |
| **Held, of 50** | **34** | **32** | **34** |

| Rule | Required | Measured | |
|---|---|---|---|
| 1 | Classical wins at least 135 of 150 | 128 | **fails** |
| 2a | at least 15 more than `h512_s8_a` | 11 more | **fails** |
| 2b | one-sided p below 0.05 against `h512_s8_a` | 0.0064 (14 positions won only by Classical, 3 only by the network) | holds |
| 2c | no fewer than Empyrean I | 128 against 119 | holds |
| 3a | no class more than 2 below either network | never below | holds |
| 3b | at most 1 draw fewer than either network | 34 against 32 and 34 | holds |

- **How wins were lost.** Mostly by the fifty-move rule, because no progress was made: 19 of 22 with Classical, 32 of 33 with `h512_s8_a`, 31 of 31 with Empyrean I. In the others a move gave the win away, 3 times with Classical and once with `h512_s8_a`.
- **Where.** All but one of the lost wins are in queen against rook and queen against pawn. 18 of the 150 positions were won by nobody, 14 of them queen against rook. In that class nobody but Classical won a position that starts beyond 25 half-moves, with one exception at 45, and Classical won 4 of 19 such positions.
- **Drawn positions.** Each evaluator lost about a third of them. Seven were held by nobody.
- **Empyrean I** was beaten by Classical in 13 positions and won 4 that Classical did not (p 0.0245). That test was not registered as a rule.
- **Operation.** 600 of 600 games finished, no fault, no repeated game. 478 seconds of the 3,600 allowed, 48 minutes of processor time. Load over one minute between 2.0 and 7.7, at least 7,568 MiB of available WSL memory. Free Windows memory was read only at the start (12,082 MiB).
- **Recount.** `recount.py` replays all games from their moves without the script or its results and gives the same outcome in all 600. Every defence move in the won positions was a longest one. **`recount.py` was written by the same investigator as the script. It is a second calculation and does not constitute independent review.** The result has had none.

**What it means and what it does not:**

- On this sample Classical is better than both networks. The registered paired test holds, but the size of the lead does not reach the limit that was set for a change of the engine. A smaller limit is not derived from this afterwards.
- The difficulty rule made rule 1 harder as well. The simulated pass rate of 98 percent had assumed that Classical wins 95 percent in the three hard classes. It won 53 of 75, 71 percent. The assumption was wrong, not the simulation, and it had been marked as an assumption.
- Games of one class can run into the same technique, so the p value is probably somewhat too small.
- The sample holds hard cases. It says nothing about average play, about playing strength, or about entering such an ending from a larger position.
- The weakness belongs to all three evaluators and not only to the networks. Of the options in the assessment only exact tables are certain to close it.

**Integrity check before the merge, 2026-12-23,** from the committed files and without an engine. It found no discrepancy:

- The checksums of the positions and of the run match. The played positions are those of the frozen protocol `ad7f0c3d`, and the scripts of the run have not changed since.
- The 600 outcomes give the totals and the class table above, and they equal the table of the recount in 600 of 600 cases.
- The paired counts over the 150 won positions, with the exact one-sided sign test:

| Classical against | Both win | Only Classical | Only the network | Neither | p |
|---|---|---|---|---|---|
| `h512_s8_a` | 114 | 14 | 3 | 19 | 417 / 65,536 = 0.0064 |
| Empyrean I | 115 | 13 | 4 | 18 | 1,607 / 65,536 = 0.0245 |

**Evidence:** `four-men/run/` with all games, the verdict, the recount, a table of all positions and checksums.
