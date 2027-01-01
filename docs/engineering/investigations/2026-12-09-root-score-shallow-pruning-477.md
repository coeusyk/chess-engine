# Root score of 3...b5 at depth 4: pruning at the last full ply (#477)

Date: 2026-12-09. Refs #477. Phase 23, External Strength Calibration (no engine behavior is changed by this write-up or by the test added with it).

Status on 2026-12-21: the investigation is complete and PR #478 is closed without a merge. Its original tip `25a3b63e` is kept as the tag `archive/root-score-soundness-478`. The test it added fails by design, so it is not part of the production suite. Its source and the source of the diagnostic probe are in the [data folder](2026-12-09-root-score-shallow-pruning-477-data/) as evidence files, which no build compiles. To run them, check out the tag. Issue #477 stays open for the mechanism, and no fix has been made or measured. The text below is unchanged from the PR, so "develop" in it means `a8fb334`.

## Question

Issue #477 records that an iterative-deepening search with move ordering and the production pruning reports `b7b5` at +223 for Black on `r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3` at depth 4 with `ATK_WEIGHT_QUEEN` 4. Pure alpha-beta gives +5 for `a7a6`, and a fresh depth 3 search after 3...b5 gives White +86. The issue asks where the 300 cp come from.

## Reproduction

The number is reproduced exactly (b7b5 +223, PV `b7b5 c4f7 e8f7 c3b5`), single thread, 1 MB private table, deterministic. It needs the constructor flags of the former `SearcherTest.moveOrderingReducesNodesComparedToDisabledOrdering`: `new Searcher(true, false, false, false, false, false)`, which turns off aspiration windows, null move, LMR, the futility and razoring group (reverse futility included) and check extensions, while the `SearchSwitches` features (LMP, SEE pruning, correction history, quiescence SEE, quiet history, delta pruning, singular extensions) stay at production values.

Two consequences for the wording of the issue:

- The statement that switching off NMP, RFP, RAZORING, FUTILITY, LMR, SINGULAR, CHECK_EXT or ASPIRATION does not remove the effect is true and uninformative for NMP, RFP, RAZORING, FUTILITY, LMR, CHECK_EXT and ASPIRATION, since the constructor had already disabled them. SINGULAR, PARTIAL_ROOT, Q_DELTA and QUIET_HIST were live, and switching any of them off leaves +223.
- With every constructor flag on and production switches, depth 4 gives `a7a6` +6 on this develop commit (depth 5: +9 against -17 for pure alpha-beta). The shipped search therefore does not print +223 here, although the same pruning rules run in it.

Depth 4, `ATK_WEIGHT_QUEEN` 4, constructor flags as above, one feature off at a time:

| Feature off | Best move | Score |
|---|---|---|
| none | b7b5 | +223 |
| LMP | a7a6 | +5 |
| SEE_PRUNE | g8f6 | -32 |
| CORR_HIST | g8f6 | -32 |
| Q_SEE | c6a5 | -21 |
| all features off (pure) | a7a6 | +5 |
| each of NMP, RFP, RAZORING, FUTILITY, LMR, SINGULAR, CHECK_EXT, ASPIRATION, PARTIAL_ROOT, Q_DELTA | b7b5 | +223 |

PR #468 (`fix/improving-ply2`, the `improving` flag read from the unset `staticEvalStack[0]`) was applied on top of develop: the result is still b7b5 +223. In the trace every node on the relevant lines has `improving` false for a legitimate reason, and the ply 2 nodes cut on their first move.

## Trace

A temporary print instrumentation of `alphaBeta` and `searchRoot` (not committed) logged the root move b7b5 in the depth 4 iteration. It is the 18th root move (index 17), with root window [-32, +inf).

Ply 1 (White to move after 3...b5), zero window [31, 32] from the root's null-window probe. Scores are from White's side:

| Move | Score | Note |
|---|---|---|
| 4.Nxb5 | -230 | first move, TT move |
| 4.Bxb5 | -344 | |
| a3, d3, Qf3, d4, f3 | -373, -360, -420, -333, -441 | the five quiet moves LMP still lets through at depth 3 (count 5) |
| 27 further quiet moves | pruned by LMP | |
| 4.Bxf7+ | -223 | losing capture, but it gives check, so it is exempt from SEE pruning |

The ply 1 node stores UPPER_BOUND -223 at depth 3. The root sees 223 above its alpha (-32), so it re-searches with the full window. The PV node at ply 1 searches every move again and returns an exact -223 (all other moves between -230 and -474). Bounds, table stores and the root re-search behave correctly. The root's +223 is an exact result of the search, so the error is inside the subtrees.

