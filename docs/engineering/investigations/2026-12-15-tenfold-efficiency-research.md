# Can Vex become ten times more efficient on one thread? (2026-12-15)

The original study of 2026-12-15 was research only. It made no new measurement and played no game. Its numbers come from the repository and from published sources. The plan is `docs/superpowers/plans/2026-12-15-tenfold-efficiency-research.md`.

**Status (2026-12-17): closed.** The owner accepted this investigation, the match and the reassessment below, and then closed the tenfold research track permanently. Challenge A and Challenge B are both closed. This is a decision to stop on the evidence. It is no proof that a tenfold improvement is impossible. The smaller findings stay on record, and no implementation backlog was created from them.

The next section replaces the transferred prices with Vex's own and reassesses what is left. Where a later section gives an older figure, it is marked. A final pass over outside literature is in `2026-12-17-tenfold-external-methods.md`. It corrects one omission of this report, which left out best-first search without saying so.

## Reassessment after the time-odds match (2026-12-17)

**Recommendation, accepted on 2026-12-17: stop active work on the tenfold challenge.** Experiment 2 is no longer worth its cost. No other hypothesis takes its place. Nothing found makes Challenge B impossible, and the conditions for looking again are at the end of this section.

### What was measured

Vex 0.8.1 at 6+0.06 lost **410 Elo** to itself at 60+0.6 (95 percent interval 370 to 459, 400 games). That is 123.4 Elo per doubling (111.5 to 138.2), averaged over the range. The report is `2026-12-15-vex-time-odds.md`.

This study had put the cost at about 241 Elo, with 330 as its high case. Both came from Stockfish, and both lie below the measured interval.

### Repriced figures

All conversions below assume that every doubling is worth the same 123.4 Elo. That is a simplification, because only the average was measured. The Elo gains themselves are still transferred from other engines and have not been seen in Vex.

| Item | At Stockfish's 72.6 per doubling | At Vex's average (interval of the slope) |
|---|---|---|
| Strong learned evaluation, 250 Elo as an equal-time gain | 10.9x | **4.1x** (3.5x to 4.7x) |
| The same, 250 Elo as an equal-node gain at half the speed | 5.4x | 2.0x (1.8x to 2.4x) |
| Small corrective network, 57 Elo | 1.7x | 1.4x (1.3x to 1.4x) |
| Everything else together, central values | 3.7x to 4.6x | about 2.5x to 3.0x |

The last row is the least certain. It assumes that the parts for missing search features and for the small network were both converted from Elo. The original derivation was not recorded.

The slope probably falls as time grows. A cut that starts at 60+0.6 would then cost less than 123 Elo for its first doublings, and 250 Elo would buy somewhat more than 4.1x. It would still fall short of ten. The whole cut costs at least 370 Elo at the lower limit, provided that the new engine responds to time as Vex does.

**What Challenge B now asks for.** A candidate has to be about 410 Elo stronger than Vex at 6+0.06. If it also runs at half the speed, it needs about 530 Elo at equal nodes (estimate). The extra doubling lies below the tested range, where it may cost more.

**A correction about chess22k.** This study argued that chess22k, 402 Elo ahead, would still lead Vex on a tenth of the time. If a tenfold cut costs chess22k what it costs Vex, the two would be about level. The argument that an existing engine already meets the target is withdrawn. The 402 Elo remains a fact about chess22k and is no threshold for anything.

### What the evidence does to each opportunity

