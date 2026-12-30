# Results of the v0.10.0 qualification

Candidate `80d662dc2a739ffa4d549a7613c1c5d38f24cc72`, registration `e7f3d45edb2ef2aa888d1ad0e373cc54715575d9`, reference v0.9.0. The rules are in [v0.10.0-readiness.md](../../../releases/v0.10.0-readiness.md) at the registration. `run-folder.sha256` has the hash of every file in the run folder.

**State on 2026-12-30: stopped. The played endgames fail with both evaluators, and that check binds. No match was played.** By section 6 of the rules this candidate is not released, the result stands and is not repeated, and only the owner can make an exception.

| Check | Result | Class |
|---|---|---|
| Identities | all equal the registered hashes, 40 tables included | pass |
| CI | registration, candidate and v0.9.0 passed | pass |
| Tactical screen | no blocking finding. First open, then passed after the owner accepted the explanations of two positions | pass |
| Played endgames | two won endgames fewer than v0.9.0 with each evaluator, where one is allowed. Also a drawn position lost by the first move at 20,000,000 nodes with Empyrean I | **fail, by the engine** |
| Four threads, memory, tables, clock, time to depth | not started | |

The tactical command ran at full size without an operational failure, in 11 minutes 24 seconds: 5 minutes of searches, 6 of proofs and 25 seconds of follow-up.

## Tactical screen

| | Classical | Empyrean I |
|---|---|---|
| Shortest mating move selected, resolved on both sides | 883 to 891 | 907 to 908 |
| Lost and gained | 10 and 18, p = 0.185 | 12 and 13, p = 1 |
| Verdict of the comparison | no significant difference | no significant difference |
| False mate reports, old and new | 1 and **0** | 1 and **0** |
| Judged not winning | the same 3 positions in both builds | the same 3 positions in both builds |

- No illegal move, error, wrong line or unresolved mate report of the candidate in 2,140 searches.
- **Short mates that only Classical reports (9 positions, searched again at 10,000,000 nodes):** none is severe. Seven are proved to mate. `mates-60` and `src-3` are the two accepted exceptions.
- **The 22 lost positions were read.** In 15 the selected move is proved to mate, one to four moves later than the shortest. In 7 the proof ran out of budget. Stockfish 19 calls six of these winning. The seventh is `mates-123`, below.
- **`mates-123` with Empyrean I is a tactical deterioration without a proven preserved mate.** Old selects a shortest move of the mate in 6. New plays `g4h3`, and no mate is proved after it. Stockfish 19 gives it +1.08, which is a diagnostic opinion and no proof of a forced win. It does not block under the registered criteria, whose limit is a mate in 3.

## The two positions that need an explanation

The owner accepted both explanations on 2026-12-30. Neither needs an exception to the criteria. They are in `tactics/explained.txt`. The second verdict judged the saved searches again: no search was repeated, the output of the screen is identical, and the check passes.

| Position | At 1,000,000 nodes | At 10,000,000 nodes | Explanation |
|---|---|---|---|
| Classical `mates-354`, mate in 3 | old plays `g8g5` and reports mate in 4. New plays `b5b6` and reports +34.77 | old stays at `g8g5`, mate in 4. New finds `a8d8`, the mate in 3 | Both moves are proved to mate in 4, so no win was lost. New had not finished iteration 6 when its nodes ran out. With more nodes it is better than old |
| Empyrean I `src-37`, mate in 3 | both play `g6f8`. Old reports mate in 3, new reports +15.63 | old repeats its report. New finds `c6c5`, the mate in 3 | `g6f8` mates in 4, so the report of old is false. New makes the same move without the false claim. That fits #584, which reduces such claims, and was not traced |

Both searches of new used their whole budget: 0.110 and 0.168 seconds, inside the usual range of searches that end at the limit. The nodes in the last `info` line are fewer, because the limit also counts quiescence and an unfinished iteration prints no line ([node counts](../../node-counting.md)).

## Played endgames

Twenty positions, 2,000,000 nodes a move for Vex, Stockfish 19 as the opponent, outcomes by the online tablebase. 80 minutes. Every position with a verified outcome was measured in all four rounds, the starting outcomes are equal, and both jars and Stockfish have the registered hashes. So this is a result of the engine and no fault of the harness or of the connection.

| | Classical, old and new | Empyrean I, old and new | Rule |
|---|---|---|---|
| Won positions converted, of 9 | 8 and **6** | 8 and **6** | at most one fewer |
| Drawn positions held, of 9 | 8 and 8 | 8 and 8 | at most one fewer |
| First move keeps the outcome, of 18 | 18 and 18 | 18 and 18 | all of new |
| The same at 20,000,000 nodes | 18 and 18 | 18 and **17** | all of new |

The wins that new lost. None was thrown away by a single bad capture or a stalemate: each time the mate came too late for the fifty-move rule.

| Position | Evaluator | Old | New |
|---|---|---|---|
| `mate-kbbk`, two bishops against a king | both, with the same game | mate at ply 45 | win gone at ply 69, `h5g4` |
| `queen-knight-pawn`, queen against a pawn on the seventh rank | Classical | mate at ply 43 | win gone at ply 79, `b4c5` |
| `imbalance-saavedra` | Empyrean I | mate at ply 97 | win gone at ply 75, `f4e3` |

- `mate-knbk` is lost by both builds, and so is one drawn position with each evaluator: `rook-side-defence` with Classical, `imbalance-rook-bishop` with Empyrean I.
- At 20,000,000 nodes new with Empyrean I starts `imbalance-rook-bishop` with `b2d2`, which loses. One of 15 legal moves holds the draw, and old finds it.
- `mate-kbbk` counts for both evaluators, and both play the same game. The two failures are therefore not independent. There are three different lost wins, not four.
- **The causes were traced afterwards,** see [the diagnosis](../2026-12-30-endgame-regression-diagnosis.md). The sample is small, and each position is one deterministic game. That limits what it says about strength in general and does not change the registered verdict.
- Correction: the budget of the deep first move is 20,000,000 nodes. This record and the message of commit `3ce5f9d2` first said 10,000,000. The verdict is the same.

## Files

| File | Content |
|---|---|
| `ci-verdict.txt`, `commits.txt`, `run-folder.sha256` | CI gate and identities |
| `tactics/screen.txt`, `tactics/short-mates.txt` | the two verdicts as printed |
| `tactics/again.json`, `tactics/search-again.txt`, `tactics/times.txt`, `tactics/console.txt` | lists, times and console output. Local folders are replaced by `PROJECTS` and `HOME` |
| `tactics/explained.txt`, `tactics/verdict-2/` | the accepted explanations and the second verdict |
| `tactics/records.zip` | every search and every proof |
| `endgames/` | verdicts, times, console output, and every game in `records.zip` |
