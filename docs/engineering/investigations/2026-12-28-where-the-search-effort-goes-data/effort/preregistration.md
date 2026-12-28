Preregistration: where the calls of Vex go (key b1-effort)

Written before the first run.

Question: of every alphaBeta and quiescence entry of a fixed-depth search of develop 63c497ad, what share belongs to each cause, and what is the largest avoidable share?

Hypothesis (H1): one or two classes of avoidable work are clearly larger than the rest (at least 20 percent of all entries each, as a union count, and at least 1.5 times the next).

Rival (H2): no class dominates. The tree is wide everywhere because pruning and reductions stop at low remaining depth: every waste class is under 20 percent, the oracle ordering pass saves under 15 percent of entries, expected all nodes at depth 4 and above search nearly all legal moves, and most entries sit in subtrees no waste class marks.

Predictions: H1 predicts a class with union share >= 20 percent and, for ordering, an oracle pass that saves >= 15 percent. H2 predicts the opposite, with a large "rest" share concentrated at remaining depth 0 to 3 and a high searched/legal ratio at all nodes.

Falsification rule: H1 is dropped if the largest waste class is under 20 percent (geometric mean over positions) in either evaluator. H2 is dropped if a class is at or above 20 percent and at least 1.5 times the next in both evaluators and both position sets.

Positions: lab/bench31.fens (31) and lab/middle40.fens (40), each with Classical and Empyrean I. Reported apart.

Measure: depth D per position is the last depth reported by a develop search with "go nodes 1500000"; the accounting run is "go depth D", new game, one thread, Hash 16. Every entry is recorded and attributed. Exclusive partition by the outermost cause on its path; union ("inclusive") share per cause; ratios as geometric means over positions with a bootstrap interval over positions. Avoidable share of a class is 1 - geomean(1 - share).

Measured ordering bound: a second and third search of the same position in which every node first tries the move that cut there in the previous search. Entries to the same depth, as a ratio to the first pass.

Check of the instrument: the first pass must print develop's lines at depth D.

Limits of the measure: a union share is an upper bound of the direct saving only; it ignores table and history entries the removed subtrees would have supplied. Node counts say nothing about Elo.

Budget: about 100 minutes wall time, first result after about 40.

Appendix, written after the runs (not before them, which the common brief asks for)

1. Run 52163257096 was added because the first run gave only union bounds for the aspiration and null classes. It measures a perfect window centre, no null move where one failed, the ordering oracle on top of the perfect window, and aspiration off.
2. Run 52165266113 was added to measure the late-quiet width that the rival hypothesis points at: a hindsight pruning of late quiets (all depths, and depth 4 and above), and the share a quiescence table probe could answer.
3. bench31 position 0 (the start position) is left out of every table: the boot warm-up searches it first and the recorder's static maps carried into the pass meant to be develop's.
4. Position counts are 70 per evaluator.
