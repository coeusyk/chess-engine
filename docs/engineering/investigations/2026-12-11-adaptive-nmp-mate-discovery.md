# Adaptive null-move reduction and late mate discovery (#493)

Date: 2026-12-11. Status: closed, candidate rejected as written. Evidence: #493 (comments of 2026-12-11, with the diagnostic patch, the probe and the raw output).

## Question

#493 replaced the null-move reduction R = 2 (3 above depth 6) with R = 3 + depth / 6 + min(3, (staticEval - beta) / 200), with the null child floored at depth 0. Its CI failed in `UciGoMateTest`. On one mate-in-3 position the candidate first reported the mate at depth 12 after 7,987,945 nodes, where the baseline did so at depth 9 after 134,256. The question was whether the size of the reduction or its interaction with the rest of the search explains that.

## Method

The method is node counts only, so wall-clock time plays no part and the measurements are deterministic and repeatable on any host.

1. A throwaway build at the frozen baseline with the candidate applied, plus a static switch selecting the reduction rule. Each term is isolated by a variant that adds or removes only that term: the develop rule, the candidate, the candidate without the margin term, the develop rule plus the margin term, the candidate with the null child floored at depth 1, and both corrections together.
2. For each variant, the first iteration that reports the mate and its cumulative node count, read from the iteration listener (one thread, fresh 16 MB table).
3. The baseline's mating line is walked from the root, and at each node of it the null-move attempts, the fail-highs, the null-child depth and the children sent to quiescence are counted.
4. The 50-position mate suite (`tactical/mate_2_3_50.epd`, depth cap 12) with the median and the total node ratio, and the positions where the depth of discovery moves.

The broader selective-rule ablations planned as a last step were not needed.

## Findings

- **The cut happens at the mated side's node.** On the target position every null move of the side being mated at ply 1 failed high on the candidate (4 of 4, three of the children in quiescence). The baseline had 2 of 2 at a mean child depth of 3.5. A null move by the defender that fails high cuts the attacker's mating line until a deeper iteration.
- **The margin term is one cause.** Before the first mate score, beta at that node is an ordinary score far below the defender's static evaluation, so the term adds the full 3 plies. Removing it restored discovery at depth 9 (1.38 times the nodes). Adding it alone to the develop rule moved discovery to depth 13.
- **The null child reaching quiescence is a second, independent cause.** On suite position #3 the extra base ply at depths 4 and 5 alone sends the child into quiescence, which cannot see a quiet mating threat. Removing the margin term left that position at 217 times the nodes, and flooring the child at depth 1 restored it exactly.
- **The mate-window guard plays no part.** It refuses a null move only once beta is already in the mate range, which is after the mate has been found.
- **The median hides the cost.** The suite median node ratio was 1.00 for every variant, because most mates are found at shallow depth, where nothing changes. The candidate's total node ratio was 115, dominated by one position at 40,744 times the nodes. Both corrections together removed the large outliers but still lost one mate within depth 12.

## Reusable points

- A wall-clock UCI test can turn a tactical regression into a timeout. The node count to the first mate score is the measure, and extending the timeout would have hidden this one.
- An eval-minus-beta margin term in a null-move reduction is evaluated at the defender's nodes too, where a lopsided window makes it largest.
- Report the total and the worst position next to the median for selective-search changes on tactical suites.
