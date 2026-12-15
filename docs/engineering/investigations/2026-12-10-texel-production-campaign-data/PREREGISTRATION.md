# Preregistration of the Stage 1 to Stage 3 rules (#481)

Written after Stage 0 (parity, K, coverage) and before any tuning arm was run. The rules below were fixed from the campaign plan draft of 2026-12-10 and the owner decisions recorded on #481, and are not changed by any later number.

## Fixed inputs

- Baseline: develop `79edf3b`, core parameter source blob `eb9f20ed`, tuner parameter source blob `720132b0`, baseline jar SHA-256 `eb693075e76c28b17ce9a5b28aba55e49d02948dfd33409d85781873660acce6`.
- Corpus `classical-2026-12-08`, read only, hashes verified against `docs/engineering/investigations/2026-12-08-corpus-identity-rebuild-data/audit-report.json` before use.
- K calibrated once on `validation.epd` at the production parameters (Stage 0, `--freeze-params`), supplied to every run as `--k` with `--freeze-k`, and used unchanged for optimization, checkpoint selection and the primary stratified tables.
- Selection carve: 10 percent of the training games, seed 411 (`selection_sha256` of Stage 0 equals the recorded `5d9f40d6...`).
- Optimizer: Adam, 400 iterations, `--min-iterations 400`, checkpoints 5, 10, 25, 50, 100, 200, 400, `--skip-smoke` (the smoke gate plays games, and no game is played in this campaign).
- Existing bounds, group masks and `--freeze-param` only. No regularization term, no learning-rate change.

## Arms (Stage 1), each started from production, all other parameters held at production

| Arm | Flags selecting the free parameters | Free parameters |
|---|---|---|
| A1 pawn structure core | `--param-group pawn-structure --freeze-param 780,781,782,783,784,785,786,787,788,789,790,791` | ISOLATED, DOUBLED, CONNECTED, BACKWARD (MG and EG), 8 |
| A2 mobility | `--param-group mobility` | MG and EG of knight, bishop, rook, queen, 8 |
| A3 bishop pair and rook file terms | `--param-group scalars --freeze-param 812,821,822,827,828` | BISHOP_PAIR, ROOK_ON_7TH, ROOK_OPEN_FILE, ROOK_SEMI_OPEN (MG and EG), 8 |
| A4 shield and file penalties | `--param-group king-safety --freeze-param 800,801,802,803,829,830,831` | SHIELD_RANK2, SHIELD_RANK3, OPEN_FILE, HALF_OPEN_FILE, 4 |

Fixed in every arm: material, piece-square tables, TEMPO, king attack weights, knight outpost, rook behind passer, passed pawns, hanging piece penalty, king safety scale, piece attacked by pawn.

## Arm pass rule

An arm passes when the checkpoint it selected (lowest production evaluator MSE on the selection carve) satisfies both of the following, computed by `tools/stratified_error_report.py` against the production parameters at the frozen K:

1. The paired game-clustered 95 percent interval (2,000 resamples, seed 22) of the all-positions MSE difference (candidate minus production) lies wholly below zero.
2. The natural-stratum interval does not lie wholly above zero.

A failing arm is dropped from the joint run and reported.

## Joint candidate (Stage 2)

One run with the union of the passing arms as the only free parameters, same flags, same grid, same carve and same frozen K. The checkpoint with the lowest production evaluator MSE on the selection carve is the candidate. It is frozen at that point: its parameter file hash is recorded before `test.epd` is read, and no second selection follows from any later number.

## Held-out reads

1. `test.epd` is read once, for the frozen candidate and production, after the hash is recorded. Reported with the stratified table. Stage gate (not a selection): point estimate of the all-positions difference below zero and no stratum whose interval lies wholly above zero. A failing gate is recorded as a null result and no other candidate is taken from the test split.
2. `singular-296` (`confirmation.epd`) is read once, for the frozen candidate and production, as supporting evidence only. It selects and changes nothing.

## Expected outcome, written before any arm ran

A small decrease of production MSE on the selection carve, of the order of 1e-4 or less, from the restricted groups. A null result at a later strength test is a likely outcome.
