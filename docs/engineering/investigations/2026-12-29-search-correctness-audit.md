# Search correctness audit after the mate and pruning corrections

2026-12-29, on develop `7b347c2b`. The audit looked for defects that remain after #584 (mate verification), #588 (late quiet pruning) and #602 (continuation history), in four areas: mate scores and the table, draws, interrupted searches, and the interplay of pruning rules. For each area one agent searched for defects and a second one, with its own drivers and references, tried to refute what was found. The candidates #603, #608, #609 and #612, open at the time, were left out. #608 and #609 have since gone into develop.

## Result

Seven defects were reproduced. Two were on record before without a position that shows them, two were on record as known limits, and three are new.

| # | Defect | What it does | Before | Now |
|---|---|---|---|---|
| 1 | Quiescence never tests the fifty-move rule | At a clock of 96 to 98 it announces a mate that the rule forbids and plays the drawing check in a won position. Both evaluators, any time control | open gap of #495, "no position for it is known" | corrected in [#618](https://github.com/coeusyk/chess-engine/pull/618) |
| 2 | Delta pruning in quiescence values a queen at 900, Classical at 1200 | The recapture of a queen is not generated, so a sound queen trade looks lost, and an offer of one looks refuted. Classical only | hazard in the Equilibrium assessment, section 4.2, which asked for a reproduction | corrected and tested, not recommended: at equal nodes Stockfish prefers develop's moves, 171 to 129 ([record](2026-12-29-delta-pruning-queen-value.md)) |
| 3 | The delta cut returns the static score of a stalemated side with 7 or 8 pieces | The guard for stalemates comes after the cut. Develop misses a stalemate draw at the root for some depths | new | corrected in [#617](https://github.com/coeusyk/chess-engine/pull/617) |
| 4 | Two or more bishops of one square colour are not a dead position | Scores of about +830 for a draw. Needs an underpromotion | known limit, reliability fixes of 2026-12-19, item 5 | corrected in [#617](https://github.com/coeusyk/chess-engine/pull/617) |
| 5 | The opening book ignores `searchmoves` | A restricted `go` gets a move outside the list. Only with `OwnBook` on | new | corrected in [#615](https://github.com/coeusyk/chess-engine/pull/615) |
| 6 | `time` in the info lines restarts at `ponderhit` | `nps` 10 to 40 times too high. Reporting only | new | corrected in [#616](https://github.com/coeusyk/chess-engine/pull/616) |
| 7 | `go depth N` with a clock or `movetime` ignores N | Searches deeper than asked | known, `docs/engineering/2026-12-15-fail-low-time-extension.md` line 25 | left, owner's call |

One further gap is a defect by the rules and was not corrected. Quiescence does not test for a dead position, so a capture that leaves king and bishop against king is scored with the evaluator at a leaf. One more ply corrects it. The correction is one line, but it changes the tree: the depth 13 bench goes from 4,119,334 to 4,052,098 nodes with Classical (3 of 31 positions), and a pinned move in `SearchRegressionTest` changes between two drawing moves. On 2,600 five-man endings the moves that changed at depth 7 went both ways (two better, one worse of those judged). That is not worth a match by itself. It can go along with a later change to quiescence that is tested anyway. The tested patch is in `draws/check/candidate-fixes.patch`.

## What was tested without a finding

**Mate scores and the table.** Every `score mate` line of 92,000 searches was checked with `tools/MateProver.java` under the fifty-move rule and with a replay of its line.

| Run | Searches | Mate lines | False |
|---|---:|---:|---:|
| cold table, 3 and 4 men, clocks 0, 40 and 80 to 99, both evaluators | 30,487 | 1,078 | 0 |
| warm table over up to 30 plies, 4 to 7 men, `Hash` 1, 2 and 16, both evaluators | 30,994 | 3,380 | 0 |
| clocks 94 to 99, 4 to 10 men, both evaluators | 28,032 | 2,270 | 23, all defect 1 |
| MultiPV 4, Classical | 1,517 | 704 | 0 |
| 4 threads, Empyrean I | 1,335 | 155 | 0 |

No principal variation held an illegal move, ran past a draw or was longer than its claim.

**Draws.** The draw rules of `Board` agree with python-chess on 280,337 queries (repetition with and without game history, fifty moves, stalemate, legal moves, incremental hash). 7,123 root scores that reach a draw or mate through UCI are right, and so are 15 draw scores in games of 750 to 1,800 plies.

**Interruption.** 234,556 searches were cut at a chosen node or poll and followed by 38,794 further searches, with both evaluators. The board, the accumulator, the best move and the lines were right after each. In 44,014 cuts of an instrumented copy every write to the table and the histories was a prefix of the writes of the uncut search, over about 283 million events. A version with one abort check removed failed at once. 1,900 random `go` commands and 155 with other commands sent during the search got one legal `bestmove` each, inside `searchmoves` where given.

**Pruning and evaluation inputs.** Incremental and fresh evaluation agree at each of 4.4 million evaluations inside real searches. With a canonical move order, a position and its colour mirror get the same score, node count and line at depth 6 and 9. Static exchange evaluation agrees with an independent version of its documented rule on 38,992 values.

## Judged and left alone

- **A search cut after a few nodes** can report `mate -1` for the one root move it has seen, although another move mates. The score is true for its line. It needs a budget of about 4 to 6 nodes.
- **Null move and razoring** score a stalemated node without looking for a legal move. This is the same kind of error as defect 3 and is latent: after a null move a stalemated side can return a score above beta, and razoring returns the static value with more than 8 pieces on the board. No root move changed in 2,000 heavy-piece positions when the test was added, so it is left as it is, and not because it would be right.
- **The tie-break between two equal attackers** in static exchange evaluation depends on the square index and so on the colour. It is documented, pinned by a test, and rare (between 1 in 15,000 and 26 in 19,496 capture pairs, depending on the positions).
- **Helper threads** do not receive `searchmoves`. The answer comes from the main thread, which does.
- `QuiescencePromotionDeltaTest.theNodePruneStillFiresWhenNothingCanPromote` proved nothing, because its position has no capture. The patch in the record of defect 2 repairs it.

## Limits

- **The raw logs of 31 runs are in another commit,** [`47d90446`](https://github.com/coeusyk/chess-engine/tree/47d90446c5f003de41d9c9bfe089af9497fccea8/docs/engineering/investigations/2026-12-29-search-correctness-audit-data) (tag `archive/evidence-cloud-logs-622`), because git ignored them at first: those of the interruption tests and the summaries of the mate searches. All 31 match the hashes noted before they were recovered. They give the numbers of this document: 234,556 cuts and 38,794 further searches without a failure, 44,014 cuts of the instrumented copy over 283 million events, and 92,365 mate searches. Their `LOGS-MANIFEST.md` names the source of each and states what is not in the repository: the fault of the control run `prefix_mutant`, and the trial fix behind `fix_Classical_hi_21`, which is not the final correction of #618.
- Both roles were played by agents of one model family. That is a second look and no external review. Gemini Helium reviewed the corrections later. They are on develop with #624 and #625, except the delta pruning value, which is not recommended.
- How often defect 1 or 2 occurs in games was not measured, and no strength or speed was measured.
- Not covered: tables above 16 MB, table ageing over long matches, more than 4 threads, `go mate` and pondering under a real GUI, the REST service, a full reference search with all pruning off, check extension and ply bounds beyond reading and the existing tests.
- The online tablebase path has its own findings, in the Syzygy work of #524.

## Records

[Data folder](2026-12-29-search-correctness-audit-data/README.md): scripts, harnesses, positions and outputs for the four areas and for the second look.
