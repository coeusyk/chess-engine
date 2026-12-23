# Measurement: does Classical convert endings with four men better than the networks?

> **Status: protocol for review, no engine search has been made.** Approved in principle by the owner on 2026-12-23, together with the thresholds in section 5. It is the measurement proposed in `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities.md` (#578). Script, positions and self-test: `docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities-data/four-men/`.

**Question.** `NnueEvaluator.classicalOwns` hands king and pawn against king and bare-king endings to Classical. Would it be right to hand over every position with at most four men?

**Not part of this:** any change to the engine, a network or a default, a match, training, and the production qualification of `h512_s8_a`, which stays stopped.

## 1. Why Classical's games stand for the changed engine

The changed engine does not exist. The claim is that inside the set it would play exactly as Classical does today. Checked before any search:

- **The set is closed.** No capture or promotion adds a man, and a null move changes nothing. A search that starts with four men never leaves the set.
- **Evaluation.** Inside the set `NnueEvaluator.evaluate` would return the score of its own `ClassicalEvaluator`, the same class with the same parameters. The accumulators are updated and not read.
- **Pruning.** The search asks which evaluator runs in one place that affects a decision: `razoringForEvaluator || NnueEvaluator.classicalOwns(board)`. It calls the same function, so razoring would follow the wider rule. Reverse futility, null move, futility, late moves, aspiration, histories and the table do not ask. The other places only switch statistics and timing.
- **Search input.** Both paths get the same options, one thread, a node limit and a fresh process, so time and earlier games play no part.
- **Saved games agree.** In the endings that Classical owns today, the network path of the final engine of 2026-12-19 repeated Classical's games in 200 of 200 simple mates, move for move. So did the build before it with the same closed set. Two builds in which the set was not closed or razoring differed repeated only 35 to 51 of 100. In stage 1 of 2026-12-23, `mate-knbk` and `mate-kbbk` agree in every move, score, depth and node count.

**What the measurement does not represent:**

- **Entering the set from a larger position.** There the search mixes scores of both evaluators, and the table can hold scores from before. Score jumps on entry are on record for the present rule.
- **Several threads and clock play.** Both are left out on purpose.
- **How often such positions arise.** That is known from saved games: 25 of 3,049 games had queen against rook or pawn.

## 2. The defence and the judge

The games are played by `play()` of `tools/endgame_assessment.py`, the harness of the registered endgame check. New is only the source of the tablebase answers: local Syzygy files (290 of 290 official checksums) instead of the Lichess service.

- **Outcome with the fifty-move rule.** A win counts while the distance to the next capture or pawn move plus the halfmove clock is at most 100. Such distances can be one half-move short, so a position at exactly 100 is played on and the rules of chess decide.
- **Defence in a lost position.** It takes a draw if a move gives one. Otherwise it plays the move after which clock plus distance is largest, so it resists as long as the fifty-move rule rewards. Ties go to the first move in alphabetical order.
- **The opponent in a drawn position.** Among the moves that keep the draw it avoids repetition where it can, and Stockfish 19 chooses with 200,000 nodes, as in the registered harness.
- **End of a game.** Checkmate, stalemate, insufficient material, threefold repetition, the fifty-move rule, or 200 half-moves. A game also ends when the engine's move gives the tablebase outcome away, because this opponent does not give it back.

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
- **One addition to the proposal: the win has to be worked for.** In queen against rook, queen against pawn and rook against pawn the next capture or pawn move that keeps the win is at least 11 half-moves away. Drawn without this rule, 50 of the 75 positions in these classes had it within 5, and all three evaluators would have won nearly all of them. The 15 extra wins of rule 2 would then have been out of reach whatever the truth is. The two lost games behind this question started at 23 and 33. The rule was added before any engine search. No threshold changed.
- **What that means:** this is a test of the hard cases and not a picture of average play. In saved games queen against rook starts beyond 10 half-moves in 4 of 5 won cases, the other classes in 3 of 63.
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
- **Cap:** 60 minutes on WSL under the exclusive host reservation, four games at a time. No GPU, no download.
- **Start-up test:** each arm plays one position outside the set, before the run. It is no evidence.
- **One run.** No repeat, no other seed, no added positions.

**Unfinished games and faults:**

- Reaching 200 half-moves counts as not won in a won position and as held in a drawn one.
- An engine that fails to start, crashes, gives no move within 60 seconds or an illegal one is a fault. The game is repeated once. If it fails again it counts as not won or not held, and every fault is reported.
- **If the cap ends the run before all 600 games are finished, there is no verdict.** The finished part is reported as incomplete.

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

**How the rules behave** (`odds.txt`, independent positions, 99 percent in the easy classes):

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
| Rule 1 holds, another fails | the networks are not worse in general, or the change would do harm. The direction is closed |
| Incomplete | reported as such, no verdict |

A pass says nothing about playing strength, and it does not reopen the qualification of `h512_s8_a`. That this network would win `queen-knight-pawn` and `imbalance-saavedra` after the change is certain by construction and is no evidence.

## 7. Execution record

- **Independent review of the protocol:** pending.
- **Run:** not started.