| Opportunity | Effect of the match | Information still to gain | Cost | Rests on | What would falsify it |
|---|---|---|---|---|---|
| Strong learned evaluation as a route to ten (H18) | **Less plausible, not falsified.** The transferred gain covers 4.1x | High if a strong network existed | Large: data, training and fast inference. Already described in #405 and #353, both deferred | 250 Elo or much more, transferred to an engine with a weaker handcrafted evaluation, where the gain could be larger | A mature network, well fitted to the search, that stays clearly below 410 Elo at equal time |
| Experiment 2, a public network with free inference | **Failure is now the expected result**, by about 160 Elo at the transferred gain | Low, see below | An adapter for a foreign network, a score mapping and 1,000 games | That the mapping and the pruning margins do not decide the result | Its own rule, for one configuration only |
| Small corrective network | Smaller, 1.4x | Useful for strength, little for this question | Moderate: data and training | One self-reported precedent | No gain over the present evaluation at equal time |
| Selective search (H14, H15) | Unchanged, still undetermined | Moderate | Moderate to large. This is the work of Horizon (#401) | That a smaller tree keeps the value of each ply | Lower growth that costs as much strength as it saves |
| Throughput, Java and native (A) | **Worth more Elo, still not tenfold** | Low, the bounds are known | Low for single steps. High for a native port, which is a second engine to prove equal | The slope at the clock in question | A timing that shows no gain |
| Time allocation (H16) | Slightly weaker. Vex already used 89 and 92 percent of its clock | Low | Low | A budget per game | No gain at equal game time |
| All of them together | **Less plausible**, about 2.5x to 3.0x without a strong network | None as a single test | The sum of the parts | Gains that add up | Each part separately |

On selective search, the match adds one reading. From the time and depth of both sides, Vex's search grows by a factor of 1.8 to 1.9 per ply. A tenfold saving at about 15 to 16 plies would need roughly 1.55 to 1.67, if a ply kept its value. Stockfish 19 was recorded at 1.51 on other positions. Trees of that shape therefore exist, but how much strength Vex would lose on the way is unknown. This is the only remaining idea whose possible size is not capped by a known bound. It also has no measured input, and the last tuning of four pruning constants found nothing.

On throughput, the steeper slope works in the other direction. At the average, a build 10 percent faster is worth about 17 Elo, the 1.3x of Challenge A about 49, and 2x about 123. The value at a given clock has not been measured.

### Why Experiment 2 is not recommended

- **The likely result is already known.** At the transferred 250 Elo, the network side would lose by about 160. The match would mostly confirm arithmetic.
- **A failure would say little.** It would cover one network with one score mapping and the search unchanged. A poor mapping could cause it as well.
- **A pass would not be enough.** Inference is free in that design. With inference at half speed, B needs about 530 Elo, and the match only tests for about 410.
- **It comes before the thing it depends on.** If Vex ever has a strong network of its own, the match on the clock answers the real question without an adapter.

The design is kept below for the record.

### Why nothing replaces it

On fixed hardware, a tenfold gain in Challenge B and a gain of about 410 Elo at 6+0.06 are the same thing. Evaluation and pruning can only deliver it by making Vex stronger, and Horizon and Equilibrium already cover that work. NNUE has its own deferred epic. A separate research programme with the same levers would duplicate them.

What was particular to this line of work was throughput on the same tree, which is closed, and the price of time, which is now measured.

### When to look again

These are signals for a new look. They are not funding thresholds, and none of them is a task.

- Some line of work produces a version of Vex whose measured gain near 6+0.06 comes close to the 410 Elo that the cut costs. The match of Challenge B can then be played directly.
- New evidence shows a design that could finish the same tree several times faster, beyond the 3.2x component bound.
- Growth per ply falls clearly below 1.8 with no loss of strength at equal time.

The local slope was considered as a further measurement. It would improve the pricing of small speedups and would not change this conclusion, so it is not proposed here.

## Answer (2026-12-15)

The figures for B in this section are superseded by the reassessment above.

**Challenge A, the same search tree in a tenth of the time: no credible route was found.** The most favourable combination that can be defended reaches about 1.3x in Java and 1.7x to 2.0x with a native port added. This is a provisional finding and no proof of impossibility.

**Challenge B, the same strength on a tenth of the time: nothing demonstrated, and one direction that could plausibly approach it.** That direction is a much stronger evaluation learned offline. Figures transferred from Stockfish put it between about 5x and 11x, depending on how they are read, so even this candidate reaches ten only on the favourable reading. It is a known technique, and Vex has no working example of it. Eleven networks have been screened over 660 games and none passed.

**Further investment:** none for A as a tenfold goal. For B, one measurement is justified now, a match of Vex against itself at a tenth of the clock. It needs no engine change and takes an estimated 1.8 to 3.3 hours. This study gives no support for funding a training campaign before the second experiment below has passed.

## How numbers are labelled

| Label | Meaning |
|---|---|
| Measured | Read from a committed record or a published measurement |
| Bound | Arithmetic on measured values, under a stated assumption |
| Estimate | Arithmetic with at least one assumed or transferred input |
| Speculation | No supporting input. Unsupported, which does not make it false |

Forum posts and engine authors' own figures are measured by someone else on hardware that is often unnamed. They are marked "reported".

## The metric

Reported NPS cannot be used for A. Vex counts a node only when it reaches move generation, and it makes 4.39 moves for every counted node (measured, #473). Counting every made move would raise NPS more than four times with no work saved. Made moves per second fails too, because it penalizes a design that avoids board updates. A is therefore judged on the time to finish the same logical tree.

"The same tree" has three levels of support:

1. Equal node totals and results on the 31 position signature. This is necessary and weak, since two different trees can agree on totals.
2. An equal hash of the ordered node trace (position, depth, window, move, returned score) over a broad corpus.
3. An argument from the source that every decision reads the same inputs.

Past Vex work has shown level 1. A claim of tree equivalence needs levels 2 and 3. The contents of the transposition table and the history tables feed back into the tree, so a change to how either is sized or filled belongs to B.

## What Vex spends its time on

| Quantity | Value | Label |
|---|---|---|
| Counted nodes per second, #434 build, native, depth 13 | 475,253 | Measured |
| Same measure, v0.8.1 candidate | 481,263 | Measured |
| Drift of the v0.8.0 jar between sessions (443,481 on 2026-12-09, 466,994 in the v0.8.1 qualification of 2026-12-12 to 2026-12-14) | 5.3 percent | Measured |
| Time per made move, from 442,376 to 481,263 NPS and 4.39 makes per node | 473 to 515 ns | Estimate, counts and times come from different runs |
| Target for A per made move of today's tree | 47 to 52 ns | Estimate |

The 4.39 covers ordinary search and quiescence makes. Null moves and legality checks are left out.

The profile splits the time as follows. It is one recording of 717 samples from 2026-12-07, before #471, #473 and #475, so every share is provisional. Across three nearly identical builds the self time of `alphaBeta` reads 7.1, 8.0 and 11.0 percent.

| Work, inclusive of what it calls | Share of samples | Time in a 10.0 s bench |
|---|---:|---:|
| Evaluation | 21.1% | 2.1 s |
| Move ordering, exchange evaluation included | 14.5% | 1.5 s |
| Move generation and legality | 12.7% | 1.3 s |
| Make and unmake | 10.8% | 1.1 s |
| Transposition table probe | 8.9% | 0.9 s |
| **Whole budget under A** | **10%** | **1.0 s** |

These rows overlap, because a method is credited whenever it appears on a sampled stack. Legality checks can call make, for example. They must not be added up and subtracted from 100. Quiescence is 14.8 percent inclusive and cuts across them.

## Challenge A

Two kinds of bound have to be kept apart.

**Component bound.** The 20 largest self times do not overlap and add up to 69.2 percent. If exactly those samples became free and everything else stayed fixed, the gain would be 3.2x. This limits optimizations inside the present design.

**Architectural bound.** A redesign can remove downstream work that the profile books elsewhere, so 3.2x does not bind it. No hard floor for a redesign was found. What can be said is narrower. Reverse futility returns the corrected evaluation minus a margin, and a quiescence stand-pat can return the evaluation itself. An identical tree needs identical values at those places. The values could be reused or updated instead of recomputed, so today's evaluation cost is no floor either. It does show the scale of the task: evaluation as it stands takes about 2.1 s of the bench, twice the entire budget, before any other work is paid for.

The nearest outside reference is a hint and no more. The fastest search speeds found for handcrafted engines are 7 to 8 million nodes per second (reported, Dumb and Leorik). Vex makes about 2 million moves per second. Those engines count nodes differently and ran on other hardware, so the ratio is only indicative. No engine was found near the 20 million that A asks for.

### Combination

Factors are not multiplied. Every idea is applied to one baseline of 100 time units, and work removed twice counts once. The ledger below is an illustrative scenario from the cost critic, using the most favourable value that could be defended for each step.

| Step | Work it acts on | Removed | Added | Net |
|---|---|---:|---:|---:|
| Early table loads | Table probe, 8.9 | 6.0 | in the net | 6.0 |
| Table and draw exits without a make | Make and unmake, 10.8 | 0.5 | in the net | 0.5 |
| Position held in a vector register, copy instead of unmake | Make and unmake, the rest | 4.0 | in the net | 4.0 |
| Incremental attack state | Evaluation 21.1, legality and attack tests | 9.0 | in the net | 9.0 |
| Evaluation memo | Evaluation left after the step above, 14.1 | 7.0 | 2.0 | 5.0 |
| Quiescence memo | Already covered by the evaluation memo | 2.0 | 2.0 overlap | 0 |
| **Total** | | | | **24.5** |

That leaves 75.5 units, or 1.32x (estimate). The removals are taken from the overlapping inclusive pools above, so 24.5 may still count some work twice and 1.32x leans high. Multiplying the stand-alone factors in the outcome table (1.05, 1.06, 1.15, 1.04 and 1.10) would have claimed 1.46x. A second critic used central values and got 1.15x.

A native port is priced at 1.3 to 1.48, the upper end being the one measured Java to C ratio for the same move generator (reported). That brings the favourable case to between 1.7x and 2.0x. Carrying a move generator's ratio over to a whole engine is an assumption, and some of the Java savings could overlap with it.

## Challenge B

### The premise, restated

Equal strength on a tenth of the time means gaining, at equal time, whatever a tenfold cut costs. When this was written, that cost had never been measured for Vex. It is now 410 Elo (370 to 459), above every estimate in this table. Other engines give a wide range:

| Source | Cost of a tenfold cut | Label |
|---|---|---|
| One Stockfish thread at 8 times the time, +217.9 Elo, extended to ten | about 241 Elo | Estimate |
| Stockfish 8 near 17 million nodes per move, about 21 Elo per doubling | about 70 Elo | Estimate |
| Stockfish at a higher local slope, 100 Elo per doubling | about 330 Elo | Estimate |

The cost rises steeply at low node counts, so it could exceed this range at fast controls.

### Why some engine could plausibly meet the target

The comparison with 241 Elo in this paragraph is withdrawn, see the reassessment.

chess22k 1.14, also a Java engine, beat Vex 0.8.1 by 85 wins to 3 with 12 draws at 10+0.1 on this host. That is 402 Elo, interval 328 to 517 (measured). If chess22k lost the central 241 Elo to a tenfold cut, it would still lead Vex at a tenth of the time. At the pessimistic corner, 328 against 330, it would only be level. This is an extrapolation. The uneven match has not been played, and chess22k's own response to time is unknown.

It also says nothing about how far Vex itself can move, and it leaves open why chess22k is stronger, because its speed on this host is not recorded. Stockfish 19 gives a hint. Over the 26 reference searches that lasted at least a second, it ran at a median 1.38 million nodes per second here (1.40 million over all 30). Vex makes about 2 million moves per second on its bench. The positions and counting rules differ, so this does not rank the two per move. It does make raw speed an unlikely main reason for a rating gap of about 900 Elo (estimate, from a chain of rating lists).

### What could close the gap

Every factor in this section uses Stockfish's 72.6 Elo per doubling and is superseded by the repriced table above.

| Lever | Equivalent speed | Label |
|---|---|---|
| Strong learned evaluation, if 250 Elo is already an equal-time gain | 10.9x | Estimate, transferred from Stockfish at 72.6 Elo per doubling |
| The same, if 250 Elo is an equal-node gain and the network halves the speed | 5.4x | Estimate, same transfer |
| Everything else together, central values | 3.7x to 4.6x | Estimate built on speculative inputs |
| Everything else together, every favourable value at once | above 10x on paper | Speculation |

These are scenarios and set no ceiling for Vex. The 250 Elo is the Stockfish project's statement about mature networks, and the source read does not say on which basis it was measured. An earlier test of Stockfish 13 reported that the network matched the old evaluation with 16 times fewer nodes at very high node counts, at about half the speed. That would be about 8x. The same test found no advantage below about 800 nodes per move.

The central value for everything else is a sum of doublings of speed:

| Part | Doublings |
|---|---:|
| Throughput, with a native port | 0.45 |
| Missing search features | 0.6 |
| Small corrective network | 0.84 |
| Time allocation, only if the budget is per game | 0 to 0.3 |
| **Total** | **1.9 to 2.2** |
| Needed for ten times | 3.32 |

The sum ignores how these changes alter each other's node mix, so it is probably optimistic.

## Strongest opportunity

**Hypothesis.** With its search otherwise unchanged, Vex with a strong learned evaluation plays at least as well on a tenth of the nodes as Vex does today on all of them.

**Why it survives**

- It is the only single lever found with outside evidence anywhere near the right size.
- Vex's own failures are evidence against the recipes that were tried, and weak evidence about a larger network trained on correct labels. The best of the 11 screened networks scored 3 wins, 56 losses and 1 draw. All of them were trained on at most about 43,000 positions, and the labels were inverted for 47 percent of the Stage 1 rows, about a quarter of the combined corpus. Leorik used over 6 billion positions and Calvin 2.7 billion (reported). How many Vex would need is unknown.
- Java is no obstacle in principle. Calvin, a Java engine, is listed at 3608 on CCRL Blitz.

**What could invalidate it**

- A tenfold cut may cost Vex much more than 241 Elo.
- Vex's pruning margins are tuned to the handcrafted evaluation and may waste a better one.
- The missing strength may be in the search. Vex still lacks ProbCut, internal iterative reduction, continuation history and a quiescence table probe.
- Inference may cost more than the one doubling assumed. No current measurement exists for Vex.
- The training data may be too expensive. Stockfish labelling was recorded at roughly 4 hours per million positions on one thread, so a billion would take about 170 days of one thread (estimate). Labelling with Vex's own depth 13 searches, at about 0.30 s each, would take about 3,500. Public data could avoid most of this.

**The runner-up** came out of the reopened round: a small network added to the handcrafted evaluation and trained only on its error, with output weights starting at zero. It begins with exactly today's scores, though not today's speed, and may need far less data. One self-reported precedent gives +57 Elo, plus or minus 28. On the Stockfish slope that is 1.7x, or about 2.3x at the upper end. It is worth keeping as ordinary strength work, and nothing found suggests it could reach 10x alone.

## Smallest next experiments

The first was played on 2026-12-17. The second has not been run and is no longer recommended.

### 1. What does a tenfold cut cost Vex? (played: 410 Elo)

| Item | Design |
|---|---|
| Question | Elo lost by Vex 0.8.1 at 6+0.06 against itself at 60+0.6 |
| Unit | One opening played twice with colors reversed. Games in a pair are not independent |
| Size | 200 pairs, 400 games, no opening repeated. Expected interval about plus or minus 35 to 40 Elo near a 240 Elo loss |
| Held fixed | Same jar, host and hash, one thread, concurrency 6, recorded seed. No opening book, tablebases or pondering. Adjudication, process reuse and time-loss rules written down before the first game, with the usual host memory and CPU monitoring |
| Also recorded | Search time actually used by each side, since a tenfold clock need not mean tenfold thinking |
| Cost | 1.8 hours if clock use scales with the clock, 3.3 hours at the 121.7 games per hour recorded for even 60+0.6 games (estimate) |
| Sensitivity | Passes if the lower 95 percent limit of the loss is clearly above the 10 Elo margin |
| Use of the result | A measurement, with no continuation or funding threshold. Later investment depends on the result, its uncertainty, implementation cost and competing work. chess22k's 402 Elo lead sets no ceiling on what an evaluation could gain |

The short side stays near the 5+0.05 at which Vex is normally tested. Whether Java warm-up still matters there has not been measured. The match scripts pass one clock to both engines, so the prepared protocol sets a clock per engine. That protocol replaces this table where they differ.

This result is useful whatever happens to the hypothesis. It gives Vex's own average Elo per doubling over this range, which would replace other engines' figures when speed and pruning proposals are priced. It does not give the local slope at either end.

### 2. Is evaluation really the missing factor? (not recommended)

This is the smallest test found that can falsify the hypothesis. It can do so only for one named configuration with the search unchanged. It needs a research-only adapter that lets Vex's search call an existing strong public network, so it is implementation work and is outside this authorization.

| Item | Design |
|---|---|
| Arms | Vex with the strong network on N/10 nodes against current Vex on N nodes |
| Budget | `go nodes`, which charges alpha-beta and quiescence entries alike. Inference time is deliberately free, which favours the hypothesis |
| N | Set before the match from a calibration of entries per move at 60+0.6. The UCI `info nodes` figure cannot be used, because it leaves out quiescence |
| Fixed in advance | The network and its license, and a score mapping fitted on positions not used in the match |
| Checked before play | Which side the score favours, that the network is really the evaluator in use, and how well the mapping fits near the pruning margins and the adjudication thresholds |
| Also recorded | Entries used, evaluator calls, wall time and memory for each side |
| Size | 500 pairs, 1,000 games, no opening repeated. One-sided 95 percent limit about 14 Elo at parity |
| Cost | Depends on the network's inference speed in Java, which is unknown. It has to be measured and stated before approval |
| Configuration falsified if | The upper limit is below 0 Elo. Free, strong evaluation did not cover the cut |
| Configuration supported if | The lower limit is above 0 Elo. B itself then needs a separate match on the clock, with inference paid for |
| Otherwise | Undetermined, and not enough to fund training |

A failure would not rule out every learned evaluation. A bad mapping or a clash with the pruning margins could also cause it, which is why those checks come first. Retuning the search around the network would be a new hypothesis and a new experiment, with no rescue inside this one.

### Final claim, if a candidate ever exists

Non-inferiority at a tenth of the clock, with a 10 Elo margin. H0 is a loss of 10 Elo or more. The match has a fixed number of pairs and passes when the one-sided 95 percent lower limit, computed from pair scores, is above -10 Elo. The power target is 90 percent at a true difference of zero.

The size depends on the variance of the mean score of a pair, which is unknown for an uneven clock. Recorded even matches give 0.054 (200 pairs at 60+0.6) to 0.075 (489 pairs at 5+0.05), so the plan is 2,200 to 3,100 pairs, or about 4,500 to 6,200 games. A 5 Elo margin needs about four times as many. Experiment 1, run under the same protocol, is the sensitivity control: a match that cannot detect the loss from the cut cannot show that a candidate avoided it. A result that is merely "not significantly worse" does not meet the criterion.

## Every hypothesis and its outcome

The investigation produced 43 hypotheses: 39 in the independent round (31 from four investigators, 8 from the coordinator) and 4 in the reopened round. The first 39 were grouped by mechanism into 19 groups. Three critics attacked each group on cost, prior art and correctness. Factors are the most favourable defensible value for the group alone. They are the values of 2026-12-15. Those for H18, H19 and the reopened groups were converted from Elo, or may have been, at Stockfish's slope, so they are too high for Vex.

| Group | Original ids | Outcome | Factor | Deciding reason |
|---|---|---|---|---|
| H01 Table memory stalls | `machine-tt-overlap-plain-array`, `transfer-cache-resident-tt`, `machine-structure-locality-tt-index`, `coord-7` | Building block | 1.05, bound 1.09 | The probe is 8.4 percent of self time. Real prefetching gained 0.6 to 2.8 percent elsewhere (reported) |
| H02 Resolve exiting children at the parent | `coord-1`, `machine-sibling-lanes-at-all-nodes`, `knowledge-premake-key-mlp`, `search-leaf-delta-materialization`, `transfer-lazy-make` | Building block, `coord-1` range falsified | 1.06, bound 1.12 | Only 4.8 percent of made moves exit on the key alone. Most exits need the child's exact evaluation |
| H03 Incremental attack state | `machine-incremental-attack-map`, `knowledge-incremental-piece-terms` | Building block | 1.15 | Attack sets are rebuilt several times per position, but the work involved is under a fifth of the time |
| H04 Position in a vector register | `machine-board-in-register-copymake` | Building block | 1.04, bound 1.12 | Make and unmake are 10.8 percent |
| H05 Exact replay of subtrees | `machine-qsearch-pure-memo`, `machine-subtree-replay-versioned`, `search-subtree-replay-cache`, `coord-4` | Building block, quiescence only | 1.06, bound 1.17 | Main-search subtrees depend on changing history and table state. Even quiescence needs the window, remaining depth and repetition context in the key |
| H06 Evaluation memo | `knowledge-eval-memo` | Building block | 1.10, bound 1.27 | The hit rate is unmeasured |
| H07 Table move before generation | `knowledge-staged-hash-first` | Duplicate | 1.006 measured | Rejected in #474 at a time ratio of 0.9943 |
| H08 Evaluation cascade | `search-window-aware-eval-cascade`, `transfer-cascade-bounds` | Building block for B. For A, returning a substitute score is falsified and an exact cascade with a fallback is undetermined | 1.12, bound 1.27 | Reverse futility and stand-pat return values built on the evaluation, so a substitute score there can change the tree |
| H09 Batched speculative evaluation | `transfer-batched-speculative-eval` | Falsified as stated | 1.00 | It saves by reusing dense-layer weights, and Vex's evaluators have no such layers. Other kinds of batching are under H01 and H02 |
| H10 Native build | `transfer-aot-pgo-native` | Building block | 1.5 | One reported same-algorithm ratio of 1.48. It also creates a second implementation to prove equal |
| H11 Specialize to the root position | `coord-8` | Duplicate | 1.03 | The pawn cache and incremental sums already hold the slow-changing part |
| H12 Results covering sets of positions | `coord-5`, `knowledge-nogood-relevance`, `transfer-readset-nogoods` | Falsified for proofs that end in the present evaluation | 1.0 | That evaluation reads the whole board, so the stored pattern becomes the exact position. Reuse of single evaluation terms stays open |
| H13 Predict the child's bound | `knowledge-child-bound-predictor` | Building block | 1.15 | Reverse futility exits are 0.36 per made move. The proposal assumed 0.66 |
| H14 Learned or calibrated selectivity | `search-probability-budget`, `transfer-risk-controlled-pruning`, `machine-cycle-priced-effort` | Undetermined | none supported | Vex grows 1.89 times per ply against 1.51 for Stockfish 19. Depths and position sets differ, so this only hints at room. The last tuning of four pruning constants was null |
| H15 Opponent-model pruning | `search-opponent-model-pruning` | Undetermined | none supported | Largely overlaps late move pruning. A wrong model loses the minimax guarantee |
| H16 Time by value of computation | `coord-6`, `knowledge-difficulty-budget`, `search-game-level-voi`, `transfer-game-budget-allocation`, `search-satisfice-decided` | Building block | 2.0, speculative | Applies only if the budget is per game. Part of it already exists |
| H17 Learned quiescence | `coord-3` | Stated range falsified, mechanism a weak building block | bound 1.17 | Quiescence is 14.8 percent, and a quiescence tree averages 1.55 nodes |
| H18 Better knowledge per node | `coord-2` | Survives, narrowed to a strong learned evaluation | 5.4 to 10.9, transferred | See above |
| H19 Multi-key online correction | `knowledge-multikey-online-residual` | Building block | 1.12 | Small by its own arithmetic. The existing table has defects worth fixing first |
| Reopened | `reopen-residual-eval-net` | Survives, narrowed | 2.3 | See the runner-up above |
| Reopened | `reopen-search-gap-differential-bundle` | Building block | 2.3 | Per-feature gains are other engines' figures |
| Reopened | `reopen-slider-table-footprint` | Building block | 1.05 | A bounded share of 11.9 percent |
| Reopened | `reopen-four-pool-stack` | Survives, narrowed | 3.7 to 4.6 central | Misses the target unless every favourable value holds at once |

The critics split on four groups. H11 was settled as a duplicate because what remains outside the cache changes on nearly every move. H14 and H15 stay undetermined because no critic had a measured input. For H17, one critic called the idea falsified. The evidence contradicts its stated factor of 1.2 to 2, and the cost of a suitable network is unmeasured, so the mechanism itself is not refuted.

H12 is the most interesting idea that failed. The cause is Vex's present evaluation, and one whose terms each read few squares could bring the idea back.

## Smaller findings worth keeping

- The correction history key XORs white and black pawns, which never share a square, so it loses which side owns each pawn (`Searcher.java:1511`). One 32 centipawn error at effective depth 16 or more takes an empty entry to its cap, and nothing decays within a search (`Searcher.java:1909` to `1915`). The table starts empty at every `go`.
- A table replacement makes two volatile `AtomicLongArray.set` calls (`TranspositionTable.java:287`). Single-thread play does not need that guarantee. What a weaker store would save has not been measured.
- Large pages for the table need only a JVM flag and have not been tested.
- One pass counting evaluation repeats and quiescence repeats would price H05 and H06 together.

None of these is a step toward 10x.

## Limits of this study

- The profile is small and out of date. No hardware counter data was found, so stall and misprediction costs are inferred from published latencies.
- The gain from a learned evaluation and most B factors come from other engines. Their transfer to Vex is an assumption. The Elo cost of time was one of these too. Its transferred value turned out 41 percent too low, which is a warning about the rest.
- The measured cost comes from self-play on one host at one pair of clocks. Elo differences from different matches do not add exactly, so sums such as 410 plus one doubling are estimates.
- Rating comparisons mix different lists and test conditions.
- Some web sources were read through a page summarizer, so exact wording was not always checked. No search can show that an idea is new.
- All investigators and critics were instances of one model family and received the project's instructions, so their agreement is weaker than independent agreement. One read-only review by a different model (gpt-6.2-sol, medium effort) followed. It checked the repository claims and the arithmetic and did not re-read the web sources. Its confirmed findings are incorporated here.

## Sources

Repository records:

- `dev-entries/phase-23.md`, lines 70 to 78 and 767 to 785 (engines and match results), 475 to 487 (speed), 715 to 725 (node accounting)
- `docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/jfr-lookup.txt` (profile)
- `docs/engineering/investigations/2026-12-10-runtime-candidates-time-to-depth-data/MANIFEST.md` (#471, #473 and #474)
- `docs/engineering/investigations/2026-12-09-release-080-time-to-depth-data/MANIFEST.md` (first v0.8.0 session)
- `docs/engineering/investigations/2026-12-15-release-081-qualification-data/` (v0.8.1 speed, second v0.8.0 session, and pair variance from the PGNs in `ltc-475-20261213` and `release-081/sprt`)
- `docs/engineering/investigations/2026-12-15-external-diagnostic-replay-data/records.zip` (Stockfish 19 speed)
- `docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md` (network record)
- `docs/architecture/research/2026-12-02-playing-strength-roadmap.md` (missing search features)

External:

- [Stockfish wiki, useful data](https://github.com/official-stockfish/Stockfish/wiki/Useful-data) and [advanced topics](https://official-stockfish.github.io/docs/stockfish-wiki/Advanced-topics.html)
- [Strength against compute for Stockfish 8 and Houdini 3](https://www.lesswrong.com/posts/4MLBK7iCW3vYd93Mn/a-closer-look-at-chess-scalings-into-the-past)
- [Stockfish and Lc0 at different node counts](https://www.melonimarco.it/en/2021/03/08/stockfish-and-lc0-test-at-different-number-of-nodes/)
- [CCRL Blitz](https://www.computerchess.org.uk/ccrl/404/), [Calvin](https://github.com/kelseyde/calvin-chess-engine) and [Leorik](https://github.com/lithander/Leorik)
- [One move generator in C, C# and Java](https://talkchess.com/viewtopic.php?t=82843), [move generation and search speeds](https://talkchess.com/viewtopic.php?p=983035), [Leorik speeds](https://talkchess.com/viewtopic.php?p=927043) and [prefetch results](https://talkchess.com/viewtopic.php?p=589959)
- [Plaat and others on minimal trees](https://arxiv.org/abs/1702.03401)
- [Zen 4 memory latency](https://chipsandcheese.com/p/amds-zen-4-part-2-memory-subsystem-and-conclusion)
- [Residual network precedent](https://huggingface.co/shubhxho/sable-chess-net), self-reported

Method: the idea generation, appraisal and experiment design followed skills from Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026), Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents, [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065).
