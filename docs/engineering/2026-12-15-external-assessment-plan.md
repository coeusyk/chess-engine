# External competitive assessment of v0.8.1: qualification plan (#414)

Written 2026-12-15. No formal calibration game has been played or authorized. It updates the ladder proposed in `docs/engineering/investigations/2026-12-06-phase-23-external-engines.md` and stays inside #414. It allocates no phase.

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

## Offline report (#414)

The launcher pins the published jar from `fbae1780acc37cccb623664b17d49f3275d31392`. Use the WSL monitor with `--min-free-mib 8192 --process-top 10` around the native Windows launcher. Check host records, arguments, seed history, opponent registration and games per hour separately.

After the light pass, keep the PGN beside its `.postprocess` directory. Run once for step 1, then repeat with a second `--stage PGN LOG PROVENANCE` for the combined selection.

```sh
python3 tools/external_assessment.py --vex engine-uci-0.8.1.jar --stage match.pgn match.log provenance.json
```

The JSON report checks archive identity, completion, terminations and distinct colour pairs. An opponent flag stays in the primary pair. Only the sensitivity score drops flagged games and counts broken pairs. The 95% interval uses the sample variance of pair means and a normal approximation. Zero variance gives no interval. Unbounded Elo endpoints are null. A replay error blocks selection and leaves the competitive result intact. A nonzero exit requires review.

## From losses to priorities

1. In each loss find the first three consecutive opponent moves at +150 cp or more from that engine’s perspective. Missing scores and mate scores (including values of magnitude 10,000 cp or more) interrupt the run. Take the Vex decision immediately before the first move of that run. Above −50 cp is **unseen**, otherwise **seen**. Keep losses without usable evidence as **unresolved**. Check earlier deterioration too. The threshold can lag the mistake.
2. Select at most 30 unseen decisions across the two stages. Alternate opponents in engine-id order, taking games in PGN order and skipping openings already selected. Keep the EPD root and preceding moves. Report counts by opponent, including unresolved and unselected losses.
3. Only with separate compute approval, compare Stockfish 19’s best and restricted played move at depth 24 from the same root. Screen for at least 50 cp lost on its own scale. A large disagreement between engines can occur even when both choose the same move.
4. Replay v0.8.1 at the recorded depth and six plies deeper. Count only completed iterations. If the original preference reproduces and deeper Vex finds a move within 50 cp of the reference best, call it **depth-sensitive**. A persistently inferior move is a **persistent disagreement**. Capped, unstable or non-reproducing probes stay unresolved.

Any Vex crash, flag or illegal move takes priority. Otherwise use two thirds of the selected sample, including unresolved probes in the denominator, only to prioritize investigation. Report the sample size and check consistency across opponents. A forcing refutation suggests tactical work. Persistent errors in quiet structures warrant controlled evaluation probes. Check clock allocation and nodes to depth separately before attributing errors to time management or search cost. These selected losses cannot establish prevalence or decide SMP or NNUE.

## Stop rules

- Step 2 starts only after step 1 is written to the Phase 23 log and the owner approves the opponent and the window.
- An invalid step is reported and not repeated without a new approval.
- After step 2 the assessment ends with a report. A longer control or a larger match is a new proposal.

Preparation and the revised diagnostic method are approved. The first window, each subsequent stage and any diagnostic searches still need owner approval.
