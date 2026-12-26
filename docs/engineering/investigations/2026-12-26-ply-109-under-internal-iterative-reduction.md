# Ply 109 under internal iterative reduction: the cause, two variants and the disposition

Date: 2026-12-26. Candidate: `7f78f722` (draft PR #587). Develop: `722c336a`, run as the research jar with `-Dvex.off=iir`, which gives develop's lines on all 31 bench positions with both evaluators. Research code: branch `research/iir-ply109` at `627c3b0e`, local and not for merge, kept here as `research.patch`. The plan with its hash, the patch, the result of every known mate and the counterfactuals are in the [data folder](2026-12-26-ply-109-under-internal-iterative-reduction-data/). The harnesses and the full rows are in `vex-nnue-work/integration-20261226/587/`, outside the repository. This follows [the first study](2026-12-25-internal-iterative-reduction.md), which left open why the cold search of ply 109 costs so much more.

Nothing here measures playing strength. No timing was taken, because every run shared the host. A call is one entry into alpha-beta or quiescence. Unless a line says otherwise, a search is cold, with Hash 64 and contempt 50. V0 is the rule as the candidate has it.

## Verdict

- The failure at ply 109 is a late discovery of a correct result.
- Its trigger is one table collision. A pawn ending shares a slot with one position of the mating line, so that position has no table move and is reduced by one ply at each visit. With 12 other table layouts the candidate proves the mate at iteration 10, as develop does, with fewer calls.
- One ply becomes three iterations because razoring, which develop has too, then hides the quiet mating checks. The calls grow so far because Vex has no mate distance pruning.
- Of the two variants fixed in advance, the reduction restricted to PV and expected cut nodes (V1) passes the rule for keeping one. It gives up part of the gain. Its pass of the ply 109 assertion is no evidence for it.

## What the failing test protects

`MateTtRepetitionRegressionTest` was written for #287. The table key omits the repetition history, so a cached mate score could cut a node in a history where its line repeats. At ply 109 the engine then stopped at iteration 2 or 4 on `e6f6` with a mate whose line does not end in checkmate.

| Assertion at ply 109 | What it is |
|---|---|
| The move is not `e6f6`, the score is a mate in six, the line of 11 plies ends in checkmate | The invariant of #287 |
| A repeat on the warm table still reaches the mate in six | The invariant that the table does not hide the shorter mate |
| The mate is proved by iteration 12, warm and cold, and cold no earlier than 10 | The shape of one search. Develop needed 10, the bounded quiet history of #352 needed 12 cold, and `8bcb2220` gave the warm search the same 12 |

The depth bound is not what catches #287. With both table guards removed all five tests of the class fail, and ply 109 fails on the mate distance (commit message of `8bcb2220` and the dev entry of 2026-12-23). The bound states a cost expectation. It is unchanged here.

## Wrong behaviour or late discovery

Late discovery. The history of the game plays no part: the FEN alone gives the same trees as the full game.

| Iteration | Move of the candidate | Score | Stockfish 18 after that move, depth 40 |
|---|---|---|---|
| 1 | `d4e5` | 960 | mate in 12 |
| 2 to 5 | `e6f5` | 972 to 1006 | mate in 5 |
| 6 | `e6e5` | 1051 | mate in 5 |
| 7 | `d4a7` | 1088 | mate in 7 |
| 8 and 9 | `e6f5` | 1096 and 1108 | mate in 5 |
| 10 to 12 | `f7f5` | 1562 to 2037 | mate in 7 |
| 13 | `e6f5` | mate in 6 | mate in 5 |

Stockfish gives the root as a mate in 6. Every move that an iteration preferred still forces mate. `e6f6` would repeat a game position and is never chosen. The halfmove clock is 3. The final line has 11 plies and ends in checkmate.

## Where the extra work comes from

### The iteration that finds the mate, in both builds

| | develop | candidate |
|---|---|---|
| Iteration that proves the mate | 10 | 13 |
| Calls in that iteration | 3,656,829 | 16,542,401 |
| Calls in all iterations before it | 102,417 | 526,962 |
| Share of the mate iteration at ply 11 or beyond, past the length of the mate | 86% | 96% |
| Share of the mate iteration with a mate-range window | 99.9% | 99.3% |
| Mating threat extensions in it | 91,064 | 372,619 |

The mate iteration is expensive in both builds for reasons that predate the reduction:

- null move and the pruning that rests on the static value are off in a mate window;
- a table score in the mate range never cuts (#287);
- a horizon node whose alpha is a mate gets one more ply;
- there is no mate distance pruning, so nodes far beyond the mate already found are searched in full.

As a counterfactual only, mate distance pruning was added to both builds. The mate iteration fell to 3,527,169 calls in the candidate (79% fewer) and to 1,045,050 in develop (71% fewer). The iteration that proves the mate did not move. The prediction was at least 80% in both, and the rest of the growth was not traced.

Repeated reductions along one path do not drive it: of the candidate's iteration 13, 13.18 M calls had no reduction above them, 2.74 M had one, 0.60 M two and 0.02 M three.

### The trigger: one slot

Position A, `8/5p2/2b5/7p/3b3P/5k1K/8/8 b`, is the mating line after `e6f5 g3h3 f5f4 h3h2 f4f3 h2h3` (the line through `e6e5` reaches it too). Position B, `8/4kp2/8/7p/5K1P/8/8/8 w`, is a pawn ending elsewhere in the tree. Their keys, `972687f017652c10` and `2a0346b2dd40ed52`, fold to indices that agree in the low 24 bits, so they share a slot at every table size from 8 to 256 MB. That is why the first study saw the delay at every Hash size. A different key always replaces the resident, and B was stored over A in each of iterations 9 to 13.

The pair is chance. With the engine's own keys, 1,000,000 random positions give 30,081 pairs with the same 24 bit index, and random keys would give 29,802 on average. A search that stores 100,000 positions holds some hundreds of such pairs.

A therefore has no table move when it is visited. At iterations 10, 11 and 12 it is searched at depth 3, 4 and 5 where it would have had 4, 5 and 6. Its mating move `f3f2` is ordered first anyway and gets no late move reduction, so the move is searched at depth 2, 3 and 4. With A's entry in place the mate is found with depth 3 below `f3f2`, at iteration 10.

### Why one ply becomes three iterations

At iteration 10 the search is one ply short. By iteration 11 a promotion line has raised the root score to 1869, and by iteration 12 to 2037. The attacker on the mating line has a static value near 1050. Razoring (depth 2 or less) now replaces the attacker's node by a quiescence search, which plays captures and promotions and no quiet checks:

| Iteration | Razored node, on the mating line | Static value, alpha | Move not searched |
|---|---|---|---|
| 11 | after `f3f2 h3h2` | 1063, 1869 | `d4e5`, check |
| 12 | after `d4e5 h2h3` | 1033, 2037 | `c6d7`, mate |

### Counterfactuals

One change at a time to the candidate, production table layout:

| Change | Mate proved at iteration | Calls |
|---|---|---|
| None | 13 | 17,069,363 |
| B is not stored | 10 | 2,575,338 |
| A is not reduced, the collision stays | 10 | 2,575,120 |
| No razoring at the two nodes above, collision and reduction stay | 11 | 3,878,798 |

A second test changes only which positions share a slot, by a salt on the index function. In 12 of 12 salted layouts the candidate proves the mate at iteration 10 with 2,322,986 to 2,692,026 calls. Develop needs iteration 10 in all 12, with 3,554,958 to 3,820,955 calls. The "3.5 to 14.9 times" of the first study comes from the production layout at several Hash sizes, which all share the collision.

### The other features at ply 109

| Feature | Part in the failure |
|---|---|
| Razoring | Hides two quiet checks once the search is late |
| Check extension | Applies after `d4e5` as designed |
| Late move reductions | None at A, whose mating move is ordered first |
| Null move and reverse futility | No cut seen at the line positions checked |
| Singular extension | Needs a table move, which A does not have |
| Rules for six pieces or fewer | Not involved: seven pieces, Classical |

## The same mechanism in other positions

### How often a reduced position had been stored before

Share of the reductions that fall on a position which the same search had stored and the table had since lost:

| Set | Hash | V0 Classical | V0 Empyrean I | V1 Classical | V1 Empyrean I |
|---|---|---|---|---|---|
| 31 bench positions, depth 13 | 16 | 7.0% | 7.4% | 6.2% | 6.4% |
| 31 bench positions, depth 13 | 64 | 2.1% | 2.5% | 1.7% | 1.8% |
| 40 middlegame positions, depth 12 | 16 | 3.6% | 4.5% | 3.3% | 3.7% |
| 40 middlegame positions, depth 12 | 64 | 1.0% | 1.3% | 0.8% | 1.0% |

The trigger is common. The rule assumes that the next visit of a node finds a table move, and an eviction breaks that assumption, as the fifty-move horizon of the first study does. Develop loses only move ordering at such a node.

### Neighbouring plies

Iteration that proves the shortest mate, Hash 64, contempt 50. Each cell gives the production layout, then salted layouts 1 to 8:

| Ply (mate in) | develop | V0 | V1 | V2 |
|---|---|---|---|---|
| 105 (8) | 15; 13 to 16 | 14; 13 | 14; 13 to 14 | 14; 13 to 14 |
| 107 (7) | 12; 12 | 12; 12 | 12; 12 | 12; 12 |
| 109 (6) | 10; 10 | 13; 10 | 10; 10 to 11 | 13; 10 |
| 111 (7) | 12; 12 | 12; 12 | 12; 12 | 12; 12 |
| 113 (6) | 10; 10 | 13; 10 | 10; 10 to 11 | 13; 10 |

Ply 113 fails the same way as ply 109 and in the same layout only. The production layout was also run with other Hash sizes (8 to 128) and contempt values (0 and 20). V1 is never later than develop there. V0 is later at plies 109 and 113 in every setting, and at ply 105 by one iteration with Hash 8 and 16. At Hash 16 it stops at a mate in seven at ply 109.

### The mates that V0 loses and gains on the screen

Most of these differences repeat across table layouts, so they come from the rule and not from one layout. The mates were selected in the production layout, which flatters the contrast a little. Searches that found the mate over the production layout and salted layouts 1 to 8:

| Mates of the screen, by V0 in the production layout | Count | develop | V0 |
|---|---|---|---|
| Classical, lost | 8 | 62 of 72 | 1 of 72 |
| Classical, gained | 44 | 1 of 396 | 384 of 396 |
| Empyrean I, lost | 14 | 98 of 126 | 22 of 126 |
| Empyrean I, gained | 37 | 5 of 333 | 318 of 333 |

For scale, the whole set was also run in two salted layouts. Between two layouts of one build the following numbers of mates change between found and missed: develop 0 to 1 with Classical and 5 to 8 with Empyrean I, V0 7 to 9 and 4 to 14.

### The 14 mates that develop finds reliably and V0 never does

Selected by rule: develop finds the mate in at least 8 of the 9 layouts and V0 in none. There are 7 with each evaluator, and both newly missed mates in three are among them.

- Without a node limit V0 proves all 14, 0 to 3 iterations after develop, with 1.1 to 44 times develop's calls.
- With razoring off in both builds, at 1,000,000 nodes: V0 finds 5 of 7 with Classical and 0 of 7 with Empyrean I. Develop finds 3 and 7.
- With mate distance pruning in both builds, at 1,000,000 nodes: V0 finds 6 of 7 and 7 of 7. Develop finds 7 and 7.

So 13 of the 14 are a matter of cost. The mate is found later, and without mate distance pruning the later mate iteration does not fit the node budget. Razoring takes part with Classical and was not shown to with Empyrean I.

### Bishop and knight endings

The first study reported longer bishop and knight mates (24.9 moves for develop and 27.4 for the candidate). The same 25 positions were played out at 200,000 nodes a move with Empyrean I in five layouts:

| Build | Mates of 25, per layout | Mean moves where mated, per layout |
|---|---|---|
| develop | 17, 12, 14, 8, 6 | 22.6 to 29.3 |
| V0 | 17, 17, 13, 12, 16 | 22.9 to 27.0 |
| V1 | 12, 12, 13, 15, 11 | 23.8 to 28.2 |

The earlier difference lies inside the spread between layouts. With 25 positions and a spread this wide a real loss could still be hidden. The two bishop positions are all mated by every build in every layout except one V1 game, with mean moves of 15.0 to 17.6.

## Variants

The plan was written and hashed before either variant was built (SHA-256 `a8bc237d2aaf849a15f0b4042446f0b777c2098aaad8af566b36e9772e1103ca`). The diagnostic switches ran before it and could not be kept. It states in advance that a pass of the ply 109 assertion is no evidence, since almost any change to the tree moves the collision. Two variants were tried.

- **V1**, the reduction only at PV nodes and expected cut nodes, minimum depth unchanged. At an all node every move is searched whatever the order, so a missing table move costs no ordering there. Current Stockfish has this form (`if (!allNode && ...) depth--`). It was known when the variant was chosen that A is an all node.
- **V2**, V0 with the quiet history of a reduced node updated at the searched depth, the open defect of the first study. No effect on the mechanism was predicted.

In V1 the expected node type is kept per ply and set by the parent before each child search:

| Child | Expected |
|---|---|
| Late move reduction probe, root sibling | cut node |
| Other zero window child, verification reply | the opposite of the parent (the verification node itself is the parent's ply and keeps its type) |
| Null move child | all node |
| Full window child of a PV node | PV node |

The rule for keeping a variant:

| | Condition |
|---|---|
| K1 | With the key off, the 31 bench positions give develop's lines with both evaluators |
| K2 | No suite failure other than tree shape pins, and the mate assertions pass unchanged |
| K3 | On the screen, more mates gained than lost with p below 0.01 with both evaluators, and no defect |
| K4 | At least half of V0's net gain with each evaluator (+18 and +12) |
| K5 | At least as many good cells as develop: plies 105 to 113 in layouts 0 to 8, a mate proved by iteration 12 |

Results (C is Classical, E is Empyrean I, the screen is 1,050 known mates at 1,000,000 nodes):

| Measure | develop | V0 | V1 | V2 |
|---|---|---|---|---|
| Bench lines with the key off | reference | 31 of 31 | 31 of 31 | 31 of 31 |
| `MateTtRepetitionRegressionTest`, tests passed of 5 | not run here | 4 | 5 | 4 |
| engine-core failures of 1,059 tests | not run here | 1, ply 109 | 4, all pins | 3, ply 109 and 2 pins |
| Screen found, C | 730 | 766 | 756 | 764 |
| Net (lost, gained), C | | +36 (8, 44), p = 4e-07 | +26 (5, 31), p = 1.3e-05 | +34 (8, 42), p = 1.2e-06 |
| Screen found, E | 771 | 794 | 792 | 797 |
| Net (lost, gained), E | | +23 (14, 37), p = 0.0018 | +21 (10, 31), p = 0.0015 | +26 (14, 40), p = 0.00054 |
| Mates in 3 or less found of 586, C and E | 554, 559 | 559, 563 | 560, 562 | 559, 562 |
| Mates in 3 or less newly missed, C and E | | 1, 1 | 0, 0 | 1, 1 |
| Net in salted layouts 1 and 2, C | | +39, +40 | +29, +25 | not run |
| Net in salted layouts 1 and 2, E | | +26, +29 | +20, +24 | not run |
| Good cells of 45 | 36 | 34 | 36 | 34 |
| Bench nodes to depth 13, C | 4,393,349 | 3,400,012 | 3,718,021 | 3,241,312 |
| Bench nodes to depth 13, E | 4,511,289 | 3,597,490 | 4,342,546 | 3,633,388 |

No build produced an engine error or an illegal move, and no desync was logged. With Classical every build, develop included, announces `mates-670` as shorter than it is (#495).

Under V1 the engine-uci suite passes (176 tests, 9 skipped) and so does the `search-regression` profile (3). Its four engine-core failures are:

- the node count test, which stops at its first position. All five counts differ (5232, 1052, 9635, 3446, 1792), the five moves do not, and the fifth score is develop's 1581 where the candidate has 1556;
- the best move of P5 (`c1c2` for `c1b2`) and of E5 (`a2e2` for `a2a6`). Stockfish 18 gives each new move the mate distance of the pinned one (16 and 10);
- the node count in the switch test.

**Result of the rule:** V1 meets all five conditions. V2 fails K2 and K5. V0 fails K2 and K5.

## Disposition

**The rule in its present form (V0) is rejected.** It fails an assertion that stays as it is, and no exception is asked for. **V1 is kept as an unplayed candidate, not as an accepted one.** It exists as research code on a develop before #584 and has to be built and screened again before a match can be registered. It should wait for the match of the late quiet pruning candidate (#588), which acts on many of the same nodes, because a result there changes what V1 has to be measured against.

These points belong to the decision on V1:

- V1's lead over V0 on K5 is two cells of one collision in one layout. The nine cells of ply 105 cannot be good for any build, because a mate in eight needs more than 12 iterations, so 36 is the maximum. In salted layouts 1 to 8 develop, V0 and V1 have the same good cells.
- V1 gives up 10 mates of net gain with Classical and 2 with Empyrean I. With Empyrean I it saves 4% of the bench nodes where V0 saves 20%.
- V1 still reduces evicted positions. It has 35 to 53% fewer such reductions than V0 in the four sets above.
- Keeping V0 instead would need an explicit exception to the unchanged assertion. The evidence that would support one is above. The rule does not grant it.

None of the following was done, and adopting V1 needs each of them:

- an implementation without the research switches;
- a decision on the open history defect, which V1 inherits: whether a reduced node updates its quiet history at the searched depth, before the screen and not after it;
- recaptured pins;
- parity, the mate screen and the ply 109 class again on the develop of that day;
- a test that fails when the node type condition is removed;
- a review;
- the owner's approval for a match.

Two things the diagnosis points to are separate candidates, neither built nor tested for strength. Mate distance pruning is absent, and it recovered 13 of the 14 lost mates above. Razoring that hides quiet checks is known from [the razoring ablation](2026-12-19-empyrean-1-razoring-ablation.md). The history defect stays open; V2 is its screen measurement.

## Checks and review

- The screens were counted again from the raw rows with a second script (`recount.py`), with the same numbers. The mate class was run again with each switch reaching the test process: V0 and V2 fail at iteration 13, and V1 passes all five tests.
- The counterfactuals on razoring and mate distance pruning had no stored output. They were run again and give every number above (`lead-*.txt`), and so does the check of the table index (`foldcheck.txt`).
- An independent review (Gemini Helium, high effort) found nothing that blocks the disposition. It confirmed the collision as a cause, the late but correct result and that no child search of V1 reads a stale node type. The limits on the lost mates, on the bishop and knight endings and on K5, and the history defect in the list above, come from it. It read the node type of the verification replies as a departure from the plan. The plan speaks of the verification node, which does keep its type.

## Not measured

Nothing was measured about playing strength or time controls. Every search used one thread, and no native timing was taken. The salt changes slot placement only and leaves replacement and table size alone. The mate distance pruning counterfactual is a research form with no tests of its own. The header of `Ply109Trace.java` on the research branch lists the `-Dtrace` switches, and with none set the tree is the candidate's.
