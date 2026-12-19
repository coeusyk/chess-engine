# Empyrean I against chess22k 1.14 and Carballo 1.8: the two registered external matches

Date: 2026-12-20 (IST); the games were played on 2026-12-19 from 21:59 to 22:18 UTC. Plan: revision 6, slice E5, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, which runs step 5 of `docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`. Tracking: #536 (competitive validation), under #405. Records: `2026-12-20-empyrean-1-external-matches-data/`.

## Result

Both matches are valid and the registered external rule is met. Against the same openings, seeds and conditions as the published v0.8.1 baselines of 2026-12-15, the frozen V8 candidate with Empyrean I scored 0.4225 points per game more than v0.8.1's Classical over the 100 opening pairs of both opponents (95 percent interval 0.350 to 0.495).

| | chess22k 1.14 | Carballo 1.8 |
|---|---|---|
| Candidate: wins, draws, losses | 48, 23, 29 | 83, 8, 9 |
| Candidate: score, pair-based 95 percent interval | 0.595 (0.5135 to 0.6765) | 0.870 (0.8055 to 0.9345) |
| Candidate: Elo, interval | +67 (+9 to +128) | +330 (+247 to +462) |
| Candidate: score with White, with Black | 0.63, 0.56 | 0.91, 0.83 |
| Candidate: pairs scoring 0, 0.5, 1, 1.5, 2 points | 4, 5, 20, 10, 11 | 1, 1, 6, 7, 35 |
| Baseline v0.8.1 Classical: wins, draws, losses | 3, 12, 85 | 42, 22, 36 |
| Baseline: score, interval | 0.090 (0.0486 to 0.1314) | 0.530 (0.4464 to 0.6136) |
| Baseline: Elo, interval | -402 (-517 to -328) | +21 (-37 to +80) |
| Paired difference per game, interval (50 pairs) | +0.505 (+0.419 to +0.591) | +0.340 (+0.227 to +0.453) |

Over both opponents (100 pairs): +0.4225 points per game, standard deviation 0.3688, 95 percent interval +0.350 to +0.495. The registered rule asks for the lower bound to be above zero, and it is.

The registered measure is the paired difference. A difference of the Elo point estimates is not reported as an improvement, because the two Elo figures of each opponent come from different matches with their own uncertainty, and an Elo difference does not combine them correctly.

## What the matches do and do not show

They show that this build, as a whole, scores clearly more than v0.8.1's Classical did against two engines outside the project, at the same openings, colours and time control. The gain holds for each opponent on its own: both paired intervals lie above zero. Against both engines the candidate's own score interval lies above 0.5. The purpose registered for the matches was to measure progress, not to beat either engine.

They do not show:
- **A rating.** 100 games against each of two engines place the candidate against those two only.
- **The network alone.** The candidate changes more than the evaluator (see "Differences from the baselines").
- **Strength at longer time controls or with more threads.** Both matches were 10+0.1 on one thread.
- **That production qualification passed.** The tactical gate and the peak-memory rule of the qualification failed and stay failed (`2026-12-19-empyrean-1-reliability-fixes.md`, `2026-12-19-empyrean-1-v8-full-engine.md`). The owner's batch ran these matches as informational measurements that do not waive qualification.

## The candidate

- **Commit:** `e5db07c7289506002ce59486c43006277ab71f1d` on `fix/empyrean-output-layer-v8`: candidate C (`0a1abb9d`) plus the V8 output layer (`e178d26f`) and its review fix. No rejected experiment or diagnostic switch is in its ancestry.
- **Jar:** `vex-v8-e5db07c7-bundled.jar`, SHA-256 `aa49aa650b5d753ad3b372685d6fc31da8f99ffc885f5dec90ed0eab6eda0c71`, the same file the 200-game internal match played (`2026-12-19-empyrean-1-informational-match.md`).
- **Network:** Empyrean I is bundled, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, stored name `vex-own-1`.
- **Options:** Hash 64, Threads 1, EvalType NNUE, StrictNnue true, OwnBook false, SyzygyOnline false, EvalFile empty so that the bundled network loads. These options are the profile `empyrean-1-v8` in the launcher's engine file.

## Validity

| Check | chess22k 1.14 | Carballo 1.8 |
|---|---|---|
| Games complete | 100 of 100, 50 colour-reversed pairs | 100 of 100, 50 pairs |
| Terminations | 100 normal; no time loss, crash, disconnect or illegal move | the same |
| Openings matching the baseline's | 50 of 50 | 50 of 50 |
| Evaluator check, first move of the 50 games Vex starts | 50 of 50 match the network, 1 also matches Classical: pass | 50 of 50 match the network, 0 Classical: pass |
| Handshake before launch | Vex printed `vex-own-1` and the network's SHA-256 (bundled) | the same |
| Opponent and book pins, before and after | held (chess22k `3118ed99...`, book `2011193b...`) | held (Carballo `882cdc2e...`, book `2011193b...`) |
| Host preflight, 30 s before launch (limits: mean CPU at most 15 percent, at least 8,192 MiB free) | 13.2 percent, 12,008 MiB: pass | 2.4 percent, 12,703 MiB: pass |
| Host during play: mean and peak CPU, lowest free memory, swap | 43.9 and 92.3 percent, 8,616 MiB, none | 44.5 and 91.2 percent, 7,703 MiB, none |
| Time (UTC, 2026-12-19) | first game 21:59:11, wrapper exit 22:08:01 | first game 22:09:44, wrapper exit 22:17:54 |

