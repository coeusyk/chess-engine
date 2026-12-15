# What Cute Chess records from bounds and unfinished iterations

Cute Chess 1.5.1 writes the score and depth of an engine's last `info` lines into the PGN. Vex used to print an iteration that the clock had cut off as if it had finished, even when the search threw its result away. Before changing that output, the question was what Cute Chess does with a score marked `upperbound` or `lowerbound`.

## Source

In `projects/lib/src/uciengine.cpp` at tag `v1.5.1`, `UciEngine::parseInfo` walks the tokens after `score` in pairs. It reads `cp` and its number, then steps over the next token. The check for `lowerbound` and `upperbound` sits in the same loop and only sees a bound that comes before `cp`. `MoveEvaluation::merge` then copies every field that is set from each new line into the evaluation of the move, so a line can replace the depth and the variation and leave the score alone.

## Check

A scripted UCI engine played one move per game under cutechess-cli 1.5.1. It printed depth 7 with `score cp 30 pv e2e4`, then one more line, then `bestmove e2e4`. The second player always printed depth 7 and +0.30.

| Last line before `bestmove` | PGN comment |
|---|---|
| none | `+0.30/7` |
| `info depth 8 ... score cp -55 ... pv d2d4 d7d5` | `-0.55/8` |
| `info depth 8 ... score cp -55 upperbound ... pv d2d4 d7d5` | `-0.55/8` |
| `info depth 8 ... score upperbound cp -55 ... pv d2d4 d7d5` | `+0.30/8` |
| `info nodes 900 nps 9000 time 90 hashfull 1` | `+0.30/7` |

The usual form with the bound after the number is recorded as an exact score. The form with the bound first keeps the old score and pairs it with the new depth. A line without depth, score and variation leaves the record of the finished iteration alone.

## Consequences

Marking a discarded score as a bound does not protect a PGN made by Cute Chess. Vex therefore reports only the running totals for a discarded iteration. `tools/uci_driver.py` skips any line with a bound, so it was not affected by this difference.

PGNs made with Vex up to v0.8.1 can carry the depth and score of a discarded iteration. The size of the effect was checked with 900 node-limited searches per jar, on the 30 positions of the [external assessment selection](2026-12-15-external-assessment-data/selected.json) with limits from 1,000 to 30,000 nodes. On the published v0.8.1 jar the last printed variation started with another move than `bestmove` in 54 searches. With the fix this happened in none, and 200 searches ended on a totals line. All 900 `bestmove` lines were identical. The limits are much shorter than a game move, so these counts give no rate for real games.

## Reproduction

The scripted engine is [stub_engine.py](2026-12-15-cute-chess-bound-scores-data/stub_engine.py) and the jar comparison is [last_pv_check.py](2026-12-15-cute-chess-bound-scores-data/last_pv_check.py). Both give their command line in the header. The jar comparison is deterministic.
