# Offline check, rules written before any score was computed (2026-12-17)

Question: is the largest remaining evaluation error structural (a missing feature), parametric (existing terms, other weights) or created by selective search? And can an offline error against reference labels be trusted to say so?

Data: the 41,045 positions with Stockfish 19 depth-16 labels of the TEMPO audit (labels.tsv). Nothing is relabelled. Target: t = 1 / (1 + 10^(-cp/400)), white point of view, mate = 3200 cp. Positions in check are dropped. Groups for resampling and folds are games.

## Step 1. Is the instrument valid? (controls with known game results)

Error = MSE of the sigmoid fit, K refitted per variant. Delta = variant minus its own reference, game-clustered 95 percent interval.

| Control | Elo in games | Expected sign of delta |
|---|---|---|
| blocked passer (#475) against its base | +16.2 (+6.9 to +25.5) | negative |
| queen king-zone weight 4 (#472) | -5.0 (-16.5 to +6.4) | not clearly negative |
| queen pawn threat (#470) | -7.1 (-18.8 to +4.5) | not clearly negative |
| drawish scaling (#469) | -3.9 +/- 6.4, H0 | not clearly negative |
| pre-CLOP king weights (Stage 0) | -12.5 (-24.0 to -1.1) | positive |
| rook behind passer predicate (#386) | -24.4 +/- 8.5 | positive |

The instrument is called usable only if the two sign-certain losers (Stage 0, #386) are not scored as improvements and #475 is scored as an improvement with an interval below zero. If a known loser is scored as a clear improvement, offline error on these labels may not rank candidates, and step 3 is reported as description only.

## Step 2. Does selective search create the error?

Fixed sample, fixed depth, same positions: full search, and the search with its selective rules switched off. If the error against the labels is about the same at equal depth, pruning is not what separates Vex from the reference on these positions.

## Step 3. Structure or parameters? (families fixed now, no family added afterwards)

Base model: K times the Vex score. Nested models, 5 folds by game, ridge fixed at one value for all families:
- R: refit of existing terms (material by type, mobility by type, king terms, passers, files, pawns), each by phase
- K: king danger (safe checks by type, queen and multi-attacker zone pressure, undefended ring squares, pawn storm)
- T: threats (pawn, minor and rook attacks on higher pieces, safe pawn pushes that attack)
- P: passers (free path, king distances to the stop square, supported or connected)
- M: piece quality (very low mobility, supported outpost, pawns on the bishop's colour)
- S: pawn structure (backward, isolated on a half-open file, phalanx by rank)

Each is measured on the static score and on a Vex search score. Only what survives the search counts, because the rest is tactics that the search already resolves. A family is a candidate only if its held-out gain beyond R has an interval above zero on the search score as well.

Limits known in advance: positions come from self-play of builds before 0.7.0, one reference engine, and an offline error is not Elo.

## Step 4. Does it show in real games of v0.8.1? (added after steps 1 and 3 static, before steps 2, 3 on search scores and this step were computed)

The 200 external games (chess22k 1.14 and Carballo 1.8, 10+0.1) give Vex's own search score before each of its moves at game depth. If a feature family is knowledge that neither the evaluation nor the search has, its correction at move i should predict how Vex's own score moves over the next 4 Vex moves.
- Family corrections use the weights fitted on the labelled positions with the Vex search score as the base. Nothing is fitted on the external games except one coefficient per family.
- Regression in win-probability space: later score on current score, side-independent constant per opponent, and one column per family (Vex point of view). Positions in check, without a recorded score or beyond 800 cp are dropped. Intervals resample games.
- A family is supported if its coefficient is above zero with a pooled interval above zero, and positive against both opponents.

## Step 5. Controls again, after a depth-8 search (added after steps 2 to 4, before this was computed)

#472 and #469 gained on the static score and nothing in games. Repeat step 1 with every variant searched at depth 8 on all positions: base 51a56af, #475, #472, and Stage 0 on the #475 build. Prediction if the measure after a search is the better screen: #475 improves with an interval below zero, Stage 0 worsens, and #472 is no longer a clear improvement. If #472 still shows a clear improvement, the measure after a search has the same false positive and can only veto a candidate.

Not preregistered, description only: the split of R into its parts and the split of K into its parts.

Result of step 5 before the next two checks: #475 -153e-6 (-268 to -45), #472 -30e-6 (-119 to +62), Stage 0 +77e-6 (-49 to +201). The prediction held for #475 and #472. Stage 0 is not separated.

## Step 6. Two more negative controls after a search (added before it was computed)

#469 (H0 in games, a clear gain on the static score) and #386 (-24 Elo) against their own bases at depth 8. If either shows a clear improvement (interval below zero), the measure after a search may veto a candidate but not rank candidates.

## Step 7. Step 4 with an outcome that Vex does not report (added before it was computed)

PGN scores of Vex up to v0.8.1 can come from discarded iterations, so step 4 is repeated with the opponent's score after the Vex move 4 moves later as the outcome. Same predictors, same filter, same rule. A family that is supported in step 4 and not here is reported as not confirmed.

Result of step 7 before the next check: K +0.59 (+0.33 to +0.85), chess22k +0.56, Carballo +0.59. All families have pooled intervals above zero. S changes sign between opponents.

## Step 8. Choice between the two narrow candidates (added before it was computed; last comparison)

Both were picked from the description-only splits, so the labelled positions cannot choose between them fairly. One model with only the king-pressure trio (middlegame) and king centralisation (both phases) is fitted on the labelled positions at depth 8. On the external games the outcome of step 7 is regressed on both corrections together. A candidate is kept if its pooled interval is above zero and it is positive against both opponents. If both are kept, the one with the larger standardised effect (coefficient times the spread of its correction) is recommended. If neither is kept, no implementation is recommended.

## Step 9. Gates of the implemented candidate (added after approval and before any candidate build existed)

The three counts and the weights 12, 5 and 3 were chosen after looking at the 41,045 positions, so an improvement there is partly built in. The deciding set is therefore one that no king-safety work has used.

Samples, fixed from labels only by `pick9.py` (no Vex score is read):

| File | Rows | SHA-256 |
|---|---:|---|
| `independent.tsv` | 60,000 | `af0c675c55a74a9838a8c8d0ff0165089206f6ee71588d74f749e85b30e7136a` |
| `mates.tsv` | 3,000 | `4074329bbd5ad3e2c071f120818693a206aeaf51db64b9c3260e978dc22efd81` |
| `screening.tsv` (the 41,045 positions) | 41,045 | `100614a4ceeccbacb1981def2c628bae65fcb541f42d2011062e82759a7d3b88` |

Source of the first two: the Lichess evaluation database as already stored for the network trainer (`stage1-lichess-ladder-1p3m/stage1.csv`, 1,300,000 rows, SHA-256 `52ce9117376f0d4724e02c7b3e4b9701b0569b01ba28a8bac8b94c1afb27fd81`). Its labels are the deepest Stockfish evaluation Lichess holds for each position, relative to the side to move. Positions that also occur in the 41,045, exactly or mirrored, are removed. One position is kept per pawn structure, chosen by a salted hash, because a single structure holds 108,224 rows.

**Mate discovery (part of gate 1).** 3,000 positions where the side to move mates in 2 to 6. Both builds search each one from an empty table at depth 10. A mate counts as found when the score is a mate score for the right side.
- A changed tree finds some mates earlier and others later, so single differences in both directions are treated as search order.
- Degradation is a net loss. The gate fails if more mates are found only by develop than only by the candidate with a one-sided exact sign test below 0.05, or if the net loss is above 1 percent of the positions (30).
- Longer and shorter mates found by both builds are reported, not judged. Develop itself returns different mate lengths from a warm table.

**Offline error (gate 2).** Metric as in the earlier steps: depth 8 from an empty table, score to expected score with scale 400, scale K refitted per build on the same grid, mean squared difference from the label. Rows with a mate label or beyond 1,000 cp are left out of the independent set, and so are positions in check. Develop is `bdc77be7` (later develop commits up to `bb984213` changed no engine code).
- Passes only if, on the independent set, the 95 percent interval of the change lies wholly below zero and the error falls by at least 0.5 percent of develop's error. The accepted blocked-passer change (#475) lowered the error by about 1.0 percent on the 41,045 positions, and half of that is taken as the smallest change worth a match. It is a relevance bar, not a conversion to Elo.
- Interval: 2,000 bootstrap samples, seed 22. The source has no game ids. Neighbouring rows are sometimes from one game, so the resampled unit is a block of 100 source rows (12,890 blocks). Games spread over several blocks would make the interval slightly too narrow.
- The 41,045 positions are then searched as well. This is exploratory screening and can only reject: their interval must also lie wholly below zero, as in the plan first approved.
- Limits known in advance: Lichess labels mix Stockfish versions and depths, the measure was never checked against game results on this set, and a pass is not evidence of strength.

**Definition check, before either gate result is read.** The three counts of the implemented evaluator must equal `K.multi`, `K.ringHits` and `K.weakRing` of `FeatureDump.java` on all 41,045 positions. Otherwise the evidence does not describe the code.

One run each. No weight, count, sample, depth or threshold is changed afterwards.

Result of step 9: the definition check passed (0 of 41,045 positions differ). Gate 1 failed on six existing assertions. The mate comparison was aborted by hand, because one position at depth 10 did not end within two hours, and is inconclusive. No limit had been set beforehand and no result was read. The offline error gate was not run. Details are in the report.
