# Changelog

All notable changes to **Vex Chess Engine** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [0.8.0] - Unreleased

The kinds of evidence below are kept apart: one accepted SPRT against the published 0.7.0, behavior-preserving speed measurements on identical search trees, and one search change with its own non-regression test. Elo from a test that stopped at an SPRT boundary is biased upward and means "above the lower bound", not a size.

### Highlights

- Against the published 0.7.0, a native Windows SPRT (5+0.05, one thread, Hash 16, bounds [0, 5], alpha = beta = 0.05) accepted H1 after 439 games: 200 wins, 76 losses, 163 draws, +100.9 +/- 26.2 Elo. The test stopped early at its upper boundary, so the figure is an early-stopped estimate that overstates the effect. It does not attribute the gain to any single change.
- A development build with the speed changes below, measured before the PV node change (#453), reached a fixed depth 1.565 times as fast as 0.7.0 at depth 13 and 1.597 times as fast at depth 16, on identical search trees (paired native time ratios 0.639 and 0.626).
- The 0.8.0 release jar itself, against the published 0.7.0 jar: paired native `--bench` (31 positions, depth 13, one thread, Hash 16), 7 alternating rounds, median time 10,010 ms against 15,518 ms, a median ratio of 0.650 (1.54 times as fast). This includes the PV node change, so the trees differ slightly (4,439,253 nodes against 4,466,430) and the figure is time to depth, not a strength result.
- Classical evaluation stays the default. NNUE is optional and is not claimed to be stronger.

### Search speed (behavior-preserving, node counts unchanged)

- Legal moves are filtered directly instead of by making and unmaking every pseudo-legal move (#425): native time to depth 13 ratio 0.854 on the same nodes.
- Static exchange evaluation works from bitboards (#431): native ratio 0.885.
- Pieces are looked up by square from an index (#434).
- Pruning decisions are made before the move is played (#420, ratio 0.944), a sole legal capture is no longer pruned on a stale score (#419), and the clock is read once per 1,024 stop polls (#421, ratio 0.981).

### Search change

- A PV node no longer takes an exact transposition-table cutoff inside its window (#453). It is the only change in this release that alters the fixed-depth search: the 31-position bench at depth 13 searches 4,439,253 nodes against 4,466,430. Native time to depth median ratio 0.991 against the develop before it, and a non-regression SPRT under bounds [-10, 0] accepted H1 after 1,280 games (qualified WSL2).

### Time management and UCI

- The soft time limit no longer stops the first iteration (#427). The engine warms up at `isready` and enforces the hard limit inside depth 1 (#438).
- A bare `go` searches until `stop` (#448), and `go mate N` is supported (#451). Both were known limitations of 0.7.0 (#268).

### Tuning and test support (no change to default play)

- `--param-overrides` fails closed on an unknown, malformed or out-of-range key (#417). It also accepts 21 named search constants (#452) and the isolated and doubled pawn terms (#460), whose production values are unchanged.
- Search features can be switched off for experiments by a fail-closed system property (#436). The default search is unchanged.

### Known limitations

- A draw by repetition against the game history can be carried through the transposition table into another path (#287, open).
- Reverse futility pruning gives up some mate-finding at equal time (measured for 0.7.0, unchanged).
- The SPRT result and the speed ratios are single measurements on one host and one time control.

### Runtime and use

- Requires Java 21 or newer. Download engine-uci-0.8.0.jar from the GitHub release assets and launch it with java --add-modules jdk.incubator.vector -jar engine-uci-0.8.0.jar. A UCI client can send uci and isready; the engine answers with uciok and readyok.
- Classical evaluation is the default. NNUE users can select EvalType=NNUE and set EvalFile to a compatible network.

## [0.7.0] - 2026-12-06

The kinds of evidence below are kept apart on purpose: accepted SPRT strength results, bounded non-regression screens, behavior-preserving performance measurements, and the cumulative comparison against 0.6.0. Elo figures from a test that stopped at an SPRT boundary are biased upward and mean "above the lower bound", not a size.

### Highlights

- Cumulative strength against 0.6.0: a 2,000 game fixed count match (5+0.05, paired openings) scored 76.15 percent, an estimated +201.7 Elo with a paired 95 percent interval of +188.0 to +215.9. It is one match, it depends on its adjudication settings, and it does not attribute any gain to a single change (details in "Cumulative comparison against 0.6.0").
- Fixed-depth speed: the median time to depth 13 on the 31-position bench fell from 62,585 ms to 15,329 ms (about 4.08 times sooner, median ratio 0.243), with 4,466,430 nodes against 21,713,284. The searches differ by design, so this is not a strength result.
- Classical evaluation stays the default. NNUE is optional and is not claimed to be stronger.
- Two candidates were screened and left out (#377 and #386, see "Candidates screened and not included").

### Search strength (accepted SPRT results)

- Reverse futility pruning for non-PV nodes (#351). H1 accepted at 979 games under bounds [0, 5] (W402 L258 D319, +51.5 +/- 18.0 Elo, LLR 2.96). Cost: in an equal-time test on positions with known mates it found fewer of them (14 down to 7 of 43 on the first sample, 9 down to 7 of 41 on a disjoint holdout). A depth cap did not hold up on the holdout and a threat-aware guard was not built.
- Persistent shared-row quiet history with bounded updates and a malus (#352). H1 accepted at 2,390 games under bounds [0, 5] (+21.3 +/- 11.1 Elo, LLR 2.95), measured against the branch that already had reverse futility pruning.
- Late move pruning of quiet moves at depth 3 and below (#372). H1 accepted at 1,567 games under bounds [0, 5] (W554 L416 D597, +30.7 Elo with a 95 percent interval of +17.2 to +44.3, LLR 2.96), against the develop that already had the two changes above. The archive validates as a complete boundary with no time losses, illegal moves or disconnects.
- All SPRTs ran on native Windows at 5+0.05 with six concurrent games, one thread per engine and paired openings.

### Time management and search correctness (bounded screens, no gain claimed)

- The best move stability scale of the time manager compared moves by object identity, so it never saw a stable move. It compares squares and reaction now (#380). A 2,000 game screen against the develop before it passed its predeclared rule: +17.4 Elo observed with a standard error of 6.2, threshold -10.2.
- When the hard time limit cuts an iteration, the search returns the best move of that cut pass if its score is exact, meaning strictly inside the window the pass used and not a mate or tablebase score. Otherwise it falls back to the last completed depth, as before (#383). A 2,000 game screen passed: +2.4 Elo with a standard error of 6.0, threshold -9.8.
- Quiescence big-delta pruning no longer prunes nodes that can promote (#378, issue #267). A 1,000 game screen passed: -5.6 Elo with a standard error of 8.6, threshold -14.1. The depth 13 bench searches 4,344,521 nodes against 4,269,228 before it, because it prunes less.
- King safety no longer softens an open file penalty when the kings stand on opposite flanks (#387, issue #278). The 75 percent discount was applied to the sum of the pawn shield bonus and the open file term, and the open file term is a penalty, so an attacked king with open files next to it could score up to 34 cp better. Only the shield bonus is discounted now, in the engine and in the tuner's copy, with no weight changed. A 1,000 game screen passed: +13.9 Elo with a standard error of 8.4, threshold -13.7. The depth 13 bench searches 4,466,430 nodes against 4,344,521 before it, and the paired native time to depth gate passed with a small margin (median ratio 1.0273 against the 1.03 warn line, slower in six of seven rounds).
- A screen can only detect a large regression. A pass here means no large regression was detected. It is not a measured gain and does not show the change is neutral, and the figures above are observations of one run each.

### Candidates screened and not included

- The two evaluation corrections of #278 were first screened as one candidate (#377). It failed its 1,000 game screen against the develop before it: W269 L343 D388, -25.8 Elo with a standard error of 8.6, threshold -14.2. It was closed without merging.
- The two halves were then screened one at a time with the weights unchanged. The opposite-flank shelter correction passed and is included (#387, above). The rook-behind-passer correction passed alone on the develop before the shelter correction (-2.8 Elo, standard error 8.4, threshold -13.8), but its final screen on top of the shelter correction failed: W262 L332 D406, -24.4 Elo with a standard error of 8.5, threshold -13.9 (#386). It is not included, was not retuned and was not tested further. The screens do not show why it lost: an interaction between the two corrections is one possible reading and a bad draw in one of the screens is another.

### Performance (behavior-preserving, node counts unchanged)

- The transposition table probe reads a packed word and no longer allocates an entry (#368): allocation per node dropped from 32.15 to 13.63 bytes on WSL2, same nodes, moves and scores. On native Windows the paired time to depth was level (median ratio 1.008), so this is an allocation result and not a speedup.
- The stalemate check of reverse futility pruning answers from the first legal move found and no longer generates every move (#371): median native time to depth ratio 0.766 on the same nodes.
- Terminal nodes are scored from the check state without a move generator (#323), and the Classical evaluator got quick-win optimizations (#349, paired native benchmark evidence under `tools/measure-277/`). The NNUE clipped-ReLU output dot product is vectorized (#313): about 65 percent faster to depth 13 on the same net and node counts in the two clean rounds (WSL2, relative).
- Late move pruning also cut native time to depth by 28.3 percent against the develop before it (median ratio 0.717, 4,269,228 nodes against 5,001,063). That is a consequence of the pruning, which changes the search, and the strength evidence is the SPRT above.
- Releases are gated on the paired native time to depth of the production bench against integrated develop (`docs/engineering/performance-regression-gates.md`). NPS is a diagnostic only.

### Correctness and protocol fixes since 0.6.0

- Search: checkmate scores above the fifty-move draw and terminal roots stay complete (#282); static exchange evaluation is pin-aware (#283); fifty-move and evaluator-specific scores stay out of the shared transposition table (#286); table entry age is an unsigned distance (#288); mate-range table score cutoffs are rejected (#337, from issue #287, which stays open); `alphaBeta` cannot index past MAX_PLY (#295); search history and game age are preserved across moves (#258).
- UCI: exactly one `bestmove` per `go`, `go infinite` and ponder are held until `stop` or `ponderhit`, and the ponderhit race is fixed (#268); ponderhit keeps the original move budget, and pre-search time is charged to the first move's budget; `go nodes N` runs a fixed-work search.
- Evaluation, books and tools: the king-safety table index is clamped (#311); Polyglot castling moves load correctly; the API returns HTTP 400 for malformed FEN. The Texel tuner now matches the production evaluator and is pinned to it by a parity test. Match tooling gained a Linux launcher, a fixed-count launcher with prepared records and provenance, completion validation and a graceful stop with a valid interrupted-run archive.
- NNUE (optional, Classical stays the default): int16 accumulator overflow and QA and bias bounds are validated (#264), float32-versus-quantized parity validation and bit-exact Python quantized inference were added (#265), and `StrictNnue` is an opt-in mode for NNUE experiments (#331). NNUE stays optional and is not the default.

### Cumulative comparison against 0.6.0

The release candidate (`engine-uci-0.7.0.jar`, built from develop `493ef8d`, SHA-256 `fab27bfb79c63fa01792b38288f97117eee35b7521f730c5bd9300d964586225`) was played against the published `engine-uci-0.6.0.jar` (SHA-256 `e16163b8fe6f8278161db0d9220883c5d49a4814df0d81f7a6cad901c07cf4e7`) in a fixed count match of 2,000 games. It has no SPRT and no stopping rule. Native Windows, 5+0.05, concurrency 6, one thread per engine, Hash 16, Classical evaluation, seed 711, paired openings (1,000 opening pairs, each played with both colors), 4 plies from `noob_3moves.epd`. The archive validated as COMPLETE_CAP with no abandoned, unterminated or orphaned games.

- Result: 1,231 wins, 185 losses, 584 draws, a score of 76.15 percent, an estimated +201.7 Elo for 0.7.0. The paired 95 percent interval is +188.0 to +215.9 (standard error 7.1 Elo), and the per-game interval is +188.1 to +215.8.
- 1,416 of the 2,000 games were decided and 1,360 of those by adjudication, so the figure depends on the adjudication settings of the match as well as on play to the end (cutechess `-resign movecount=5 score=400` and `-draw movenumber=40 movecount=8 score=10`). There were no time losses, illegal moves or disconnects.
- This estimates the cumulative difference between these two builds in this one match. It does not attribute any of it to a single change, and Elo between two versions of one engine at this time control does not carry over to other time controls, hardware or opponents.
- Time to depth, paired native `--bench` (31 positions, depth 13, one thread, Hash 16), 7 alternating rounds against the published 0.6.0 jar: median time 15,329 ms against 62,585 ms, a median ratio of 0.243. The searches are different, so the node counts differ by design (4,466,430 against 21,713,284) and nodes per second is lower for 0.7.0 (0.84 times). The time result says the engine reaches depth 13 sooner, and it is not a strength result.

### Known limitations

- `go mate N` and the semantics of a bare `go` are not fully handled (#268 stays open for them).
- Reverse futility pruning gives up some mate-finding at equal time, as measured above.
- The cumulative Elo and the time to depth reported in this section are single measurements on one host and one time control, not guarantees for other conditions.

### Runtime and use

- Requires Java 21 or newer. Download engine-uci-0.7.0.jar from the GitHub release assets and launch it with java -jar engine-uci-0.7.0.jar. A UCI client can send uci and isready; the engine answers with uciok and readyok.
- Classical evaluation is the default. NNUE users can select EvalType=NNUE and set EvalFile to a compatible network.

## [0.6.0] — 2026-10-11

### Search correctness and performance

- Phase 21 derives PV-node identity from the active alpha-beta window and applies zero-window probes with full-depth verification and PV-owned re-searches. Regression coverage includes root fail-high, singular-search bounds, LMR verification, and legal PVs.
- Other search fixes address a lock-free transposition-table read race, per-ply move-order metadata, singular-search result semantics, root fail-high termination, and quiescing SMP helpers before table mutations.
- Native fixed-depth Stage 5 passed its throughput gate with a 12.6234% median elapsed-time improvement.

### Evaluation and engine tooling

- Added optional NNUE evaluation through the EvalType and EvalFile UCI options. Classical evaluation remains the default.
- Expanded the reproducible self-play and VSPR training-data pipeline, with corpus and run-manifest validation.
- Hardened shared transposition-table and helper-thread behavior for SMP searches, with additional regression and qualification coverage.

### Strength qualification

- Stage 6 accepted H1 under SPRT bounds [0,10] with alpha = beta = 0.05 after 13,118 scored games: 4,080 wins, 3,829 losses, and 5,209 draws. LLR was 2.97; estimated Elo was +6.6 +/- 4.6. H1 acceptance does not prove a minimum +10 Elo gain.
- The first attempt's setup fault and missing records leave its exact failure and any unrecorded outcomes unreconstructable. The maintainer's retrospective statement and accepted limitation are documented in the [Phase 21 closure](docs/architecture/research/phase21-closure.md).

### Runtime and use

- Requires Java 21 or newer. Download engine-uci-0.6.0.jar from the GitHub release assets and launch it with java -jar engine-uci-0.6.0.jar. A UCI client can send uci and isready; the engine answers with uciok and readyok.
- NNUE users can select EvalType=NNUE and set EvalFile to a compatible network. The standard UCI workflow and Classical default remain available.

## [0.5.7] — Phase 14: Eval Optimization — 2026-07-03

### Search — SPRT-Validated Strength Gains

- **A-4 Aspiration window delta** (#173): `ASPIRATION_INITIAL_DELTA_CP` changed from 50 → 25.
  SPRT H1 at +156.2 Elo (TC 60+0.6, 185 games, LOS 100%). Bracket-verified: 25cp beats 40cp
  beats 75cp, confirming the global optimum in the tested range. Largest single-change Elo
  gain of the phase.

### Search — No-Change Validated

- **A-5 Contempt** (#174): Asymmetric draw-contempt implemented — avoids repetition/50-move
  draws when the side to move holds a >150cp advantage, accepts them when losing by the same
  margin — exposed via `EvalParams.CONTEMPT_THRESHOLD`/`CONTEMPT_VALUE`. Isolated SPRT
  (`phase14-a5-contempt`, 871 games) returned H0 at −16.8 ±16.8 Elo, LOS 2.5% — a clean,
  decisive regression at TC 60+0.6. `UciApplication`'s `Contempt` UCI option default reverted
  50 → 0; the constants and `Searcher.contemptScore()` logic remain available via
  `setoption Contempt <cp>` for opponent-specific or CLOP tuning.

### Evaluation — Correctness Fixes

- **Eval asymmetry fix** (#183): Corrected a White/Black scoring asymmetry traced to
  `PIECE_ATTACKED_BY_PAWN_MG` applying from the wrong perspective and opposite-flank
  king-shield over-suppression. SPRT confirmed neutral (H0, +0.1 ±4.1 Elo, 14,218 games) — a
  correctness fix shipped regardless of Elo, not a strength change.
- **`backwardPawnCount` fix**: corrected double-counting caused by an incorrect pawn-support
  mask; now excludes isolated pawns and uses the correct support-square mask.
- **`PIECE_ATTACKED_BY_PAWN_MG` taper**: full weight in the opening/middlegame, tapers to zero
  below 20% phase; made colour-relative (symmetric) as part of the eval-asymmetry fix.
- **Opposite-flank king-shield scale**: `OPPOSITE_FLANK_SHIELD_SCALE` changed 50 → 75
  (defender side only) — corrects over-suppression of attacking urgency when kings castle to
  opposite flanks.
- **`SAFETY_TABLE` extension** (18 → 32 entries, cap 50cp → 160cp): fixes a zero-gradient
  saturation region (attacker weight `w ≥ 17`) that made `ATK_WEIGHT_ROOK`/`ATK_WEIGHT_KNIGHT`
  values above the old cap indistinguishable to the Texel tuner. Pure eval-table extension —
  indices 0–17 are byte-identical, no behavior change at existing attacker-weight levels.
- **`KING_SAFETY_SCALE` gradient wiring** (#180): fixed a tuner-only bug where parameter [830]
  received zero gradient every iteration (missing term in
  `PositionFeatures.accumulateGradient()`). No engine behavior change — tuner-only fix.
- **Passed-pawn rank bonuses** wired into `EvalParams` (tunable at runtime; defaults unchanged).

### Evaluation — Texel Tuning (All Deferred, No Elo Gain)

Three parameter-group retuning attempts on the 703k-position `quiet-labeled.epd` corpus, all
showing the same pattern: trains fine, validation MSE regresses, and (where SPRT-tested) real
Elo is negative.

- **A-1 King safety** (#170): 4 attempts across the phase (1 SPRT'd, 3 diagnostic-only).
  Final attempt (post-`SAFETY_TABLE` fix): val MSE +5.6% vs. baseline;
  `ATK_WEIGHT_BISHOP`/`ATK_WEIGHT_QUEEN` gradient-dead due to corpus coverage gaps for
  bishop/queen king-zone attack positions. Deferred to Phase 15 pending corpus seed
  augmentation.
- **A-2 Mobility** (#171): val MSE +3.5% vs. baseline despite clean Fisher coverage on all 8
  mobility parameters. LR-overshoot hypothesis tested (4× LR reduction) and falsified —
  converges to the same point regardless of learning rate. Deferred as inconclusive; hand-tuned
  values likely near a local optimum for this corpus.
- **A-3 Pawn structure** (#172): val MSE +4.29% vs. baseline with clean Fisher coverage,
  ruling out corpus starvation. Third and cleanest confirmation of the pattern.
- **Task 14.7 (WDL self-play pilot)**: investigated as a direct test of the
  corpus/gameplay-distribution-mismatch hypothesis; deferred indefinitely without generating
  fresh self-play data. Uncovered two prior undocumented self-play-WDL failures in this
  project's history (Phase 12/13): a −465 Elo material-collapse regression from an
  under-sized/biased corpus, and a silently-broken WDL loader that produced a fake "tuned"
  result. Superseded by planned NNUE work (Phase 17).

### Tuner Infrastructure / Diagnostics

- **`Evaluator.explainEval()` + UCI `eval` command**: per-term evaluation breakdown for manual
  diagnosis.
- **NPS baseline re-established** on native Windows: **328,623 NPS** (was 316,964 NPS,
  now superseded). Node count on the 31-position/depth-13 bench suite shifted ~24%
  (101,771,086 → 77,265,370 nodes) as a direct consequence of the eval changes above shifting
  move ordering and pruning cutoffs — not a measurement artifact (deterministic and identical
  across both WSL2 and native-Windows runs). New regression gate floor: **312,192 NPS**
  aggregate (native Windows only — WSL2 is never a valid NPS gate).

---

## [0.5.6] — Phase 13: Tuner Overhaul — 2026-04-19

### Search — SPRT-Validated Strength Gains

- **C-2 LMR divisor** (#148): `LMR_LOG_DIVISOR` changed from 2.0 → 1.7.
  SPRT H1 at +41.6 Elo (TC 10+0.1, 236 games). Largest single-change Elo gain
  in Phase 13.
- **C-4 Singular extension margin** (#153): `SINGULAR_EXTENSION_MARGIN` changed
  from 0 → −10. SPRT H1 (TC 10+0.1).
- **C-5 Null-move depth threshold** (#147): `NULL_MOVE_DEPTH_THRESHOLD` changed
  from 3 → 4. SPRT H1 (TC 10+0.1).
- **C-6 Correction history resize** (#165): Correction history grown to 4096
  entries with `key >>> 52` addressing and `min(GRAIN, depth * 16)` weight
  formula. SPRT H1 (TC 10+0.1).

### Search — No-Change Validated

- **C-1 Aspiration window** (#153): Delta values 25, 40, 75 all failed H1 vs.
  current delta=50. No change applied.
- **C-3 Futility margin** (#136): `FUTILITY_MARGIN_DEPTH_1` values 125 and 175
  both H0 vs. current 150. No change applied.

### Evaluation — CLOP Tuning

- **CLOP king-safety params** (#142): Two-phase CLOP tuning (queen-only, then
  K/B/R/H) at TC 1+0.01. Final baked values: `ATK_WEIGHT_QUEEN=0`,
  `ATK_WEIGHT_KING=6`, `ATK_WEIGHT_BISHOP=2`, `ATK_WEIGHT_ROOK=12`,
  `HANGING_PENALTY=40`.
- **Engine-tuner formula mismatch fixed** (#166): Engine used `w²/4` (unbounded
  quadratic) for king-safety penalty; tuner used `SAFETY_TABLE` (piecewise-linear,
  capped 50 cp) × `KING_SAFETY_SCALE/100`. Fix aligns engine to use
  `SAFETY_TABLE` + `KING_SAFETY_SCALE`. SPRT H1 accepted at 84 games (TC=100+1):
  +75.6 ±56.9 Elo, LOS 99.5%. The `w²/4` formula was actively miscalibrated
  (over-penalising high attacker counts), suppressing engine strength.

### Evaluation — B-Track Texel Tuning

All three B-track group tuning experiments returned H0 and are deferred to
Phase 14 for re-evaluation with the corrected formula:

- **B-1 King safety scalars** (#166 → #170): H0 at −9.0 Elo (540 games).
- **B-2 Pawn structure scalars** (#168 → #172): H0 at −12.9 Elo.
- **B-3 Mobility scalars** (#167 → #171): H0 at −15.8 Elo.

### Performance

- **Merged eval loop** (#145): Combined mobility and king-safety attack BB
  computation into a single pass, eliminating ~50% redundant sliding-piece
  attack generation.
- **Branchless hangingPenalty** (#147): Removed per-piece loop and dead code
  in D-2/D-3 hanging penalty computation.
- **NPS baseline**: 340,144 NPS aggregate (Ryzen 7 7700X, BenchMain depth 10).

### Tuner Infrastructure

- **Quiet-labeled EPD corpus** (#140): Replaced self-play corpus with
  `quiet-labeled.epd` as primary Texel tuning base.
- **Stockfish eval regression mode** (#141): WDL labels replaced with static
  eval scores via `sigmoid(sf_cp / 340.0)` conversion.
- **Logarithmic barrier method** (#134): Fixed PST absorption of scalar eval
  weights using log-barrier constraints.
- **Block coordinate descent** (#133): Two-phase diagnostic freeze-PSTs mode
  to isolate scalar from PST parameter interactions.
- **D-optimal corpus augmentation** (#135): Coverage audit + targeted FEN
  generation for under-represented features.
- **SPRT statistical corrections** (#136): Bonferroni adjustment and batched
  H1 scaling for multiple hypothesis testing.
- **L-BFGS optimizer** (#137): Full re-tune with L-BFGS optimizer transition.
- **Post-run validator** (#143): Three-gate validator (convergence audit,
  param sanity, 100-game smoke test) before params go to SPRT.
- **Coverage audit CSV** (#150): A-1 coverage audit writes per-parameter
  activation counts.
- **Coverage threshold recalibration** (#163): A-2 STARVED threshold
  recalibrated for quiet-labeled corpus.

### Bug Fixes

- **Q-search check-giving quiet moves** (#138): Fixed horizon blindness on
  mating combinations — mating-threat leaf extension at depth 0.
- **D-2 king-ring pre-filter** (#152): Pre-filter incorrectly suppressed
  hanging penalty for distant sliding pieces. Removed.
- **Corpus script fix** (#146): Script stored pre-computed sigmoid WDL instead
  of raw SF centipawn values.
- **Search regression suite** (#144): Replaced Stockfish-agreement checks with
  self-consistency and EPD suite validation.
- **Pre-existing test failures** (#164): Resolved stale EvalParamsTest and
  GradientDescentTest expectations after CLOP partial revert.

### Tooling

- SPRT harness (`sprt.ps1`): Added `-Tag`, `-TC`, `-Concurrency`,
  `-EngineThreads`, `-MinGames` parameters. Tees stdout to `.log` file.
- Per-group SPRT scripts: `run_c1_sprt.ps1` through `run_c6_sprt.ps1`.
- Opening book: All SPRTs now use `tools/noob_3moves.epd` (EPD, random order).
- `apply-tuned-params.ps1`: Updated for safety-table formula.

---

## [0.5.5] — Phase 12: Data Pipeline

_See previous release for details._
