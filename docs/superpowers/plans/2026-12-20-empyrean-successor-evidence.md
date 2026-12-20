# Empyrean I: internal evidence inventory for the successor initiative

Prepared 2026-12-20 from the repository at develop commit a2955e28 (read-only; nothing was run, built, trained or downloaded). All paths are relative to the repository root. `INV` below means `docs/engineering/investigations`. Items marked [UNVERIFIED] were not confirmed against a primary record. The GitHub issues read were #405, #524, #533, #534, #535, #537 and #541 (bodies and comments scanned only for the "124 curated" collection, see section 4.7).

Conventions: "first-own-network-data" means `INV/2026-12-17-first-own-network-data/`. A "men" count includes both kings.

---

## 1. Empyrean I training corpus, configuration, labels and sampling

Primary sources: `docs/architecture/research/nnue/empyrean-1.md`, `docs/superpowers/plans/2026-12-17-first-own-network.md`, `INV/2026-12-17-first-own-network.md`, and the code and records under first-own-network-data (`fetch.py`, `prepare-data.sh`, `vexnet/src/lib.rs`, `vexnet/src/bin/prep.rs`, `vexnet/src/bin/train.rs`, `run.py`, `calibrate.py`, `qualify.sh`, `data/full-audit.txt`, `run/*`, `candidate/*`).

### 1.1 Identity

| Item | Value | Source |
|---|---|---|
| File | `empyrean-1.nnue`, 394,828 bytes, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, stored name `vex-own-1` | `docs/architecture/research/nnue/empyrean-1.md`, Identity |
| Trained | 2026-12-17, one run, seed 20261217, last checkpoint (40 of 40) taken with no selection | plan, "The recipe" |
| Reproducibility | Not bit-repeatable (GPU, same seed and file give different weights). A retrain needs its own gates | `empyrean-1.md`, "Training another network this way" |

### 1.2 Dataset and revision

- Hugging Face dataset `Lichess/chess-position-evaluations`, revision `8c5285259fdbf3218bf2582de9775dd1378f520b`, data uploaded 2026-10-07, licence CC0 1.0 per the dataset card. 20 parquet files, 44,069,249,584 bytes, 1,003,347,246 rows, 416,442,401 distinct positions (one row per variation). Every file checked against its LFS SHA-256 by `first-own-network-data/fetch.py`. Sources: plan "Data rules"; `data/full-audit.txt` lines `rows` and `positions`.
- What the positions are: Stockfish evaluations "produced by, and for, the Lichess analysis board, running various flavours of Stockfish within user browsers" (dataset card quoted in `empyrean-1.md`, "Attribution and licences"). So they are positions users put on the analysis board (game positions and set-up positions alike), not engine self-play and not Vex's own games. The evaluation depth and node count vary per row.
- A server export of 2026-12-02 (22,553,228,074 bytes) was the first plan. It was replaced by this copy; 99.7 percent of the first 2,471,058 positions agreed on score, best move and depth (`data/mirror-comparison.txt`, `mirror_check.py`).

### 1.3 Label selection (before any filter)

`vexnet/src/bin/prep.rs`, header comment and `scan()`:
- One label per position: the row group with the highest `depth`, ties broken by the larger `knodes`; the label is the first variation listed (the best line). Chosen over the whole export, rows of one position are joined across file boundaries, and `finish` proves no position has a second run of rows (`data/full-audit.txt`: "positions crossing a file boundary 0", "positions with more than one run of rows 0").
- Where several variations share the chosen depth and knodes, the program checks that the first one is the best: 150,788,745 multi-variation evaluations, 150,722,499 with the first best (99.96 percent) (`data/full-audit.txt`).
- Score is made mover-relative (`record()` builds a bullet `ChessBoard` from White-relative centipawns and the side to move; the constant result field is 0.5).

### 1.4 Filters (exact order in `prep.rs` `emit()`)

| Step | Rule | Positions dropped (`data/full-audit.txt`) |
|---|---|---|
| 1 | FEN does not parse, or not exactly one king per side, or a pawn on rank 1 or 8, or material not reachable (pawns plus promotions needed greater than 8 for a side), or the side not to move is in check | 211,880 ("invalid position") |
| 2 | Label is a mate (`mate` column set) | 51,466,824 |
| 3 | No cp score | 0 shown |
| 4 | abs(cp) greater than 10,000 | 306,230 |
| 5 | Side to move is in check | 25,097,699 |
| 6 | Best move missing or illegal | 1 |
| 6 | Best move is a capture (en passant included) | 81,778,973 |
| 6 | Best move is a promotion | 685,631 |
| 7 | Position, its colour-flipped twin or a file mirror is in the 41,045-position yardstick (canonical key; castling and en passant ignored) | 266 |
| Result | Kept before deduplication | 256,894,897 |

Not filtered: depth (no minimum; 5.7 percent below 20, 53.5 percent 20 to 24, 40.8 percent 25 or more), piece count, ply, material imbalance, repetition, game result, source game. No sampling weight by phase or ending. Notes:
- Mates are removed, not converted to a large cp value. The network therefore never saw a mate-labelled target, and no position whose deepest label was a mate is in the training file.
- Positions whose best move is a capture, a promotion, or that are in check are removed. By construction this removes most forcing tactical positions and every position with a forced capture sequence as the best line, which includes many endgame and mating positions. The effect on endgame or mate coverage was not measured (see 1.9).

### 1.5 Deduplication, split, shuffle

- Duplicate network inputs (exact mover-relative key, so a colour-flipped twin is a duplicate) are removed, keeping the deepest label (sort key: exact key, depth descending, knodes descending, score, occupancy; so ties go to the lower score). 1,958,559 removed, of which 70,369 differed by more than 100 cp from the kept label (mean difference 70.0 cp). Source: `data/full-audit.txt`; plan "Data result".
- Holdout: all positions whose canonical key (equal for a position, its colour flip and its file mirror) falls below a threshold that takes slightly more than 1,000,000 positions; the first 1,000,000 by a hash order are written to `holdout.bf`, 142,779 are "held back and unused". So no relative of a training position is in the holdout. `prep check` proves zero overlap among training, holdout and yardstick and zero repeated inputs.
- Training positions: 253,793,559. Holdout: 1,000,000. Final files: 254,793,559. `train.bf` SHA-256 `05458d8a1db8725358e76bea82c110f6fbe6075f3d747ca1e67fb43bab8fbba3`, `holdout.bf` `10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a` (`data/SHA256SUMS`).
- Shuffle: 256 buckets by the high byte of the canonical key, each bucket shuffled with ChaCha8 seeded 20261217 plus the bucket number, and written in bucket order. Training then reads the file sequentially (`DirectSequentialDataLoader`). The bucket index is a hash of the position, so this is a random partition read in blocks; no further global shuffle.
- Output does not depend on thread count or input file order (checked: one thread, reversed input order, byte-identical) per plan "Independent review".

