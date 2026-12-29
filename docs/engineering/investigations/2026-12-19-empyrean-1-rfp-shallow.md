# Empyrean I: a shallow-depth reverse futility correction, tested once on new positions

Date: 2026-12-19. Plan: revision 5, slice S, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, committed (`1573d56d`) before any run. Tracking: #533.

## Summary

- **Rejected.** On 1,499 new mate positions, the correction finds 1,144 mates at 1,000,000 nodes against candidate C's 1,138 (19 gained, 13 lost, two-sided sign test p 0.38). It loses four mates in 3 that C finds, and the preregistered rule allows no such loss. As fixed in advance, this line of margin experiments stops here.
- **Its cost is lower than the rejected 63 cp correction's,** but its short-mate losses are not. Network bench to depth 13: 5,208,839 nodes (+15.5 percent on C), against 6,253,572 for the all-depth correction. Both lose exactly the same four mates in 3. All 13 of its losses are found at 10,000,000 nodes, so they come from a larger tree under a fixed budget, not from a pruned mate.
- **The registered gate stays failed.** S2 finds `src-3` at the 10,000,000-node re-search, which was not predicted. It still misses `mates-60`, which was predicted, and newly misses `mates-929`, which C finds. `mates-438` stays missed.
- **One independent replication came out of the references.** Candidate A, which keeps razoring on the network path, finds 58 fewer new mates than C (19 gained, 77 lost, p below 0.0001). That confirms the razoring change of the reliability fixes on positions nobody had searched before.

## Why this correction, and what was predicted

All 7 false network cuts of the earlier sample (`2026-12-19-empyrean-1-rfp-interventions.md`, B3) lay at remaining depths 1 and 2. That is also where 93 percent of the sampled cuts lay, because the sample came from 50,000-node searches. At depths 3 to 6 the network had 0 false cuts in 111, about what its overall rate of 0.46 percent predicts (0.5), so the depth pattern does not show that deeper cuts are safe.

The causal low-clearance cuts of the known misses are deeper. In `mates-60` they sit at depth 3, in `src-3` at depths 3 to 5. A depth-1-and-2 correction therefore could not remove any of them, and revision 5 recorded that prediction before the run. The experiment asked something narrower: whether limiting the 63 cp clearance to depths 1 and 2 keeps the earlier correction's coverage gain at a lower search cost, without its short-mate losses.

The threshold keeps the earlier derivation (the largest false-cut clearance plus 1). The depth limit is therefore the only difference from the rejected correction `2407f24f`, and no other value was tried.

## The correction

