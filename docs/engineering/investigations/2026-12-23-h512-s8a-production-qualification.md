# Production qualification of h512_s8_a: stage 1, and why it fails

Date: 2026-12-23. Protocol: `docs/superpowers/plans/2026-12-23-h512-s8a-production-qualification.md`, frozen in `9a105098` before the first search. Tracking: #533 (tactical gate), #405 (Empyrean networks). Data and scripts: `2026-12-23-h512-s8a-production-qualification-data/`.

The network is `h512_s8_a` (H=512, SCReLU, eight material buckets, SHA-256 `31adc06f...`), the research incumbent since #575. The engine is the jar `4d7e7a8d...`, which a clean build of develop at `bca0e4ae` reproduces.

## Summary

- **Stage 1 fails for both levels, on two separate requirements.**
  - *Short mates.* The network misses two mates in 3 or less that Classical finds, and still misses them at 10,000,000 nodes: `mates-60` and `mirror-4`. The default level allows none. The optional level allows no severe miss, and `mates-60` is one: the network's move gives the forced win away.
  - *Played endgames.* The network keeps 6 of 9 won endings and Classical 8. The rule, the same for both levels, allows one fewer.
- **The mates are a search interaction.** The harness, the test positions and the engine were checked first and are sound. Reverse futility pruning cuts the defender's first reply, because the network scores the defender too well there.
- **The two mates are different problems.** `mates-60` is a zugzwang, where both evaluators have the wrong sign and the cut clears its margin by 10 to 15 centipawns when it matters. `mirror-4` is a quiet mating threat, where the network sees the mated side 11.5 pawns better than Classical does and the cut clears its margin by 532 to 815 centipawns. No margin fits both, and the two margin corrections tried in December were rejected.
- **The endings are an evaluation limitation.** With a queen against a pawn or a rook the network wins no ground until the fifty-move rule takes the win away.
- **One narrow search change is left untested,** a stricter zugzwang guard. The case for it is good for `mates-60`, weak for `mirror-4`, and there is none for the endings.
- **Recommendation: stop the production qualification of this network.** No single correction removes both failures. The guard is worth a small investigation of its own later, for the benefit of any network, and not as a rescue of this one.

## Stage 1 verdicts

| Requirement | Optional level | Default level | Measured |
|---|---|---|---|
| Correctness, tactical suite | pass | pass | no crash, missing answer, illegal move, false mate, desync or static score in the mate range in 1,100 searches with the network and 1,145 with Classical |
| Correctness, four threads | pass | pass | no error, illegal move or desync in 50 searches of 5 seconds (87,234,901 nodes). One position has a single legal move and is answered without a search |
| Mates found, against Classical | pass | pass | 775 against 729 of 1,049 known mates, net gap -4.39 percent, p 1.0 |
| Short mates still missed at 10,000,000 nodes | **fail** | **fail** | 2 missed, 1 of them severe |
| Played endgames | **fail** | **fail** | first moves 18 of 18, draws level, wins 6 against 8 |
| **Stage 1** | **fail** | **fail** | |

Speed, start-up, memory and growth belong to stage 2, which was not run. They are neither passed nor failed.

The tactical gate in numbers, over the 1,069 positions that decide it (1,070 with the unreachable `mates-438`):

| | Classical | `h512_s8_a` |
|---|---|---|
| Known mates found at 1,000,000 nodes, of 1,049 (of 1,050) | 729 (730) | 775 (775) |
| Found by this side only | 29 (30) | 75 (75) |
| Mates in 3 or less found, of 586 | 554 | 564 |
| Mates in 3 or less that only the other side finds, still missed at 10,000,000 nodes | 2 | **2** |

- Classical's 1,070 searches equal those of 2026-12-18 in every field that was compared, so the reference has not moved.
- The gate looks at one direction only. In the other direction Classical also misses two short mates that the network finds (`src-14`, mate in 2, and `mates-263`, mate in 3). This is stated for the reader and changes no verdict.
- `src-3`, which Empyrean I missed, is found (mate in 2 after 573 nodes). `mates-438`, which is diagnostic, is missed at 1,000,000 nodes and found at 10,000,000.

### Played endgames

`tools/endgame_assessment.py`, 20 positions played once per evaluator, 2,000,000 nodes a move against Stockfish 19, outcomes checked with the tablebase.

| | Classical | `h512_s8_a` | Empyrean I on this engine's rules (2026-12-19) |
|---|---|---|---|
| First moves correct, of 18 | 18 | 18 | 18 |
| Wins kept, of 9 | 8 | **6** | 8 |
| Draws kept, of 9 | 8 | 8 | 8 |