### 1.6 Label to target transformation and loss

`vexnet/src/bin/train.rs`:
- Inputs: bullet `Chess768` (768 = 2 colours x 6 piece types x 64 squares; no king buckets, no mirroring), dual perspective.
- Target: sigmoid(score_cp / 400), mover-relative (`eval_scale` 400). Game results off: `wdl::ConstantWDL { value: 0.0 }`; the result field is a constant 0.5 and has zero weight (pilot check: runs with all results draw or win differ by 0.0023 RMS, equal to run-to-run noise; plan "Pilot evidence").
- Loss: `output.sigmoid().squared_error(target)`, i.e. mean squared error on win-probability-like values (not log loss, no Huber).
- Cp is not clipped; scores beyond 10,000 cp are dropped. Score distribution of the 256.9M kept positions (`data/full-audit.txt`, bins by abs(cp)): below 50 cp 42.0 percent, 50 to 99 15.1, 100 to 199 12.3, 200 to 399 13.3, 400 to 799 13.7, 800 to 1599 2.1, 1600 to 3199 0.2, 3200 and above 1.4.

### 1.7 Optimiser and schedule

- Trainer: bullet at commit `d8a6bee2654fa47c2ac826a5562d72287d703016` (MIT), AdamW (decay 0.01, betas 0.9 and 0.999, weights clipped to 1.98), batch size 16,384, 6,104 batches per superbatch, 40 superbatches = 244,160 batches = 4,000,317,440 presentations = 15.76 passes over the 253,793,559 training positions.
- Learning rate: `StepLR { start 0.001, gamma 0.1, step 18 }`, which is 0.001 for superbatches 1 to 18, 0.0001 for 19 to 36, 0.00001 for 37 to 40.
- Seed 20261217. Candidate = last checkpoint. Nothing was tuned; the plan says learning rate, width, filters and target "are starting points that worked once and were not tuned".
- Holdout loss by checkpoint (computed after the run, bullet at this commit cannot validate): 0.008314 (sb 1), 0.007942 (2), 0.007483 (10), 0.007413 (18), 0.007268 (19), 0.007235 (30), 0.007216 (37), 0.007215 (40); constant prediction 0.025189; mean training loss of the last superbatch 0.007173 (`INV/2026-12-17-first-own-network.md`, "Training and validation"; `run/holdout-by-checkpoint.txt`, `run/loss.csv`).

### 1.8 Architecture, quantisation, scale

- (768 to 256) x 2 to 1, clipped ReLU, no output buckets, no hidden layer beyond the 512-wide concatenation (`train.rs`: `l1.forward(l0.forward(stm).crelu().concat(l0.forward(ntm).crelu()))`). 197,377 int16 values (768x256 + 256 + 512 + 1, from `parity.py` layout) plus a VNUE container header (VNUE version 1).
- Quantisation: QA 255 (feature layer), QB 64 (output layer), output bias at QA x QB. Integer weights cost 5.8 cp on average against float (`INV/2026-12-17-first-own-network.md`).
- Training eval scale 400; the shipped integer output scale is 444, fitted once by `calibrate.py` on 200,000 holdout positions with K fixed to Classical's (Classical K 0.736 on that set; Classical error 31,684, network error 17,614 in millionths). Frozen at 2026-12-17T21:02:35Z before any score on the yardstick (`candidate/calibration.txt`, `candidate/frozen.json`). Engine output = raw sum x 444 / (255 x 64) (`NnueEvaluator.networkScore`).
- Gates: offline error on the 41,045-position yardstick 19,050 without search and 10,501 after 10,000 nodes against Classical's 32,279 and 18,495 (differences -13,229 and -7,994, both intervals below zero); match 400 games at 5+0.05, 326 wins, 34 draws, 40 losses, +312 Elo (+270 to +362) on the unchanged v0.8.1 jar.

### 1.9 GPU, time and cost

