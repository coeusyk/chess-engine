# Empyrean I: the informational match against Classical at 20+0.2, void by its frozen evaluator check

Date: 2026-12-20, 2:06 to 2:37 AM IST (2026-12-19, 20:36 to 21:07 UTC). Plan: revision 5, slice G, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Tracking: #536. The owner authorized this one informational match while the tactical and peak-memory gates of the qualification remain failed. It is not a waiver of those gates.

Status since 2026-12-20: the match is accepted as informational evidence through the owner-authorized protocol deviation recorded at the end of this report. The original verdict below, void by the frozen check, is kept as it was recorded. The original check did not pass.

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

## Protocol deviation of 2026-12-20: the match accepted on a corrected verification

The owner authorized a corrected verification procedure for this match on 2026-12-20. The condition: the match is accepted through an explicitly documented protocol deviation if the configuration mismatch was the sole cause of the failed check and the corrected verification reproduces every required identity. It is not repeated. This section records that procedure under revision 6, slice E2, of the plan. Nothing above it was changed except the status line under the title.

**Deviation.** The frozen decision record makes the match void when the frozen evaluator check fails, and it failed. This section replaces that check, for this match only, with the corrected procedure below. The frozen check's failure stays in the record. The original verification did not pass.

### What the original records show

- **The match played at Hash 64 on both sides.**
  - The Cute Chess argument list (`arguments.json`, its hash in `RESULTS.sha256` verified again on 2026-12-20) gives `option.Hash=64` for NEW and for OLD.
  - The match provenance records the options each side was started with: `Threads=1, Hash=64, PawnHashSize=1, MultiPV=1, Contempt=0, OwnBook=false, SyzygyOnline=false`, plus `EvalType=NNUE`, `EvalFile` and `StrictNnue=true` for NEW and `EvalType=Classical` for OLD.
- **Only the check used Hash 16.** The frozen `evaluator_check.py` sends `setoption name Hash value 16` (its line 28) and, apart from the evaluator options, no other option. The diagnostic copy differs from it in that one line, set to 64, and in its docstring.
- **No other setting differed.** Every option the check and the diagnostic left unsent has an engine default equal to the match's value: Threads 1, PawnHashSize 1, MultiPV 1, Contempt 0, OwnBook false, SyzygyOnline false (the `option name` lines of `UciApplication.java` at `e5db07c7`). Hash was therefore the only engine setting in which the frozen check differed from the match. With Hash corrected, the diagnostic reproduced each side's own evaluator in 100 of 100 searches, as predicted before it ran.
- **Same jar, network, games and positions.**
  - `FROZEN.sha256` of the run folder still verifies on 2026-12-20. That covers the jar (`aa49aa65...`) and the network file NEW loaded (`490f8216...`), which the match preflight also pinned for that side.
  - The PGN still has the SHA-256 in `RESULTS.sha256`.
  - Every check took the same 200 searches: the first move of each game, for the side that starts it, from that PGN.
- **The statistics recompute.** Recomputed from the PGN on 2026-12-20, independently of `analyze.py`: 200 games, 100 openings each played once with each colour, NEW 164 wins, 14 draws, 22 losses, pair scores 0 / 1 / 1.5 / 2 on 2 / 19 / 12 / 67 openings. That gives a mean score of 0.855 with a 95 percent interval of 0.8092 to 0.9008 (1.96 standard errors of the pair mean, sample variance) and Elo +308.2 (+251.0 to +383.2), identical to `result.json`.

### One more difference, found while checking, and how it was closed

- **The Java runtime.** The frozen check and the diagnostic both ran on the WSL side and started `java` from its path, Ubuntu's OpenJDK 21.0.13. The match ran on native Windows with Zulu 21.0.10. The jar, network, games and positions were the original ones, but the Java runtime was not.
- **Why it did not matter.** The search is integer arithmetic, and the WSL diagnostic reproduced 200 of 200 scores that Zulu had produced, so the runtime evidently did not change any of them.
- **The native repeat.** That is still not "the original executables", so the corrected procedure was repeated on native Windows, from 3:23 to 3:27 AM IST (21:53 to 21:56 UTC). It used the hardened check of slice E3, `tools/evaluator_check.py` at `b0873add`, run by Windows Python 3.13. That check takes the engine command, the JVM arguments, the jar and every option from the match's own `arguments.json`, and changes only the evaluator. Its preflight confirmed that every replay sends the match's options except the evaluator ones. It ran with the match's runtime (Zulu 21.0.10) and with the heap setting the match was started with (`JDK_JAVA_OPTIONS=-Xms256m -Xmx512m`).

| Check | NEW: same as network / Classical | OLD: same as Classical / network | Result |
|---|---|---|---|
| Frozen, Hash 16, WSL OpenJDK 21.0.13 | 9 / 3 of 100 | 13 / 2 of 100 | fail (kept) |
| Diagnostic, Hash 64, WSL OpenJDK 21.0.13 | 100 / 3 of 100 | 100 / 2 of 100 | pass |
| Corrected procedure, the match's own command, options and runtime, native | 100 / 3 of 100 | 100 / 2 of 100 | **pass** |

### Decision

Hash was the sole cause of the failed check. The corrected procedure reproduces every required identity with the original executables: the jar, the network, Java and the options. The match is therefore accepted as informational evidence through this deviation. The figures are 164-14-22, +308 Elo (+251 to +383) at 20+0.2 for the V8 candidate `e5db07c7` with Empyrean I bundled, against Classical on the same jar (`aa49aa65...`).

- The step 5 criterion, the 95 percent interval of the mean pair score converted to Elo lying above 0, holds for this match.
- The match was played as the one informational match the owner allowed while the tactical and peak-memory gates were failed. It does not satisfy step 5's condition that the earlier gates pass, and it waives none of them.
- It is self-play and says nothing directly about strength against other engines.
- It applies to this jar only. A changed candidate does not inherit it.

**Prevention.** The cause was a check that kept its own copy of a setting. `tools/evaluator_check.py` now replays from the match's own argument list. `tools/external_match.py` refuses, before any game, a match whose identity replay would send other options. A regression test shows a Hash 16 replay refused against a Hash 64 match (local branch `infra/match-identity-preflight`, `1d856eb1` and `b0873add`).

Records of the corrected procedure, in `2026-12-19-empyrean-1-informational-match-data/corrected-verification/`: `evaluator-check-manifest-replay.txt` (the output), `java-version.txt`, `times.txt`, and `evaluator_check.py` as run.
