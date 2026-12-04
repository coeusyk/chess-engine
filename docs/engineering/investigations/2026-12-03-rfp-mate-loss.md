# Reverse futility pruning and lost mates: a bounded investigation (2026-12-03)

Issue #351, PR #360. Branch `research/rfp-mate-loss`, source `8657709` on top of the accepted RFP candidate `2912714` (diagnostic jar `a162a896`). Nothing here is for merge.

## Question

At equal time (3 s per position) the matetrack sample reaches the true mate distance in 14 of 43 positions without RFP and in 7 with it, and every one of the 7 differences goes against RFP. The SPRT of the same candidate was positive. Is there a narrowly justified guard that fixes the mechanism without turning pruning off broadly?

## What was run

All searches are `go movetime 3000` on one jar, Hash 16, one thread, WSL2, one position at a time, with `ucinewgame` before each. The unrelated Ordivant pytest was running on the host at about 20 percent of one core during these runs, which is noise for a time-based comparison, so differences of one or two positions are not meaningful.

Diagnostic switches added in `8657709` (default behavior unchanged): `-Dvex.rfp.diag=rootSideOnly` allows RFP only at nodes where the side to move is the side to move at the search root, `otherSideOnly` the opposite, and `-Dvex.rfp.maxdepth=N` caps the remaining depth at which RFP may cut.

Sample A is the 43 positions of the earlier suite (every 16th matetrack position of each mate length 3 to 6). Sample B is a holdout of 41 positions that share none of them (offset 8 of each 16).

| variant | sample A, true distance reached (of 43) | sample B (of 41) |
|---|---|---|
| RFP off | 14 | 9 |
| RFP on (default) | 7 | 7 |
| root side nodes only | 11 | not run |
| other side nodes only | 8 | not run |
| RFP at remaining depth 3 or less | 11 | 6 |
| RFP at remaining depth 1 only | 13 | not run |

Cost in the deterministic depth 13 bench (31 positions): RFP off 22,431,869 nodes, default RFP 4,213,995, depth cap 3 5,524,574 (31 percent more than default RFP), depth cap 1 7,347,389. Against the unpruned 22,431,869 that is 81.2 percent fewer nodes for default RFP, 75.4 percent for the cap at 3 and 67.2 percent for the cap at 1. The WSL times for the same runs were 23.6 s, 30.1 s and 34.4 s, so the cap at 3 takes about 27 percent longer to depth 13 than default RFP (WSL time is not a gate, only a relative signal).

Independent tactical control: the 20 WAC positions of the search regression suite at 1 s each. RFP off, default RFP and the cap at 3 all solve 20 of 20, so the set does not separate the variants and says only that no variant breaks ordinary tactics.

## What it showed

1. On sample A the harm sits in cuts at deeper remaining depth, and mostly in cuts at nodes of the side that is not on move at the root. Allowing RFP only at root side nodes recovers 4 of the 7 lost positions, a cap of 3 recovers 4, a cap of 1 recovers 6. That fits the usual explanation: after a sacrifice the defender's static eval is far above beta, RFP calls the sacrifice refuted, and the mate behind it is never searched.
2. The holdout does not confirm it. On sample B default RFP reaches 7 against 9 without RFP (the gap is 2, not 7), and the cap at 3 reaches 6, one fewer than default RFP. So the improvement of the cap on sample A (11 against 7) was fitted to those positions, which is the failure the task said to avoid. Across both samples (84 positions) RFP off reaches 23, default RFP 14 and the cap at 3 17, but that net gain of 3 is a gain of 4 on sample A and a loss of 1 on sample B.
3. The root side split is a diagnostic and not a rule: in a game both sides alternate as the side to move at the root, so no gate can be written in those terms.

## Conclusion

I did not find a guard I can defend. The only structural lever the data point to is a lower maximum RFP depth, and it gives up part of the speedup (75 percent fewer nodes instead of 81, about 27 percent more time to depth 13) without a gain that survives a holdout. I am not preparing a corrected candidate. The accepted candidate is unchanged and the merge stays on hold for the owner's decision with this evidence: RFP loses mates at equal time, by roughly 9 of 23 positions the unpruned search solves across the two samples (7 of 14 on A, 2 of 9 on B), and its SPRT result and fixed-depth speedup stand.

## Not tested

A threat-aware gate (for example a null move probe that detects a mating threat before RFP cuts) addresses the mechanism directly, but it adds a search at every RFP-eligible node and so gives back part of the saving. I did not build it inside the time box. If the mate loss turns out to matter in play, that is the next thing to try, with the same two samples and the WAC control, and with the sample B result known in advance.

## Reproduction

`tools/rfp_mate_suite.py --bm --stride 16 --offset 0|8` selects the samples. `tools/rfp_variant_eval.py JAR OUT POOL 3000 16 "<jvm options>" [OFFSET]` runs one variant, `tools/tactics_eval.py` the WAC control (`uv run --no-project --with chess python`). The matetrack EPD is the one used in the earlier suite and is not tracked here.
