# Equilibrium (#403): Classical evaluation technical assessment

Written 2026-12-07 against `develop` at `082364c` (`082364cce9feb1a7c0c1dea644b2d66e7f19645f`). Read-only assessment: no code, parameter, test, issue, or roadmap entry was modified, and no benchmark, tuning run, or match was launched.

**Status update, 2026-12-09, against `develop` at `fee57b4`.** Only the findings and prerequisites that the Vertex and Signal work since `082364c` changed are updated, each marked "Update 2026-12-09" where it stands. Source line numbers elsewhere are those of `082364c`, and the search files have moved since (#425, #431, #427, #438, #453). The changes that matter here:

| Item | State at `082364c` | State at `fee57b4` |
|---|---|---|
| #409 runtime exposure | evaluation group only (#417) | 21 search constants exposed and fail-closed through `--param-overrides` (#452). Still open for the UCI path and the `--verify-production-eval` check of the evaluation group |
| #410 game-based tuning harness | not qualified | qualified on 2026-12-09 for SPSA under the conditions in section 8 of `docs/engineering/spsa-tuning-loop.md` (two parameters, 5+0.05, Threads=1, qualified WSL2). The CLOP route is marked unqualified |
| #411 Texel objective against production | open | closed. A fixed production mop-up offset in the objective (#439, #460), parity on three corpora, and checkpoint selection ranked by production evaluator MSE (#462) |
| #413 adjudicated-label audit | open | closed, inconclusive on the primary cells (TEMPO effect present on reference labels overall) |
| #354 representative corpus | open | still open |
| #412 pruning ablation | open | closed. Fixed-depth cost ranking recorded, decision tier inconclusive (placebo gate) |
| Vertex tooling prerequisites (section 6) | unfiled | unchanged and still unfiled. `GradientDescent.java:272` still enforces material ordering on `params` after `accum` is updated, `tools/apply-tuned-params.ps1:444` still targets a `/* tempo */` marker that `Evaluator.java` no longer has (TEMPO is read from `EvalParams`), and `Evaluator.java:408` still takes `Math.abs(PIECE_ATTACKED_BY_PAWN_MG)` |
| Flux throughput | in progress | direct legality (#425) and direct SEE (#431) merged. Paired native time ratios against v0.7.0 of 0.639 (depth 13) and 0.626 (depth 16) on identical trees, 1.565x and 1.597x |
| Cumulative strength | none since v0.7.0 | `c2ea26d` against the published v0.7.0: SPRT [0, 5] accepted H1 after 439 games, +100.9 +/- 26.2 Elo as an early-stopped estimate (#464) |

**External research assessed:** *Strategic Chess Principles in Classical Evaluation: Research Blueprint for Vex's Equilibrium Initiative*, supplied locally as `Classical Chess Evaluation Strategy Research.pdf` (1,672,268 bytes; SHA-256 `8f214ad79457da17963c193399d71411194cd97febd4be4096bf111ecc3561f3`, currently untracked under `docs/gemini-deep-research/`).

**Source path shorthand used below:**
- Core eval: `engine-core/src/main/java/coeusyk/game/chess/core/eval/` (`Evaluator`, `EvalParams`, `EvalConfig`, `PieceSquareTables`, `PawnStructure`, `KingSafety`, `MopUp`, `Attacks`)
- Core models and search: `engine-core/src/main/java/coeusyk/game/chess/core/models/` (`Board`) and `.../core/search/` (`Searcher`, `StaticExchangeEvaluator`, `TranspositionTable`)
- Tuner and UCI: `engine-tuner/src/main/java/coeusyk/game/chess/tuner/` (`EvalParams` [cited as `tuner/EvalParams`], `TunerEvaluator`, `PositionFeatures`, `GradientDescent`, `TunerMain`) and `engine-uci/src/main/java/coeusyk/game/chess/uci/` (`UciApplication`)

- Primary records reused rather than duplicated:
  - Parameter provenance, parity probes, label audit (historical: A0), external-loss diagnostic replay (historical: X1), Gradient #408: `docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment.md`
  - Scalar triage, self-play corpus, CLOP ingestion audit (#423): `2026-12-02-scalar-reversion-triage.md`, `2026-12-02-selfplay-corpus-inventory.md`, `2026-12-07-tuning-result-ingestion-audit.md`
  - Drawn-endgame audit (#262) and manual endgame probe: `2026-11-23-see-262-sprt-adjudication-audit.md`, `2026-11-27-manual-chesscom-games.md`
  - Profiling, gates, and testing policy: `2026-12-05-post-v070-performance-research.md`, `docs/engineering/performance-regression-gates.md`, `docs/engineering/strength-testing-policy.md`, `dev-entries/phase-23.md`
  - Trackers: #403 (Equilibrium), #398/#408 (Gradient), #402/#409/#410/#411/#423/#428 (Vertex), #404/#413/#354 (Signal), #401/#412 (Horizon), #400 (Flux), #399/#267/#287 (Invariant), and #278/#386/#387 (parked eval fixes)

---

## 1. Executive verdict

### What Vex already understands
- **Phase-tapered material and placement.** `Board` maintains incremental MG/EG material and PST scores (`Board.java:80-81, 574-587`), interpolated linearly over `TOTAL_PHASE = 24` (`Evaluator.java:157-158, 256-258`). Asymmetrical pawn PSTs already capture central-file MG premiums and wing-pawn EG reversal (`PieceSquareTables.java:43-63`).
- **Shared attack generation and pawn caching.** `computeMobilityAndAttack()` computes piece attack bitboards once per leaf for mobility, king-zone pressure, and hanging checks (`Evaluator.java:535-611`). A 1 MB pawn hash caches passed, isolated, and doubled pawn scores at a 94% to 96% hit rate (`Evaluator.java:185-202`).
- **Core positional and tactical basics.** Vex scores bishop pair, rooks on open/semi-open files and the 7th rank, connected pawns (fixed in #213), opposite-flank shelter discounting (fixed in #387), undefended hanging pieces (with #138 mating-net suppression), pawn attacks on restricted minors/rooks, `TEMPO`, and low-phase `MopUp`.

### What Vex misunderstands or cannot express
- **Every production weight lacks valid post-parity tuning.** Zero v0.7.0 weights came from a post-#274 Texel run. All current constants are pre-parity Texel (`T-pre`), noise picked from swapped-column CLOP runs (`C-inv`), or hand-set (`H`/`I`). The tables show starved-cell anomalies (`MG_KING` pinned at `+200` on `b8`/`c8`; `EG_KING` asymmetric by `21.5 cp` on average) and structural overlap with explicit scalar terms (§5.1).
- **Drawn and drawish endgames.** Vex has no endgame scale factors and no local Syzygy prober. `Board.isInsufficientMaterial()` (`Board.java:1255-1269`) covers legally dead positions only (`K`, `KN`, `KB`, same-color `KB vs KB`). In the #262 audit, 5 of 6 false resignations were tablebase-drawn or statistically drawish endings (`KNN vs K`, `KBB vs KB`, `KRB vs KR`, `B+P vs P`, `B+2P vs B+P`) scored `-4.0` to `-7.6` pawns.
- **King danger and shelter.** `ATK_WEIGHT_QUEEN` is `0` (`EvalParams.java:63`), so attacking queens add zero pressure. `SAFETY_TABLE` caps at `160 cp` MG (`KingSafety.java:171-174`). Safe checks, enemy pawn storms, and queenless de-escalation do not exist, and `isCastled()` drops the shield to zero if the king steps to `b2`, `c2`, `g2`, `h2`, `a1`, or `f1` (`KingSafety.java:113-120`).
- **Dynamic passed pawns and endgame king activity.** Passed pawns depend only on rank (`PawnStructure.java:63-78`), ignoring blockaders, safe advances, and king proximity. Endgame king activity is a static, asymmetric centralization table (`EG_KING`) plus `MopUp` (silent below a 400 cp lead).
- **Trapped pieces and real outposts.** Mobility is strictly linear per safe square with no king-pin exclusion (`Evaluator.java:538-600`). The "knight outpost" term (`Evaluator.java:231-232`) rewards any knight on ranks 4 to 6 not currently attacked by an enemy pawn, even undefended on an edge file and kickable in one move.

### What deserves implementation first
Keeping Equilibrium's (#403) existing gates intact, work separates into Vertex tooling prerequisites (which do not wait on Signal) and two Equilibrium tracks:
- **Vertex prerequisites (independent of Signal #413):** Repair tuning-tool correctness defects before qualifying the harness or running any calibration (`apply-tuned-params.ps1` dropping `TEMPO` and skipping PST sync, `GradientDescent` material ordering on dead `params`, and `PIECE_ATTACKED_BY_PAWN_MG` sign parity alongside #409/#411).
- **Track A (low-parameter, independent of Texel corpus qualification):** **Conservative endgame scaling** for tablebase-drawn and statistically drawish material configurations (0-pawn/1-pawn stronger side, opposite-colored bishops, and position-validated damping for `KNN vs K`, `KBB vs KB`, and `KRB vs KR` without treating them as universally dead draws). Direct #262 evidence, near-zero CPU cost, and no dependence on Signal #413.
- **Track B (strictly after Vertex #409/#410/#411 and Signal #413/#354):** *Update 2026-12-09:* #410, #411, #412 and #413 are closed. What still gates Track B is the three tooling prerequisites above, the evaluation-group part of #409 and the corpus of #354 for any Texel refit. A game-based SPSA run of a small evaluation group is possible now under the qualified loop conditions, with an independent acceptance match.
  1. **Baseline parameter calibration** (add PST prior regularization, lift `ATK_WEIGHT_QUEEN` off zero, and retune existing scalars and PSTs on qualified data).
  2. **Passed-pawn dynamics** (blockader, safe advance, king distance) and re-testing #278's rook-behind-passer predicate under joint retuning.
  3. **King-safety structure** (queenless de-escalation, shield fixes, enemy pawn storm, safe checks).
  4. **Non-linear mobility, bishop-pawn color complex, and real outposts**, split atomically and retuned jointly with PSTs.
  5. **Compact bitboard threats**, followed by **conditional studies and simplification passes**.

---

## 2. Challenging the external research's assumptions

The external research PDF surveys classical engine practice well, and its separation of empirical engine evidence from human coaching heuristics is sound. Because it did not inspect Vex, nine of its operational premises conflict with the codebase at `082364c`.

| PDF assumption | Reality in Vex (`082364c`) | Impact on Equilibrium |
|---|---|---|
| Adam-based Texel tuning over 820 params (pp. 1, 10) | **832 params** (`tuner/EvalParams.java:83`; 4 locked, 32 unreachable pawn PSTs, 122 starved). Projected L-BFGS replaced Adam for scalars; zero v0.7.0 weights are post-#274. | Existing weights are uncalibrated; PST regularization and Vertex #411 must land before Track B tuning. |
| Retune jointly on `quiet-labeled.epd` (pp. 4, 12) | `quiet-labeled.epd` (703,755 filtered) is endgame-heavy (57% `<=15` pieces vs 18% in Vex games; 14.2% MopUp-active). L-BFGS candidates C/D lowered val MSE by 1.6% yet worsened Vex self-play fit and scored inconclusive (`+3.5 Elo`, 2,000 games). Vex's self-play corpus (#354) is 64% adjudicated (A0 audit inconclusive; Signal #413 open). | Neither corpus is qualified for Track B feature fitting today. |
| Syzygy tablebases resolve low-piece endings (pp. 1, 9) | **No local Syzygy prober exists.** `SyzygyPath` is an unused stub (`UciApplication.java:75-76`). `OnlineSyzygyProber` is off by default (`false`), 5-piece, Lichess HTTPS, root-only DTZ, and unused in matches. | Endgame draw scale factors matter **more** in Vex than the PDF assumes. |
| Active Lazy SMP context (p. 1) | Lazy SMP exists (`UciApplication.java:978-1110`), but `Threads=1` is the only qualified setting (`CLAUDE.md` §6; Confluence #406 deferred). | Keep eval SMP-safe (`EvalConfig` immutable), but run all tuning and gating at `Threads=1`. |
| Pair Texel with online SPSA (pp. 6, 12) | **No working game-based tuner exists.** `clop_tune.ps1` had W/L/D swapped until #426 (#423) and still selects the noisiest single iteration (regressing in 77% to 83% of simulated runs). SPSA is unbuilt. | Non-linear and search-coupled tuning waits on Vertex #409 and #410. |
| Lazy Evaluation thresholds (p. 10) | **Absent** in both `Evaluator.java` and `Searcher.java`. | No lazy-eval cliff risk today; do not add lazy eval while Classical features are moving. |
| Zero heap allocation per `evaluate()` (p. 10) | Clean on pawn-hash hits, **violated on misses**: `PawnStructure.evaluate` allocates three `int[2]` arrays (`PawnStructure.java:45-46, 60, 77`, `2.9 B/node`). `Evaluator.evaluate` is already 15.8% of inclusive CPU post-pre-move pruning (historical: B1). | Reuse existing attack masks and pawn hash; coordinate with Flux pawn-hash cleanup (historical: W2-3). |
| Profile on STS1 to STS15, Arasan20, ERET, `ssm_4_5_men.epd` (pp. 4 to 12) | **None of those EPD suites is in the repo.** Tracked sets are `wac.epd`, `draw_failures.epd`, `mate_2_3_50.epd`, `tools/seeds/*.epd`, and the 34 external-loss replay positions (historical: X1). | Use Vex's real diagnostic sets, `explainEval`, and the #181 PGN pipeline. |
| Live pentanomial SPRT/GSPRT on UHO book (pp. 1, 12) | `cutechess-cli 1.5.1` runs **trinomial** live SPRT on paired `noob_3moves.epd` openings (`release-sprt-analyze.py:19`). Pentanomial pair stats are computed post-hoc only. | Budget tests under `strength-testing-policy.md` and #403's actual acceptance bar. |

Two empirical lessons from Vex's own history also contradict naive feature rollout:
1. **A "correct" chess predicate can lose Elo without retuning.** Fixing `rookBehindPasser` (#278) to check adjacent files lost **`-24.4 Elo` (SE 8.5)** over 1,000 games on top of #387 (#386, deferred).
2. **King-safety weight scaling alone did not explain Vex's external losses.** Gradient #408 scaled all 10 overridable king-safety scalars ±50% across the 7 X1 disagreement positions and classified **mixed**: only 1 of 5 attack positions moved to Stockfish's move, rook-endgame controls shifted 16 to 30 cp, and in 3 of 5 attack positions Stockfish's move stayed outside Vex's top 5 lines. Horizon #412 (pruning ablation) therefore rightly stays ahead of king-safety group tuning.

---

## 3. Domain-by-domain hypothesis classification

Every significant hypothesis from the research PDF is classified into one of the six required buckets and tagged as **Observed defect**, **Parameter quality**, **Proposed improvement**, **Existing strength**, or **Reject**.

### 3.1 Material imbalances and context-dependent piece values

Vex's incremental tapered material framework works well, and asymmetrical pawn PSTs already capture file value shifts. Gaps are T-pre calibration, the missing opposite-color check on the bishop pair, and untested compact Kaufman modifiers.

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Tapered MG/EG material values (incl. minor-piece EG drop) | **Already implemented adequately** (code); **Primarily a parameter-quality problem** (weights) | Parameter quality | `PieceSquareTables.java:22-39`, `Board.java:574-587`, `Evaluator.java:256-258`. Clean incremental architecture; weights are T-pre (EG minors already drop ~104 to 117 cp vs MG). |
| Opposite-colored Bishop Pair with tapered MG/EG bonus | **Implemented but potentially inadequate** | Observed defect (minor) + Parameter quality | `Evaluator.java:59-60, 209-216` awards `29/52` (T-pre) for `bitCount >= 2` without checking opposite square colors. Trivial 2-mask fix; rare in real games. |
| Pawn file discounts (MG) and wing-pawn reversal (EG) | **Redundant with existing features** | Reject duplicate | Already encoded in 64-square `MG_PAWN` (e-file `+23.0` vs a `-11.3`, h `-36.2`) and `EG_PAWN` (a `+42.8`, h `+31.7` vs d `+2.5`; `PieceSquareTables.java:43-63`). |
| Knight and Rook pawn-count sensitivity (Kaufman M2) | **Missing** | Proposed improvement | Absent. High overlap with mobility and tapering; defer to conditional studies after mobility and PST retuning. |
| Major-piece redundancy (`RR`, `QR`; no `NN` term) | **Missing** | Proposed improvement | Absent. Compact (2 tapered pairs, O(1)), but small expected gain and collinear with rook file/7th terms (conditional studies). |
| Quadratic material polynomial + Material Hash Table | **Insufficient evidence** | Reject (complexity) | No material hash on `Board.java`. Stockfish's own ~15 Elo after a month of flat tuning is poor ROI while core weights remain uncalibrated. |

### 3.2 Piece activity, mobility, outposts, bishop-pawn, and coordination

Single-pass attack generation is already in place. The main gaps are linear mobility slopes, a flawed knight-outpost proxy, missing bishop-pawn color-complex awareness, and collinear rook bonuses.

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Shared single-pass attack generation | **Already implemented adequately** | Existing strength | `Evaluator.computeMobilityAndAttack` (`Evaluator.java:535-611`, PR #349 `+7.09%` native NPS). Minor exception: `pieceAttackedByPawnRelative` (`L431-444`) recomputes slider attacks on rare hits. |
| Filtered non-linear mobility tables (`mobilityArea` + lookup arrays) | **Implemented but potentially inadequate** | Proposed improvement + Parameter quality | `Evaluator.java:88-101, 538-600` masks `~friendly & ~enemyPawnAttacks`, but ignores king-pinned pieces and uses linear slopes (`MG 7/8/7/2`, `EG 1/3/2/6`, T-pre; two later refits lost SPRTs) around untuned baselines (`4/7/7/14`). Cannot steepen trapped-piece penalties. |
| Knight and Bishop outposts (ranks 4 to 6, supported, outside enemy span) | **Implemented but potentially inadequate** | Observed defect (proxy) + Proposed improvement | `Evaluator.java:64, 74-75, 230-234` scores `knights & OUTPOST_ZONE & ~enemyPawnAtk` (`+40/+30`): includes a/h files, ignores pawn support and forward enemy pawn spans, and overlaps a 30 to 40 cp dip in `MG_KNIGHT` ranks 4 and 5 (`PieceSquareTables.java:68-70`). Bishop outposts absent. |
| Continuous Bishop-Pawn color-complex penalty | **Missing** | Proposed improvement | Absent. Cheap bitwise `Long.bitCount` using color-square masks and blocked central pawns; avoids Watson's binary bad-bishop flaw (mobility/outposts workstream). Binary bad-bishop flag: **Reject**. |
| Rook on open/semi-open file and 7th rank | **Primarily a parameter-quality problem** | Parameter quality | `Evaluator.java:61-63, 218-229, 502-521`. `rook7thMg = 0` and `rookOpenFileEg = 0` are T-pre zeros. `EG_ROOK` rank 7 (`PieceSquareTables.java:122`) sits ~32 cp below rank 6 alongside `rook7thEg = 32` (§5.1). |
| Trapped rook / cornered bishop patterns | **Missing** | Proposed improvement | Absent. Re-evaluate only after non-linear mobility tables, which absorb most trapped-piece geometry cleanly. |

### 3.3 King safety, safe checks, and defensive resources

King safety suffers from both invalid weights (`C-inv`) and real structural omissions. Fixing it safely requires careful coupling with Horizon #412 because sharp king-danger scores amplify pruning errors.

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Non-linear multi-attacker king danger (`SAFETY_TABLE` + `ATK_WEIGHT_*`) | **Implemented but potentially inadequate** and **Primarily a parameter-quality problem** | Observed defect + Parameter quality | `KingSafety.java:171-191`, `EvalParams.java:53-71`, `Evaluator.java:553-597`. Weights `6/2/12/0` are C-inv under obsolete `w*w/4`; **`ATK_WEIGHT_QUEEN = 0`** (short-circuited); table caps at `160 cp` MG; binary hit-per-piece with no `>=2` synergy gate; unclamped board-edge king zones (`KingSafety.java:18-52`). |
| Queen-absence de-escalation and defensive resources | **Missing** | Proposed improvement | No enemy-queen check or defender count in `KingSafety.java`; king-safety terms remain nonzero at phase 4/24. Consistent with (though not an isolated proof of) the 16 to 30 cp rook-endgame control shifts seen in Gradient #408. |
| Pawn shelter, open king files, opposite-flank handling | **Implemented but potentially inadequate** | Observed defect + Proposed improvement | `KingSafety.java:69-158`. Opposite-flank sign bug fixed in #387 (`L80-89`). Remaining flaws: `isCastled()` (`L113-120`) covers only `b1/c1/g1/h1` (zero shield on `b2/c2/g2/h2/a1/f1`); `pawnShield` (`L135-138`) double-counts doubled shield pawns; no castling-rights shelter lookahead. |
| Enemy pawn storm | **Missing** | Proposed improvement | Absent from `KingSafety.java`. Candidate gap in opposite-side castling positions (e.g., SF4 French game, assessment §6.2), though not isolated as the cause of that loss. |
| Safe checks (N/B/R/Q), weak ring squares, escape deficit | **Missing** | Proposed improvement | Absent from `KingSafety.java` (even though `hangingPenalty` at `Evaluator.java:466-492` already computes `escapes <= 1`). Reusable from shared attack masks once per-type masks and `attackedBy2` exist; high RFP/NMP risk (king-safety structure workstream). |
| Legacy distance-based king tropism | **Redundant with existing features** | Reject | Absent; double-counts king-ring attacks and safe checks. |

### 3.4 Pawn structure, passed pawns, and exploitable weaknesses

Vex caches basic pawn structure, but passed pawns ignore pieces and kings, structural weaknesses ignore open-file exploitability, and #278 remains parked.

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Zero-allocation Pawn Hash Table for pawn scores and masks | **Implemented but potentially inadequate** | Observed defect (perf/alloc) | 1 MB cache (`Evaluator.java:185-202`, 94% to 96% hit rate), but `Board.getPawnZobristHash()` (`Board.java:1343-1358`) rescans pawns every leaf, `PawnStructure.evaluate` allocates three `int[2]` per miss (`L45-46, 60, 77`), `connectedPawnCount` runs uncached (`Evaluator.java:237-240`), and `new Searcher()` flushes the cache every `go`. Scoped in Flux (historical: W2-3/W2-4). |
| Non-linear passed-pawn rank curve | **Primarily a parameter-quality problem** | Parameter quality | `EvalParams.java:123-130`, `PawnStructure.java:63-78`. Exists, but T-pre: `PASSED_MG` is non-monotone (`{0, 8, 4, 0, 8, 10, 52, 0}`), `PASSED_EG[6]` was hand-bumped to 129, and `PASSED_MG_6` is starved. |
| Passed-pawn dynamics (blockader, safe advance, king proximity, unstoppable) | **Missing** | Proposed improvement | Zero piece/king interaction in `PawnStructure.java`. The `2026-11-27` probe showed a `+295 cp` Stockfish search shift vs `+46 cp` Vex static shift on a blocked `f3` pawn retreat (with passed pawns unchanged), flagging a blind spot without isolating a single feature (passed-pawn dynamics workstream). |
| Rook behind passed pawn | **Implemented but potentially inadequate** | Observed defect (#278) | `Evaluator.java:699-737` checks same file only, not adjacent files. Fixing alone passed (`-2.8 ± 8.4`), but failed on top of #387 (`-24.4 ± 8.5`, #386). Reopen only with joint retuning (passed-pawn dynamics workstream). |
| Exposed (semi-open) vs sheltered (closed) isolated & backward pawns | **Implemented but potentially inadequate** | Proposed improvement + Parameter quality | `PawnStructure.java:7-11` (`isolated 14/7`, `doubled 0/13`, hardcoded) and `Evaluator.java:66, 243-248, 665-693` (`backward 0/0`, disabled after broken pre-#274 fit; Candidate D wanted `13/11`). Neither distinguishes open vs closed files (Watson exploitability). Move backward into pawn hash before enabling. |
| Rank-scaled connected / phalanx pawns | **Implemented but potentially inadequate** | Proposed improvement | `Evaluator.java:65, 237-240, 646-657` uses flat `9/4` weights with no rank scaling or phalanx distinction, computed uncached outside pawn hash. |
| Standalone pawn-island count | **Redundant with existing features** | Reject | Absent; subsumed by isolated and connected terms. |

### 3.5 Space and territorial control

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Enemy-territory square counting (Rozman 2023) | **Redundant with existing features** | Reject (anti-pattern) | Absent. Conflates piece activity with pawn-defined space and mis-scores closed structures. |
| Smoothly phase-gated pawn-defined safe maneuvering space | **Insufficient evidence** | Proposed improvement (low) | Absent. Extreme double-counting risk with `MG_PAWN` PSTs, connected pawns, and mobility. Defer until after baseline calibration and mobility/outpost retuning settle. |

### 3.6 Positional compensation, threats, and static-dynamic balance

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Side-to-move `TEMPO` | **Primarily a parameter-quality problem** | Parameter quality | `EvalParams.java:91`, `Evaluator.java:268` (`17 cp`, C-inv). Candidate D hit the cap (`30 cp`); triage and A0 showed `TEMPO` drove `2.42x` the D-vs-B self-play MSE gap solely in adjudicated labels. Blocked on Signal #413. |
| Hanging piece penalty | **Implemented but potentially inadequate** and **Primarily a parameter-quality problem** | Parameter quality + Proposed improvement | `EvalParams.java:78`, `Evaluator.java:459-495` (`40 cp` C-inv; Candidate D wanted `27 cp`). Has #138 mating-net suppression, but applies flat 40 cp to a hanging pawn and a hanging queen alike. |
| Safe pawn threats (`ThreatBySafePawn`) | **Implemented but potentially inadequate** | Observed defect + Proposed improvement | `EvalParams.java:85`, `Evaluator.java:262-264, 399-446` (`-20 cp` hand-set). Requires `<= 1` safe retreat, **omits queens** (`L401-406`), and uses `Math.abs()` (`L408`), causing sign-parity divergence from tuner if overridden positive. |
| Safe pawn-push threats, minor/rook on higher-value targets, threats on queen | **Missing** | Proposed improvement | Absent. `computeMobilityAndAttack` merges all attacks into one bitboard per side (`temp*Attacks`) without per-type masks or `attackedBy2`. Cheap once split, but carries medium-high QSearch/RFP volatility risk (compact bitboard threats workstream). |
| Standalone "Lead in Development" counter | **Redundant with existing features** | Reject (anti-pattern) | Absent. Emerges from MG PSTs, mobility, tempo, and search. |

### 3.7 Advantage conversion, simplification, and endgame scaling

| Hypothesis | Classification | Tag | Grounding and verdict |
|---|---|---|---|
| Endgame `MopUp` | **Already implemented adequately** (when won) | Existing strength (R1 caveat) | `MopUp.java:21-46` (`phase <= 8 && Math.abs(diff) >= 400 && hasNonPawnPiece`). Works for `KQK`/`KRK` (`EndgameHandlingTest.java:91-99`), but also fires in tablebase-drawn material like `KNN vs K` when unscaled, and causes Texel Residual R1 (14.2% of `quiet-labeled.epd`, Vertex #411). |
| Conservative endgame scaling (tablebase-drawn & statistically drawish material: OCB, 0/1-pawn stronger side, `KNN vs K`, `KBB vs KB`, `KRB vs KR`) | **Missing** | Proposed improvement (Track A) | Absent. Keep three classes distinct: legally dead positions (already handled by `Board.isInsufficientMaterial()` at `Board.java:1255-1269` for `K/KN/KB/same-color KBvKB`), tablebase draws with rare tactical/mate traps (`KNN vs K`, `KBB vs KB`, `KRB vs KR`), and statistically drawish endings (OCB, 0/1-pawn). With no local Syzygy, 5 of 6 false resignations in #262 fell into the latter two classes (scored 4 to 7 pawns); use conservative, position-validated scaling, never blind hard-zeros. |
| Linear `rule50` evaluation damping | **Missing** | Proposed improvement (TT hazard) | Absent. `Searcher.fiftyMoveSensitive` (`Searcher.java:2134-2136`) only disables TT store/cutoff at `clock + depth >= 84`, so placing `rule50` inside `Evaluator.evaluate` would pollute TT scores across clocks 1 to 83. Defer unless applied strictly outside TT. |
| Endgame winnability and king activity (`pawnsOnBothFlanks`, infiltration, outflanking) | **Missing** | Proposed improvement | Absent; `EG_KING` (`PieceSquareTables.java:164-173`) is static centralization only (and asymmetric). Test in conditional studies at LTC (`60+0.6`) after `EG_KING` retuning and passed-pawn king-distance terms. |
| Additive "trade pieces when ahead" bonus | **Redundant with existing features** | Reject (anti-pattern) | Absent. Multiplicative endgame scale factors avoid distorting tactical exchange pricing. |

---

## 4. Observed defects and hazards vs. proposed improvements

Everything below is source-verified at `082364c`. Items already tracked in issues are marked; newly observed items are recorded here without creating issues (read-only scope).

### 4.1 Observed defects and hazards in core evaluation (Equilibrium scope)

| Status | Location | Defect or hazard | Practical consequence |
|---|---|---|---|
| Tracked (#278, parked) | `Evaluator.java:699-737` | `rookBehindPasserPacked` checks only same-file enemy pawns. | Rewards non-passers; fixing without retuning lost `-24.4 ± 8.5 Elo` (#386). |
| Tracked (#409 note) | `Evaluator.java:408` vs `TunerEvaluator.java:1438` | Core applies `Math.abs(PIECE_ATTACKED_BY_PAWN_MG)`; tuner multiplies signed `params[831]`. | Positive runtime override preserves penalty in core but flips sign in tuner; non-monotone across zero. |
| Newly observed | `Evaluator.java:231-232` | `knightOutpost` checks `OUTPOST_ZONE & ~enemyPawnAtk` on all 8 files, without pawn support or forward enemy pawn-span check. | Overly broad rank-4-to-6 mask that overlaps the 30 to 40 cp dip in `MG_KNIGHT` ranks 4 and 5; needs redefinition before tuning as an outpost. |
| Newly observed | `KingSafety.java:113-140` | `pawnShield` gives doubled shield pawns both `SHIELD_RANK2` and `SHIELD_RANK3`; `isCastled()` excludes `a1/f1/b2/c2/g2/h2`. | Over-rewards doubled flank pawns and drops shield to zero on ordinary king steps (`Kb2`, `Kh2`). |
| Newly observed (minor) | `Evaluator.java:209-216` | `bishopPair` checks `bitCount >= 2` without opposite-color-square mask. | Rewards same-colored underpromoted bishops. |
| Newly observed | `Evaluator.java:401-406` | `pieceAttackedByPawnRelative` omits queens. | Trapped queen attacked by a pawn gets zero penalty. |
| Tracked (Flux, historical: W2-3) | `PawnStructure.java:45-46, 60, 77` | Allocates three `int[2]` arrays per pawn-hash miss (`2.9 B/node`). | Violates `CLAUDE.md` §4 hot-path allocation rule on misses. |
| Tracked (#403 / assessment) | `EvalParams.java:63`, `PieceSquareTables.java:153-173` | `ATK_WEIGHT_QUEEN = 0`; `MG_KING[b8/c8] = +200` (`343 cp` max file asymmetry); `EG_KING` `21.5 cp` avg file asymmetry; non-monotone `PASSED_MG`. | Baseline weights show visible anomalies from pre-#274 and invalid CLOP runs. |

### 4.2 Coupled hazards in adjacent layers (Horizon / Invariant / Vertex / Signal scope)

These belong to other initiatives, but each directly affects how Equilibrium changes prune in search or behave during tuning:

| Initiative | Location | Observed hazard | Coupling to Equilibrium |
|---|---|---|---|
| **Horizon / Invariant** | `Searcher.java:106-109, 2242-2288`, `StaticExchangeEvaluator.java:10-18` | Source-level mismatch: `DELTA_PIECE_VALUES` (`Q=900, B=330, N=320`) sits up to **300 cp** below `PieceSquareTables.MG_MATERIAL` (`Q=1200, B=428, N=391`). | Requires a deterministic reproduction showing whether QSearch actually mis-prunes queen or minor captures before deciding any fix; do not mechanically synchronize the two tables without search evidence. *Update 2026-12-29:* the queen case is reproduced, and a correction was tested and not recommended, see [the delta pruning queen value](2026-12-29-delta-pruning-queen-value.md). The minor pieces stay inside the margin. |
| **Horizon / Invariant** | `Searcher.java:1306-1311, 1689-1697` | `correctionHistory` hashes color-blind `whitePawns ^ blackPawns`, updates with no bound/quiet/mate filter or gravity decay (saturates `±32 cp`), and resets every `go`. | Shifts `staticEval` by `±32 cp` before `improving`, RFP, Razoring, NMP, and Futility, adding noise to subtle eval SPRTs. *Update 2026-12-09:* #267 was reconciled and closed. The 32 cp cap is a deliberate design bound, held by `CorrectionHistoryBoundTest` (#461). The redesign items are recorded there as not pursued, so this row is context for eval SPRT noise and no longer a pending defect. |
| **Horizon** | `Searcher.java:1315-1317, 1703-1716, 1794-1814` | `canApplyNullMove` lacks `!isPvNode` and king-danger guards; `canApplyFutilityPruning` does not exempt `isTtMove`; `improving` at `ply == 2` reads unwritten `staticEvalStack[0] == 0` for LMR/LMP. | Sharper king danger or threat weights increase tactical pruning risk right on those unguarded gates. |
| **Vertex prerequisite (unfiled)** | `GradientDescent.java:268-274, 312` | `tuneWithFeatures` enforces material ordering on dead `params` instead of returned `accum`; `tuneWithFeaturesLBFGS` never enforces it during optimization. | Tooling defect blocking reliable Vertex qualification (independent of Signal): overlapping N/B bounds can violate `N <= B` during optimization and fail only post-run. |
| **Vertex prerequisite (unfiled)** | `tools/apply-tuned-params.ps1:209-212, 451` | `Apply-Scalars` targets removed `/* tempo */` in `Evaluator.java` (silently dropping `TEMPO`); `Apply-Pst` skips syncing PSTs into `tuner/EvalParams.java`. | Tooling defect blocking reliable Vertex qualification (independent of Signal): script-based promotion would silently drop `TEMPO` and drift PST baselines. |
| **Vertex (#410, #411)** | `TunerEvaluator.java:18-19`, `PositionFeatures.java:160-161`, `tools/clop_tune.ps1:445-475` | `MopUp` excluded (R1: 14.2% of `quiet-labeled.epd`), float-vs-int MSE offset `+2.5e-5 to +3.0e-5` (R2), undifferentiable opposite-flank step wrt `ATK_*`, zero L2/prior regularization, and noise-selecting CLOP update rule. | Prevents trusting raw Texel feature MSE or `clop_tune.ps1` for any Track B calibration until closed. *Update 2026-12-09:* #411 and #410 are closed. `MopUp` is handled by a fixed production offset in the objective, export is ranked by production evaluator MSE, and the SPSA loop is qualified while CLOP stays unqualified (#423 still open). Zero L2/prior regularization and the opposite-flank step remain. |

---

## 5. Collinearity, search-pruning coupling, and JVM cost

### 5.1 Observed parameter anomalies and feature overlap
Inspecting `PieceSquareTables.java` surfaces three concrete anomalies consistent with feature overlap and unregularized fitting (observed patterns, not a controlled causal proof of how the T-pre optimizer converged):
- **Rook 7th-rank overlap:** `EG_ROOK` row 1 (rank 7, `L122`) averages `+3.6 cp` against `+43.6` on rank 8 and `+35.6` on rank 6, while `rook7thEg = 32` (`Evaluator.java:61`) adds `+32 cp` on that exact rank. In MG, `MG_ROOK` carries `+52` to `+81` on central 7th-rank squares while `rook7thMg = 0`.
- **Knight-outpost overlap:** `MG_KNIGHT` rank 3 (outside `WHITE_OUTPOST_ZONE`, `L71`) averages `+47.0 cp`, while ranks 4 and 5 (`L69-70`) average `+9.5` and `+17.8 cp` alongside `knightOutpostMg = 40`.
- **Starved-cell anomalies:** With no L2/prior penalty in `GradientDescent.java`, 119 PST entries are starved on balanced `quiet-labeled.epd`; `MG_KING` sits on the `+200` cap at `b8`/`c8` (`a7 = +198` vs `h7 = -145`), and `EG_KING` averages `21.5 cp` horizontal asymmetry.

**Rule for Equilibrium:** Do not add overlapping terms (mobility tables, outposts, bishop-pawn, pawn-count slopes, space) without (a) prior regularization toward symmetric/baseline tables in `engine-tuner`, and (b) joint retuning of interacting PSTs and scalars on a qualified corpus.

### 5.2 Search-pruning interactions
`Searcher.alphaBeta` calls `evaluate(board)` at every interior node (`Searcher.java:1299`, ~20.2M calls per 5.0M counted nodes post-RFP) and `quiescence` calls it for stand-pat (`L2231`). There is no TT static-eval cache and no lazy eval.
- **RFP (`depth <= 6`, `margin = 80 * (depth - improving)`, `L1726-1768`)** produces ~14.6M early exits per bench run. At depth 1 (and depth 2 when improving), an 80 cp 1-ply swing flips a cutoff. Steep king-safety cliffs or oversized threat weights risk pruning forced defenses and sacrifices (already documented on sacrificial mates in `2026-12-03-rfp-mate-loss.md`).
- **Futility (`150/300`), Razoring (`300/600`), and QSearch Delta (`DELTA_MARGIN = 200`)** rely on bounded 1-ply eval volatility; the `DELTA_PIECE_VALUES` mismatch (§4.2) should be reproduced deterministically before assuming it harms play.
- **NMP (`depth >= 4`)** lacks a king-danger guard and runs in PV nodes, so raising king-danger ceilings needs LTC and mate-suite scrutiny alongside Horizon #412.
- **50-move TT guard (`fiftyMoveSensitive`, `L2134-2136`)** protects only `halfmoveClock + depth >= 84`, ruling out clock-dependent `rule50` damping inside TT-cached static scores.

### 5.3 JVM runtime cost budget
Fresh native Windows JFR (`dev-entries/phase-23.md:186-188`) shows `Evaluator.evaluate` at **13.3%** inclusive CPU in v0.7.0 and **15.8%** after pre-move pruning (historical: B1, `082364c`). Once Flux lands direct legality (historical: B2b, `-12.8%` vs B1) and local bitboard SEE (historical: B3), evaluation will near **~20%** of engine time. Because evaluation changes alter search trees, time-to-depth reflects both per-node cost and tree-size shifts (§7 item 4); keeping per-node cost flat protects against losing depth on every move. *Update 2026-12-09:* direct legality (#425) and direct SEE (#431) are merged, and the combined throughput against v0.7.0 is 1.565x at depth 13 and 1.597x at depth 16 on identical trees. The evaluation share after those changes has not been re-profiled, so the ~20 percent above stays a projection.

Every new feature must therefore stay zero-allocation, use bitwise primitives (`Long.bitCount`, `Long.numberOfTrailingZeros`), reuse `computeMobilityAndAttack()` attack masks (splitting per piece type only when needed for king-safety safe checks or bitboard threats), and keep pawn-only state inside the pawn hash (aligned with Flux pawn-hash cleanup, historical: W2-3).

---

## 6. Prioritized shortlist

This shortlist keeps Equilibrium's (#403) roadmap gates intact without reorganizing initiatives. Every item is atomic (one concept per branch) and ranked by expected playing-strength return per unit of complexity and CPU cost.

### Vertex tooling prerequisites (independent of Signal #413)

These correctness fixes belong to Vertex (#402) and should land before Vertex qualification (#410/#411) rather than waiting for Signal. *Update 2026-12-09:* #410 and #411 closed without them, because neither used the script-based promotion or the Adam material ordering path. All three are still present at `fee57b4` and still block any Texel promotion through `apply-tuned-params.ps1` or `GradientDescent`:
- **Parameter application & constraint hygiene:** Fix `tools/apply-tuned-params.ps1` (`TEMPO` regex and PST tuner sync), fix `GradientDescent.tuneWithFeatures` / `tuneWithFeaturesLBFGS` material-ordering enforcement, and resolve the `Evaluator.java:408` `Math.abs` vs `TunerEvaluator.java:1438` sign-parity hazard alongside #409 and #411.

### Track A: Low-parameter structural workstream (independent of 832-param Texel fitting)

| Priority | Workstream | Cost | Risk | Dependency |
|---|---|---|---|---|
| **1** | **Conservative endgame scaling** (position-validated damping for tablebase-drawn and statistically drawish configurations: 0/1-pawn stronger side, pure & piece OCB, and cautious scaling/MopUp guards on `KNN vs K`, `KBB vs KB`, `KRB vs KR` without hard-zeroing tactical wins) | Negligible (O(1) bitwise endgame checks) | Low if conservative (never zero forced wins or mate traps) | None in engine; sync `TunerEvaluator` or document in Vertex #411 |

**Why first:** It is the single candidate with direct, measured harm in Vex's match records (5 of 6 false resignations in #262), no local Syzygy fallback, negligible CPU cost, and no dependence on Signal #413.
**Validation:** Position tests separating legally dead draws, tablebase draws, and tactical win traps (the #262 positions, `draw_failures.epd`, `EndgameHandlingTest`, and mate-trap controls); mirror symmetry; paired native time-to-depth check; Kind 2 screen (1,000 games) then Kind 4 `[0, 5]` SPRT at `5+0.05` plus `>= 400` games at `60+0.6`.

*(Optional micro-hygiene, not worth its own SPRT: opposite-color-square check on `bishopPair` at `Evaluator.java:209-216`, foldable into any normal `Evaluator` pass.)*

### Track B: Tuning-dependent workstreams (strictly after Vertex #409/#410/#411 and Signal #413/#354)

| Priority | Workstream | Cost | Risk | Dependencies |
|---|---|---|---|---|
| **1** | **Baseline parameter calibration** (add PST prior regularization for 119 starved cells; lift `ATK_WEIGHT_QUEEN` off `0`; retune existing scalars and PSTs on qualified data) | Zero runtime | Medium (history of offline MSE failing to transfer) | Vertex prerequisites + #409, #410, #411; Signal #413, #354; Horizon #412. *Update 2026-12-09:* open are the Vertex prerequisites, the #409 evaluation group and #354 |
| **2** | **Passed-pawn dynamics and #278 rook-behind-passer retune** (blockader, safe advance, clamped king distances; cache passer masks in pawn hash; re-test #278 3-file predicate with retuned weights) | Low (runs only on passers) | Low to medium (retune `PASSED_*` and `EG_KING` jointly) | Baseline calibration; ideally Flux pawn-hash cleanup (historical: W2-3) |
| **3** | **King-safety structure** (queenless de-escalation, shield geometry/doubled-shield fix, enemy pawn storm, safe checks from shared attacks, `SAFETY_TABLE` ceiling review) | Low to medium (shared bitboards) | High (largest 1-ply volatility source; RFP/NMP coupling) | Baseline calibration; Horizon #412; Vertex #410 (game-based scaling) |
| **4** | **Non-linear mobility, bishop-pawn color complex, and real outposts** (piece lookup tables + pin mask; blocked same-color pawn penalty; supported, non-kickable outposts) | Low (table lookup + cached pawn span) | Medium (high PST overlap; 2 earlier mobility refits lost) | Baseline calibration (joint PST retuning mandatory; split into 3 atomic SPRTs) |
| **5** | **Compact bitboard threats** (fix `pieceAttackedByPawnRelative` to include queens; safe pawn/pawn-push threats; minor/rook on higher targets; value-aware hanging) | Low (bitwise on shared masks) | Medium to high (QSearch stand-pat & RFP coupling) | King-safety / mobility workstreams (reuses per-type `attackedBy` and `attackedBy2`) |
| **6** | **Conditional studies and simplification passes** (exposed vs sheltered isolated/backward inside pawn hash; lightweight `winnable` [`pawnsOnBothFlanks`, infiltration]; compact Kaufman N/R pawn-count & `RR`/`QR` redundancy; non-regression pruning of overlapping `rook7th` or legacy scalars) | Negligible to low | Low (treat null SPRT as expected overlap outcome) | Prior Track B workstreams settled |

**Rationale for Track B order:**
- **Baseline parameter calibration first** prevents building new features on uncalibrated `T-pre`/`C-inv` weights and repeating #386's `-24.4 Elo` regression.
- **Passed-pawn dynamics ahead of king-safety structure** because passed-pawn dynamics have concrete static-probe evidence (`2026-11-27`), low CPU cost, and lower pruning-volatility risk than king-safety overhauls.
- **King-safety structure before mobility/threats** because it addresses concrete structural omissions (`ATK_WEIGHT_QUEEN = 0`, missing queenless de-escalation, safe checks, and pawn storms) and introduces per-type attack masks reused by compact bitboard threats. (Because the external-loss diagnostic replay [historical: X1] did not isolate evaluation gaps from unresolved tactics or search pruning, king-safety structure still waits for Horizon #412.)
- **Mobility, bishop-pawn, and outposts split atomically** (non-linear mobility first, then bishop-pawn color complex, then real outposts) so each earns incremental Elo over jointly retuned PSTs.

**Explicitly rejected / out of scope:** Rozman enemy-territory space counting, binary bad-bishop penalties, standalone development counters, distance king tropism, additive piece-trade bonuses, full quadratic material polynomials + Material Hash Table, lazy evaluation while Classical features are changing, and `rule50` damping inside TT-cached static scores.

---

## 7. Validation protocol grounded in Vex's actual gates

All Equilibrium patches follow `CLAUDE.md` §§4 to 6, `strength-testing-policy.md`, `performance-regression-gates.md`, and #403's acceptance bar:

1. **Atomic scope and parity.** One conceptual change per branch off `develop`. Keep `engine-core` and `engine-tuner` in 0 cp parity under `CoreTunerParityTest` (documenting any intentional endgame-scaling exclusion under Vertex #411).
2. **Mandatory suites.** Pass `mvn -pl engine-core,engine-tuner -am test`, Perft, `EvalMirrorSymmetryPropertyTest` (100,000 random legal positions, 0 cp violation), `SearchRegressionTest`, and `mate_2_3_50.epd`.
3. **Diagnostic checks (non-gating).** Verify `explainEval` shifts on concrete repo positions (#262 drawn endings and tactical controls for conservative endgame scaling; `2026-11-27` blocked-passer and external-loss replay positions [historical: X1] for passed-pawn and king-safety work, checking whether rook-endgame controls stay unaffected).
4. **Performance validation (distinguishing Kind 1 from eval changes).**
   - *Behavior-preserving optimizations (Kind 1, e.g., Flux pawn-hash cleanup):* Must keep identical bench node count (`same_nodes` true) and identical per-position moves/scores/PV, and pass `tools/native-bench-pairs.ps1` + `tools/bench_gate.py` (31 positions, depth 13, `>= 5` alternating rounds, native Windows; median time ratio `> 1.03` warns, `> 1.05` fails).
   - *Evaluation changes (which intentionally alter search trees and node counts):* Still run the paired native time-to-depth gate as a slowdown guard (with `same_nodes` false, `nps_ratio` is diagnostic only and never a pure per-node throughput claim; for example, #387 shifted depth-13 nodes by `+2.8%` with median ratio `1.0273`). Strength matches decide whether the altered tree is stronger.
5. **Candidate selection (Track B).** Select on `computeProductionEvaluatorMse` (not raw feature MSE) after #411 and #413 land, recording the predicted Elo sign before playing games. *Update 2026-12-09:* both are closed, and `SelectionProtocol` now exports the checkpoint with the lowest production evaluator MSE (#462).
6. **Strength gating.** Never promote from a 400-game screen or optimizer MSE:
   - Fresh trinomial SPRT `[0, 5]` (`alpha = beta = 0.05`, cap 10,000 games) or `>= 3,000` fixed-count paired games with 95% pair-level CI `> 0` (`5+0.05`, Threads=1, Hash 16, paired `noob_3moves.epd` on unseen seed/openings; native Windows or qualified WSL2).
   - No loss over `>= 400` games at `60+0.6` (native Windows; mandatory for endgame scaling, passed pawns, and king safety).
   - Run the #181 PGN post-processing pipeline (`sprt_pgn_pipeline.py` light mode + `release-sprt-analyze.py`) to archive paired/pentanomial CIs, color splits, and adjudication rates.
7. **Periodic simplification.** After accepted Track B batches, run Kind 3 non-regression SPRTs (`[-10, 0]` or `[-5, 0]`) to remove terms made redundant by retuned PSTs or non-linear mobility.
