# Results of the second v0.10.0 candidate

Candidate `c09f94633f968105ed5928c070fc5430258b3693`, registration `26ea77f64e7af3397f4a910c8cc5b784aafa3b11`, reference v0.9.0. The rules are in [v0.10.0-readiness-2.md](../../../releases/v0.10.0-readiness-2.md) at the registration.

**Verdict, 2027-01-01: the candidate meets every registered requirement except one. The peak memory with Empyrean I failed its limit, and the owner made an exception for that one figure.** All three matches pass. By the rules the candidate may be released. Only the owner releases.

| Check | Result | Class |
|---|---|---|
| Identities and CI | all equal and passed | pass |
| Tactical screen | no blocking finding, no significant difference. Two entries were covered by the explanations of the first run | pass |
| Played endgames | within the rule with both evaluators | pass |
| Four threads | 100 searches, no failure | pass |
| Start-up | -1.5 ms with Classical, +3.0 ms with Empyrean I, limit 300 | pass |
| Growth of the retained heap | below 0.001 MiB in all eight runs, limit 5. No category to explain | pass |
| Peak memory, Classical | +7.5 MiB, limit 10 | pass |
| **Peak memory, Empyrean I** | **+15.1 MiB, limit 10** | **fail**, exception of the owner |
| Root tables, 40 files | 0 of the checks failed. With tables all 1,010 positions keep their exact result, with both evaluators | pass |
| Clock without an increment | 48 games at 10+0, none lost on time | pass |
| Time to depth 13, median of 7 pairs | 0.936 of v0.9.0 with Classical, 0.802 with Empyrean I. The builds search different trees | reported, never binding |
| **Match A**, Classical, 2,000 games at 5+0.05 | **+48.6 Elo, bounds +38.4 and +58.8** | **pass**, stronger than v0.9.0 |
| **Match B**, Classical, 1,000 games at 20+0.2 | **+79.5 Elo, bounds +66.1 and +93.0** | **pass**, a loss of 20 Elo is excluded |
| **Match C**, Empyrean I, 2,000 games at 5+0.05 | **+67.2 Elo, bounds +57.9 and +76.5** | **pass**, a loss of 15 Elo is excluded |

## Peak memory

Native Windows, `go depth 13`, one thread, `Hash=64`, a fresh process each time. The host was quiet before the session, and 0 of 76 samples during it were disturbed.

| MiB | v0.9.0 | Candidate | Median difference |
|---|---|---|---:|
| Classical | 171.7, 170.3, 173.2 | 179.3, 179.2, 176.1 | +7.5 |
| Empyrean I | 233.0, 246.9, 233.4 | 248.5, 247.9, 252.4 | **+15.1** |
| Empyrean I, four threads, no limit | 251.1, 257.0, 250.0 | 270.3, 296.3, 269.9 | +19.2 |

What the records of this session say about it, with no new measurement:

- **It does not look like one stray reading.** The candidate repeated the same configuration in the runs for the cost of tables, with 273.8, 267.9 and 249.2 MiB. All six of its runs lie above all three of v0.9.0.
- **It is not only a peak.** In the five-minute searches, from the second minute on, the working set of the candidate is 262 to 264 MiB against 251 to 254, about 11 MiB more.
- **Little of it is live data.** The retained heap is 71.7 MiB against 70.6 to 70.8, about 1 MiB more, and it does not grow. The rest is memory that Java holds and does not need for live objects. Which change since v0.9.0 causes it is not known.
- The registration notes that the spread of Empyrean I was not known and that its limit rests on that of Classical. Single runs of one build differ here by up to 25 MiB. That is a remark on the limit and changes nothing about the result.
- The first candidate never reached this check, so it is not known whether it would have missed the limit as well.

## The exception of the owner

Made on 2026-12-31, after the result was known. It covers the peak memory with Empyrean I of the candidate `c09f9463` as measured above and nothing else. It lets the remaining checks and the matches start although this check failed. No other exception exists.

- The peak rose from 233.4 to 248.5 MiB. That is 15.1 MiB, 5.1 more than allowed.
- The increase appears reproducible across the recorded runs.
- Longer searches show about 11 MiB more memory, of which about 1 MiB is live data.
- The evidence suggests memory that Java retains and no accumulating leak. The cause remains unestablished.
- Classical passes the requirement.
- The practical impact does not justify another candidate and a full qualification at this stage.

**Two departures from the first registration were looked at again before going on.** Both are in the text of the registration, which was committed at 14:24:37 UTC. The first step started at 14:34:08.

- *Native steps from an idle session instead of closed ones.* The quiet check passed before the memory session. During it the load was at most 0.23 (limit 0.5) and the host processor at most 27 percent (limit 70).
- *Two further checks that a plan had named are not registered.* The first registration did not have them either. Sections 2 to 6 of the two documents differ in one added passage on explanations and in two links, and the table of steps is the same.

