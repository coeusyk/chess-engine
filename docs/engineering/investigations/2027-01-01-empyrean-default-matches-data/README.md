# Registration: the matches Empyrean I still needs as a default

**Phase:** 26, NNUE Qualification and Default Adoption (#653). Registered on 2027-01-01, while stage 4 was still playing and before any score of it was known.

Section 5 of [the plan](../../../superpowers/plans/2027-01-01-strength-cycle-after-v0100.md) lists what a default candidate needs after the batch. This folder holds the scripts for its three matches. All of them play Empyrean I (NEW) against Classical (OLD) on the released jar of v0.10.0, native Windows.

**Condition for all three:** Empyrean I has met the external criterion of stage 4. `run.sh prepare` reads that from the verdict of the campaign and refuses otherwise.

## The matches

| | `sprt-plain` | `sprt-module` | `long` |
|---|---|---|---|
| Question | Is the network stronger where a user starts plain `java -jar`? | Is it stronger on the release build with the vector module? | Does anything break, or is there a large loss, at a longer control with several threads? |
| Vector module | off for both | on for both | on for both |
| Time control | 5+0.05 | 5+0.05 | 60+0.6 |
| Threads, Hash | 1, 16 MiB | 1, 16 MiB | 4, 64 MiB |
| Games at once | 6 | 6 | 2 |
| Test | SPRT, 0 against 10 Elo, alpha = beta = 0.05 | the same | 100 games as 50 pairs |
| Cap | 4,000 games or 3 h 15 min | 2,000 games or 2 hours | 4 hours |
| Adjudication | two-sided resignation at 400, draws at 10 from move 40, as in every SPRT here | the same | none |
| Passes at | H1, also after wrong adjudications are corrected | the same | no crash, stall, illegal move or loss on time, and the 95 percent interval does not lie below 0 Elo |
| Seed, spare | 2027010111, 2027010121 | 2027010112, 2027010122 | 2027010113, 2027010123 |

**Where the settings come from.** `sprt-plain` is the match proposed in section 5 of the plan. `sprt-module` and `long` are its second and third row, with the settings of stage 3 of `docs/superpowers/plans/2026-12-23-h512-s8a-production-qualification.md`. Three things were open and are filled in here:

- The error rates of `sprt-plain`. The plan does not name them. 0.05 and 0.05 are those of every other SPRT of the plan.
- Its limit of time. The plan expects 2.7 hours for 4,000 games. The limit is half of the 6.5 hours that the same plan gives a match of 8,000 games.
- The openings of `long`: the pinned book with a seed, as in the other two.

## Order and next step

| After | Outcome | Next step |
|---|---|---|
| `sprt-plain` | H1 | the network stays eligible as the default of a plain `java -jar` |
| | H0, cap or limit of time | it is not the default there. It can be the default only in a download that brings the module along |
| | any of these | `sprt-module` |
| `sprt-module` | H1 | `long` |
| | H0, cap or limit of time | the network is no default. `long` is not played |
| `long` | pass | the matches for a default are complete. Distribution and release qualification are left |
| | fail, or limit of time | the step is not passed, and the network is no default |

A match is not repeated, extended or pooled because of its result. For broken runs section 4.6 of the plan applies: a demonstrated failure of the host makes a match VOID, with one repetition on the spare seed. Everything else that is no result is HELD until its cause is known. In the two SPRT matches more than 10 losses on time on a quiet host are HELD too. In `long` a single one is a failed step, because the rule of that step says so.

`long` starts only when its 4 hours fit into the time that is left on the machine.

## The vector module

`tools/sprt.ps1` always added the module. Its new switch `-NoVectorModule` takes the two arguments away from both engines and changes nothing else. Arguments alone are no evidence, so `vector_check.py` asks the running processes:

| Sign | How | Applies to |
|---|---|---|
| The engine says so | its line "NNUE runs without the vector module" comes from the module list of the running JVM | both sides, before and after the match. Classical is switched to the network after its search, outside any game |
| The class is not loaded | `jcmd` lists `jdk.incubator.vector.Vector` when a process has loaded it. The vector code cannot run without it | both sides before and after the match, and in the two SPRT matches all 12 playing processes twice during the match. In `long` the engines' own lines during the match stand in for that |
| Speed | nodes per second of the network in a search of 3 seconds, with and without the module | reported, decides nothing |

Before and after the match each side is also started the other way round, so every sign is seen in both states. A match whose vector check did not pass is HELD. The two looks at the playing processes take a few milliseconds of each and hit both sides alike.

"Without vector support" means without the vector module, as in the plan. The Java compiler can still use vector instructions of the processor for ordinary loops. A user of a plain `java -jar` has the same.

## Who played

The two SPRT matches are checked as in the assessment, by searching first moves again (`tools/evaluator_check.py`). A search with four threads does not repeat its scores, so that check cannot judge `long`. There Cute Chess writes down what the engines say, and every process that played as Empyrean I has to name the pinned network. That replaces the rehearsal of two games which the plan of December asked for.

## A failed start and its repair, 2027-01-01

Both SPRT matches were played from commit `700d1cf7` and have their verdicts. The first start of `long` ended after 2 seconds, before an engine was started: `launch.ps1` passed `-debug` without a value, and Cute Chess 1.5.1 refuses that. No game was played. By section 4.6 of the plan a run that failed to start is HELD, and a demonstrated fault of the runner makes it VOID with one repetition on the spare seed. That repetition is `long-2`. A second failure stops everything.

What changed in the scripts:

- `launch.ps1` passes `-debug all`. Two games of one second with another seed in a folder of their own showed that the match runs, that `engines.log` gets its lines and that the check of who played reads them.
- `run.sh prepare` can take over the matches of an earlier run folder that have a verdict. Their files are compared by hash. Nothing of them is played or judged again.
- `run.sh play` waits for up to three minutes after the vector check until the load is below the limit. The check itself raises the load, and six starts had been refused, four of them for that reason and two because of other work on the machine. The limit did not change.

No setting, opening, seed, limit or rule of a match changed.

## Files

| File | Content |
|---|---|
| `launch.ps1` | the settings above, and the pinned files |
| `run.sh` | prepares the run folder, plays and judges. Host record, monitor, limit of time and check of GitHub's CI are those of the assessment |
| `vector_check.py` | the signs of the vector module |
| `judge.py` | the verdicts. `judge.py check` has the known answers |
