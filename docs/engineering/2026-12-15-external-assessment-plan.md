# External competitive assessment of v0.8.1: qualification plan (#414)

Written 2026-12-15. This is a plan. No external game has been played, and this document authorizes none. It updates the ladder proposed in `docs/engineering/investigations/2026-12-06-phase-23-external-engines.md` and stays inside #414. It allocates no phase.

## Question

Where does the published v0.8.1 stand against engines it was not derived from, and do its losses point clearly enough at one area of the engine to order the next work?

## What the existing 200-game proposal can and cannot show

The proposal is 100 games each against chess22k 1.14 and Carballo 1.8 at 10+0.1, one thread, Hash 64, no books, tablebases or adjudication. The intervals below treat games as independent and assume draw ratios of 16 to 30 percent, which have not been measured against these engines.

| True score | 100 games, 95 percent interval | As Elo difference |
|---|---|---|
| 50 percent | 42 to 58 percent | -57 to +57 |
| 65 percent | 57 to 73 percent | +49 to +172 |
| 80 percent | 73 to 87 percent | +175 to +327 |

| It can show | It cannot show |
|---|---|
| Whether the setup runs cleanly under load: time losses, illegal moves, disconnects | A rating for Vex. CCRL conditions differ in time, books, tablebases and pool |
| Whether each opponent is far above, far below or within reach | A difference below about 115 Elo between two such matches with reasonable certainty |
| The real game rate, which every later size depends on | Whether v0.8.1 is better than v0.8.0 against these engines. The self-play estimate of about +47 Elo, which overstates the gain, is already below that resolution |
| A first set of Vex losses against unrelated engines, with both engines' evaluations in the PGN | Why Vex loses. A score has no cause attached |
| | Anything about more than one thread, or about long time controls |

So the score alone does not order the development work. The losses may, and only if one pattern dominates.

## One change to the proposal

The two opponents were fixed in advance, about 375 CCRL points apart. If Vex scores near 50 percent against chess22k, it should score around 90 percent against Carballo, and those 100 games would say very little. The second opponent should depend on the first result, at the same total of 200 games.

| Step 1 score against chess22k 1.14 (CCRL 3115) | Step 2 opponent | Why |
|---|---|---|
| below 35 percent | Carballo 1.8 (1.7 is rated 2739) | brackets Vex from below |
| 35 to 65 percent | Stockfish 4 (3155) | a second engine at a similar level shows whether the result is specific to one opponent |
| above 65 percent | Stockfish 8 (3358) | brackets Vex from above |

CCRL orders the opponents and is used for nothing else. Two limits go with the report: Carballo 1.8 has no rating of its own, and the Stockfish 4 and 8 binaries are local builds whose bench signatures match their tags. Bagatur stays out, because its extra files are not pinned and its tablebase setting has not been confirmed through Cute Chess.

## Protocol

| Item | Value |
|---|---|
| Vex | the published `engine-uci-0.8.1.jar`, SHA-256 `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843` |
| Launcher | `tools/external_match.py` inside `tools/run_with_monitor.py`, native Windows |
| Games | 100 per step (50 colour-reversed pairs), fixed count |
| Conditions | 10+0.1, `Threads=1`, Hash 64, concurrency 6, no adjudication, `noob_3moves.epd`, a fresh seed per step, checked as unused when registered |
| Preflight | mean CPU at most 15 percent, at least 8,192 MiB available, no other Cute Chess process |
| Validity | `COMPLETE_CAP`, 50 complete pairs, no illegal move or disconnect by either side. Time losses are registered before the run: none by Vex. A time loss by the opponent is kept, reported, and the score is given with and without those games |
| Statistic | score, pair-based 95 percent interval, and games per hour. No SPRT |
| Extra record | the largest processes by working set, sampled during the match, to look into the memory decline seen in earlier runs |

Estimated host time is about 20 minutes per 100 games. That extrapolates from 2.3 s per game at 5+0.05 with adjudication. Step 1 replaces it with a measurement.

**Before step 1.** `tools/external-engines.json` still pins v0.7.0 as the Vex jar. Moving it to v0.8.1 is a small change to that file, to two texts in the launcher and to one test. It is not made here.

## From losses to priorities

The rule is fixed before any game, so the reading does not follow the result. It uses the evaluations that both engines write into the PGN.

1. In each Vex loss, find the first move from which the opponent's evaluation stays at 1.5 pawns or more in its favour for three moves. Record Vex's own evaluation at that move and the game phase.
2. Call the loss **unseen** if Vex's evaluation was above -0.5 there, and **seen** otherwise.
3. Take at most 30 unseen losses, one position each, shortly before that move. Re-search them with v0.8.1 at the game's depth and at 6 plies more, with the pinned Stockfish 19 as reference. This is the method of the 34-position replay. It plays no games and needs its own approval of compute.
4. A position is **search-limited** if the deeper search moves to a choice the reference accepts, and **evaluation-limited** if the deeper search keeps both the choice and the score.

| Pattern | What it would support |
|---|---|
| Any Vex illegal move, crash or time loss | Reliability first, before anything else |
| At least two thirds of the sample evaluation-limited, mostly in one phase or structure | Classical evaluation terms for that phase or structure |
| At least two thirds search-limited | Search or speed work. More threads would help only multi-threaded play |
| Most losses seen by Vex in time | Neither. The positions were already worse, so look at the opening and early middlegame separately |
| No class reaches two thirds | No priority follows. Say so |

The two-thirds line is a proposal. With 30 positions, a share of 67 percent has an interval of about 50 to 84 percent, so a smaller majority would not separate the classes. The engines' evaluation scales also differ, so the 1.5 pawn mark does not mean the same for each opponent. The sample is taken from losses, so it says nothing about positions Vex handles well.

## Stop rules

- Step 2 starts only after step 1 is written to the Phase 23 log and the owner approves the opponent and the window.
- An invalid step is reported and not repeated without a new approval.
- After step 2 the assessment ends with a report. A longer control or a larger match is a new proposal.

## Decisions needed

1. The choice of the second opponent by result, in place of fixed Carballo.
2. The re-pin of the Vex jar to v0.8.1.
3. The loss classification and its two-thirds line.
4. The window for step 1.
