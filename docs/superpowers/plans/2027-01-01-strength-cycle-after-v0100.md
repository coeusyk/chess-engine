# Strength cycle after v0.10.0: strategy and registration of the first batch

**Phase:** 26, NNUE Qualification and Default Adoption (`dev-entries/phase-26.md`).

**Status:** the direction, the four stages and the rules of section 4 are approved (2027-01-01, section 8). The start of every stage is a separate approval. Stages 1 and 2 were approved and run on 2027-01-01, with the results in `docs/engineering/investigations/2027-01-01-default-network-assessment-results/README.md`. `h512_s8_a` passed stage 1 and missed a memory ceiling in stage 2, so its assessment has ended and stage 3 is not played. The owner accepted the measured memory on 2027-01-01. Stage 4 without `h512_s8_a` was approved and played on 2027-01-01, and Empyrean I meets its external criterion. The three matches of section 5 were approved, registered in #657 and played in the following night, and Empyrean I passed all of them (`docs/engineering/investigations/2027-01-01-empyrean-default-matches-results/README.md`). The owner selected Empyrean I as the default on 2027-01-02, subject to the qualification of the release build. The change is #659. On the same day the owner put the release on hold until Vex is measurably stronger than v0.10.0 with Empyrean I, and asked for an investigation of the memory of `h512_s8_a`. No training so far. The state of each stage is in #653.

**Objective:** the strongest practical Vex for a user who downloads it and changes nothing.

**Two separate questions.** *Network:* which network does Vex ship as its optional evaluator? *Default:* what plays when no option is set? An answer to one is no answer to the other. If `h512_s8_a` fails, Empyrean I can still become the default.

**Not part of this cycle:** a rating, two permanently supported networks, in-search tablebases, any change to the published release or its records.

## 1. Order of work

1. Screen `h512_s8_a`, and put all three evaluators on a fresh tactical suite (stage 1).
2. Measure what the networks cost, with and without vector support (stage 2).
3. Play `h512_s8_a` against Empyrean I (stage 3).
4. Play the external campaign (stage 4).
5. Decide the default on that evidence, then what a default still needs (section 5).

Search and network research start after the batch (section 6).

## 2. Where v0.10.0 stands

Develop (`a4a12cb2`) has the same engine sources as the tag `v0.10.0`. Everything below uses the released jar, SHA-256 `c32c299e...`.

| Question | Evidence | Applies to v0.10.0? |
|---|---|---|
| Against v0.9.0, Classical | +48.6 at 5+0.05 (2,000 games), +79.5 at 20+0.2 (1,000) | yes |
| Against v0.9.0, Empyrean I | +67.2 at 5+0.05 (2,000 games) | yes |
| Empyrean I against Classical | 164 wins, 14 draws, 22 losses, +308 (251 to 383) at 20+0.2 | older build. Direction safe, size not remeasured |
| External, v0.8.1 Classical, 100 games each | chess22k 1.14: 9 percent. Carballo 1.8: 53 percent | no, two releases old |
| External, pre-v0.9.0 build with Empyrean I, 100 games each | chess22k 1.14: 59.5 percent. Carballo 1.8: 87 percent | no, search changed since |
| `h512_s8_a` against Empyrean I | never played. It beat `s512_base` (637-532-782), which beat Empyrean I (137-53-98) | older search. The two estimates are not added |

No registered external match exists for v0.9.0 or v0.10.0.

The swap study of 2026-12-29 put the larger part of the gap to Stockfish 19 in the evaluator (13.3 against 7.0 thousandths of expected score per move, equal work, Empyrean I). By its own criterion the gap counts as shared.

## 3. `h512_s8_a`

**Reused, because it does not depend on the search:** integer parity, accumulators, overflow and format checks, the cost of its output head (below 1 percent), and the unchanged file `31adc06f...`.

**Open:**

| Item | Last result |
|---|---|
| Registered qualification of 2026-12-23 | **failed at both levels.** That verdict stands until a new registered run |
| `mates-60`, gives a win away | found on the v0.10.0 line (diagnostic of 2026-12-31) |
| `mirror-4` | still missed. Its move keeps a forced mate |
| Played endgames, four threads | would pass (same diagnostic) |
| Speed, start-up, memory, growth | never measured against Classical |
| Games against Empyrean I, Classical or an outside engine | none registered |

## 4. Registration of the batch

Folder: `docs/engineering/investigations/2027-01-01-default-network-assessment-data/` (called DATA below).

### 4.1 What decides and what only informs

| Measurement | Kind | For |
|---|---|---|
| Registered optional level on the old suite, four threads, played endgames (rules of 2026-12-23, unchanged) | **gate** | `h512_s8_a` as the network |
| Correctness on the fresh suite, and for `h512_s8_a` also every mate report on the old one and every move of the played endgames. Only "pass" passes, "unresolved" does not | **gate** | network and default |
| Severe misses on the fresh suite that Empyrean I does not share | **gate** | `h512_s8_a` as the network |
| Severe misses that Classical does not share, aggregate and short-mate rules | **gate** | default |
| Memory ceiling, start-up, memory growth, equal move counts with and without vector support | **gate** | network and default |
| Memory ceiling and start-up without vector support | **gate** | default for a plain `java -jar` |
| Memory above the anchor, and the additional memory of a default network | **owner decision, before stage 3** | anything that is released |
| Direct match | **gate** | `h512_s8_a` as the network |
| External comparison of the two networks | **gate** | `h512_s8_a` as the network |
| A network against Classical on their common external opponent | **gate** | default |
| The tactical rules with proved moves alone, without Stockfish | diagnostic, printed beside the verdict | |
| Moves per second, with and without vector support | diagnostic | |
| External scores of the released configurations | diagnostic (calibration) | |
| `h512_s8_a` against Empyrean I on the fresh suite, longer severe misses, results by opponent | diagnostic | |

No gate accepts on missing evidence: a network has to show that it stays inside a margin. Every gate has to be passed, so several of them do not raise the chance of a wrong acceptance.

The registered suite is a regression check and no blind test. `h512_s8_a` already passed its optional level in a diagnostic on a build close to v0.10.0.

### 4.2 Tactical policy for a default network

It replaces the short-mate rule of #533 for default decisions registered after its approval. The start was part 2 of `2026-12-20-empyrean-1-adoption-policies.md`. Old verdicts stay as they are, including both failures of `h512_s8_a` and those of Empyrean I.