Ply 3 after 4.Nxb5 a6 (White to move, effective depth 1, non-PV, knight on b5 attacked by the a6 pawn). Move order: d2d3 (killer, 900000), a2a3 (killer, 800000), d1f3 (history 1560), c2c3, b5a7, b5d6+, b5c3, b5a3, ... LMP at depth 1 with `improving` false keeps two quiet moves. The two killers, which do nothing for the knight, take both slots. Qf3, the quiet retreats Nc3 and Na3 and the remaining quiet moves are pruned. The searched moves are d3 (-318), a3 (-290), Nd6+ (-313, a check), Nxc7+ (-230, a check) and Bxf7+ (-301). Best is -230, so ply 2 reports +230 for 4...a6 and the ply 1 node reports 4.Nxb5 as -230. With LMP off the same ply 1 move returns +9.

Ply 3 after 4.Bxb5 a6 (bishop attacked). The same two killers use the quiet budget. Every bishop retreat (Ba4, Bc4, Bd3, Be2, Bf1) is pruned by LMP. 5.Bxc6 (ordering score -100010, so SEE -10) and 5.Bxa6 are dropped by SEE pruning, which applies at depth 2 or less in non-PV nodes unless the move gives check. SEE rates Bxc6 as -10 because the piece values are bishop 330, knight 320 and the d7 pawn recaptures. The fresh search plays exactly this move (`Bxb5 a6 Bxc6`). The searched moves score -348 and -344 (quiescence takes the bishop), so ply 3 returns -344. With SEE pruning off the same ply 1 move (4.Bxb5) returns +82.

b5 is overvalued only when both White replies are refuted in this way at the same time. Turning off either LMP or SEE pruning repairs one of them, and the other reply then scores +82 or +9 for White, which is enough to keep b5 from being preferred.

## The other two features named by the issue

CORR_HIST. The correction history changes the static evaluation used for the `improving` flag, and `improving` selects the LMP count (2 against 5 at depth 1). With CORR_HIST on, the ply 1 evaluation after 3...b5 is raw 83 and corrected 115, and the ply 3 evaluation after 4.Bxb5 a6 is raw 107 and corrected 90, so `improving` is false and the count is 2. With CORR_HIST off the same ply 3 node reads 107 against 83, `improving` is true, the count is 5, Ba4 and Bc4 are searched and 5.Bc4 returns +83 for White.

Q_SEE. Turning it off changes the 4.Nxb5 line (-230 becomes -75) and leaves 4.Bxb5 at -344. In the 4.Nxb5 a6 5.Nxc7+ Qxc7 subtree, quiescence with the SEE filter drops Bxf7+ and Bxa6 (SEE -230 each, and Bxf7+ gives check). Without the filter the leaf value after 5.Nxc7+ moves from 230 to 75 for Black. Why the evaluation after the dropped capture is so much better for White was not traced further (the weight-4 king-zone terms are the likely source, since Bxf7+ Kxf7 exposes the king). The filter therefore changes how bad the already broken ply 3 result is, and the broken result itself comes from the pruned retreats. Quiescence does not hide a recapture here.

Neither CORR_HIST nor Q_SEE was traced beyond these two subtrees. The remaining root moves (0 to 16) also run through LMP, history and killers before b5 is reached, and the killers d2d3 and a2a3 at ply 3 come from those moves, so the exact set of lines that rescue or fail to rescue b5 depends on that state.

## State carried across iterations

The issue could not say why only the iterative search is wrong. A fresh search from the child has no killers at ply 3, no history scores and no correction values from the other 17 root moves. In the trace the two killers at ply 3 are the moves that consume the LMP budget, and the correction values decide `improving`. A search of the child alone starts with empty tables and its ordering does not put two irrelevant killers first.

## Not causes

- The table. Entries probed at the nodes of this line are too shallow to cut (`ttUse=null` at ply 2 and ply 3), and the only reuse is the move hint.
- A fail-high or fail-low kept as an exact score at the root. The ply 1 zero-window fail low is re-searched, as described above.
- A node that returns after pruning all of its moves. LMP needs a searched move first (`bestScore` above the mated range), and the late moves are the only ones skipped.
- The ply 2 `improving` defect of #468.
- A SEE sign error. The sign convention is consistent. Bxc6 is -10 with the current piece values.

