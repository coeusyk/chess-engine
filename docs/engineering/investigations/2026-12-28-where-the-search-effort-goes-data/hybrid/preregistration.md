# Preregistration: what the saved records can falsify about a hybrid

Written 2026-12-27, before the computations below. Paths are relative to the main checkout `chess-engine`.

## Scope

Re-analysis of saved records only. No engine, no network, no download, no lab run. The owner decided on 2026-12-26 that no further experiment for #581 starts and nothing is installed for it (record: `docs/engineering/investigations/2026-12-26-aimed-verification-of-disagreements.md`). The positions are development data used several times, so every result is exploratory and no result supports a strength statement.

## Data

- `docs/engineering/investigations/2026-12-25-external-research-review-data/disagreement/roots.tsv`: 962 positions. Vex 0.9.0 with Empyrean I at 256,000 (B256) and 1,000,000 visits (B1M), the Leela 15x192 search at 100 and 400 evaluations (N100, N400), root-price hybrids (D100, D400). Grades by Stockfish 19 (sf19) and Stockfish 12 (sf12).
- `docs/engineering/investigations/2026-12-26-aimed-verification-of-disagreements-data/records/`: Vex develop `722c336a` at 256,000 (base) and 512,000 visits (alone), a MultiPV 2 search at 256,000 (mpv), grades by Stockfish 19 and Stockfish 11.

Win probability per move is 1 / (1 + 10^(-cp / 400)), a mate is 3200 cp. All differences are paired by position, divided by 962. Intervals are the mean plus or minus 1.96 standard errors (normal approximation, chosen to keep local processor time under one second, tails are heavy).

## A. Is Vex a special second opinion, or would any second opinion leave the same room?

- room(P, Q): one grader picks Q over P when it rates Q higher by more than 0.02, the other grader scores the gain over P. Both directions.
- Pairs: (N400, B1M), (N400, B256), (N400, N100), (B1M, B256).
- Hypothesis: alpha-beta carries information that the network lacks, so room(N400, B1M) is clearly above room(N400, N100), a shorter run of the same network search.
- Rival: room is a property of two decent choosers that sometimes differ. It grows with the number of disagreements and not with the difference in method.
- Falsifier: the paired difference room(N400, B1M) minus room(N400, N100) is not above zero in both directions, per position. The gain per disagreement is reported too, because a shorter run of the same search disagrees less often.

## B. The same step spent on the stronger single engine

- Compare N100 to N400 (four times the evaluations), B256 to B1M (about four times the visits) and room(N400, B1M).
- Rule: if N100 to N400 is at least as large as room(N400, B1M), then one fourfold step of the network is worth at least a perfect choice between the network and Vex under this metric. Extrapolation beyond 400 evaluations is not measured and is not claimed.

## C. Does a disagreement with the network locate where more computation pays?

- Value of computation per position: value of the deeper move minus value of the base move. Deeper is B1M (roots.tsv grades) and, separately, the 512,000-visit search (aimed study grades).
- Base move: B256, which the aimed study reproduced in 962 of 962 positions.
- Triggers, each selecting the same number k of positions: (net) base move differs from N400, so k is the number of those; (net100) the same against N100, with its own count; (gap) the k positions with the smallest score gap between Vex's two best moves; (random) k/962 of the total.
- Hypothesis: the network trigger collects more of the value than the gap trigger, which needs no network.
- Rival: disputed positions are only sharper, so they hold more value and more loss, and a free trigger finds them as well.
- Falsifier: net minus gap is not above zero under both graders, for both deeper searches. If net minus random is not above zero either, the trigger does not locate value at all on these data.

## D. Descriptive, no falsifier

D100 and D400 against B256, against B1M and against N400.

## Budget

One script, under one second of processor time, run once. A defect may be fixed and the run repeated, with the reason appended here.

## Appended 2026-12-27 after the first run, post hoc

Reason: the first run showed that the net trigger collects more value than all positions together, which needs rivals that were not named above. These readings change no verdict rule of A to D and are labelled post hoc in the report.

- self: a trigger without the network. Vex's MultiPV 2 search at the same budget names another first move than the base search. Compared with a random selection of the same size and with the net trigger.
- Where the selected value comes from: the deeper search moves to the network's move, moves to a third move, or keeps the base move.
- The same network output used inside the search (D100, a root price) against the same output used as a trigger for more visits (net100), paired by position.
- Stockfish 11 (no network) on the B1M pairs, where the aimed study graded both moves.

Appended after the first post hoc run, because the self trigger selects fewer positions than the net trigger: the two are also compared at equal counts (the net trigger thinned at random to the self count). Also added, descriptive: N400 against D100 and D100 against N100, the nearest readings of the equal-budget test that the saved moves allow.