**Solved** means that the move played mates within the shortest distance plus four moves. The December draft counted what the engine *reported*. A user gets the move, so the move counts. Every record says how its move was settled, alike for every evaluator (`records.jsonl`, and the counts in the verdict):

| Settlement | Meaning | Solved |
|---|---|---|
| `proved` | `tools/mate_moves.py` proved the mate with at most 20,000,000 moves. An exact proof | yes |
| `refuted` | it proved that the move does not force mate within that distance. Also exact | no |
| `adjudicated` | its budget ended without an answer, and Stockfish 19 reports a mate within the distance (10,000,000 nodes). The finding of a finite search, and no proof | yes |
| `unresolved` | neither of them settled it | no |

**Influence of the adjudication.** The verdict prints every rule a second time with the proved moves alone and names the rules whose result would change. `decide.py` repeats that note. The reading with both decides, because without Stockfish 34 of the 39 positions that only one side solved on the old suite were open proofs, and the prover's budget would have weighed more than the evaluators.

Stockfish agreed with the prover wherever both answered on moves of the old suite: a mate in all 120 proved ones, in none of the 11 refuted ones, and the same answer on all 7 open moves (of 20) that ten times the proof budget could decide. That supports its use here and proves no single move. On the saved rows of v0.10.0 it adjudicated 22 moves of Classical and 21 of Empyrean I, none of them in a mate in 2 or 3. The aggregate rule passed in both readings: 8 against 18 with it, 14 against 25 without.

| Rule | Positions and budget | Passes when |
|---|---|---|
| Correctness | every search | its status is `pass`, see below |
| Aggregate | all 1,500 at 1,000,000 moves | the one-sided 95 percent upper limit of (only Classical solves) minus (only the network solves) is below **1.5 percent** |
| Short mates | the 1,000 mates in 2 and 3. Each side searches its own misses again at 10,000,000 moves | the same limit is below **1.0 percent** |
| Severe misses | the same 1,000, after the second search | **at most 3** that Classical does not share |

**Correctness** has three results, and the severe-miss allowance touches none of them:

| Status | When | Effect |
|---|---|---|
| `fault` | an illegal move, a false mate report, a wrong mate line, a desync, or a static score in the mate range | demonstrated defect, at any count. `h512_s8_a`: its assessment ends. Classical or Empyrean I: the batch stops |
| `unresolved` | a search without an answer, or a mate report that stays open after 20,000,000 and then 200,000,000 moves of the prover. Stockfish settles no report | no pass, for the network and for the default. No game is played until it is resolved by evidence, or the owner decides it in `stage1/owner.txt` with the reason |
| `pass` | neither | |

The registered rules for the old suite accept a mate line that stops early. They stay as they are, and the same three results are applied there to every mate report of `h512_s8_a` as well. The saved rows of Empyrean I in v0.10.0 pass it.

A miss is severe when the position is not solved and Stockfish 19 gives less than +200 centipawns and no mate for the side that moved. +200 is the line the repository already uses for "winning". The December wording asked for a forced mate and would call a position 14.5 pawns ahead a severe miss. The registered suite keeps its own, stricter definition.

For the **network** question the severe rule is applied once more, with Empyrean I in the place of Classical. The full number of severe misses of every evaluator is reported, and so are the positions with 2 to 7 men by themselves.

The limit is Tango's score interval for paired proportions.

**How often the rules pass** (`screening.py rates`):

| Rule | True state | Passes |
|---|---|---:|
| Aggregate | network better by 1 point, as Empyrean I on the old suite | over 99 percent |
| | equal | 97 |
| | worse by 0.5 points | 76 |
| | worse by 1 point | 31 |
| | worse by 1.5 points | 5 |
| Short mates | equal, 0.25 to 0.5 percent lost on each side | 88 to 98 |
| | worse by 0.75 points | 14 |
| | worse by 1 point | 4 |
| Severe misses | 0.07 percent | 99 |
| | 0.2 percent | 86 |
| | 0.5 percent | 26 |
| | 0.77 percent | 5 |

The margins are about as tight as the suite allows. At 1.0 percent an equal network would fail the aggregate rule in 24 percent of the runs, and at 0.75 percent the short-mate rule in 13 to 30.

**Earlier limits that this batch replaces, with what was known.** Networks had failed every one of them, and the new values were chosen with those results on the table:

| Earlier limit | Known result | Now | Reason |
|---|---|---|---|
| No short mate lost (#533) | both networks failed | upper limit below 1.0 percent | the old rule counts losses and no gains |
| No net loss of short mates (December draft) | not registered | the same | equal evaluators fail it in 41 to 44 percent of the runs |
| Aggregate fails on a significant loss only (draft) | not registered | upper limit below 1.5 percent | stricter: a small suite would have passed almost anything |
| No severe miss (draft) | Empyrean I failed, `mates-60` | at most 3 that Classical does not share | Empyrean I had 1 in 1,419. Zero on 1,000 mates would fail half of the time at that rate. The draft too looked only at mates that Classical finds |
| 30.52 MiB above Classical | Empyrean I was about 62 above it in v0.9.0 | ceiling, anchor and a separate acceptance (section 4.4) | it compared two evaluators and could not show growth from release to release |
| 0.80 and 0.40 of Classical's moves per second | Empyrean I: 0.863 with the module, 0.31 without | diagnostic (section 4.4) | games at equal time already charge for speed |

**Known results under the new tactical rules:**

- Empyrean I in v0.10.0 on the 1,050 known mates, first search: 1,028 solved against 1,018. Only Classical 8, only the network 18. It would pass the aggregate rule.
- The 586 short ones among them: 5 against 3, upper limit 1.29 percent. That is above the margin, on fewer positions and before the second search that the rule includes. Severe misses at that point: 4 each, and 3 of them are the same positions.
- Empyrean I in December after both second searches, counted the old way as reported mates: 3 against 3 on 581 short mates, and 0 against 4 on 838.
- `h512_s8_a`: 778 mates reported against 732, and `mirror-4` missed (not severe).

So the old suites cannot confirm these rules. Only the fresh suite can. For memory and speed there is no fresh test of that kind, which is why the owner decides about the figures.

### 4.3 The fresh suite

Drawn, proved and frozen on 2027-01-01. No evaluator of Vex has searched it. `fresh-mates.tsv`, SHA-256 `96ba2d71c9ebf48dedf840643719c25d126fefd02e1010648715cc92e66adc88`.

- **Content:** 1,500 mates. Mate in 2: 602, in 3: 398, in 4: 221, in 5: 164, in 6: 115. White to move in 1,008.
- **Choice:** by salted hash from 56,412 mates of the Lichess evaluations file that the earlier suites came from. The shortest distance of each was proved by the prover, never by an evaluator. 62 were dropped because the proof failed or gave another distance.
- **Second draw.** The first one left out every pawn structure of an earlier suite. The review found that this removed the sparse endings, where networks had failed before. It was discarded before any search. Now only near duplicates are left out: the same pawn structure with at least 6 pawns, or with at most 6 squares that differ.

| Share of the mates in 2 and 3 | Registered suite | First draw | Frozen suite |
|---|---:|---:|---:|
| 2 to 7 men | 16.0 | 9.3 | 21.0 |
| 17 to 32 men | 51.1 | 57.4 | 48.4 |

**Independence**

| Check | Result |
|---|---|
| Against every FEN in every version of every file on all branches and tags, in the local work folders and in the run folders, archives unpacked: 4,436,554 positions, colour-flipped and mirrored ones counted as equal | 5,291 candidates dropped, none left |
| Against near duplicates in the earlier mate suites (5,616 positions) and inside this one | 19,556 and 18,510 candidates dropped, none left |
| Against rows 100,000 to 149,999, the holdout of older networks | 2,332 candidates dropped, none left |
| Against the training file of `h512_s8_a` (253,793,432 positions), which is that of Empyrean I without 127 positions | none. A control with three planted positions was found |
| Against the three holdout files of the trainer (1,000,000 positions each) | none |
| A separate text search for all 1,500 boards in the tracked files | none |

**What this does not show**

- The population is the one of the earlier suites: Lichess positions with a mate by Stockfish, set up without history and with the clock of the 50-move rule at 0. The suite tests whether the earlier results repeat on new positions of that kind. It says nothing about mates in Vex's own games.
- Mates in 6 that the prover cannot prove within its budget are missing, so the longest ones lean to the easier side.
- The search changes of v0.10.0 and both networks were developed while results on the earlier suites were watched. A general fit to this kind of position cannot be excluded.
- Positions one or two moves away from a training position were not looked for. Both files come from Lichess, so some will exist. Both networks were trained on the same positions, so this can favour the networks against Classical and hardly one network against the other.
- Two of the scanned files could not be read, and records that were deleted before 2027-01-01 cannot be searched.
- The suite is used up after stage 1. A later candidate needs a new one.

### 4.4 Resource policy

**Peak working set of one process, Hash 64, native Windows:**

| Rule | Limit | Kind |
|---|---|---|
| Ceiling, one thread | **320 MiB**, in every round and in a search of five minutes | gate |
| Ceiling, four threads | **368 MiB**, in every round. 16 MiB more for each further thread | gate |
| Above the anchor in the same configuration, medians of 7 rounds (one thread) and 5 (four threads) | 5 percent or 10 MiB, whichever is more | above it only with the owner's acceptance |
| Growth of the retained heap, minute 1 to minute 5 | 5 MiB | gate |
| Any kind of native memory that rises every minute | 5 MiB in total | gate |
| Start-up above Classical | 300 ms | gate |
| Ceiling and start-up without vector support | the same figures | gate for the default of a plain `java -jar` |

**Which figure is held against which.** All four configurations are measured with both jars in one session, and each is compared only with itself:

| Evaluator of v0.10.0 | Anchor | 1 thread, module | 4 threads, module | 1 thread, no module | 4 threads, no module |
|---|---|---|---|---|---|
| Classical | Classical of v0.9.0 | anchor | anchor | anchor | anchor |
| Empyrean I | Empyrean I of v0.9.0 | anchor, 320 | anchor, 368 | anchor, 320 (plain default) | anchor, 368 (plain default) |
| `h512_s8_a` | Empyrean I of v0.9.0, because it would take its place | anchor, 320 | anchor, 368 | anchor, 320 (plain default) | anchor, 368 (plain default) |

Only one and four threads have an approved ceiling. Nothing is claimed for another number.

- **Why 320 MiB.** It is a chosen budget. No measurement gives it. Six games at once (12 processes) stay below 4 GiB at the ceiling, half of the 8 GiB that every match already requires. The largest single figure known for Empyrean I in v0.10.0 is 288.8 MiB in five minutes, so about 30 MiB are left.
- **Accepted before the games.** The owner accepts or refuses the measured figures after stage 2. `decide.py` starts no match before that, so a figure cannot be judged by the score of its network.
- **An acceptance is for the figures of one report.** `native/acceptance.txt` names the SHA-256 of that `report.json`, and `decide.py` refuses it for any other. It moves no anchor and allows no later increase: the next build is measured against v0.9.0 again and needs its own acceptance. Another anchor would need a separate decision of the owner that names it.
- **No compounding.** Growth is measured against a fixed anchor and not against the previous release. Releases that each add 4 percent to Classical would need an acceptance from the second one on. No acceptance moves a ceiling.
- **The anchors are Classical and Empyrean I of v0.9.0.** The exception granted for v0.10.0 is not carried forward, so v0.10.0 is measured against them again. Its medians of 2026-12-31 were 179.2 against 171.7 MiB (Classical, inside) and 248.5 against 233.4 MiB (Empyrean I, outside by 3.4).
- **A default network costs its users about 70 MiB.** That is no regression of a build, so the anchor does not cover it. It is a separate acceptance for each network (the lines `default empyrean-1` and `default h512_s8_a`), and the README has to state the figure.

**Speed is a diagnostic.** The registration of 2026-12-23 asks for 0.80 of Classical's moves per second with vector support, and the requirements document for 0.40. The non-vector figure shows that these cannot both be gates and mean what they should:

- Empyrean I reached 0.863 with the module and 0.31 without it. As gates they would let it pass and fail at the same time.
- The direct match and every external game run at equal time, so a slow network already pays for its speed. `h512_s8_a` is expected near 0.78 to 0.80. A gate there could end a stronger network over one percent of speed.

This replaces a registered gate for this batch, as approved on 2027-01-01. The verdicts given under it stay as they are.

### 4.5 The stages

**Stage 1, screening (WSL).** `h512_s8_a` runs the registered suite, four threads and the played endgames. Classical's and Empyrean I's saved results from the v0.10.0 qualification are reused there: same jar, harness, positions and options. All three evaluators run the fresh suite.

**Stage 2, native session.** Released jar with all three evaluators, and the v0.9.0 jar as the anchor. With and without vector support: bench at depth 13, start-up, peak memory with one and with four threads. Heap growth with the module. The session runs whatever stage 1 gives, because the default question needs it for Empyrean I too.

**Stage 3, `h512_s8_a` against Empyrean I.**

| | |
|---|---|
| Engines | the released jar on both sides. Both networks through `EvalFile`. Only that option differs |
| Test | SPRT, 0 against 10 Elo, alpha = beta = 0.05, bounds -2.944 and +2.944. NEW is `h512_s8_a` |
| Cap | 8,000 games or 6.5 hours |
| Conditions | 5+0.05, one thread, Hash 16, six games at once, paired random openings, seed 2027010101 (spare 2027010102), two-sided resignation at 400 for 5 moves, draw at 10 for 8 moves from move 40 |
| Checks | which network each side really played (800 games), wrong adjudications, host record |

| True gain | H1 | H0 | Open | Mean games |
|---:|---:|---:|---:|---:|
| 0 | 4 | 84 | 12 | 4,050 |
| 5 | 34 | 32 | 34 | 5,440 |
| 10 | 84 | 4 | 12 | 4,020 |
| 20 | over 99 | 0 | 0 | 1,620 |

**Stage 4, external campaign.** 10+0.1, one thread, Hash 64, six games at once. No adjudication, books or tables.

| Opponent | Empyrean I | `h512_s8_a` | Classical |
|---|---:|---:|---:|
| chess22k 1.14 | 300 | 300 | 100 |
| Stockfish 4 | 300 | 300 | |
| Stockfish 8 | 300 | 300 | |
| Carballo 1.8 | | | 100 |

- **2,000 games, or 1,100 without `h512_s8_a`.** All pairings are played whatever the scores are. The earlier rule that skipped Stockfish 8 after a weak result is gone: it would have made the mean depend on the result.
- **Openings:** 500 different ones, drawn by hash from the pinned book and frozen in `openings.json`. Each opening belongs to one opponent. Both networks play the same ones, and Classical plays the first 50 of chess22k's, which gives all three evaluators a common opponent.
- **Order:** blocks of 150 games as A B B A, so a slow change of the host falls on both networks.
- **Comparison of the networks:** the difference in points per game on the same opening with both colours, averaged over the three opponents with equal weight. 450 openings are the sample.

| Outcome | Definition | Meaning |
|---|---|---|
| CONFIRMED | 95 percent interval above 0 | the gain holds against outsiders |
| CONSISTENT | not confirmed, one-sided 95 percent lower limit above -0.03 points (about 20 Elo) | no relevant loss against outsiders |
| UNRESOLVED | neither, and the interval reaches 0 | not supported |
| CONTRADICTED | 95 percent interval below 0 | weaker against outsiders |

With the spread of December (0.37 points per opening) the standard error is 0.017 points. A true difference of 0.03 points ends CONFIRMED in 40 percent and CONSISTENT in 56. No difference at all ends CONSISTENT in 51 percent and UNRESOLVED in 44. A true loss of 0.03 points passes in 5 percent, one of 0.015 (about 10 Elo) in 22.

So this stage is a guard. It rules out a loss of about 20 to 25 Elo against outsiders and does not show a gain unless it says CONFIRMED. The gain itself has to come from stage 3. Results by opponent are reported, because a gain against one can hide a loss against another.

- **Network against Classical:** the same paired difference on the 50 shared openings, 95 percent interval above 0.
- **Two reports.** Classical and Empyrean I are released configurations, and their scores calibrate v0.10.0. `h512_s8_a` is an experimental file beside the same jar. Its scores are never reported as a result of v0.10.0.
- **What the campaign cannot say:** a CCRL or other rating, strength at long controls, with several threads or with tables. List ratings chose the opponents and are added to nothing.

### 4.6 Broken runs

| Word | When | Next step |
|---|---|---|
| VOID | a demonstrated failure outside Vex: the host record shows a disturbance, the host gate failed, or the log names the outside opponent as the side that crashed, stalled, or had more than 3 losses on time and illegal moves | nothing counts. One repetition with the spare seed or the same openings. After a second void run everything stops until the owner has decided about the host |
| HELD | everything else that is no result: a crash, stall or illegal move of Vex, a run that ended early or failed to start, a log, PGN or run folder that changed, a check of who played that did not pass, no host record. On a quiet host also more than 10 losses on time in stage 3, or more than 3 of Vex in an external block | never repeated by itself. The cause is looked for and written down, one word and the evidence |
| Interrupted stage 1 | the fresh suite | it goes on where it stopped. Every failure of an engine is on record there |
| | the other parts | they start anew only with a written cause, by the same rules. A fault with four threads that is already on record counts |
| | the endgames, when only the tablebase or the time gave out | no verdict, and they may start anew. An illegal move of Vex there is a correctness fault, and an engine that gave no move leaves correctness unresolved |
| Killed with the machine | no end on record | HELD until the cause is written down |

| Cause of a HELD run | Next step |
|---|---|
| `network`: a fault of `h512_s8_a` | its assessment ends for good, in every stage. Its unfinished parts of stage 1 are not needed any more. In stage 2 a second session measures the released evaluators, and nothing in it takes the fault back |
| `engine`: a fault of the released build | the batch stops |
| `outside`: a demonstrated failure of host, runner or files, with its evidence | the run becomes VOID |
| `unknown` | **it stays HELD.** It is resolved later by evidence, or by the owner in `owner.txt`: `network`, `engine` or `void`, with the reason |

A disturbed host explains losses on time and nothing else. A crash, an early end or a wrong player stays HELD on a disturbed host too. A verdict is made once, and the checks behind it are not run again until they pass. The owner's `void` settles an unknown cause and cannot take back a fault that is written down.

The score of a running or void match is not read. A valid result is never repeated, extended or pooled, and no limit changes after a result.

### 4.7 Next step for every outcome

`decide.py` prints the row that applies. Its test runs every row.

| After | Outcome | Next step |
|---|---|---|
| Stage 1 | correctness fault of Classical or Empyrean I | stop. The released build has a defect |
| | `h512_s8_a` fails the optional level, or correctness or severe misses on the fresh suite | its assessment ends, without tuning or repetition. Stage 2, then stage 4 without it |
| | `h512_s8_a` fails only the aggregate or the short-mate rule | it cannot be the default. The network question goes on |
| | Empyrean I fails a default rule | it cannot be the default. It stays the released optional network |
| | correctness of any evaluator `unresolved` | no game, for the network question and the default alike, until evidence or the owner has settled it. Stage 2 plays nothing and may run. Settled as a fault: the row for a fault. Settled as a pass: as a pass |
| Stage 2 | a network misses a gate | it cannot be the default. `h512_s8_a` also ends there |
| | a network misses a gate only without vector support | it can be the default only where the module is present |
| | always | the owner accepts or refuses the memory above an anchor and the additional memory of a default. No game before that |
| | refused for `h512_s8_a` | its assessment ends |
| | refused for Classical or Empyrean I | games go on. No release before the build is back inside its anchor, and a refused Empyrean I cannot be the default |
| | refused for a network as the default | that network cannot be the default. The network question goes on |
| Stage 3 | H1 | stage 4 with `h512_s8_a` |
| | H0, cap, time limit, or a verdict that wrong adjudications could overturn | Empyrean I stays the network. Stage 4 without `h512_s8_a` |
| Stage 4 | CONFIRMED or CONSISTENT | `h512_s8_a` is the network |
| | UNRESOLVED or CONTRADICTED | Empyrean I stays the network. No more games |
| Default | the network passes every default gate | it is the default candidate |
| | `h512_s8_a` is the stronger network, and only Empyrean I passes the default gates | Empyrean I is the default candidate and would be the one bundled network, if it completes the checks of section 5. If it does not, Classical stays the default and `h512_s8_a` is the optional network |
| | neither passes | Classical stays the default |

A candidate has passed this batch and is not qualified as a default. Section 5 has what is left.

### 4.8 Time and host

| Stage | Where | Expected | Limit |
|---|---|---:|---:|
| 1 | WSL | 1.5 to 2 h | 4 h, then it is looked at |
| 2 | Windows | 45 min | 1 h |
| 3 | Windows | 1.5 h at a gain of 20 Elo, 3 to 4 h near 0 or 10 | 6.5 h, then 0.5 h of checks |
| 4 | Windows | 3.6 h with `h512_s8_a`, 2 h without | 45 min per block, no new block after 8 h |
| **Together** | | **about 7 to 10 h** | **about 21 h** |

The stages do not have to follow each other on one day. Between stages 2 and 3 the owner decides about the memory, so the batch cannot run through unattended.

- One machine, mains power, no sleep, no other match. Other projects' sessions and desktop applications closed from stage 2 on.
- Free memory at the start: 8,192 MiB for a match, 4,096 for stage 2.
- Six games at once with one thread for each engine. No GPU.
- Network access for the tablebase cache of the endgames and for the check of GitHub's CI before every match.
- The registration has to be on GitHub with all checks passed before the first match.

### 4.9 Commands

```bash
# once, from the checkout of the registration. OLD_RUN is the run folder of the v0.10.0 qualification
PY12=... SYZYGY=... bash $DATA/prepare_run.sh RUN_DIR OLD_RUN h512_s8_a.nnue
# in RUN_DIR
bash prepare_matches.sh                                        # arguments of every match, no game
bash stage1.sh registered; bash stage1.sh threads; bash stage1.sh endgames; bash stage1.sh fresh
bash native_session.sh 1
# the owner's decision goes into native/acceptance.txt: "report SHA256", then one line each, for example "default empyrean-1 accepted"
bash run_match.sh sprt; bash verdict.sh sprt
bash campaign.sh with                                          # or: without. Every block in order, then the verdict
```

`decide.py RUN_DIR` prints the next step at any time. `run_match.sh` and `campaign.sh` refuse a stage that is not the next one.

Every command that searches or plays needs the owner's word for its stage.

### 4.10 Rehearsal of the native tooling

The frames of these scripts ran in the qualification of v0.10.0. This combination of them has not run on Windows. The rehearsal tests whether it starts, stops, collects and judges as planned. It measures nothing, and no figure of it is kept.

| Part | What runs | What has to happen |
|---|---|---|
| Session | `native_session.sh`, every part once instead of 7, 3 and 2 times | every record is there, `report.json` is made, `decide.py` can read it |
| Before the matches | `prepare_matches.sh` asks for every match, registered ones too, whether the check of who played can tell its sides apart | it can, for every match |
| `rehearsal-match` | Empyrean I against Classical, 24 games at 5+0.05. The first version had Empyrean I on both sides | ends by itself, verdict UNDECIDED, H0 or H1 |
| `rehearsal-stop` | the same with a cap of 8,000 games | `watch.sh` ends it after 60 seconds, verdict UNDECIDED by the limit of time |
| `rehearsal-block` | Empyrean I against Carballo 1.8, 12 games at 10+0.1 | verdict valid |
| After each | | log, PGN, hashes, host record, check of who played and verdict are there, and no process is left |
| At the end | the three verdicts are put before `decide.py` under registered names, in a folder that is deleted again | it reads them as it would read registered ones |

It does not cover `campaign.sh`, the verdict of the whole campaign, the two registered launchers beyond their prepared arguments, or a stop after a fault. Those rest on the made-up runs of section 10.

- **Released configurations only:** the jar of v0.10.0, the jar of v0.9.0 for the memory arms, Classical and Empyrean I. The file in the place of `h512_s8_a` is Empyrean I.
- **Unrelated openings:** the 12 positions of `rehearsal.epd`, after one move of each side. The registered book has positions after three moves only.
- **Separate:** its own run folder with a marker file. Registered names refuse to start there, rehearsal names refuse to start anywhere else, and `decide.py` decides nothing in it.
- **Time:** about 25 minutes on a quiet Windows host with 8,192 MiB free. It needs the registration on GitHub with all checks passed, as every match does.
- **When it fails:** the script is repaired in a new commit before any registered stage. A rule or limit does not change for it.

```bash
PY12=... SYZYGY=... bash $DATA/prepare_run.sh REHEARSAL_DIR OLD_RUN rehearsal
# in REHEARSAL_DIR
bash prepare_matches.sh; bash rehearsal.sh
```

**First run, 2027-01-01: failed at `rehearsal-match`.** It took 14 minutes, ended by itself at the first failed part, and left no process behind. The session passed. The match ended by itself after 24 games with no fault, and its verdict was HELD, as it has to be when a check has no result. There were two causes, both in the tooling:

| Cause | Would it have reached a registered match? | Repair |
|---|---|---|
| Both sides played Empyrean I. `evaluator_check.py` refuses two sides with one network, because nothing tells them apart. The stand-in of that check had accepted it | no, the registered sides have different networks | Empyrean I against Classical, and the question is asked before the first game |
| The run folder had only the 20 endings of the memory session. The check of adjudications needs every ending of 3 to 5 men and stopped at the first game that ended in another one | **yes, stage 3.** A finished match would have stayed HELD | the 290 verified files are part of the run folder. `verdict.sh` judges nothing until the Windows Stockfish finds them |

`rehearsal-stop` and `rehearsal-block` did not run. No rule, limit, suite, opening or registered argument changed. The evidence of the first run is kept in its own folder, and the run stays recorded as failed.

**Second run, 2027-01-01, from the repaired tooling (#652) in a new folder: passed.** It took 23 minutes, and every check of the table above was met. The watcher ended `rehearsal-stop` at its limit, the block against Carballo 1.8 was valid, and `decide.py` took all three verdicts over.

## 5. After the batch: the default

### What a default candidate still needs

| Step | Form | Approval |
|---|---|---|
| Strength without vector support | the match below | separate |
| Strength against Classical on the release build | SPRT, 0 against 10 Elo, at most 2,000 games (stage 3 of the plan of 2026-12-23). Passes at H1 only | separate |
| Longer control, four threads | 100 games at 60+0.6 against Classical (same plan). Passes without a crash, stall, illegal move or loss on time of Vex, and when the 95 percent interval does not lie below 0. Its standard error is about 28 Elo, so it finds only a large loss | separate |
| Memory | accepted after stage 2 | reserved |
| Release qualification and packaging | as for v0.10.0 | separate |

### A match without vector support is warranted

The README starts Vex with plain `java -jar`. There the network runs at about 0.31 of Classical's speed. No game was ever played that way, and a speed ratio does not say who wins. **Until this match is played, the batch can name a default candidate and cannot make a default.**

Proposed once the candidate is known: the candidate against Classical, both with plain `java -jar`, SPRT 0 against 10 Elo, 5+0.05, one thread, Hash 16, at most 4,000 games (2.7 hours). `tools/sprt.ps1` always adds the module, so it needs one switch first. Its rules for broken runs are those of section 4.6.

| Outcome | Next step |
|---|---|
| H1 | one default for every start. No rule that depends on the JVM |
| H0, cap or time limit | the network is not the default of a plain `java -jar`. It can be the default only in a download that brings the module along (below). Without such a download Classical stays the default |
| The same, and the candidate was `h512_s8_a` | Empyrean I is half as wide and may lose less speed. If it passed every default gate, the owner may ask for the same match once with it. Otherwise nothing more is played |
| The candidate missed a limit of section 4.4 without the module | the match is not played. As for H0 |

If `h512_s8_a` is the candidate and ships in the plain jar as the optional network, its users without the module get it at its slowest. Stage 2 measures that speed beside Empyrean I's, and the README has to state it. Short controls are the hardest case for a slow evaluator, so a win there is safe to rely on. A loss would not settle longer controls.

### Release qualification of v0.11.0

**On hold since 2027-01-02.** The owner changed the objective of the release on that day: v0.11.0 has to play measurably stronger than v0.10.0 with Empyrean I, and the new default comes on top of that. No such improvement exists yet, so there is no build to qualify. Nothing of this section is started or authorized.

The section was written for a release that only changes the default. It stays as the list of what that change adds to the procedure of v0.10.0 (`docs/releases/v0.10.0-readiness-2.md`, sections 3 to 9, and `docs/releases/v0.10.0-checklist.md`), whose rules and limits stay in force. The change of the default leaves the search, both evaluators and the network as they are in v0.10.0. New are the default, the build of the jar, the release workflow and the messages.

**Matches.** The completed matches stay valid evidence for the default and are not repeated because the default changed (decided by the owner on 2027-01-02). That covers the three matches against Classical, the external campaign and matches A, B and C of v0.10.0. The condition is that every class outside `UciApplication`, `BenchRunner`, `BundledNetwork` and `EvalParams` is equal to the v0.10.0 jar byte for byte, that the network is equal, and that both evaluators visit the same nodes on the 31 bench positions at depth 13. An improvement in the search, an evaluator or the network breaks that condition on purpose. Its release then plays the games of the release rule against v0.10.0 with Empyrean I, under a registration of its own. The fresh suite of stage 1 is used up either way.

**What is checked again on the new jar**

| Check | Why | Time in the last run |
|---|---|---|
| Identity: two clean builds with equal hashes, the comparison of classes above, the network inside | the build changed | 15 min |
| CI of the frozen commit | rule | under 1 min to read, 30 min to run |
| Both starts on native Windows and Linux with `tools/check_uci_jar.sh`, and the jar without its network | new default and new build | 5 min |
| Tactical screen, 1,070 positions, both evaluators, and the searches at 10,000,000 nodes | rule. Must equal v0.10.0 search by search | 15 min |
| Played endgames, both evaluators | rule | 80 min |
| Four threads, both evaluators | rule | 8 min |
| Memory, growth and start-up in all four configurations, against the fixed anchors of v0.9.0, limits of section 4.4 | the exception and the acceptance for v0.10.0 hold for that jar only | 45 min |
| Root tables | rule | 3 min |
| Clock without an increment, 24 games for each evaluator. The games of Empyrean I set no evaluator option and are played once in a plain start and once with the module | rule, and the first games in which the jar chooses its evaluator itself | 8 min |
| Time to depth 13 against v0.10.0, both evaluators, and with Empyrean I in a plain start | reported, binds nothing | 12 min |
| A GUI: a new engine entry, and an entry that was saved with v0.10.0 and points to the new jar | saved options were never tested | 20 min, by hand |
| The jar of the release workflow against the qualified one, entry by entry | rule, and the workflow changed | after the tag |

About 4 hours without matches, with the GUI check by hand. Writing the registration and its scripts comes before that.

**The scripts need one repair first.** They select Classical by sending no evaluator option, which is Empyrean I on the new jar: `step1.py` of 2026-12-18 (tactics), the four-thread part of `checks.sh`, `memory_variants.py` and `syzygy_check.py`, and `native.py` of stage 2. The new copies name `EvalType=Classical`, and every Classical run is checked for the absence of the line "NNUE network loaded". The frozen originals are not touched.

**Memory needs a new acceptance.** With equal classes, figures like those of stage 2 are expected: Classical 12.4 MiB above its anchor with four threads, Empyrean I 17.1 to 20.3 above it in three configurations, and up to 72.9 MiB above Classical. All of that lies above the allowance and inside the ceilings. The owner decides on the new report. A missed ceiling ends the candidate.

**What stays with the owner:** the start of the qualification, the acceptance of the memory, the GUI check by hand, the promotion to master, the tag, the run of the release workflow and the publication. The workflow is started without `-f network=...` now, because that input is gone.

### Can a user get full speed without JVM flags?

Checked on 2027-01-01 with Java 21 and the released jar:

| Way | User does | Finding |
|---|---|---|
| `Add-Modules` in the jar manifest | nothing | does not work. Java ignores it |
| `JDK_JAVA_OPTIONS`, argument file | sets a variable or edits a command | works, and is still configuration |
| Script beside the jar | selects the script in the GUI | not tested in a GUI. Some accept only an `.exe` |
| Bundled Java runtime made by `jlink` with the option stored inside | unpacks, starts | **works on Windows and Linux.** The released jar starts without a flag, with the module and Empyrean I. 38 MB on Windows, 46 MB on Linux. The user needs no Java |
| The engine restarts itself with the module | nothing | not tested. Engine change, and a second process between GUI and engine |

The bundled runtime is the candidate to assess first, as the main download beside the plain jar. A native launcher (`jpackage`) and the licence texts of the runtime are open. Nothing here is authorized.

## 6. Research after the batch

Neither direction starts during the batch. **Their order stays open** until its evidence is in.

| Direction | For | Against | First test |
|---|---|---|---|
| **History pruning of late quiet moves** | History orders moves and influences no pruning or reduction today. Shallow pruning is the one group that met the rule for a source of the search gap | It added only 0.3 to 2.5 percent of information on the moves the present rule leaves. #519 shows a refutation hidden by negative history | one changed term, about 2.8 h of match time on average |
| **Network inputs and capacity** | Doubling the width gave the largest offline gain of the direction study (6.9 percent) and an accepted match. King-dependent inputs and more data were never tried | Width 1,024 took 1.36 times as long as 256 on an equal tree | offline: two seeds of one input layout and its control, about 1.2 GPU hours |

What would order them: a clear gain of `h512_s8_a` in stages 3 and 4 speaks for capacity. A network that wins offline and not in games speaks for the search. A poor result without vector support speaks against more width.

**Deprioritized:** exact endgame labels and in-search tables (#621). In 42,081 games, play with five men or fewer changed the result in 0.97 percent, which is 3 to 4 Elo if all of it went one way. A census with six to nine men that shows a large loss would reopen the labels. A match with tables on one side that shows a gain would reopen the tables.

**Closed without new evidence:** node-type and iterative reductions, ProbCut and multicut (they lost known mates), pruning margins for the network, #493, table replacement. `archive/lmr-history-aware` can return after an accepted history pruning.

## 7. Limits

- The fresh suite has the source of the earlier suites. It is a new sample of the same kind of position, and no test on another kind.
- The limits of section 4.2 were chosen with the old results known.
- An adjudicated move rests on a finite search of Stockfish. A few of them can be wrong in either direction, and the reading with proved moves alone shows how much depends on them.
- The comparison with Classical uses 100 games against one opponent. It is enough for a large difference only, which is what is expected.
- Every game of the batch uses the vector module, one thread and at most 10+0.1. A network that gains only at longer controls would be dropped, and nothing here would show it.
- The external interval assumes the December spread for the two Stockfish opponents, which were never played.
- Accepted search changes were tested with Empyrean I and Classical. Stage 3 measures the network together with a search that was tuned around another one.
- Peak working set depends on the Java version and the memory of the machine. The anchors are measured in the same session for that reason.
- Six concurrent games share the processor, so absolute speed in a match is below that of a single game.

## 8. Decisions for the owner

**Decided on 2027-01-01, before any result**

- Tactical margins of 1.5 percent (aggregate) and 1.0 percent (short mates), and at most three severe misses that the comparator does not share. This is a threshold of tactical quality and excuses no demonstrated correctness defect.
- Ceilings of 320 MiB with one thread and 368 MiB with four. Fixed anchors of v0.9.0, with the owner's acceptance above 5 percent or 10 MiB, whichever is more, and before any competitive result.
- Moves per second are a diagnostic and no gate.
- All earlier qualification verdicts and exceptions stay as they are.
- If `h512_s8_a` is stronger and only Empyrean I qualifies as a default candidate, Empyrean I is preferred as the single bundled network, on the condition that it completes the remaining checks for a default.
- This registration and its tooling are committed, pushed and put up as a pull request.

**Open, each by itself**

1. The merge of the registration. Done on 2027-01-01 (#651).
2. The rehearsal of section 4.10. Done on 2027-01-01: the first run failed, its repairs were merged (#652), and the second run passed.
3. The start of each stage. Stage 1 needs the registration on GitHub and no rehearsal. Stages 2 to 4 follow the rehearsal.
4. After stage 2: accept or refuse the measured memory where it is above an anchor, and the additional memory of each network as the default. For Empyrean I about 15 MiB above its anchor are expected.
5. After the batch: the default, the match without vector support, the other steps of section 5, and the download with a bundled runtime. Done up to the default itself, which was selected on 2027-01-02. The release qualification of section 5 is on hold, and the bundled runtime is not authorized.

**Decided on 2027-01-02**

- Empyrean I is the default evaluator on `develop`, and it stays the qualified incumbent.
- v0.11.0 has to show more playing strength than v0.10.0 with Empyrean I. The new default alone is no release.
- Completed matches are kept and not repeated because of the new default.
- A release measures the performance of Empyrean I and of Classical. Each has its own baseline.
- Registered research and qualification matches name the evaluator of both sides, and the launcher verifies it. Other uses of the launchers keep working.
- The memory of `h512_s8_a` is investigated. The failed assessment of section 4 stays closed: its figures, its limits and the decision to skip stage 3 stand as they are. A new attempt needs a new registration.

## 9. Sources

- Release: `docs/engineering/investigations/2026-12-31-release-0100-second-qualification-results/README.md`
- `h512_s8_a`: `2026-12-23-h512-s8a-production-qualification.md`, `2026-12-22-h512-output-heads.md`, `2026-12-31-retained-table-and-rook-ending.md` in `docs/engineering/investigations/`
- Policies: `2026-12-20-empyrean-1-adoption-policies.md`, section 3 of `docs/superpowers/plans/2026-12-23-h512-s8a-production-qualification.md`, `docs/engineering/strength-testing-policy.md`, `docs/NNUE_PRD.md`
- External: `2026-12-15-external-assessment-data/README.md`, `2026-12-20-empyrean-1-external-matches.md`, `tools/external-engines.json`
- Search and endings: `docs/engineering/search-development.md`, `2026-12-28-where-the-search-effort-goes.md`, `2026-12-29-endgame-error-census.md`, `2026-12-20-empyrean-direction-study.md`, the tag `archive/search-efficiency-gap-20261229`

## 10. Execution record

- **Approved:** the direction and the four stages, with amendments, and then the rules of section 4 with five corrections, 2027-01-01
- **Prepared on 2027-01-01, without a search of the fresh suite, a search of `h512_s8_a` or a game:**
  - the suite, the openings, the scripts of all four stages and their known-answer checks in DATA
  - profiles for the three evaluators and an option for the order of openings in `tools/external_match.py`, with tests. Full tool suite: 1,117 passed, 47 skipped
  - a rehearsal: the run folder was built and verified, all 30 argument sets were written (each engine only answered its handshake), the compared sides were shown to differ in the evaluator alone, and every start was refused as intended
  - stage 1, the loop of stage 4 and the rehearsal of section 4.10 ran from start to end with stand-ins for every program that searches or plays, including an interruption, a tablebase outage, an unresolved mate report, void and held runs, and a match that the watcher has to stop
  - the screening driver searched six positions of the old suite, with Empyrean I's file in the place of `h512_s8_a`
  - the new definition of "solved" was applied to the saved rows of v0.10.0
- **Rehearsal, 2027-01-01:** the first run failed on two faults of the tooling, and the second run passed. Section 4.10 has both
- **Stage 1, 2027-01-01:** both networks pass the screening. The last step of the part with the registered suite crashed on a position that decides nothing, and the repaired script judged a copy of its rows. The part was closed formally with the repaired script in a run folder of its commit, without a new rule or limit
- **Stage 2, 2027-01-01:** the first session was void because of the host, and the second one is valid. `h512_s8_a` misses the ceiling with four threads (516 MiB in one round, limit 368). Empyrean I keeps every limit
- **Stage 4, 2027-01-01:** 1,100 games without `h512_s8_a`, all eight blocks valid, no repetition. Empyrean I scores 0.57 per game more than Classical on the 50 shared openings against chess22k (0.47 to 0.67), so the external criterion is met. The results folder has every score
- **Matches of section 5, 2027-01-01 to 2027-01-02:** Empyrean I against Classical without the vector module (H1 after 196 games), with it (H1 after 128 games), and 100 games at 60+0.6 with four threads (92.0 percent, no fault). The first start of the last one was void before an engine ran, and its one repetition counts. The outcome is the row H1 of section 5: one default for every start
- **The default, 2027-01-02:** the owner selected Empyrean I for every start, subject to the qualification of the release build. The implementation is #659. The release it was planned for is on hold (section 5)
- **Independent review, 2027-01-01:** two fresh, read-only reviewers (Opus 5.6 and Gemini, both at high effort) got the rules, the evidence and the tooling without this plan. The Gemini line took part in earlier work on Empyrean, so its independence is limited. Both found the statistics and the equality of the sides right. What they found wrong, and what was done:

| Finding | By | Done |
|---|---|---|
| Broken runs without a next step, a disturbed host recorded as HELD, `decide.py` blind to HELD and a second VOID | both | section 4.6, causes, and a test for each case |
| A match stopped at its time limit skipped the check of who played | Gemini | the check comes first |
| A tablebase outage would have failed `h512_s8_a`. Three parts of stage 1 could not be restarted | Opus | no verdict on an outage, every part restarts |
| The default ends in tests without outcomes, far from a plain `java -jar` | both | outcome table in section 5, limits without the module |
| The budget of the prover weighed more than the evaluators | Opus | second referee |
| The severe rule ignored Classical's own misses | Opus | only misses that are not shared |
| The suite had lost its sparse endings | both | drawn again |
| Memory could be accepted after the score was known. Nothing watched four threads and native memory | Opus, Gemini | acceptance before the games, both measured |
| Replaced limits and known results not stated | both | table in section 4.2 |
| Stage 4 reads like a confirmation | Gemini | called a guard, with its rates |

- **Kept in spite of the review:** the external comparison has no gate for a single opponent, because 150 openings against one opponent leave about 6 points per 100 games open in either direction. Who played is checked in the first 800 games of stage 3 and 100 of each block, because the options are fixed when the engines start
- **Corrections with the approval, 2027-01-01:**

| Correction | Done |
|---|---|
| Exact proofs, adjudications by Stockfish and unresolved moves are kept apart | one settlement for every move, and the verdict with proved moves alone beside the one that decides |
| An unresolved mate report let `h512_s8_a` go on as the optional network | correctness has three results and is one gate for both questions. Unresolved blocks every game |
| An unknown cause, an early end, a changed file or a failed identity check became VOID | HELD until there is evidence or the owner decides |
| Anchors covered two of four configurations, and an acceptance was said to move them | all four measured and compared, fixed anchors, an acceptance names its report |
| | found on the way: a mate line that stops early on the old suite was no finding at all. The prover now has to confirm those reports too |

- **Focused review of these changes, 2027-01-01:** one fresh, read-only reviewer (Sonnet 5.6, high effort) read the scripts, the assertions and the transitions. The first verdict was "not ready", with nine findings. All nine were confirmed in the code and repaired. The same reviewer then checked the repairs twice. The last verdict was "not ready" for one line, with no reason to hold the commit once that line is in. It is in, and the state from that report was run again and keeps the fault

| Finding | Done |
|---|---|
| The endgame tool calls a crash, an illegal move and a tablebase outage all "unresolved", so the first two would have been replayed | sorted by their messages. An illegal move on record ends the assessment of `h512_s8_a`, also in a run that was cut off |
| A good second native session erased a fault of the first | a written fault stays, and the owner's `void` cannot take it back |
| External blocks could start before their stage | `run_match.sh` asks `decide.py` for every registered name |
| The reading of stage 1 and two gates of the default had no tests | made-up records for each. Of 31 deliberate changes to the rules the checks catch 30, and the last one cannot be reached |
| An interrupted part of stage 1 could be restarted over a crash | only with a written cause |
| A run killed with the machine could not be judged at all | HELD until its cause is written |
| The rehearsal did not show that verdicts reach `decide.py` | it does now, and section 4.10 names what it leaves out |
| Checks could be repeated until they passed | one verdict, made only after the tools it needs have answered |
| A refusal by the owner was ignored when nothing was asked | every refusal counts |

- **Left as it is:** if `h512_s8_a` cannot even start in the part `fresh`, no evaluator gets a verdict there and the batch waits for the owner. The same file has already run a full screening
- **Next action:** the open decisions of section 8