## Sensitivity to the LMP counts

A sweep of the six LMP counts (non-improving 2/3/5 and improving 5/7/11 on develop) raised together with the depth 1 base `k` (counts k, k+1, k+3 and k+3, k+5, k+9): k = 2 gives +223, every k from 3 to 12 gives +5 with `a7a6`. This shows how narrow the margin is on this position. It is not a recommendation to change the counts.

## Remedies (not implemented)

The mechanism is the combination of LMP and SEE pruning at the last full ply, ordering by killers that are unrelated to the position, and a quiescence that stands pat after the attacked piece is lost. Every candidate fix changes a pruning rule or its threshold, so each one changes the tree and needs an SPRT. None was implemented.

- Do not let LMP prune the quiet moves of a piece that is attacked by a lower-valued enemy piece, or that is otherwise hanging.
- Do not count killers and the TT move against the LMP budget (`quietsSeen`), which changes the budget from 2 quiet moves to 2 non-exempt quiet moves.
- Treat equal-value minor piece trades (bishop 330, knight 320) as non-losing in the SEE pruning decision, or give SEE pruning a small margin.
- Revisit `LMP_COUNT_1` through `LMP_COUNT_3` in the SPSA set (the sweep above is not a measurement of strength).

A production against pure alpha-beta soundness check over a position set at depths 3 to 5, as the issue suggests, would find this class. `RootScoreSoundnessTest` covers this one position.

## Test

`RootScoreSoundnessTest.productionPruningStaysWithinMarginOfPureAlphaBeta` asserts that the depth 4 score with production switches is within 150 cp of pure alpha-beta for the position above. It is red on develop (223 against 5). `switchingOffAnyOneOfTheFourNamedFeaturesRestoresTheScore` passes on develop and pins the attribution (LMP off 5, SEE_PRUNE off -32, CORR_HIST off -32, Q_SEE off -21, each within the margin of the pure +5). The margin is a soundness bound of about half the observed gap, and was not tuned.

## Limits

One position and one evaluation weight were traced. The weight-0 depth 6 case of the issue was not traced. Whether the same effect decides real moves in play is open (the shipped flag set gives +6 here).

## Shipped-default check (2026-12-10)

The bounded check named in #477 section (c) was run on this branch (base `a8fb334`). The later search changes on develop up to `e7dedb9` (#471 and #473) were qualified node-identical, with 4,439,253 bench nodes on both, so the result applies to develop's search.

`ShippedDefaultSoundnessProbe` (diagnostic, asserts nothing) searched 32 positions at depths 3, 4 and 5 with a cold table: the 31 bench positions and the #477 position. Each position was searched in three ways:
- the shipped search: `new Searcher()`, production switches, `ATK_WEIGHT_QUEEN` 0
- pure alpha-beta, with move ordering on and every switch off
- pure alpha-beta restricted at the root to the shipped move

The rows are in `2026-12-09-root-score-shallow-pruning-477-data/probe-477-shipped-default.tsv` (96 rows, SHA-256 `be4645e07fd1c63a...`). Command, run on one core at the lowest priority:

    nice -n 19 taskset -c 15 mvn -o -B -q -pl engine-core -Dtest=ShippedDefaultSoundnessProbe -Dsurefire.failIfNoSpecifiedTests=false test

| Depth | Same move as pure alpha-beta | Median score gap | Largest absolute score gap | Largest move loss under pure alpha-beta |
|---|---|---|---|---|
| 3 | 27 of 32 | 0 | 78 | 24 |
| 4 | 26 of 32 | 0 | 154 | 66 |
| 5 | 26 of 32 | 0 | 93 | 18 |

- **Largest score gap.** Bench position 30 at depth 4: +154, on the same move as pure alpha-beta. It becomes -93 at depth 5.
- **Largest move loss.** Bench position 2 (Kiwipete) at depth 4: 66 cp. At depth 5, pure alpha-beta itself chooses the shipped move d5e6.
- **The #477 position.** The shipped search gives g8f6 -10, a7a6 +6 and a7a6 +9 at depths 3 to 5, so the +223 of the test flag set does not appear.

On this set the shipped defaults show shallow-depth score noise, which resolves at the next depth, and no persistent move-choice error of the #477 kind. The mechanism traced above is real for the test flag set, and the shipped search runs the same pruning rules. A shipped-default error that decides moves was not found, so no pruning change is justified by this evidence. The limits are 32 positions, depths up to 5 and a cold table. Game depths and warm tables were not covered.
