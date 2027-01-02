# Results: Empyrean I against Classical, and what is left before it can be the default

Phase 26, #653. The rules are in [the registration](../2027-01-01-empyrean-default-matches-data/README.md) and in section 5 of [the plan](../../../superpowers/plans/2027-01-01-strength-cycle-after-v0100.md). All games were played on native Windows in the night of 2027-01-01 to 2027-01-02, with the released jar of v0.10.0 on both sides.

**All three matches passed, so the matches for a default are complete.** Release qualification, packaging and the owner's decision are left. Classical is still the default.

| Match | Setup | Games | Won | Drawn | Lost | Verdict |
|---|---|---:|---:|---:|---:|---|
| `sprt-plain` | plain `java -jar`, 5+0.05, 1 thread | 196 | 130 | 25 | 41 | **H1** |
| `sprt-module` | with the vector module, 5+0.05, 1 thread | 128 | 108 | 6 | 14 | **H1** |
| `long-2` | with the vector module, 60+0.6, 4 threads | 100 | 88 | 8 | 4 | **pass** |

Won, drawn and lost are from the side of Empyrean I.

## Scores

| Match | Score | 95 percent interval | Elo difference in these games | LLR, bound 2.944 |
|---|---:|---|---|---:|
| `sprt-plain` | 72.7 % | 67.4 to 78.0 | +170 (126 to 220) | 2.965 |
| `sprt-module` | 86.5 % | 81.1 to 91.9 | +323 (253 to 422) | 2.972 |
| `long-2` | 92.0 % | 87.6 to 96.4 | +424 (340 to 572) | no SPRT |

- **The Elo figures of the two SPRT matches are rough and lean high.** A match that stops as soon as the evidence is enough stops more often after a good run. The verdict is what these matches were played for.
- The differences are between two evaluators of one engine, on one machine. They are no rating.
- The intervals take an opening with its two games as one unit. The score of `sprt-module` is that of its 63 complete pairs. Over all 128 games it is 86.7 percent.

## Checks

**Second count.** `recount.py` in `matches.zip` reads only the game files. It finds the same wins, draws and losses. Its LLR is 2.961 for `sprt-plain` and 2.958 for `sprt-module`, both above the bound. For `sprt-module` the 126 games in complete pairs alone give 2.895, a little below it. The registered rule counts every finished game, so the verdict stands, and the two games outside a pair are mentioned here because they carry it over the line.

**Adjudications.** 140 games of `sprt-plain` and 101 of `sprt-module` were ended by the registered resignation and draw rules. The check of these endings changed no result, and both verdicts were accepted after it. `long-2` had no adjudication, and all 100 games ended on the board.

**Vector module.** In `sprt-plain` it was absent from both sides, by the signs of the registration:

| | `sprt-plain` | `sprt-module` | `long-2` |
|---|---|---|---|
| Check before and after the match | pass, pass | pass, pass | pass, pass |
| Processes looked at during the match, twice | 12 | 12 | not registered |
| of them with the module in their arguments | 0 | 12 | |
| of them with the vector class loaded | 0 | 6, those of Empyrean I | |

Without the module each side itself says "NNUE runs without the vector module", and the network searches 230,000 to 260,000 moves per second where it reaches 490,000 to 640,000 with it.

**Who played.** Searches repeated from both SPRT matches gave the moves and scores of the registered evaluator. In `long-2` every process that played as Empyrean I named the pinned network (`490f8216...`).

**Faults.** No loss on time, stall, lost connection or illegal move in 424 games.

**Host.** None of the 291 samples taken during the three matches was disturbed (14, 8 and 269). At least 10,166 MiB of memory stayed free. A browser stayed open, as in stage 4.

## Starts that gave no games

- **Six refused starts.** The host check refused `sprt-plain` three times and the longer match three times before a game began. Four times the vector check before the match had raised the load by itself, and twice there was other work on the machine.
- **One void start.** The first start of `long` ended after 2 seconds, before an engine ran, because the script gave Cute Chess an incomplete argument. That is a demonstrated fault of the runner, so the match was VOID and had its single repetition on the spare seed, `long-2`. The registration describes the repair. No score existed at that time, and no setting or rule changed.

