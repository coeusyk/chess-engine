# Preregistration: the multicut that the singular search gives for nothing

Key `h2-multicut`. Written 2026-12-28 before the first run. Develop `22735a51`. Later changes are appended with a reason and nothing above them is rewritten.

## Question and rivals

Vex already runs a reduced search of all moves but the table move at depth 8 and more. When that search finds a move at or above `singularBeta`, and `singularBeta` is itself at or above beta, two different moves beat beta (the table move by its stored score, the found move at reduced depth).

- Hypothesis: returning at such a node saves calls to a fixed depth, and its cuts are wrong no more often than null move cuts at the same depths.
- Rival 1: the condition holds in too few nodes, or above too little of the tree, to matter.
- Rival 2: the cuts are wrong more often than the cuts Vex already makes (the reduced depth is `depth / 2`, and the table score is from a shallower search), so calls fall at the price of quality.
- Rival 3: the calls do not fall because the skipped move loops filled the table and the histories that later nodes used.

## The rule

At a node where develop runs the singular search (singular feature on, not a direct reply of another singular search, not in check, no mate range window, depth at least 8, a table entry with a move, entry depth at least depth - 3, bound exact or lower, score usable under the fifty-move guard), after that search reports that an alternative reached `singularBeta = ttScore - (8 * depth - 10) + 1`, the node returns `singularBeta` when all of these hold:

1. the node is not a principal variation node (`beta - alpha == 1`),
2. `singularBeta >= beta`,
3. `|ttScore| < TB_WIN_SCORE - MAX_PLY` (99,616), and neither alpha nor beta is in the tablebase or mate range,
4. `!fiftyMoveSensitive(halfmoveClock, depth)`, the guard that reverse futility and the table store use.

No table write, no correction history write, no killer or history update. Key: `-Dvex.off=multicut`.

Constants: none is new. Threshold 8, margin 8 per ply less 10, reduced depth `depth / 2` and entry depth `depth - 3` are the ones of the singular search on develop.

Return value: `singularBeta`, fail soft. It is the bound the found move was tested against, and it is at or above beta. It is not the child's own score, which can be a mate score of a reduced search, and not `beta` (what null move returns), which would throw away a bound that was tested. Stockfish 13 to 16 return the same value. A value at or above beta is never a mated claim, so the rule of #584 is not touched. Nothing is stored because a result of depth `depth / 2` must not be stored at `depth`, and the entry that is there is deeper.

Alternative form: none. One rule is judged.

Not built: the negative extension. Only the number of singular searches in which its condition holds is recorded (an alternative reached `singularBeta`, the node was not cut, `ttScore >= beta`).

## Positions

- Cost and ceiling: `bench31` to depth 13 and `middle40` to depth 12, one thread, new game before each, Hash 16.
- Mates: the 1,550 positions of the study of 2026-12-27 (1,050 screen, 500 held out), 1,000,000 entries, Hash 64.
- Audit: `bench31`, `middle40` and 60 positions from the manual game records under `docs/engineering/investigations/` (plies 20, 30, 40 and 50 of each game file in name order, side to move not in check, first 60), all to depth 13.
- No constant or form is chosen from any of them.

Both evaluators everywhere. A call is one entry of alpha-beta or quiescence.

## Gate 0: the ceiling, before anything else is judged

Measured on develop's tree (key off) with a counter only. A would-cut node is one where the rule's conditions hold. The share is the calls made after the singular search inside would-cut nodes (the move loop a cut would skip, outermost nodes only) over all calls, pooled over the 71 cost positions.

**Stop if the share is below 2 percent with both evaluators.** By the engine's time-odds slope (123 Elo per halving) 2 percent of the calls is worth at most about 3.6 Elo, which is where the protocol says a single refinement can no longer be resolved.

Reported with it: singular searches, those with `singularBeta >= beta` (all and non-PV), would-cut nodes, failed tries (eligible, no alternative reached `singularBeta`) and their calls, and the negative extension count. The singular search runs on develop anyway, so a failed try costs nothing extra.

## Stop rule

The candidate is stopped if any of these holds.

- (a) With the key off, any of `bench31` (depth 13) or `middle40` (depth 12) differs from the develop jar in any line other than time fields, with either evaluator.
- (b) The full `engine-core` and `engine-uci` suites fail for a reason that is not a pin of the shape of the tree. No expectation of a mate, a mate distance, a score bound or a time limit is changed for any reason. The new key is added to the tests that list or exercise every switch key, as for every new key.
- (c) On the 1,550 mates the moves played show a loss at two-sided sign p below 0.05 with either evaluator, or a mate in 3 or less that develop plays is missed and stays missed at 10,000,000 entries.
- (d) Calls to a fixed depth, geometric mean of candidate over develop over the 71 positions with a 95 percent bootstrap interval over positions: the interval does not lie below 1 with at least one evaluator, or the geometric mean is above 1.03 with either.
- (e) The audit: with either evaluator, the multicut wrong-cut share exceeds the null move's wrong-cut share at depth 8 and more (weighted to the multicut's depth mix) by more than 5 percentage points, or the 95 percent bootstrap interval over positions of that difference lies above 0. Fewer than 100 audited multicut cuts with both evaluators also stops it, as not judgeable.

## Audit method

At a sampled cut node the same node is searched again, before the cut value is returned, at the same depth with window `(beta - 1, beta)`, with no forward cut at that node (reverse futility, razoring, null move, multicut) and with multicut off below it. The cut is wrong when that search returns less than beta, and `beta - score` is a lower bound on the error. Multicut cuts are taken from the candidate's tree, null move and reverse futility cuts from develop's tree (key off). Sample: every multicut cut up to 30 per position and depth, every null move cut at depth 8 and more up to 30 per position and depth, one in 64 by position hash (up to 10 per position and depth) of the null move cuts below depth 8 and of the reverse futility cuts. The verification changes the table and histories for the rest of that search, so audit runs are used for the audit only.

## What the measures cannot show

A saving of calls to a fixed depth is not strength. The audit compares a cut with a full-depth search by the same engine, not with the truth. Mates found say little about positional play.

## Budget

About 100 minutes in all, two Actions rounds: the first with gate 0, check (a) and the calls of (d), the second with (b), (c) and (e). Nothing in the second is run if gate 0 fails.

## Addendum 1, appended after the first round (run 52182345184)

Gate 0 failed: the share is 1.30 percent with Classical and 0.93 percent with Empyrean I, both below 2 percent. The candidate is stopped. None of (b), (c) and (e) is run.

One thing is added, with its reason: the patch is to be kept for a later try, and its own tests have never been executed. They are run once, with two mutants that must make them fail. This is a check of the kept patch. It runs no measure of the stop rule and cannot change the verdict.
