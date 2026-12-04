# Throughput of integrated develop after reverse futility pruning and persistent history

Phase 22, search and runtime performance. 2026-12-04. Source analysis and one existing JFR recording, no new profiling and no native run (the host is shared). The question: why does develop report about 186,000 NPS where pre-RFP develop reported about 358,000, which of that is real cost and which is an accounting effect, and what is worth changing.

## What the node count counts

`nodesVisited++` in `Searcher.alphaBeta` runs after the table cutoff, the reverse futility return, the razoring return and the null move search, just before move generation. A call that leaves through any of those exits is not counted, but it has already paid for a table probe, a static evaluation and, for reverse futility pruning, a legal move check. So the node count is the number of nodes that generated moves, and NPS falls when pruning moves more of the work into uncounted exits. I did not change that and do not propose to: the node count is pinned by tests and used in the policy as the behavior check.

Time per counted node on native Windows, from the existing runs: pre-RFP develop f74a264, 62.6 s over 22,431,869 nodes, 2.79 microseconds. The RFP branch with RFP on, 22.6 s over 4,213,995, 5.37. Integrated develop 7b6cb75, 26.6 s over 5,001,063, 5.32. Part of the rise in cost per counted node is the survivors being the expensive nodes (the cheap, shallow, mostly-cut nodes are the ones removed), and that part is not recoverable. I could not separate that from the uncounted work at the exits without the exit counts, which nobody recorded (see the last section). One piece of the uncounted work is large and measurable.

## The existing recording

`base.jfr`: JFR with the profile settings, 28 s, WSL2, the bench of develop 7b6cb75 (5,001,063 nodes), 2,524 execution samples. With that many samples a 20 percent share has a sampling error of about one point, so the figures below are good to a point or two and nothing finer. WSL2 and JIT inlining make the attribution of self time unreliable, so inclusive shares of a call tree are the thing to read.

| subtree (share of all samples) | share |
|---|---|
| `reverseFutilityScore`, which is `hasLegalMove` | 21.9 percent |
| `Searcher.evaluate` (node entry 8.8, quiescence stand pat 7.4) | 16.2 percent |
| `MovesGenerator.generate` (all callers) | 35.2 percent |
| `quiescence` | 19.4 percent |
| `MoveOrderer.orderMoves` | 13.7 percent |
| `StaticExchangeEvaluator.evaluate` | 12.0 percent |
| `runSingularitySearch` | 7.6 percent |
| `Board.makeMove` self (plus `updateCastlingAvailabilityForMove` 9.6) | 11.4 percent |

Inside `hasLegalMove`: 55 percent under `filterLegal` (make and unmake of king moves, pinned pieces and special moves), 40 percent in the pseudo-legal piece generators, nothing else. It generates every move of the position to learn whether there is at least one, at every node reverse futility pruning cuts. That is about a fifth of the whole run, and it is spent entirely on uncounted nodes, which is why it did not show in any count.

## Opportunities, ranked

| rank | change | evidence | benefit | complexity | behavioral risk |
|---|---|---|---|---|---|
| 1 | Answer the RFP legal move check from a non-pinned pawn push, knight or slider move, full generator only as fallback | 21.8 percent of samples in `hasLegalMove`, nearly all removable | on the order of 10 to 20 percent of time to depth, same nodes (an estimate from the share, not measured) | one method of about 40 lines, no new type | none by construction: same boolean, node counts cannot change. Prepared on `perf/rfp-legal-move-check`, 1c5678f |
| 2 | Decide king-move legality with an attack test instead of make and unmake in `filterLegal` | `filterLegal` outside `hasLegalMove` is 10.4 percent of samples, and the slow path is all king, pinned and special moves | a few percent | moderate: castling, en passant and discovered attacks through the king's own square need exact handling | moderate, needs perft at depth 5 or more on the tactical positions |
| 3 | Reuse the node's static eval in the singularity re-search of the same position | `runSingularitySearch` is 7.6 percent, one evaluation of the same board per search | under 1 percent | small but changes `alphaBeta`'s signature | low |
| 4 | Remove the three remaining allocations (`applyTtBound` boxed `Integer`, `Board.NullMoveState`, `PawnStructure.evaluate` arrays) | 0.8, 1.4 and 2.9 bytes per node of the 22 measured before #368, 13.6 in total after it. Their frames are 0.1, 0.0 and 0.1 percent of CPU samples | not measurable as time | `applyTtBound` is a sentinel int, the other two change public signatures | none |

Rank 1 is the only item whose cost the recording measures as large, and it is the only one prepared. Rank 2 is supported by the recording but touches castling and en passant, so it needs its own perft evidence before anyone writes it. Ranks 3 and 4 are real but small, and the repository rule against allocation in hot paths is the argument for rank 4, not a runtime number.

Rank 1 improves actual runtime and leaves the node count alone: the same search finishes sooner, so NPS rises as a consequence. A change that only raised the reported NPS, such as counting the cut nodes or moving the increment above the pruning exits, would change nothing about time to depth and is not proposed.

## Hypotheses that did not hold

- Duplicate evaluation at razoring nodes. Razoring calls `quiescence` on the position it has just evaluated, which evaluates it again. The razoring call site is 1.1 percent of samples including its whole quiescence subtree, so the duplicate is a fraction of that. Not worth a signature change.
- `updateCastlingAvailabilityForMove` as a cost of its own. It shows 9.6 percent self time, entirely under `Board.makeMove`, and the method is a handful of comparisons and four boolean stores. It is attribution inside the inlined `makeMove`, so `makeMove` is about 21 percent in total and the castling method is not a target.
- Allocation as a throughput limit. After #368 the search allocates 13.6 bytes per node and the three remaining items are a few bytes between them. The bench is dominated by the per-position table allocation, not by the search.

## Not done

How many nodes leave through each uncounted exit (RFP, razoring, table cutoff) is not recorded anywhere. A counter per exit under the existing `instrumentationEnabled` flag would give the full split of the NPS change and is the one measurement left in this question, together with the paired native time to depth comparison of rank 1 against develop (`tools/native-bench-pairs.ps1`, `tools/bench_gate.py`). Both need a compute window. The single unpaired WSL2 run of the rank 1 jar (21.1 s against 26.9 s, same 5,001,063 nodes) is consistent with the recording and is not a measurement of the gain.