## Where the evidence ends

- The plain start was tested at 5+0.05 with one thread. Longer controls, several threads and the external games were played with the module.
- Empyrean I searches 0.41 of Classical's moves per second in a plain start and 0.96 with the module. Short controls are the harder case for a slow evaluator, so the result at 5+0.05 is the cautious one. It is still no measurement of longer games.
- One machine and one Java version (Zulu 21.0.10). On Linux the jar of v0.10.0 was screened in stage 1 and started by the release workflow. None of these matches was played there.

## What this means for the distribution

**The simplest strategy the evidence supports is the plain jar as it is today, with Empyrean I as its one default in every start.** The README keeps the sentence on `--add-modules jdk.incubator.vector`, as advice for more speed. Section 5 of the plan names this outcome for H1: one default, and no rule that depends on the Java start.

| Configuration | Strength | Limits of stage 2 | Empyrean I as its default |
|---|---|---|---|
| Plain `java -jar` | H1 | memory and start-up inside | justified, subject to the release steps below |
| `java --add-modules jdk.incubator.vector -jar` | H1, longer match passed, external criterion met | memory and start-up inside | justified, subject to the release steps below |
| Download with its own Java runtime | the same jar and module as the row above, and no games of its own | not measured | not needed for the default. It would be a convenience |

**Platforms and GUIs.** The plain jar needs Java 21 and is added to a GUI as it was for v0.10.0. Nothing new is distributed with it, because the jar of v0.10.0 already contains Empyrean I.

**The runtime download can wait.** The assessment of 2027-01-01 found that an image made by `jlink` starts with the module and the network on Windows (38 MB) and Linux (46 MB) and asks nothing of the user. It would give every user the faster network. These points are open:

- a program file that a GUI accepts as an engine, and a test in real GUIs
- the licence texts of the runtime (GPLv2 with the Classpath Exception) and the offer of its source
- one build for each platform in the release workflow
- a new release whenever Java fixes a security fault

None of that is needed for the default, and nothing of it is authorized.

## What a release with the new default still needs

1. **The owner's decision on the default.** It should cover the known tactical record too. Empyrean I passed the tactical rules registered for this decision (section 4.2 of the plan). It failed the older rule of #533, which allowed no missed short mate, and the acceptance recorded there is for the optional evaluator only.
2. **The change itself**, with these cases settled:
   - **A build without a network.** The network gets into the jar only with `-Dvex.networkDir`. With a network as the default, a plain `mvn package` would give an engine that ends with status 2 at its first search. The weights are in `networks/empyrean-1/`, so every build could carry them.
   - **Automated starts.** All three starts of the jar in the CI and release workflows use the vector module. The start that most users have needs one as well.
   - **Programs that rely on the default**, among them `--bench`, which the performance gate runs without naming an evaluator. They have to ask for Classical or get a new reference.
   - **Saved GUI profiles.** A GUI that stored `EvalType` as Classical may go on sending it after the jar is replaced. This was not tested. The release notes should say how to reset it.
3. **Release qualification as for v0.10.0**, on the new build. Its memory is measured against v0.9.0 again and needs its own acceptance, because the one of 2027-01-01 holds for the jar of v0.10.0 only.
4. **The README**, with the memory a user pays for the network: 9 MiB more than Classical in a plain start and 73 MiB more with the module, at one thread. With four threads it is 24 and 63 MiB.

## Files

| File | Content |
|---|---|
| `matches.zip` | games, logs, host records, vector checks and verdicts of the three matches, the void start and the refused starts, and `recount/` with the second count |
| `SHA256SUMS` | hash of every file in the archive. Six files that list programs of the host are left out and named with their hash |

The matches ran from `700d1cf7` (both SPRT matches) and `c05fcc6f` (`long-2`).
