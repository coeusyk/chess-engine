# Follow-up: does the pawn index of the correction history carry information?

Written on 2026-12-25 after the first study (`plan.md`) was analysed and before any follow-up log or control existed. The first study's verdict (saturation benign, no repair candidate) is not reopened.

## Why

The constant control of the first study predicted about as well as the table. That constant was fitted afterwards to a judge that sits a median 65 to 72 cp above the raw value, so the comparison says little about the index. The question here is whether the value the table serves depends on reading the right key.

Seen before writing this plan: every number of the first study, including M1 within 200 cp for `present`, `const` and `none`. Never computed: `global` and `shuffled`.

## Data

- Fresh positions, seed 20261226, none of the 128 of the first study: 160 per kind, 640 in all. Opening, middlegame and endgame come from the same files with the same limits. The WAC positions are used up, so tactical is every short mate of `mate_2_3_50.epd` that the first study did not use, filled to 160 from `mates-1001-1500.fens` (investigation of 2026-12-19). Nothing is fitted, so there is no fit and held-out split: every position is a test position.
- Same patch, node budget (200,000), trees (P present rule, N correction history off), evaluators (Classical, Empyrean I) and judge (30,000 nodes, correction history off, up to 30 reads per position) as in the first study. No flips are judged.
- The replayed present table must reproduce every logged correction on tree P.

## Variants

All replayed with the present update equation and clamp.

- `none`, `present`.
- `global`: one entry per side to move, no index.
- `shuffled`: the present table, but the read is served from the entry of another key, drawn at random among the keys of the same side that have been written so far at that moment (seed 20261226 plus the position number). A read with no such key gets 0. A read of a key never written gets another key's entry, where `present` gets 0.
- `const`: the constant of the first study, frozen at +32 cp.
- `shuffled-written` (descriptive only): as `shuffled`, but 0 where the read key was never written. It separates "the right key" from "knows that this structure is new".

No running mean is computed.

## Measure

Primary: M1 as in the first study (absolute error of raw value plus correction against the judge, mean per position, then over positions), on the reads whose judge score is within 200 cp of the raw value. This subset is registered as primary because a static correction cannot repair a hanging piece. Beside it: M1 over all reads, signed error, mean size of the correction, M1 by kind.

Bias of the subset: it is selected on the target. It keeps reads where the raw value was already roughly right in the eyes of a deeper search of this engine, and it cannot be formed in play. It removes most of the reads on which any positive offset gains, so it works against variants with a large mean correction compared with `none`. `present`, `global` and `shuffled` serve values of similar size, so between these three the bias mostly cancels. Against `none` it does not.

## Rule

Paired differences per position `present - control`, 95 percent bootstrap interval over positions (4,000 resamples, seed 1). Margin 0.5 cp on the primary subset.

"present beats a control" for an evaluator: the difference on tree P is at most -0.5 cp, the upper end of its interval is below 0, and the difference on tree N is below 0.

- The index carries information: `present` beats `global` and `shuffled`, with both evaluators.
- The index carries none: the lower end of the tree P interval is above -0.5 cp for both controls with both evaluators, so a benefit of 0.5 cp is excluded.
- Otherwise undecided. This includes beating one control and not the other.

`none`, `const`, `shuffled-written`, the all-reads M1 and the by-kind table do not enter the rule.

## Table statistics

Tree P, every read: share of reads at a limit, and of those the share at +32 and at -32, by side to move and by kind of position.

## Consequences

- Information: the table stays as it is.
- None: direction 2 of the ledger becomes "on against off as a simplification" with the existing key `corr_hist`, and a match that only the owner can approve.
- Undecided: the ledger's direction 2 stays as written.

No engine change in any case.
