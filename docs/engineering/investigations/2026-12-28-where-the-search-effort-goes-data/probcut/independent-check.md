# ProbCut candidate: adversarial verification

2026-12-27. Candidate `d03b78c4` on develop `22735a51`. The diff was read against develop, the main numbers were recomputed from the raw rows, and one lab run was made (`lab/h1-probcut-verify`, run `52186049258`; run `52185613999` failed on a match count in the lab script before any test).

## Verdict

The stop is correct. No defect in the build explains it. Criterion (b) as written names three kinds of pin, and item 3 of the standing protocol in `docs/engineering/search-development.md` independently allows only node counts and `SearchRegressionTest` best moves to change on a candidate branch.

## Code reading

No unsound return, wrong bound, evaluator stack mismatch or overwritten move list was found.

- ProbCut children use the move list and ordering scores of deeper plies. Quiescence does not call the move orderer.
- `onMake` and `onUnmake` pair in the order of the main loop. An aborted child is neither used nor stored.
- The stored entry is a lower bound at `depth - 3`. The table keeps a deeper entry of the same key.
- A return is at or above beta + 200 with beta outside the mate range, so it cannot claim a mated node (#584 untouched).
- The quiet queen promotion exchange value uses the same convention as `evaluate`.
- Minor: the class comment of `SearchSwitchExclusivityTest` still says "the other fourteen". `ProbCutTest` checks neither the stored entry nor the abort path.

## Recomputed from the raw rows

| Item | Result |
|---|---|
| Key off against develop, both runs | 31/31 and 40/40, both evaluators |
| Calls, margin 200 | Classical 0.940 [0.860, 1.024], Empyrean I 0.865 [0.732, 1.000] |
| Calls, margin 320 | Classical 0.981 [0.898, 1.064], Empyrean I 0.863 [0.776, 0.949] |
| Moves played on 1,550 mates, margin 200 | Classical 6 lost 1 gained (p 0.125), Empyrean I 3 lost 0 gained (p 0.25) |
| Reported mates, margin 200 | Classical 14 lost 3 gained (p 0.013), Empyrean I 4 lost 7 gained |
| Wrong cuts | ProbCut 0 of 1,816 and 0 of 1,799, null move 6 of 1,835 and 2 of 1,840 |

## Weaker than stated

1. Criterion (d) at margin 200 passed within bootstrap noise. With 60,000 draws the Empyrean I upper end is 0.9996 and 2.47 percent of the draws are at or above 1, against a limit of 2.5. Of 12 bootstrap seeds with 2,000 draws, 3 put the upper end above 1. The lab script's 0.998 is one such draw.
2. The singular extension counts (down 26 to 43 percent) are sums, set against geometric means of calls. On the same footing (ratio of totals per set), calls fell by 11, 5, 6 and 41 percent and extensions by 39, 43, 26 and 33 percent. Extensions per call fell in three of the four sets and rose in the Empyrean I middlegame set. The loss is broad (fewer in 24 to 33 positions of each set).
3. The proposed retry ("no ProbCut at a node that qualifies for the singular test") addresses only the direct path. The table refusal already stops ProbCut at a qualifying node unless its score is at or above beta + 200. Inference, not tested: most of the loss is indirect, because a ProbCut cut stores `depth - 3`, which is one ply too shallow for the singular test of the next iteration.
4. `SearcherTest.nullMovePruningReducesNodesOnQuietPosition` is listed as a node count pin. It asserts that null move pruning saves nodes, which is a behavior expectation. It fails only at margin 200 and does not change the decision.
5. Criterion (e) is close to automatic for ProbCut: a cut already requires a reduced search 200 above beta, and "wrong" means below beta. It shows no harm at these nodes and says little about how safe the rule is compared with null move. "Nodes won by far" is by construction of the margin.

## The run

A failing test stops at its first failed assertion, so the three singular failures hid later assertions (the mate verification counter and every per key check after the singular one). The report's statement that the candidate would meet every written criterion with no new measurement rested on assertions that had never run. They were run with only the singular assertions removed. All passed. The one failure left is the node count pin (9579 to 8620). The statement therefore holds for margin 200, apart from the check that the `singular` key changes the search, which was removed together with the other singular assertions. Margin 320 was not run.

The lab worktree is `../chess-engine-wt-lab-h1-probcut-verify`.