RTX 4060 (8 GB), driver 621.47, CUDA 13.0 runtime libraries from NVIDIA archives, Rust 1.95.0, Ryzen 7 7700X, WSL2 Ubuntu 24.04 (`run/environment.json`). Full run just under 8 minutes (471 s by the trainer's timer, 460 s by the launcher), about 8 million positions per second (`INV/2026-12-17-first-own-network.md`, "Cost"). Data preparation about 4 minutes with 12 GB of memory (`empyrean-1.md`). Pilot and tests about 3 GPU minutes. Download 44.07 GB plus 957 MB of CUDA archives; about 60 GB of disk. No cloud compute. The approval allowed up to 12 GPU hours; about 1 percent was used.

### 1.10 Is there an endgame or mate representation statistic?

Partly. `first-own-network-data/data/full-audit.txt` holds histograms computed over the 256,894,897 positions kept before deduplication (after all filters, before dedup and before the train/holdout split). They are not recomputed for the final training file. Derived shares (computed here from the audit counts):

| Men on board (4-wide bins, `board.occ.count_ones()/4*4`) | Positions | Share |
|---|---|---|
| 2 to 3 | 97,972 | 0.04 percent |
| 4 to 7 | 13,323,751 | 5.19 percent |
| 8 to 11 | 21,469,171 | 8.36 percent |
| 12 to 15 | 27,376,623 | 10.66 percent |
| 16 to 19 | 33,484,474 | 13.03 percent |
| 20 to 23 | 42,388,300 | 16.50 percent |
| 24 to 27 | 53,039,891 | 20.65 percent |
| 28 to 31 | 50,751,347 | 19.76 percent |
| 32 | 14,963,368 | 5.82 percent |

- So 2 to 7 men (the tablebase range) is 13,421,723 positions, 5.22 percent; 2 to 11 men is 13.58 percent (the plan's "2 to 11 men 13.6 percent" row, "Data result").
- Material imbalance, mover-relative in pawns (1, 3, 3, 5, 9), capped at 9 (`imbalance` rows): level 51.4 percent, 1 pawn 27.9 percent, 2 pawns 9.9 percent; 4 or more 5.96 percent; 6 or more 2.18 percent; 9 or more 0.49 percent (computed from the audit). This is the only available measure of how many "very lopsided" positions the network saw. The short-mates report leaves open whether poor scores on lopsided mating lines come from this coverage ("not tested", `INV/2026-12-18-empyrean-1-short-mates-and-pruning.md`, "Open questions").
- Orientation check: where a side is at least 2 pawns up and the score is at least 100 cp, they agree in 88.3 percent (white to move) and 88.6 percent (black to move).

NOT available anywhere in the repository (confirmed by reading the audit, the two Rust programs and the plan): counts by ending type (KPK, KQK, KRK, KBNK, rook endings and so on), the number of positions per material class, any mate-distance statistic, the number of KPK or bare-king positions after dedup, any count of the dropped positions by piece count, and statistics of the final `train.bf` and `holdout.bf` by piece count. The 51.5M dropped mates and 81.8M dropped capture-best-move positions have no breakdown by pieces. A piece-count or material-class histogram of the final training file could be produced by `prep dump`/`prep check`-style code but has not been. [UNVERIFIED that no such table exists in the external, uncommitted work folder.]

---

## 2. Qualification records for endgames and tactics

The 2026-12-18 qualification (`INV/2026-12-18-empyrean-1-qualification.md`) ran on develop at `bfc08c9b` (jar SHA-256 `42a1291a...`), network loaded with `EvalFile` and `StrictNnue=true`, searches on one thread, Hash 64, a fresh `ucinewgame` per position. The jar at that commit had no KPK or bare-king handover for the network.

### 2.1 Gates, position sets and results (develop, 2026-12-18)

| Gate | Position set | Rule | Result |
|---|---|---|---|
| Tactics, missed mates | 1,070 positions: `engine-core/src/test/resources/regression/wac.epd` (20 data lines), `engine-core/src/test/resources/tactical/mate_2_3_50.epd` (50), first 1,000 rows of `mates.tsv` (external file, SHA-256 `4074329b...1efd81`, 1,050 positions with a known mate); `go nodes 1000000`, 20 s guard | Net gap above 2 percent of known mates and one-sided sign test p below 0.05 is a regression | Classical 730, network 708 (both 662, only Classical 68, only network 46); gap 2.10 percent, p 0.0244. FAIL |
| Tactics, re-search | each mate only Classical found re-searched at `go nodes 10000000 movetime 120000`; a mate in 3 or less still missed fails the gate | | network found 59 of 68; 9 missed, four of them mates in 3 or less: `mates-438-row551320`, `mates-443-row56660`, `mates-60-row1144629`, `mates-704-row374842`. FAIL |
| Tactics, failures at any count | same 1,070 positions | no crash, illegal move, wrong PV, static score in mate range | pass |
| Simple mates | 25 random legal positions each of KQK, KRK, KBBK, KBNK, seed 20261218 (positions file SHA-256 `5208aa4c3163ee6a761b2532b5cae8de3536a81a9641e156f03d0711a36e9d8b`); attacker at 200,000 nodes vs Classical defender | KQ and KR mate within 50 moves in every position; bishops no worse than Classical by more than one | rules run: Classical 25, 25, 25, 17; network 24, 25, 13, 0. FAIL |
| Endgame assessment | the 20 positions of `tools/endgame-positions.csv`; Vex 2,000,000 nodes, Stockfish 19 opponent at 200,000 nodes, Lichess tablebase for outcomes | no verified win or draw lost on move 1; wins and draws no worse than Classical by more than one each | first move 18 of 18 both; wins kept 5 of 9 vs Classical 8 of 9. FAIL (all four lost wins went to cursed wins after 63 to 85 plies) |
| Four threads | 50 parity positions, 5 s each | no error | pass |
| Drawn games of the +312 match | 16 of the 34 draws with a peak of +3.00 or more; tablebase on 261 queried positions | classification only | 1 failed conversion (game 49), 1 theoretical draw scored as won (game 155, KNvKPP), 14 not decidable |
| KPK compatibility (branch with shared KPK) | all 331,352 KPK positions, 15 `KpkSearchTest` cases over UCI | won above 0, promotion case above 900 | FAIL for both KPK variants (-36 for one won position; 826 vs threshold above 900) |

Data: `INV/2026-12-18-empyrean-1-qualification-data/` (`step1.py`, `step1-results.zip` with `tactics-develop.jsonl` carrying FEN, id, result for every position, `misses.tsv`, `endgame-results.zip`, `draws.py`, `draws-classification.json`, `draws-tablebase-cache.zip`, `KpkScale.java`).

### 2.2 Follow-up records and their conclusions

- `INV/2026-12-18-empyrean-1-kpk-conflict.md` and `INV/2026-12-18-empyrean-1-mop-up-reuse.md`: the network's own score has no gradient towards the edge in bare-king endings (Spearman rho of score against defender-king centre distance: KQK -0.317, KRK -0.059, KBBK -0.273, KBNK -0.046; Classical +0.57 to +0.71) and prefers the wrong corner in KBNK. In KPK the network scores 1,742 of 222,564 won positions at or below 0 (lowest -436) and calls most drawn pawn endings good for the pawn side (93,752 of 108,788 above 0). Conclusion of the mop-up record: "Reusing the term unchanged is therefore not a fix ... Classical's whole evaluation does lead the attacker in these endings."
- `INV/2026-12-18-empyrean-1-short-mates-and-pruning.md` (plan section 3 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`): the four missed mates in 3 or less "have two causes. Neither is the one the qualification report suspected." Quoted: "The mate is pruned at shallow depth." (razoring with margins 300 and 600, plus late move pruning, on lines the network scores 300 to 945 cp below alpha, 45 of 49 traced nodes at 300 or more, where Classical stays within 235), and "The iteration that finds the mate cannot finish" (the mate-window guard switches pruning off, probes cost 0.2 to 1.3 million nodes, budget runs out, an unfinished iteration's mate is never adopted). `mates-60` is "different": reverse futility at node depths 2 and 3 and null move from depth 4 on cut the defender's reply node in a zugzwang. It also corrects two earlier readings: the 25 quiescence nodes per main node is frontier branching, not a quiescence explosion (S2 refuted); the "1.3 times" scale factor does not hold for static scores (median ratio 1.00 to Classical, slope 0.86 on 2,861 positions) but the absolute disagreement between evaluators grows with the advantage (SD 266 cp at 100 to 300, 535 at 1,000 to 2,000). Open: "why the network scores these mating lines low", "Whether this comes from the training data's coverage of very lopsided positions is not tested."
- `INV/2026-12-19-empyrean-1-razoring-ablation.md`: with razoring off (`-Dvex.off=razoring`), network finds 773 of 1,050 registered mates (Classical 730, gap -4.10 percent, p 1.0) and, on a disjoint 500-row set, 375 vs Classical 343; 14 mates lost against 79 gained on the registered set. Decision rule met. "With razoring off two such mates remain (mates-438 and src-3), against four before, and src-3 is a new miss at that node count." It traces why `go nodes 10000000` stops early: `SearchNodeBudget` counts every alphaBeta and quiescence entry while reported nodes count only the alphaBeta nodes that pass early returns (about 15 to 1 in src-3). On mates-438: "The network's miss there is a real search cost on a position far outside its training data, not a budget artefact."
- `INV/2026-12-19-empyrean-1-reliability-fixes.md` (issues #533, #534, #535): candidate A (packaging plus the Classical-owned endings) and candidate C (A plus razoring off wherever the network scores the node). On C: tactics 771 vs Classical 730 (gap -3.90 percent, p 1.0); mates in 3 or less still missed after re-search: mates-438, mates-60, src-3 (FAIL); simple mates 25, 25, 25, 17 equal to Classical (pass, and on a fresh seed 20261219: 25, 25, 25, 14 equal to Classical); KPK 15 of 15 (pass); endgame assessment wins 8 of 9, draws 8 of 9 (pass); peak memory +110.2 MiB vs a 32 MB limit (FAIL). Quote: "On candidate C, reverse futility pruning is necessary for each of the three remaining short misses: with it switched off, each mate is found at Classical's depth or below. Null move pruning is necessary for mates-60 as well." Diagnostic switch table: mates-60 found with null move off (depth 5, 772 nodes) or RFP off (depth 5, 811); mates-438 found only with RFP off (depth 4); src-3 found with null move off (depth 8) or RFP off (depth 3). Also: mates-60 is "sensitive to the slice E handover" (tree changes from depth 14 on).
- `INV/2026-12-19-empyrean-1-rfp-trace.md`: with a preregistered rule, `mates-438` has three causal RFP cuts (all labelled calibration: network static score -1108 to -1363 against Classical's -2827 to -3834), `mates-60` and `src-3` have none because the rule's comparison search stops at the mate (a defect of the rule, recorded and not changed). Descriptive: in src-3 the cut node's network static score is -32 to -64 against Classical -347 (a 2.8 to 3.2 pawn difference). Quote: "That these three cases reflect a general property of the network's score scale is a hypothesis. The traces do not show it."
- `INV/2026-12-19-empyrean-1-rfp-interventions.md`: interventions (switching RFP off at chosen nodes only) show the target set is causal for all three of mates-60, mates-438, src-3 while random controls find nothing. B3, over about 1,500 sampled cuts each: Classical 0 false cuts, network 7 (0.46 percent, one-sided Fisher p 0.0080, all with clearance below 63 cp). B4: in mates-60 "Zugzwang is therefore not shown to be specific to the network in this revision"; the reverse futility part is the low-clearance mechanism (network clearance +55, +30, +23 in iteration 4 against Classical -7, -32, -39). For mates-438 the causal cuts "clear the margin by 604 to 869 centipawns, far outside the mechanism measured in B3" (tactical-policy record: "because the network scores this material at about half of Classical's value").
- `INV/2026-12-19-empyrean-1-rfp-shallow.md` and the 63 cp correction in the interventions record: both margin corrections rejected by preregistered rules (they lose short mates under a fixed 1,000,000-node budget, e.g. `mates-1506`, `new-61`, `new-631`, `new-986`, `new-1154`). "Margin experiments against these failures stop here."
- `INV/2026-12-19-empyrean-1-tactical-policy.md` and `INV/2026-12-20-empyrean-1-adoption-policies.md`: `mates-438` is `k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1` (eight white bishops plus three pawns; unreachable in a game); the owner accepted the three categories (correctness, practical performance, stress tests) on 2026-12-20 but not the replacement thresholds; registered gate stays failed on V8's search; `mates-60` and `src-3` are accepted as "known practical tactical weaknesses" for the optional evaluator only. 2c severity check: after the network's chosen move in mates-60 Stockfish 19 scores 0.00 (forced mate gone), src-3 and src-35 are budget misses (mate in 5 and in 15 still on).
- `INV/2026-12-20-empyrean-1-adoption-recommendation.md`: decision B (optional evaluator, Classical default), #541 merged as `ea4ea189`; default blocked by mates-60 class (#533), memory, distribution, no multi-thread or long-TC strength evidence.

### 2.3 Causal attribution for mates-60 and src-3 (answer to "evaluation, pruning or both")

- Proximate cause, established by intervention: pruning. For each of mates-60, mates-438 and src-3 on candidate C, switching reverse futility off (globally via `vex.off=rfp`, or at the specific nodes) finds the mate at Classical's depth or below; random controls do not. For mates-60, switching null move off at the node is also enough (`INV/2026-12-19-empyrean-1-reliability-fixes.md`, "The three short mates still missed on candidate C"; rfp-interventions B1 and B4).
- Why the pruning fires for the network and not for Classical: the evaluation supplies the numbers. mates-60: network static score for the defender +256 vs Classical +194/+195 at the same node; reverse futility fires at depth 3 only with the network's higher value (clearance +55 to +23 vs -7 to -39). src-3: the defender's node scores -64 for the network vs -347 for Classical, clearance +22 to +53 vs -230 to -261. Both evaluations are wrong in sign in the mates-60 zugzwang and null move cuts it in Classical's search too. So the repo's reading is a joint one: a pruning rule is the mechanism, a few tens (mates-60) or hundreds (src-3, mates-438) of centipawns of evaluation difference at specific nodes tip it.
- What the repo does NOT establish: that the cause is a defect in what the network learned (or in its training data). The documents explicitly list "why the network scores these mating lines low" and "whether this comes from the training data's coverage of very lopsided positions" as untested. B2 finds no general compression of scores (median ratio 1.00 to 0.95 from 500 cp up), but the five positions with Classical's absolute score of 4,000 or more are scored at 0.09 to 0.72 of Classical's value.
- src-3 also carries a budget-accounting component: the network without razoring misses it at the registered 10,000,000-node re-search because the node budget is spent in quiescence long before reported nodes reach the limit; by time, the network without razoring finds the mate in 2 at depth 8 (`INV/2026-12-19-empyrean-1-reliability-fixes.md`, "Causes established"). Candidate A finds src-3 and C does not "because of how far each search gets within the budget" (`INV/2026-12-19-empyrean-1-rfp-trace.md`).
- mates-438 is a position outside the training distribution by construction (eight white bishops); it is the only reachability failure among the 1,070 registered positions.

---

## 3. Classical handover on the network path (KPK and bare king)

### 3.1 Code

- `engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/NnueEvaluator.java`:
  - `evaluate(Board)` (line 230): `return classicalOwns(board) ? classical.evaluate(board) : networkScore(board);` One evaluator per position, no blend. Accumulators are still updated, simply not read.
  - `public static boolean classicalOwns(Board)` (line 243): if any pawn is on the board, true only when exactly one pawn exists and exactly 3 pieces are on the board (king and pawn against king, either colour with the pawn); if no pawns, true when either side's occupancy equals its king (a bare king). Javadoc: the set is closed under every move (a capture or promotion from it stays in it), so a search that starts inside these endings is Classical's search.
  - `networkScore(Board)` (line 252) is the network's raw output, read by the oracle, the debug explanation, golden tests and `parity.py`.
- `engine-core/src/main/java/coeusyk/game/chess/core/eval/Kpk.java`: `Kpk.adjust(...)` returns 0 for a drawn KPK and adds `WIN_BONUS = 400` (bounded: won above 0, below every queen ending) for a win; table `kpk.bin` of 24,576 bytes built from Syzygy and an independent solver (`INV/2026-12-15-kpk-bitbase.md`). Classical calls it from `Evaluator.java` (lines 280 and 379).
- `engine-core/src/main/java/coeusyk/game/chess/core/eval/MopUp.java`: Classical's mop-up. Active when phase is 8 or less, endgame material lead at least 400, and the side ahead has a non-pawn piece. Adds 10 cp per step of the losing king's Manhattan distance from the centre (0 centre to 6 corner) plus 4 cp per step closer than 14; it is added to Classical's endgame score before phase interpolation (`Evaluator.java` lines 263 and 368 to 369). Not bishop-colour aware.
- `engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java`: line 545 `razoringForEvaluator = !(evaluator instanceof NnueEvaluator)` and line 1543 `(razoringForEvaluator || NnueEvaluator.classicalOwns(board))`: on the network path razoring is off except at nodes Classical owns. This is candidate C's search, which develop now carries (`ea4ea189`).
- Test: `engine-core/src/test/java/coeusyk/game/chess/core/eval/nnue/NnueEndgameKnowledgeTest.java` (Classical's score for KPK, KQK, KRK, KBNK, KBBK, KRQK, KQK with a bare opponent, KNNK, KBBK same colour and bare kings; the network's own score elsewhere).

### 3.2 What is scored by Classical instead of the network

1. King and pawn against king (3 men, exactly one pawn): Classical evaluation plus the exact table (draw 0, win plus 400 or minus 400 from White's view).
2. Any pawnless position where one side has only its king: KQK, KRK, KBBK, KBNK, KBK, KNK, KNNK, same-coloured bishops, two queens, KQ against K plus more pieces, bare kings and so on, with Classical's full evaluation including mop-up.
3. Not covered: KPK plus any extra piece or pawn (KPPK, KPK with a minor piece on either side), KQ against KR, KR against KB, KR against KN, all pawnless endings where both sides have more than a king, and every pawn ending with 2 or more pawns. These stay with the network.

Known limits stated in the records (`INV/2026-12-19-empyrean-1-reliability-fixes.md`, "Independent review" and "What this does not show"): Classical scores same-coloured bishops against a bare king (a dead draw) as a win, and `Board.isInsufficientMaterial` misses that case, so the network path inherits it (+938 instead of the network's +311, both wrong); pawnless endings that cannot be won (two knights) are scored by mop-up as if won, on both paths. A capture that enters a covered ending changes which evaluator scores the node; 455 static-score inversions over 7,226 sampled captures, against 2,186 with the network's own scores (13 material classes, seed 20261219).

### 3.3 Records

- Design and result: `INV/2026-12-19-empyrean-1-reliability-fixes.md`, "What was changed" (slice E: `73356778`, closed by `40da8fd2`), plus the gates table (simple mates 25, 25, 25, 17; KPK 15 of 15; endgame assessment 7 of 9 wins on A, 8 of 9 on C).
- Reasons: `INV/2026-12-18-empyrean-1-kpk-conflict.md`, `INV/2026-12-18-empyrean-1-mop-up-reuse.md`.
- Original (rejected) variants: `INV/2026-12-18-empyrean-1-qualification.md`, "KPK with Empyrean I: two variants", with `kpk-candidate-win-bonus.diff` and `kpk-candidate-draws-only.diff` in `INV/2026-12-18-empyrean-1-qualification-data/`.
- Classical's KPK: `INV/2026-12-15-kpk-bitbase.md`, `INV/2026-12-15-retained-state-endgames.md` (the study that motivated it: wrong first moves 8 to 0 in 300 positions, 12 to 17 to 0 in the 200 new lines).
- Open limit for the successor: the handover hides the network's own endgame competence for these endings from every gate that uses the production path, so a successor claim about endgame understanding must say whether `networkScore` or `evaluate` was measured (`networkScore` is what `parity.py` and the oracle read).

---

## 4. Position collections and prior use (contamination ledger)

### 4.1 The registered tactical suite (qualification, 2026-12-18)

| Collection | Where | Content | Used for |
|---|---|---|---|
| WAC subset | `engine-core/src/test/resources/regression/wac.epd` | 20 data lines (the plan says 47, a line count including comments) | qualification step 1; used also by `SearchRegressionTest` since earlier phases |
| Mate-in-2/3 suite | `engine-core/src/test/resources/tactical/mate_2_3_50.epd` | 50 unique FENs; ids `src-N-ChestUCI_23102018.epd-LN` and `mirror-N-of-...`; sourced from vondele/matetrack (`ChestUCI_23102018.epd`, `mates2000.epd`) plus horizontal mirrors; the tactical-policy record classes the 50 as 32 src and 5 mirror positions with ordinary material, 12 with a static score beyond 20 pawns and 1 with promoted material; `src-3` is `3N3K/B2bRB2/1Qp4p/1R1pppp1/1P2k3/r3pNP1/2P1P3/b2r3q w`; also copied as `bench/nnue-corpus/tactical.epd` | qualification, razoring ablation, RFP interventions, tactical policy, adoption policies; also NNUE corpus benchmark |
| `mates.tsv` | NOT in the repository. Written by `pick9.py` (external, not committed) from `stage1-lichess-ladder-1p3m/stage1.csv`, 1,300,000 rows of the Lichess evaluation database (`database.lichess.org/lichess_db_eval.jsonl.zst`), SHA-256 of the generated file `4074329b...1efd81`; 3,000 rows; selection: one mate in 2 to 6 per pawn structure, lowest salted hash. Ids are `mates-<row>-row<stage1 row>` | rows 0 to 999 | qualification (registered), razoring ablation, reliability fixes, RFP trace and interventions |

FEN copies in the repository: registered rows 0 to 999 are inside `INV/2026-12-18-empyrean-1-qualification-data/step1-results.zip` (`tactics-develop.jsonl`, field `fen`); rows 1,001 to 1,500 (1-indexed; the ablation record calls them rows 1,000 to 1,499) are `INV/2026-12-19-empyrean-1-rfp-interventions-data/b2/mates-1001-1500.fens` (500 FENs); rows 1,501 to 3,000 are inside `INV/2026-12-19-empyrean-1-rfp-interventions-data/validation/records.zip` (`rows-heldout.jsonl`); the 1,499 new positions are `INV/2026-12-19-empyrean-1-rfp-shallow-data/mates-new-clean.tsv`; the four missed mates are in `INV/2026-12-18-empyrean-1-short-mates-and-pruning-data/positions.tsv`.

### 4.2 Row-spending ledger for the mate sets (a spent set cannot validate a later correction)

| Rows | Use | Status |
|---|---|---|
| mates.tsv 0 to 999 | registered tactical gate; basis of every diagnosis (mates-438, mates-443, mates-60, mates-704, src-3) | spent, in-sample for every Empyrean I search investigation |
| mates.tsv 1,000 to 1,499 (0-indexed) | disjoint arm of the razoring ablation (all three arms); B2 static scale check; B3 sampling positions | spent |
| mates.tsv 1,500 to 2,999 (0-indexed; plan says 1,501 to 3,000) | validation of the 63 cp RFP correction (rejected) | spent ("never used for any decision until then", used once) |
| New entries 3,001 to 4,500 of `pick9.py`'s ordering (`mates-new-clean.tsv`, 1,499 positions, entry 4,489 dropped because it was among the 2,000 parity positions) | S2 shallow RFP correction (rejected); then reused as the "further set" in the adoption-policy effect | spent. The adoption record states 2d (independent validation) "is not established" because this set was used |
| Ordering entries 4,501 onward (14,516 mate structures available in the ordering) | none | unused per `INV/2026-12-19-empyrean-1-rfp-shallow.md` [UNVERIFIED that later work has not touched them] |

Contamination notes for a successor:
- All mates.tsv and `stage1.csv` positions come from the Lichess evaluation database, the same origin as Empyrean I's training data (the Hugging Face dataset is a de-normalised version of it per its card). Every mates.tsv position carries a mate label in that database, so by the label rule of 1.4 its deepest label is a mate and it was dropped from training; that is an inference from the filter and not a measured overlap. [UNVERIFIED: no overlap check of mates.tsv or `mates-new-clean.tsv` against `train.bf` exists; the shallow-RFP record only says "Empyrean I may have seen some of these positions in training, as with every Lichess-derived set".] Neighbouring positions (a move before or after the mating line) can have cp labels or capture best moves and may be in training; not measured.
- The 41,045-position yardstick and 200,000/2,000 parity sets were excluded from training by canonical key (colour flip and file mirror). The mates, WAC, endgame-assessment and KPK sets were not (the training exclusion list was the yardstick only; `vexnet/src/bin/prep.rs`, step 7).

### 4.3 Endgame, simple-mate and KPK sets

| Collection | Where | Content | How made | Used for |
|---|---|---|---|---|
| Endgame assessment, 20 positions | `tools/endgame-positions.csv` (header plus 20 positions, 9 verified wins, 9 verified draws and 2 larger positions that the tablebase cannot settle) | families mate, pawn, rook, minor, queen, imbalance; goal win or draw; origin constructed (15) or classical (5: Reti 1921, Lucena after Salvio 1634, Philidor position 1777, queen against rook after Philidor 1777, Barbier and Saavedra 1895) | built independently by the project (not Chess.com data), outcome verified by the Lichess tablebase; plan `docs/engineering/2026-12-15-endgame-proficiency-plan.md`; checked against the three Texel EPD corpora only (not against NNUE shards) | endgame pilot 2026-12-15 (`INV/2026-12-15-endgame-pilot.md`), retained-state study (`pilot-games.tsv`), qualification step 1, reliability fixes (candidates A and C), later gates. Not checked against Empyrean I's training data [UNVERIFIED]; `pawn-breakthrough` and `rook-four-three` have more than 7 pieces. The plan says the file is "the list to exclude when a new corpus is built" |
| Simple mates seed 20261218 | positions file SHA-256 `5208aa4c...` (zip `INV/2026-12-18-empyrean-1-qualification-data/step1-results.zip`, `simple-develop.fens`) | 25 each KQK, KRK, KBBK, KBNK; random legal, defender not in check and cannot capture at once | seeded generator in `step1.py` | qualification, razoring-independent gates, candidates A and C; spent for tuning |
| Simple mates fresh seed 20261219 | `INV/2026-12-19-empyrean-1-reliability-fixes-data/simple_fresh.py`, results in `records.zip` under `simple/` | same four endings, new draw | | candidates A and C only (independent of the registered draw) |
| Drawn games of the 5+0.05 match | `INV/2026-12-18-empyrean-1-qualification-data/draws-classification.json` | 16 games with a peak of +3.00 or more; 261 tablebase requests | | analysis only |
| KPK cases | `engine-core/src/test/java/coeusyk/game/chess/core/search/KpkSearchTest.java` (cases listed in the test); `KpkTest.java` (table equality, bounds) | 15 UCI cases including two fresh winning controls | | qualification, reliability fixes |
| KPK exhaustive set | generated in code (331,352 legal KPK positions, 222,564 won, 108,788 drawn) by `KpkScale.java` and `KpkTest` | all king, pawn, king positions | | KPK scale checks |
| KPK and king-and-pawn lines | `INV/2026-12-15-retained-state-endgames-data/kpk.tsv` (300 positions with one saving move), `lines.tsv` (200 lines), `pilot-games.tsv` (20 pilot positions, 443 pilot positions in the games); `INV/2026-12-15-kpk-bitbase-data/fresh.tsv` (540 rows, labelled "KPK draw|N" and similar) | | | Classical KPK work, December 2026 |
| Transition positions | `INV/2026-12-19-empyrean-1-reliability-fixes-data/transitions.py`, `EvalFens.java` | 13 material classes, 2,000 random legal positions each, seed 20261219 | | score-jump measurement |

### 4.4 Evaluation yardstick and parity sets

- 41,045 labelled positions: `INV/2026-12-08-reference-label-audit-data/labels.tsv` (columns fen, depth, cp, mate, nodes, ms). Sample of the preregistered 76,673-position frame (`frame.tsv`, SHA-256 `368d87cd...`) at 1,686 per cell over 52 cells; the frame is the validation and test splits of the 2026-12-02 corpus of Vex self-play positions from builds before v0.7.0; 7,255 games; Stockfish 19 (SHA-256 `45bc8e49...`), fixed depth 16, one thread, Hash 64, no tablebases, a mate score read as 3,200 cp (`INV/2026-12-08-reference-label-audit-result.md`). Used by: TEMPO audit (#413), the king-pressure question (`INV/2026-12-17-king-pressure-evidence.md`), the Leorik comparison, Empyrean I's two offline gates (19,050 and 10,501 against Classical 32,279 and 18,495; `candidate/offline-scores.zip`). It is exploratory-spent for Classical features and "for the final check only" for networks per `empyrean-1.md`; a successor net compared on it uses it again. Position-type mix is Vex self-play, so endgame and mate content is whatever Vex games reached (no stratification by ending).
- Holdout: 1,000,000 Lichess positions (`holdout.bf`, hash in 1.5); the 200,000 of them used for scale calibration; the loss by checkpoint was computed on all 1,000,000.
- Parity set `par.fens`: 2,000 positions plus colour flips, from the 2026-12-17 work folder (SHA-256 `ea31b556e07e3b79...`); not in the repository. [UNVERIFIED how drawn; first-own-network-data `qualify.sh` expects it in the work folder.] Used for parity, the 100-search accumulator check, four-thread check, the static scale studies, and RFP B2 and B3 (all 7 false cuts came from parity positions).

### 4.5 Corpora under `bench/nnue-corpus/` and `data/`

| File | Positions (data lines) | What it is |
|---|---|---|
| `bench/nnue-corpus/tactical.epd` | 50 | copy of `mate_2_3_50.epd` |
| `bench/nnue-corpus/quiet.epd` | 100 | every 7,250th line of the gitignored `tools/quiet-labeled.epd` |
| `bench/nnue-corpus/opening.epd`, `middlegame.epd`, `random-legal.epd` | 60 each | fixed-seed (20260713) random-legal self-play |
| `bench/nnue-corpus/endgame.epd` | 63 | self-play tail (12 pieces or fewer) plus the 3 manually seeded positions of `engine-core/src/test/resources/regression/draw_failures.epd`; README calls them "curated" (`bench/nnue-corpus/README.md`) |
| `engine-core/src/test/resources/regression/draw_failures.epd` | 3 | manual seeds for draw-from-winning failures (#125 KQK repetition and others) |
| `data/quiet-labeled-augmented.epd` | 776,109 | Classical Texel tuning set |
| `data/wdl-selfplay.epd` | 100,000 | Vex self-play WDL positions |
| `tools/quiet-labeled.epd` | 725,000 (gitignored, not in this checkout) | Classical Texel base corpus; 565 KPK positions (`INV/2026-12-15-kpk-bitbase.md`) |
| `tools/seeds/*_seeds.epd` | 31 to 10,127 each (`rook_endgame_seeds.epd` 3,000, `queen_endgame_seeds.epd` 3,000) | Classical feature seeds for Texel and parameter research |
| `INV/2026-12-15-retained-state-endgames-data/` | see 4.3 | |

These are Classical tuning and benchmark corpora; none was used to train or select Empyrean I. [UNVERIFIED for the older Python-trainer experiments, which are out of scope.]

### 4.6 Other position sets touched by Empyrean work

- Match openings (shared pools for the 5+0.05, 20+0.2 and external matches): `bench/e16-shared-opening-pool.txt` and the per-match `openings` in the `*-data/match` folders; not an endgame set.
- `INV/2026-12-17-playing-strength-direction-data/` (Leorik 3.0 comparison on the same yardstick).

### 4.7 The collection reported as "124 unique manually curated endgame positions"

NOT FOUND in the repository, its issue tracker, or the Veyrath public export. Exactly what was searched:
- Repository text (all tracked and untracked files under `docs/`, `dev-entries/`, `tools/`, `data/`, `README.md`, `bench/`, `engine-*/` resources, `trainer/`): case-insensitive `124 (unique|manual|curated|endgame|position)`, `manually curated`, `hand-curated`, `curated endgame`, and every whole-word `124` in `docs/engineering`, `docs/superpowers`, `docs/architecture/research/nnue`, `dev-entries`, `tools/*.py|csv|md`. The only hits are unrelated: 124 test rows in a Texel split (`docs/superpowers/plans/2026-11-28-classical-texel-tuning-run.md`, line 12), a legacy shard item size of 124 bytes (`trainer/trainer/dataset/mmap_shard.py`), issue number #124 (Syzygy), and incidental numbers in data files. `dev-entries/misc.md` ("Endgame proficiency assessment: tool and pilot") and `docs/engineering/2026-12-15-endgame-proficiency-plan.md` both describe the 20-position set, not 124.
- GitHub issues and PRs of `coeusyk/chess-engine` through the search API: `curated endgame`, `124 unique`, `manually curated`, `curated positions`, `unique endgame positions`, `124 endgame`. Hits: #70 (search regression test suite, "curated position set", closed, Phase 7), and number matches #124, #348, #207, #128 that are not about such a set. Bodies and comments of #405, #533, #534, #535, #537, #541, #397, #408, #354, #411 and #353 were scanned for `124`, "curated", "manually"; no match.
- The Veyrath public export directory named in the project instructions (the only Veyrath location that may be read): grep for `curated` and `124`: no hit. The private Veyrath store was not read (project instructions).
- Closest in-repo candidates, none with 124 positions: `tools/endgame-positions.csv` (20 positions, constructed or classical, "independently built" but not called curated), `bench/nnue-corpus/endgame.epd` (63 positions, partly generated), `engine-core/src/test/resources/regression/draw_failures.epd` (3), `tools/seeds/*endgame_seeds.epd` (3,000 each, generated), the retained-state files (300, 200, 20 and 443 positions), and `INV/2026-12-15-kpk-bitbase-data/fresh.tsv` (540).
- The endgame plan mentions Chess.com "training positions considered at first", which were rejected because the site's terms restrict dataset creation and engine development (`docs/engineering/2026-12-15-endgame-proficiency-plan.md`, "Positions"; `dev-entries/misc.md`, 2026-12-15). Nothing from that collection is in the repository. If the 124-position set is that collection or another external or private set, it is not recorded here. [UNVERIFIED: whether it lives in an uncommitted work folder outside the repository, in the Windows tools folders, or in a chat; none of those were searched.]

---

## 5. Syzygy and tablebase support in Vex

Current state (code at the audited commit; `docs/ccrl-submission.md` lines 13, 53 to 56, 71, 85 to 93, 122 to 129, 177 agree):

- Options advertised in `engine-uci/src/main/java/coeusyk/game/chess/uci/UciApplication.java` (lines 327 to 330): `SyzygyPath` (string, default empty), `SyzygyOnline` (check, default false), `SyzygyProbeDepth` (spin 0 to 100, default 1), `Syzygy50MoveRule` (check, default true).
- `SyzygyPath` is accepted and stored in a field annotated `@SuppressWarnings("unused") // UCI setoption stub` (line 79 to 80, option handling at line 630 to 631) and is never used. Issue #524 "uci: SyzygyPath is accepted but never used" is OPEN. No local Syzygy file reader exists in the repository (no `.rtbw`/`.rtbz` parser, no native library, no dependency).
- `SyzygyOnline` creates an `OnlineSyzygyProber` (`engine-uci/src/main/java/coeusyk/game/chess/uci/syzygy/OnlineSyzygyProber.java`): Lichess tablebase HTTP API (`https://tablebase.lichess.ovh/standard`), 5 s timeout, 30 s failure cooldown, FEN-keyed cache, 50-move rule handling (`win`/`syzygy-win`, `loss`/`syzygy-loss`, cursed and blessed as draws). `allowsInteriorProbing()` is false for it (line 63), so the search probes only at the root. Piece limit is the interface default of 5 (`getPieceLimit()` is not overridden). It is wired only in the `go` path (`UciApplication.java` lines 1232 to 1233).
- Core abstractions: `engine-core/src/main/java/coeusyk/game/chess/core/syzygy/` has `SyzygyProber` (WDL and DTZ probe, `isAvailable`, `getPieceLimit` default 5, `allowsInteriorProbing`), `NoOpSyzygyProber` (default), `WDLResult` and `DTZResult`. `Searcher.java`: root DTZ probe at about lines 1219 to 1223 (positions with at most the piece limit); interior WDL probe at lines 1495 to 1503 (only when `allowsInteriorProbing` and depth at least `syzygyProbeDepth`). Accounting counter `acctSyzygyReturns`. `Syzygy50MoveRule` is stored by `Searcher.setSyzygy50MoveRule` and marked unused.
- Tests: `engine-core/src/test/java/coeusyk/game/chess/core/search/SyzygyRootOnlyProbingTest.java`; `engine-uci/src/test/java/coeusyk/game/chess/uci/syzygy/OnlineSyzygyProberTest.java` and `SyzygyProbingIntegrationTest.java`; Syzygy mentions in `KpkTest`, `KpkSearchTest`, `SearchRegressionTest`, `NodeCountRegressionTest`, `EndgameHandlingTest`, `UciApplicationIntegrationTest`. History: Phase 11 (#124 in-check guards, #126 KBN vs K stub verification; `dev-entries/phase-11.md`) with stub probers; the online prober replaced implicit `SyzygyPath` activation in Phase 11.
- Experiment harnesses always run Vex with `SyzygyOnline=false` and `SyzygyPath` empty (`tools/endgame_assessment.py` `VEX_OPTIONS`, `INV/2026-12-18-empyrean-1-qualification-data/step1.py`, `INV/2026-12-19-empyrean-1-rfp-trace-data/trace_run.py`), so no Empyrean I result used tablebase help inside the engine.

Tablebase use outside the engine (evidence and tooling):
- Lichess tablebase web API (7 pieces) is used for outcome verification: `tools/endgame_assessment.py` (sequential, 1 request per second minimum, cached on disk, status 429 means wait a full minute, request cap per run), the drawn-game analysis `draws.py` (261 requests), `INV/2026-12-02-shared-row-history-mate-and-kpk-checks-data/kpk_tablebase_check.py`.
- Local Syzygy files are used only through python-chess in `INV/2026-12-15-endgame-pilot-data/followup.py` (mode `reference SYZYGY_DIR`) to cross-check cached answers for at most four pieces: 297 positions and 2,431 moves, no difference. The KPK table was built from Syzygy and agrees on all 331,352 positions (`INV/2026-12-15-kpk-bitbase.md`). The Syzygy files' location is outside the repository. [UNVERIFIED which files, how many men.]
- Consequence for a successor: Vex has no local tablebase prober to label or filter by endgame outcome inside its own code; any ground-truth labelling for 7 or fewer pieces would go through the rate-limited Lichess API or python-chess with local files, or needs new work (#524).

---

## 6. Gaps worth knowing before planning

1. No endgame or mate coverage table exists for the final `train.bf` (only the pre-dedup piece-count and imbalance histograms in `data/full-audit.txt`; 5.22 percent of kept positions have 2 to 7 men, 0.04 percent have 2 to 3, and the 3-man KPK count and any mate-related content are unknown).
2. Mate-labelled positions (12.4 percent of the source positions), in-check positions (6.0 percent), and best-move-capture and promotion positions (19.6 percent plus 0.2 percent) were removed outright, a design choice fixed before training; the successor's "targeted data" question interacts with these filters.
3. The causal chain for the remaining short-mate failures is pruning margins meeting network scores at particular nodes. No record isolates the data or the network as the cause, and none tests a retrained network.
4. mates.tsv is not committed and `pick9.py` and `stage1.csv` are outside the repository, so the mate set can only be regenerated with the local Lichess file. The unused remainder of the ordering (entries 4,501 to 14,516) is the only independent mate reservoir noted.
5. The tactical gate, the endgame assessment and the simple mates measure the production path in which Classical owns KPK and bare-king endings (3.2); the network's own endgame score is measured only by the 2026-12-18 develop-jar results (no handover) and by `networkScore`-based parity and scale studies.
6. The "124 unique manually curated endgame positions" set was not found (4.7). A second, bounded search on 2026-12-20 also found nothing: no file in any git ref (local and remote branches, archive tags) holds 118 to 130 unique FENs; no FEN-bearing text file under 2 MB in the work folder beside the repository, the native tools folder or the native checkout holds 118 to 130 unique FENs; and the local agent session records mention the collection only in the request that asked for it. The limitation is recorded and the successor plan does not depend on the set.