## Matches

The bounds are one-sided 95 percent bounds from the opening pairs. `verify_match.py` computes each result again from the PGN alone, with every game replayed, and shares no code with the judge.

| | A | B | C |
|---|---:|---:|---:|
| Evaluator of both sides, time control | Classical, 5+0.05 | Classical, 20+0.2 | Empyrean I, 5+0.05 |
| Wins, draws, losses of the candidate | 794, 690, 516 | 392, 441, 167 | 759, 864, 377 |
| Score | 0.5695 | 0.6125 | 0.5955 |
| Elo, standard error | +48.61, 6.19 | +79.53, 8.16 | +67.19, 5.66 |
| Bounds | +38.43, +58.79 | +66.12, +92.95 | +57.87, +76.50 |
| Score as White and as Black | 0.5655, 0.5735 | 0.6170, 0.6080 | 0.5985, 0.5925 |
| Games ended by adjudication | 1,374 | 635 | 1,253 |
| Losses on time, crashes, stalls, illegal moves | 0 | 0 | 0 |
| Disturbed host samples | 0 of 150 | 0 of 314 | 0 of 145 |

The second computation gives the same figures for all three. So does a third one, by a reader without part in the work (Claude Sonnet 5.6, high effort), who wrote their own code, compared the settings, seeds and hashes with the registration, and found the verdicts right.

**What the matches answer and what they do not.** A asked for a gain and shows one. B and C asked whether a loss can be excluded, and it can. Their estimates lie far above zero, but a gain was not their registered question. All three are self-play against v0.9.0 with one thread and Hash 16 on one host. The difference between A and B is no finding about time controls, because each is one match. Nothing here is a rating against other engines, or a result for more threads, longer controls or tables.

**A, Classical, 5+0.05.** 794 wins, 690 draws and 516 losses in 2,000 games, a score of 0.5695, +48.61 Elo with a standard error of 6.19. No game was lost on time and there was no crash, stall or illegal move. None of 150 host samples was disturbed. The second computation gives the same figures. NEW scores 56.5 percent as White and 57.4 as Black. The owner followed the live log during the match. The session that ran it did not read the score before the verdict.

**B, first attempt, void.** The owner asked to stop the match while its preflight ran. The first stop ended the runner and cut the reading of the processor load short, and the match script went on and opened its first games. It was then ended with the registered stop, 17 seconds after the preflight. **Six games had started and none had finished.** The stop had no technical cause in either engine, and there was no score. The folder was renamed to `B-void-1`, and its records are in `match-B-void-1/`. The owner approved a replay from the beginning with the registered artifacts, settings, openings and seed. Its arguments were equal to those of the first attempt.

**B, replay, and C.** Both ran without interruption in the night to 2027-01-01, B from 21:07 to 23:59 UTC and C after it. Before each of them the run folder was compared with its hashes, and the check for a quiet host passed.

## Played endgames

| | Classical, old and new | Empyrean I, old and new | Rule |
|---|---|---|---|
| Won positions converted, of 9 | 8 and 7 | 8 and 7 | at most one fewer |
| Drawn positions held, of 9 | 8 and 8 | 8 and 9 | at most one fewer |
| First move keeps the outcome, of 18, at both budgets | all | all | all of new |

- `mate-kbbk`, which the first candidate lost, is won in 35 plies against 45 for v0.9.0, with both evaluators.
- `imbalance-rook-bishop` is held with Empyrean I. v0.9.0 loses it.
- Both builds lose `mate-knbk`. The candidate also loses the win in `queen-knight-pawn` with Classical and in `imbalance-saavedra` with Empyrean I, as the first candidate did.

## Limitations

- The cause of the additional memory with Empyrean I is not established.
- One thread was played in all matches. Four threads were only checked for faults.
- The tables were checked as a feature, and no match used them. Tables of 6 and 7 men were not run.
- The native steps ran beside an idle session and not with every session closed, as section 9 of the registration says.
- The jar was built on Linux. The registration asks that the jar of the release workflow is compared with it entry by entry. That can only be done after the tag.
- The known defects are those of section 8 of the registration.

## Tactical screen

The 2,140 searches of each build and the 11 repeated at 10,000,000 nodes equal those of the first run in move, report, depth and nodes. The condition for the two accepted explanations, `mates-354` with Classical and `src-37` with Empyrean I, is therefore met. `tactics/explained.txt` holds them, and the second verdict passes.

## Files

`steps.txt` has the start and end of every step, `native/` the tables, the clock and the time to depth, `match-*/` the arguments, verdict and records of a match with its PGN and log, `memory/` the runs and verdicts of the native session, `records.zip` every search, game and sample. Local folders are removed from the texts. `run-folder.sha256` has the hash of every file in the run folder.
