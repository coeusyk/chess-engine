# Measurement: does Classical convert endings with four men better than the networks?

> **Status: reviewed, not started. No engine search has been made.** The measurement and the thresholds in section 5 were approved by the owner on 2026-12-23. **Open: the rule on the distance in section 3.** It was added afterwards and changes what the thresholds measure, so the owner decides on it before the run. It is the measurement proposed in `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities.md` (#578). Script, positions and self-test: `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities-data/four-men/`.

**Question.** `NnueEvaluator.classicalOwns` hands king and pawn against king and bare-king endings to Classical. Would it be right to hand over every position with at most four men?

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
- **Open decision: does the win have to be worked for?** The proposal said "random draw". In queen against rook, queen against pawn and rook against pawn a random draw mostly gives positions that are decided within a few half-moves. `positions.tsv` therefore takes only positions of these three classes whose next capture or pawn move that keeps the win is at least 11 half-moves away. The rule was added before any engine search. No threshold changed, but the thresholds now measure something else:

| | With the rule (`positions.tsv`) | Random draw as proposed |
|---|---|---|
| Question answered | does Classical convert the hard cases better? | does Classical convert a random four-man position better? |
| Won positions that need more than 5 half-moves to the next step, of the 75 in the three classes | 75 | 25 |
| The approved rules hold if Classical wins 95 percent of these and `h512_s8_a` 60 percent (`odds.txt`) | 98 percent | 3 percent |
| SHA-256 of the positions, same seed | `afe1e210...` | `1b285846bc7b78b8f0e025b2479f47cbb825371dae065ea94d338053ed0385d0`, from `draw` with MINIMUM 0 |

- **For the rule:** the two lost games behind this question started at 23 and 33, and an easy position shows no difference between evaluators. **Against it:** it makes a pass much more likely when Classical is better, and hard cases are not average play. In saved games queen against rook starts beyond 10 half-moves in 4 of 5 won cases, the other classes in 3 of 63.
- **Duplicates and correlation.** Counting mirrored and rotated positions as equal, all 200 are different, none is one of the 20 registered endgame positions, and no two of a class share three of their four squares. Games of one class can still run into the same technique. The report therefore gives every class separately.
- **The three classes with an extra pawn** are easy for every evaluator. They are there to show harm, not to show a gain.

## 4. Arms, budget and conduct

| Arm | Network | SHA-256 |
|---|---|---|
| Classical | none | |
| `h512_s8_a` | research incumbent | `31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585` |
| Empyrean I | released optional network | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8749` |

- **Engine:** the jar of develop, `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda`, for all arms, vector module on. Opponent in drawn positions: Stockfish 19, `45bc8e4969147db9...`, the pinned one.
- **Search:** `go nodes 200000`, one thread, Hash 64, no book, no tablebases, Contempt 0, as in the registered simple mates. A fresh process per game.
- **Pairing:** every position is played by all three arms, one after the other. The order of the positions is shuffled with the seed, so an interrupted run stays paired and balanced.
- **Cap:** 60 minutes on WSL under the exclusive host reservation, four games at a time. No GPU, no download. The time per move in stage 1 suggests about half an hour, which is an estimate.
- **Identities:** the script checks the hashes of the positions, the jar, both networks and Stockfish and does not start with another file.
- **Start-up test:** each arm plays one position outside the set, before the run. It is no evidence.
- **One run.** No repeat, no other seed, no added positions.

**Unfinished games and faults:**

- Reaching 200 half-moves counts as not won in a won position and as held in a drawn one.
- An engine that fails to start, crashes, gives no move within 60 seconds or an illegal one is a fault. The game is repeated once. If the engine under test fails again, the game counts as not won or not held. If the opponent or the harness fails again, the game is unfinished. Every fault is reported.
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

A pass says nothing about playing strength, and it does not reopen the qualification of `h512_s8_a`. That this network would win `queen-knight-pawn` and `imbalance-saavedra` after the change is certain by construction and is no evidence.

## 7. Execution record

- **Independent review of the protocol, 2026-12-23** (Gemini Helium, high effort, read-only, of `d7121868`). The same model reviewed earlier parts of #575 and #577, so it is not a fresh pair of eyes. It had no python-chess and could not check the distances or the redraw. **Nothing blocking, two material findings:**
  1. The rule on the distance is a change in substance and not a correction. Accepted: it is put to the owner, see section 3.
  2. `verdict()` took a run as complete when the cap prevented the repeat of a faulty game. Accepted and fixed. The same defect had shown up in a parallel test with invented results. After the fix all 17 such cases give the expected verdict, including each limit from both sides.
- **Minor findings:** adopted are the hash checks, the separation of faults of the opponent, the pawn ranks, the pawn table, the wording on repetition and on what a failure means. Not adopted: a distance rounded up, which the documentation of python-chess rules out.
- **Decision on the distance rule:** pending.
- **Run:** not started.
