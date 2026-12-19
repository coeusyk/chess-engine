# The correction candidate and how condition 1 is tested, fixed before any test of it

Written after B1 (all three positions have a causal set under the registered rule) and B3 (the network's overall false-cut rate 7/1,527 against Classical's 0/1,509) and before any run that uses the gate. The rule for a correction in the plan has three conditions and says nothing about which correction to test, so the candidate is defined here from B3 alone.

**Candidate K.** On the network path only (the network scores the node: the searcher's evaluator is the network and Classical does not own the position), a reverse futility cut needs a clearance, static evaluation minus margin minus beta, of at least 63 centipawns. That is the same as an extra margin of 63 centipawns on that path. 63 is one more than the largest clearance among the seven false network cuts of B3 (62), the smallest threshold that would have removed every false cut in the sample. No other value is tried. Classical's search is untouched.

**Test of condition 1 ("a causal set whose cuts the correction would remove").**

- T1: reverse futility off at the positions of S only where the clearance is below 63 (the cuts K would remove inside S), everything else as C. A position passes when K would remove at least one cut of its S and T1 finds the mate within the registered budget.
- T2 (expected effect, not part of the rule): K applied everywhere on the network path, on the three positions, and the network and Classical benches to depth 13 against C's 4,511,289 and 4,393,349.