| Outcome that differs | Classical | Network |
|---|---|---|
| `queen-knight-pawn`, queen against a pawn on the seventh rank | mate after 43 plies | the win is gone under the fifty-move rule after 69 plies |
| `imbalance-saavedra`, queen against rook after the promotion | mate after 63 plies | the same after 81 plies |
| `imbalance-rook-bishop`, a draw | held | lost after 81 plies |
| `rook-side-defence`, a draw | lost after 5 plies | held |

`mate-knbk` is lost by both in the same way, move for move, because Classical scores that ending for the network too. The three positions that the network loses in this table are known: Empyrean I lost the same three on 2026-12-18. After the engine corrections of 2026-12-19 it kept both wins. `h512_s8_a` runs with those corrections and loses them all the same.

**Diagnosis of the two lost wins** (`replay_endgames.py`, `endgame-replay.json`):

- **Harness:** all 76 searches repeat in a fresh process with the same move, score, depth and node count. No defect.
- **Test positions:** the tablebase confirms both wins at the start and at every move before the last. The assumption holds.
- **Engine:** `NnueDebug` changes no search and reports no desync, and all 76 static scores equal the integer reference. No defect.
- **Search:** not separated. The registered question, one feature switched off at a time, is defined for a single search and not for a game of 40 moves.
- **Evaluation:** the likely class, by elimination and by what the scores show. In `queen-knight-pawn` the search returns exactly +846 in 27 of 35 moves, while the network's static score of the same positions jumps between +332 and +915 without a trend, and the attacking king walks from e7 to c8, away from the pawn. The search has nothing to follow. `2026-12-18-empyrean-1-mop-up-reuse.md` found the same for bare-king endings, which Classical has scored since then. These two endings are outside that rule.

## The two missed mates

| | `mates-60` | `mirror-4` |
|---|---|---|
| Position | `8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w` | `4R3/8/8/1K3p2/5p2/2B5/2BNPp1R/4k1b1 w` |
| Mate and first move | in 3, `c3c4` | in 2, `e2e4` |
| Network's move at 10,000,000 nodes | `d6b4`, +46 | `d2e4`, +1648 |
| Stockfish 19 after that move | 0.00 at depth 55, the win is gone | mate in 3 for the attacker |
| Severe | **yes** | no |

The questions of section 5 of the protocol, in their order (`diagnose.py`, `diagnosis.json`):

1. **Harness:** a fresh process repeats move, score, depth and node count exactly. No defect.
2. **Test positions:** Stockfish 19 confirms both mates at the labelled length, and both positions are reachable. The assumption holds.
3. **Engine:** the search without the vector module is identical, `NnueDebug` reports no desync, and all 8 static scores along the mating lines equal the independent integer reference. No defect.
4. **Search:** with reverse futility pruning switched off, both mates are found within 924 nodes. This is the class of both failures. Each is also found with check extensions off or quiescence delta pruning off, and `mates-60` with null move off.

### The decisions that hide the mates

The cut happens at the defender's first node after the mating move. The rule there (`Searcher.canApplyReverseFutility`) returns without searching a move when `static score - 80 * remaining depth >= beta`, up to a remaining depth of 6.

| Iteration | Remaining depth | Margin | `mates-60`: beta | clearance | `mirror-4`: beta | clearance |
|---|---|---|---|---|---|---|
| 2 | 1 | 80 | 190 | +150 | -1460 | +744 |
| 3 | 2 | 160 | 190 | +70 | -1460 | +664 |
| 4 | 3 | 240 | 170 | **+10** | -1691 | +815 |
| 5 | 4 | 320 | 85 | **+15** | -1691 | +735 |
| 6 | 5 | 400 | 74 | -54, no cut | -1687 | +651 |
| 7 | 6 | 480 | 58 | -118, no cut | -1648 | +532 |
| 8 | 7 | none | 66 | too deep for the rule | | never completed |

The defender's static score at that node:

| | Network | Classical | Truth |
|---|---|---|---|
| `mates-60` after `c3c4` | +420 | +194 | mated in 2 |
| `mirror-4` after `e2e4` | -636 | -1790 | mated in 1 |

- **`mates-60`: two rules take turns.** Reverse futility cuts the node in iterations 2 to 5. From remaining depth 4 null move can cut it too, and it does so from iteration 6. This matches the switches: with reverse futility off, `c3c4` is the best move from iteration 3 and the mate is proven in iteration 5. With null move off, the mate appears in iteration 6, the first iteration in which reverse futility no longer clears its margin.
- **`mirror-4`: one rule is enough.** Reverse futility cuts the node in every iteration up to 7. In iteration 8 the node is too deep for the rule, but that iteration does not finish within 10,000,000 nodes. With check extensions off, or with delta pruning off, iteration 8 finishes and finds the mate. `src-3` failed the same way with Empyrean I.

The static scores are measured. The betas are derived from the iteration scores (`iterations.json`, read from repeats of the recorded searches that matched them exactly), because no trace of this network was recorded. The correction history can shift a static score by up to 32 centipawns, so the clearances of +10 and +15 are near zero rather than exact. The switches confirm the reading independently.