The three void rules were fixed before the first game: an evaluator check below 90 percent for the Vex side's own evaluator or above 20 percent for the other, incomplete games, and more than 1 percent of games lost on time, by crash, by disconnect or by an illegal move. None applies to either match. Neither match was repeated or extended, they ran one at a time, and neither came near its hard stop.

Before each launch the hardened match harness compared every evaluator-check replay with the match's own engine options. It printed "every replay sends the match's options except the evaluator (Vex)". This is the check added after the Hash 16 fault of the internal match's frozen verification. It refuses a match before any game when a replay's options differ in the ways it compares. The independent review found differences it did not compare (below).

**The independent review of 2026-12-20.**
- **What the reviewer reproduced:** it replayed every archived first move on Linux with the frozen jar, and got the recorded counts of both matches: 50 matching the network with 1 also matching Classical for chess22k, and 50 with 0 for Carballo.
- **What it found:** the harness that ran these matches was weaker than the paragraph above first said.
  - The preflight compared options in one direction only, and did not compare launch settings or `EvalFile`.
  - The replay could take a score from the wrong move, or from a lower-ranked line.
- **Why these matches are unaffected:**
  - the replay reproduced their counts;
  - every game has a `FEN` tag;
  - no game set `MultiPV`;
  - no `EvalFile` was sent.

The copy in `launcher/` stays as it ran. The fixes are on the local branch `infra/match-identity-preflight`, which is not part of this record.

For comparison, the baselines' hosts during play: 52.6 and 48.3 percent mean CPU, lowest free memory 5,694 and 7,888 MiB.

## Differences from the baselines

These are the same as in the frozen record, plus what the records show. The argument arrays of the baselines and of these matches are identical apart from the Vex jar, `EvalType` (Classical there, NNUE here) and `StrictNnue true`. The opponents' binaries, the opening book, the seeds, Cute Chess 1.5.1, the Zulu 21.0.10 runtime, the vector module flag, the time control, Hash, threads and concurrency are all the same.

- **The jar.** The baselines played the published v0.8.1 jar with Classical. The candidate is a later build, so the comparison measures it as a whole and not the network alone. Besides the network, the following differ:
  - **On develop since v0.8.1:** Classical's exact KPK knowledge (`d8f8317e`) and a UCI fix that stops reporting discarded iterations as results (`052004a7`).
  - **On the network path only:** razoring only where Classical scores the node, and the KPK and bare-king endings scored by Classical.
- **Speed.** The network searches at about 0.86 of Classical's nodes per second (step 4). Matches at equal time include that cost.
- **Date.** The baselines ran on 2026-12-15 on the same machine. The host state on each day is recorded above.

## Records

`2026-12-20-empyrean-1-external-matches-data/`, listed with SHA-256 in its `SHA256SUMS`:

- **`run/`:**
  - `decision-record-frozen.md`, the rules and analysis fixed before the first game;
  - `FROZEN.sha256` and `FROZEN.id` (132 files frozen at 2026-12-19T21:57:41Z);
  - `launch.sh` and `handshake.py`.
- **`launcher/`:** `external_match.py`, `evaluator_check.py` and `external-engines.json` as they ran, from the local branch `infra/match-identity-preflight` at `b0873add`.
- **`chess22k/` and `carballo/`:**
  - `match-pgn-log.zip` (PGN and Cute Chess log);
  - `provenance.json` and `arguments.json`;
  - `evaluator-check.txt`, `handshake.txt`, `frozen-check.txt` and `watch.out`;
  - the host monitor's `preflight.json` and `monitor-summary.json`.
- **`analysis/`:** `compare.py`, which implements the analysis of the frozen record, and its output `external.json`.
- **`RESULTS.sha256`:** the SHA-256 of the original outputs in the run folder.

`arguments.json` is redacted: the native tools folder is written `TOOLS` and the run folder `RUN`. So its hash differs from the original listed in `RESULTS.sha256`. Every other copied file is byte-identical to its original.

Recomputing the analysis needs the baselines' archives in `2026-12-15-external-assessment-data/`, the two `match-pgn-log.zip` archives unpacked as `match.pgn` and `match.log` into a folder per opponent, and the repository's `tools/` folder:

```
python -I compare.py TOOLS_DIR OUT.json chess22k-1.14 BASELINE_STAGE1.zip CHESS22K_DIR carballo-1.8 BASELINE_STAGE2.zip CARBALLO_DIR
```