Commit `e68ae600` in the tag `archive/empyrean-rfp-shallow` (a local branch `fix/empyrean-rfp-shallow` until 2026-12-29), parent `0a1abb9d` (candidate C's production head). In `Searcher.canApplyReverseFutility`, a cut needs a clearance of at least 0 everywhere. Where the network scores the node and the remaining depth is 1 or 2, it needs at least 63. Classical, the endings Classical owns, and depths 3 to 6 keep their boundary. Three new tests in `ReverseFutilityTest` fix the boundary at 62 and 63 cp at depths 1 and 2, including the improving margin at depth 2, the unchanged boundary at depths 3 to 6, and Classical's. The first failed before the change and all pass after it. Network bench to depth 13: 5,208,839 nodes. Classical: 4,393,349, unchanged.

## New, independent positions

The last unused rows of `mates.tsv` were spent on the previous validation, so new positions were drawn with `pick9.py`'s own rule from its own source: `stage1-lichess-ladder-1p3m/stage1.csv`, SHA-256 `52ce9117...`, 1,300,000 rows of the Lichess evaluation database. `newset.py` repeats the rule unchanged: per pawn structure, the mate in 2 to 6 with the lowest salted hash, positions labelled in the earlier audit excluded. It confirms that the first 3,000 entries of the ordering equal `mates.tsv` byte for byte (14,516 mate structures are available). Entries 3,001 to 4,500 form the new set, so by construction no new position shares a pawn structure with any of the 3,000 used rows.

The overlap checks, run before any search, found no new position in `mates.tsv`, `pool.tsv`, the parity flips or the registered tactical positions. One was among the 2,000 parity positions, which B2 and B3 had used: entry 4,489 (`6rk/8/5n1B/3q4/4Q3/8/1P5P/5R1K b`, mate in 2). It was dropped, leaving 1,499 positions (`mates-new-clean.tsv`, SHA-256 `606650ec...`). Empyrean I may have seen some of these positions in training, as with every Lichess-derived set; that bears on the evaluator equally in every arm, not on the comparison of search changes.

## Results

Every arm used the registered harness (`ablation.py` over `step1.py`, unchanged): `go nodes 1000000` with the 20-second guard, a fresh process state per position, Hash 64, one thread, `StrictNnue`. The arms are C (`0a1abb9d`), S2 (`e68ae600`), and as references candidate A (`40da8fd2`) and the rejected correction (`2407f24f`). Every resource-intensive step ran alone under one lock.

| Arm | Mates found (1,499 known) | Against C: gained / lost | Sign test p | Mates in 3 or less lost | Network bench, depth 13 |
|---|---|---|---|---|---|
| C, candidate | 1,138 | | | | 4,511,289 |
| S2, depths 1 and 2 | 1,144 | 19 / 13 | 0.38 | 4 | 5,208,839 |
| 63 cp at every depth (rejected) | 1,148 | 30 / 20 | 0.20 | 4, the same four | 6,253,572 |
| A, razoring kept | 1,080 | 19 / 77 | below 0.0001 | 21 | 3,770,100 |

**Rule (frozen):** S2 finds at least as many mates as C (holds); loses no mate in 3 or less that C finds (**fails**: `new-61`, `new-631`, `new-986`, `new-1154`); network bench below 6,253,572 (holds); Classical's bench unchanged (holds). Rejected.

**Diagnostic, after the rule:** S2's 13 losses were searched again at 10,000,000 nodes, and all 13 were found. The four mates in 3 were found at depths 6 to 8 (81,089 to 449,899 reported nodes). The loss under the budget is the cost of the larger tree, as with the rejected correction's `mates-1506`.

**Registered set, S2:** 775 mates against Classical's 730 (gap -4.29 percent, sign test p 1.0; C had 771). Mates in 3 or less still missed after the re-search: `mates-438`, `mates-60`, `mates-929`. C's were `mates-438`, `mates-60` and `src-3`. S2 finds `src-3` at 10,000,000 nodes, through some indirect effect on the tree that was not traced, and loses `mates-929`, which C finds at 10,000,000. The gate fails either way.

## What this establishes

- A clearance requirement on the network path finds a few more mates at a fixed budget, but costs nodes. At 1,000,000 nodes that cost shows up as lost short mates, at every depth limit tried. Neither the gain (net 6 and net 10, both not significant) nor the losses decide whether it helps or hurts at a time control.
- The known misses `mates-60` and `src-3` are not reached by a depth-limited correction, as predicted. Their causal cuts are low-clearance cuts at depths 3 to 5, which the independent sample does not show to be unsafe.
- Margin experiments against these failures stop here, as revision 5 fixed. The remaining tactical question is the qualification policy (`2026-12-19-empyrean-1-tactical-policy.md`), not a further margin.

## Records

In `2026-12-19-empyrean-1-rfp-shallow-data/`:

- `newset.py` and `mates-new-clean.tsv`: the new positions and the script that draws and checks them.
- `run-s.sh`: the runs in their order.
- `records.zip`: the rows and every search record of the four arms, the registered run and re-search of S2, and the diagnostic re-search.
- `analyze.py` and `analysis.txt`: the figures above.
- `registered-stats-S2.json`: the harness's own registered statistics.
- `correction-e68ae600.patch`: the rejected change, without author lines.
- `SHA256SUMS`.