## What the earlier work already settled

| Earlier work | Result | What it means here |
|---|---|---|
| Introduction of the rule, 2026-12-03 (#351) | Accepted with Classical as evaluator: H1 of [0, 5] after 979 games, 81 percent fewer nodes. Its cost was recorded: on 43 independent mates at 3 seconds, the true distance was reached in 14 without the rule and 7 with it | Lost mates are a known price of this rule with Classical too |
| Search for a guard, 2026-12-03 | A lower maximum depth looked good on one sample and failed on the next. A null-move probe before each cut was not built, because it adds a search at every candidate node | A depth limit stays rejected |
| Traces of Empyrean I, 2026-12-19 | `mates-60` is cut by reverse futility and then by null move, on +256 for the defender. `mates-438` is cut with clearances of 604 to 869, `src-3` with 22 to 150 | The same node and the same two rules. `h512_s8_a` scores it higher still, +420 |
| Interventions at single nodes, 2026-12-19 | Switching the rule off at the one node of `mates-60` finds the mate, and so does switching null move off there | The cause is that node, not the tree around it |
| Error rate of the cuts, 2026-12-19 | 7 of 1,534 sampled network cuts were wrong, 0 of 1,519 of Classical's. All seven had a clearance below 63 and were wrong by at most 50 centipawns. None hid a mate | The rule is slightly less reliable with a network, at the edge of its margin |
| 63 centipawns more margin at every depth | **Rejected.** It found `mates-60` and `src-3`, cost 39 percent more nodes and lost a mate in 3 on held-out positions | It might find `mates-60` again. It cannot reach `mirror-4`, whose clearance is at least 532 |
| The same at depths 1 and 2 only | **Rejected.** 16 percent more nodes, four mates in 3 lost, `mates-60` still missed | It cannot work here: the cuts that matter sit at depths 3 and 4 |

A uniform factor on the margins was never tried and has no basis. The network's static scores are not uniformly larger than Classical's.

## A wrong rule, or a right rule with a wrong assumption?

**The rule is implemented as intended.** The guards in the code are the documented ones, the scores they receive equal the integer reference, and the scalar and vector paths give the identical search.

**Its assumption fails, in two ways.** A search of all replies separates them. After the mating move every legal reply loses in both positions, 7 in `mates-60` and 9 in `mirror-4`. If the defender could pass instead, `mates-60` would no longer be mate in 2, while `mirror-4` would be mate in 1. The first is a zugzwang, the second a threat.

- **"Passing would not be better than moving."** Reverse futility treats the static score as a floor for the side to move. In a zugzwang every move makes things worse, so no static score is a floor. That has nothing to do with NNUE: in `mates-60` Classical also scores the mated side as better, and Classical's own search cuts the same node by null move in iteration 5. Classical finds the mate because its score is lower by enough to miss the margin once, in iteration 4. The guard in the code asks only for one piece besides pawns, and the defender has one bishop.
- **"The static score sees the danger."** In `mirror-4` the mating net is quiet and neither static score sees it. Classical's is far lower for the defender, low enough that the node is searched and the mate is found. The network's is not. This part does depend on the evaluator. The margin of 80 per ply was accepted with Classical and has never been tested against a network in games.

## One position or a general problem?

**The kind of failure is general, its rate is low, and the network is not worse overall.**

- Of the 586 short mates in the suite the network finds 564 at 1,000,000 nodes and Classical 554. Of the mates that only one side found, each side still misses two after the larger search.
- Empyrean I had three such misses and this network has two. Only `mates-60` is common to both.
- **Another network is not a dependable cure for `mates-60`.** All 19 networks scored at that node in December gave the mated side the better game, from +113 to +443. Three were below Classical's +194. The lowest of them, `s_ob8`, is one training run, and two runs that differ only in their seed moved another of these nodes from +213 to -40.

**A shared property, found after the fact.** In `mates-60`, `mirror-4` and `mates-438` the defender has exactly one minor piece and no rook or queen. Only 30 of the 586 short mates are like that. The second position set of 2026-12-20 allows a check:

| Mates in 3 or less | Positions | Classical misses | Network misses | Only Classical finds | Only the network finds |
|---|---|---|---|---|---|
| Suite, `h512_s8_a`, lone minor piece | 30 | 6 | 10 | 6 | 2 |
| Suite, `h512_s8_a`, the rest | 556 | 26 | 12 | 1 | 15 |
| Second set, Empyrean I, lone minor piece | 27 | 4 | 3 | 0 | 1 |
| Second set, Empyrean I, the rest | 815 | 28 | 24 | 7 | 11 |

Such positions are harder for both evaluators in both sets. The extra weakness of the network in the suite does not show in the second set. That set was searched with Empyrean I, not with this network, and both groups are small. So the property marks positions that are harder in general. It is not shown to be a weakness of the network, nor that the cuts cause the other misses in this group.

## Is there an intervention left?

| Idea | Status | Assessment |
|---|---|---|
| Wider margin, at any depth | rejected twice | closed. No constant covers clearances of 10 and of 815 |
| Lower maximum depth | failed on held-out positions | closed |
| Null-move probe before each cut | never built | adds a search to every candidate node and so removes much of what the rule saves. It would also not help `mates-60`, where the null move is wrong itself |
| Mate distance pruning | proposed on 2026-12-18, never run | shortens iterations that have already found a mate. Neither position gets that far |
| Another training run | possible | no dependable effect on these nodes, and a new network would repeat the whole qualification |
| **Stricter zugzwang guard** | named on 2026-12-18 as open to the owner, never tested | **the only credible one** |

**The guard.** Reverse futility and null move would need more than a single minor piece on the side to move. Today one piece of any kind is enough. It is a condition on the node, it has no constant to tune, and it would apply on the network path only, so Classical's search would stay as it is.

- **For `mates-60` the case is good.** It is a zugzwang, both rules cut the same node, and the guard switches both off there.
- **For `mirror-4` the case is weak.** The defender is not in zugzwang. The guard would apply because of the material alone. The mate is found when the rule is off everywhere, and whether it is found with the rule off at such nodes only is not known.
- **The cost is probably small in ordinary play and unknown in endings.** In the sample of 1,534 network cuts, 47 (3 percent) came from positions with at most one minor piece on each side and no rook or queen.
- **The risk is fitting to known positions.** The first margin correction found two of the known mates, and both corrections then lost other short mates on new positions.

## Recommendation

**Stop the production qualification of `h512_s8_a`.** It stays the research incumbent, and stage 2 is not run.

- **Two independent requirements fail, and both block even optional use.** The guard could remove one of them at best. The endings would need a second change, for example letting Classical score more endings, which has not been designed or tested for this network.
- **Rescuing it would mean two changes made for known positions,** each with its own validation, a match to show that the changed search is not weaker, and then the whole qualification again on a new engine. Both margin corrections of December failed on positions they had not seen, although they were derived from an independent sample and not from the known failures.
- **Stage 2 cannot help.** No speed or memory result changes a verdict that already fails.

**What is worth keeping from this:**

1. **The zugzwang guard as an ordinary search question, separate from this network.** `mates-60` will probably stop the next candidate too, because all 19 networks score that node the wrong way. Proposed limits, if it is ever approved:
   - One change, on the network path only, with no constant and no second variant. Classical's bench stays at 4,393,349 nodes, and the network's grows by at most 5 percent from 4,664,323.
   - On new positions that no experiment has used, it finds at least as many mates as today's search and loses no mate in 3 or less. This rule rejected both earlier corrections and is not relaxed. About 10,000 positions of the existing order are left, less any that a later training or validation set contains.
   - `mates-60` must be found. `mirror-4` is reported and does not decide, because the guard has no reason to help there.
   - If any of this fails, the idea is closed. If it passes, a match with its own approval decides on the merge.
2. **An earlier check for the next network.** The tactical gate took 4 minutes here and the played endgames about 35. Both can run before a match is played, so that a network with these failures is known before hours of games are spent on it.

**The alternative** is the bounded investigation now, together with one of the endings. It is only reasonable if this network in particular has to reach production.

Changing a requirement is not proposed.

## Limits

- The suite's failures were known before this assessment, and the shared property was found by looking at them. It is a reason for a test, not a result.
- The betas are derived, as stated above. No new trace was made.
- That the one node is the cause was shown for `mates-60` with Empyrean I, by switching the rules off there alone. For `h512_s8_a` the rules were only switched off everywhere. For `mirror-4` the node is therefore inferred from the clearances and from the iteration in which the mate appears.
- Whether these misses cost games is not known. The network has not played Classical.
- The independent review of the qualification evidence is still open. It was planned for after stage 2.
- The endgame suite is small, 9 wins and 9 draws, and each position is played once. The verdict follows the frozen rule. It does not measure how often such endings are lost in games.

## Records

In `2026-12-23-h512-s8a-production-qualification-data/`:

- `stage1/records.zip`: every search of the tactical gate and its repeats, the played endgames and the four-thread run.
- `stage1/*.json`, `stage1/*-parity.txt`: the verdicts, the severity check, the diagnoses and the comparisons with the integer reference.
- `analyze_stage1.py`, `diagnose.py`, `iterations.py`, `replay_endgames.py`, `short_mates.py`: the scripts behind the verdicts, the diagnoses and the tables above. `short_mates.py` reads saved records only. `iterations.py` read the scores per iteration from repeats of the recorded searches.
- `stage1/SHA256SUMS`.
