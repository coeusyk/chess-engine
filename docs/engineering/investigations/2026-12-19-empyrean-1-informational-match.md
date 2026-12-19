# Empyrean I: the informational match against Classical at 20+0.2, void by its frozen evaluator check

Date: 2026-12-20, 2:06 to 2:37 AM IST (2026-12-19, 20:36 to 21:07 UTC). Plan: revision 5, slice G, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Tracking: #536. The owner authorized this one informational match while the tactical and peak-memory gates of the qualification remain failed. It is not a waiver of those gates.

## Summary

- **All 200 games were played, without a fault.** Empyrean I (V8, `e5db07c7`, bundled) scored 164 wins, 14 draws and 22 losses against Classical on the same jar: 0.855, or **+308 Elo with a 95 percent interval of +251 to +383**.
- **By its frozen decision record the match is void.** The evaluator check failed. Neither side's first-move scores were reproduced by either evaluator often enough: the network side matched the network in 9 of 100 searches, and the Classical side matched Classical in 13 of 100.
- **The failure is a fault in the check as prepared.** The check script replays each search with `Hash 16`, the table size of the earlier match it was copied from. The match ran at the registered `Hash 64`, because the run folder's `screen.py` was changed to 64 and `evaluator_check.py` was not.
- **A diagnostic run after the failure** repeated the check with that single line set to 64. The network side then matched the network in 100 of 100 searches (Classical in 3). The Classical side matched Classical in 100 of 100 (the network in 2). Both sides played their own evaluators.
- **The recorded verdict stays void.** Whether the diagnostic resolves the void condition is the owner's decision. The match is not repeated, extended, or counted as valid here.

## Setup, frozen before the first game

The decision record and the hashes of 27 files were frozen at 2:05 AM IST (`FROZEN.sha256`, SHA-256 `7f506624...`), before the first game.

- **Candidate:** V8, commit `e5db07c7`, built with the network bundled. Jar SHA-256 `aa49aa65...`. It was chosen by revision 5's rule: its native time to depth was 0.984 of candidate C's.
- **Sides:** NEW is `EvalType=NNUE`, `StrictNnue=true`, Empyrean I (`vex-own-1`, SHA-256 `490f8216...`). OLD is `EvalType=Classical`. The same jar played both sides.
- **Settings:** one thread, Hash 64, PawnHashSize 1, no book, no tablebases, Java 21 with the vector module and `-Xms256m -Xmx512m`.
- **Match:** 200 games as 100 colour-reversed pairs from `noob_3moves.epd` in random order, seed 20261222. 20+0.2, concurrency 6, Cute Chess 1.5.1, native Windows, no adjudication.

This is the registered step 5 internal match, with one disclosed difference: the NEW side loaded the network through `EvalFile` from a file with the same SHA-256. The match preflight (`nnue_preflight.py`) requires and pins such a file, and it passed for both sides.

The host qualified at launch. The match preflight read a mean CPU of 10.7 percent over 30 seconds and at least 13,742 MiB free; the check just before it had read 9 percent. No other engine or heavy application was running.

## Result

| | Value |
|---|---|
| Games | 200 of 200, 100 complete pairs, none unpaired |
| NEW wins / draws / losses | 164 / 14 / 22 |
| Score (95 percent interval, pairs, sample variance) | 0.855 (0.809 to 0.901) |
| Elo (95 percent interval) | +308 (+251 to +383) |
| Pair scores 0 / 0.5 / 1 / 1.5 / 2 | 2 / 0 / 19 / 12 / 67 |
| NEW score as White / as Black | 0.875 / 0.835 |
| Endings | 186 mates, 10 threefold repetitions, 4 fifty-move draws |
| Time losses, crashes, disconnects, illegal moves | 0 |
| Mean game length | 109.3 plies |
| Mean depth, NEW / OLD | 12.43 / 12.79, median 13 / 13 (`move-stats.txt`) |
| Seconds per move, NEW / OLD | 0.4935 / 0.5055 (`move-stats.txt`) |
| Host during the match | mean CPU 45.5 percent (max 59.4), free memory at least 10,209 MiB, no swap |

The interval lies entirely above 0, which the decision record would call "above 0" had the match not been void.

Depth and time per move come from `move_stats.py` (the script of the 2026-12-17 match, which counts moves without a comment correctly). `result.json` shows 12.55 / 12.66 and 0.4985 / 0.5004 instead: its script can credit a move's figures to the wrong side after a move without a comment.

## The evaluator check

The frozen check takes the first move of one game per pair for each side. It replays that search from an empty table, at the recorded depth, with each evaluator, and counts how often the printed score equals the one in the PGN. Each side must match its own evaluator in at least 90 percent of searches and the other in at most 20 percent.

| Check | NEW: same as network / Classical | OLD: same as Classical / network | Result |
|---|---|---|---|
| Frozen, replay at Hash 16 | 9 / 3 of 100 | 13 / 2 of 100 | **fail**: the match is void |
| Diagnostic after the failure, replay at Hash 64 (one line changed) | 100 / 3 of 100 | 100 / 2 of 100 | would pass |

A depth-limited search from an empty table depends on the table's size, so the replay reproduces a score only at the size the game was played with. The earlier 400-game match ran at Hash 16, and the same script reproduced 192 and 197 of 200 there. The prediction for the diagnostic was stated before it ran: if the table size alone caused the failure, each side would reproduce its own evaluator in at least 90 percent of searches. It reproduced all of them.

The cause was in preparation. Adapting the earlier run folder to the registered settings changed `Hash=16` to `Hash=64` in `screen.py` but left `evaluator_check.py` unchanged, and no dry run of the check on the frozen settings was made before the first game.

## What this does and does not show

- Read with the diagnostic, Empyrean I on the production branch with V8 plays far stronger than Classical in self-play at 20+0.2. That holds at four times the earlier time control (+312 at 5+0.05, a 400-game match on the published v0.8.1 jar). The two matches differ in jar, openings, seed and table size, so the figures are not a paired comparison.
- It is self-play: one engine, two evaluators. It is not a rating against other engines, and the external matches were not run.
- It does not lift the failed tactical and peak-memory gates, and it applies to this jar only. A later change of the candidate does not inherit it.

## Records

In `2026-12-19-empyrean-1-informational-match-data/match/`:

- **Frozen:** `decision-record-frozen.md`, `run.json`, `launch.sh` and `FROZEN.sha256` with `FROZEN.id`.
- **Arguments:** `arguments.json`, the Cute Chess arguments with the local folders written as `TOOLS` and `RUN`. Its hash in `FROZEN.sha256` is that of the unredacted file.
- **Scripts:** `screen.py` (the runner, Hash 64), `no_adjudication_match.py`, `analyze.py`, `evaluator_check.py` (the frozen check, Hash 16) and `evaluator_check_hash64.py` (the diagnostic copy).
- **Results:** `match-pgn-log.zip` (PGN and Cute Chess log), `result.json`, `move-stats.txt`, `evaluator-check.txt`, `evaluator-check-hash64-diagnostic.txt`, `provenance.json`, the pressure monitor's `monitor-summary.json` and `preflight.json`, and `watch.out`.
- **Hashes:** `RESULTS.sha256` (the run folder's original outputs) and `SHA256SUMS` (this folder).
