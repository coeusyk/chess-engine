# Quiet queen promotions ordered with the captures, rebuilt on current develop

2026-12-27. Candidate, not accepted, and stopped by the letter of its preregistered rule (see "The stop rule"). No match was played. Draft PR #599.

## The change

A non-capturing queen promotion is not a capture to the move orderer, and Searcher writes no promotion to the killer slots or the quiet history. Every quiet pawn move to the last rank is a promotion, so the history cell it read was always zero. It was tried after the table move, after every capture that does not lose material, after both killers and after every quiet with a positive history.

The candidate scores it `CAPTURE_BASE + (900 - 100) * 16` (1,012,800) on both scoring paths the search uses (packed moves in the tree, `Move` objects at the root). `-Dvex.off=promo_order` restores develop's order. This is the change of #490 (tag `archive/490-standalone-qualified`) ported by reading it. #490 was deferred, not rejected, when it failed two mate expectations on top of #489.

The promotion ranks behind the table move, above every capture of a rook or less, and behind a pawn, minor piece, rook or queen taking a queen without losing material. It ranks **above a king taking a queen** (1,012,800 against about 1,005,300), because the order subtracts the value of the capturing piece. The message of commit `4c3b5a0c` says "below capturing a queen", which is false in that case. The message stays as it is (no history rewrite) and this is its correction.

The old build's 1,000-game screen gave +22.3 Elo (5.7 to 38.9) against develop `aab23b8`. It was registered as a regression screen, on an engine without the root order from the table and without later corrections. It is no proof of a gain and nothing from it carries over.

## What it touches besides the order

Read from the code, with no second mechanism added:

| Rule | Quiet promotions | Effect of the new order |
|---|---|---|
| Late move reductions | never reduced (`isQuietMove` is false for every promotion) | the quiets the queen promotion passes move one place back, and the reduction reads the move index |
| Late move pruning | never pruned | counts quiets only, unchanged |
| Futility pruning, losing-capture pruning | never pruned | none |
| Pawn promotion extension | never applies: after a promotion the target square holds no pawn | none. It still applies to a push to the seventh rank |
| Killers and history | never written | none |
| Quiescence | every quiet queen promotion is searched, without the orderer | none |
| Under-promotions | keep the quiet score of 0 | unchanged |

**No exchange value is read.** `StaticExchangeEvaluator.evaluate` returns 0 for a move without a victim and the orderer calls it for captures only. A promotion onto an attacked square that loses the queen is ordered like a safe one, before the killers and before every winning capture of less than a queen. The counts below show how often this happens.

## Verification

- Key off equals develop `22735a51` in move, score, node count and line on 31 bench positions at depth 13 and 40 middlegame positions at depth 12, with both evaluators. The instrumented build equals the candidate with the key on and develop with the key off on the same sets.
- `QuietPromotionOrderingTest` covers the two scoring paths, the under-promotion, the switch, and that the table move and a pawn taking a queen stay ahead of the promotion. The three switch tests take the new key.
- `SearchRegressionTest` E5 (`8/4k3/8/4P3/8/8/R7/4K3 w`) moves from a2a6 to a2e2, recaptured once. Syzygy gives both as wins. The online tablebase's distance to mate (DTM) is 16 plies after a2e2 and 20 after a2a6. Syzygy tables hold no mate distance, so the message of commit `af84f29f`, which gives these distances as Syzygy's, is wrong in that attribution.
- **One mate expectation fails and is not changed:** `UnprovenMateScoreTest.trueMatesInAMatedWindowKeepTheirScore`. CI is red for this reason alone. The other suites of all modules pass (on `af84f29f`: engine-core 1,070 tests with this one failure, engine-uci 202, api 45, tuner 210). The later test of the order against the table move and a queen capture adds one engine-core test. `MateTtRepetitionRegressionTest`, which stopped the combined build of #490, passes.

### The failing expectation

The node is `r6k/1p1bP3/p1n5/5p2/PPPPp2p/4N2P/6R1/2B1Q1K1 b` with Empyrean I, depth 2, ply 4, window (-99944, -99943). The test demands the recorded score -99988 (mated at ply 12). The candidate returns -99984 (mated at ply 16).

Cause, from the trace of cut-offs: at ply 5 White searches for any mate inside the window. In develop `e1h4` comes first in most lines and mates quickly (99994). With the candidate `e7e8q` comes first, also mates (99988, in one line 99984) and cuts off before `e1h4` is tried. The node's fail-soft bound takes the weakest of these, so it rises from -99988 to -99984.

Both values are at or below alpha, and the solver of the test confirms a mate within 6 plies of the node, so -99984 is a true and weaker upper bound. No false mate is claimed. The recorded -99988 is a bound of the same kind and not the exact distance. Whether the test should demand the exact bound is a question about the test, and the protocol sends it to its own branch.

### The stop rule

The preregistration, written before the first run, says: "The candidate stops if a suite fails for a reason that is not a tree-shape pin, if a false mate appears, or if the mate screen loses at p below 0.01." No false mate appeared and the screen did not lose. The failing test is a mate expectation on the value a search window returns, not a pin of the tree's shape such as a node count or a best move. **By the letter of the rule the candidate is stopped.** CI stays red and the expectation is not changed.

A separate study of candidates that ended on mate expectations (branch `lab/f1-blocked-by-mates`) classes this item as a mate distance item and describes the returned value as a looser, still true mated bound. Whether a looser true bound should count against the candidate is the owner's decision.

The same study ported this change onto develop and ran 1,550 positions with a known mate (1,050 of the registered screen and 500 held out) at 1,000,000 entries, without and with an exact mate bound that is not part of this candidate (Actions run 52169891723). Mating moves played by the candidate, with positions gained and lost against develop at the same setting, were 1,508 (+1 -1) without and 1,529 (+1 -0) with the bound for Classical, and 1,529 (+0 -0) and 1,536 (+2 -1) for Empyrean I.

## Fixed depth

Entries are calls of `alphaBeta` plus `quiescence`. Ratios are candidate over key off, as geometric means over positions with a 95 percent bootstrap interval.

| Set | Evaluator | Entries ratio | Ratio of sums | Positions with another best move |
|---|---|---|---|---|
| bench31, depth 13 | Classical | 0.998 (0.937 to 1.059) | 1.036 | 4 of 31 |
| bench31, depth 13 | Empyrean I | 0.951 (0.811 to 1.070) | 0.893 | 8 of 31 |
| middle40, depth 12 | Classical | 1.104 (0.997 to 1.267) | 1.339 | 4 of 40 |
| middle40, depth 12 | Empyrean I | 0.984 (0.940 to 1.022) | 0.993 | 2 of 40 |

Every interval contains 1. "About level" is weakest for Classical on middle40: 27 positions have more entries, 5 fewer and 8 the same, the geometric mean is 1.104 and its 95 percent interval (0.997 to 1.267) only just reaches 1. The Classical middlegame sum is one position (9.3 times the entries, 1.038 without it). Node counts and time to depth do not predict strength for a change of the tree, and no time was measured here: the host was in a match and times on a shared runner are no evidence. The time, time per node and memory figures of protocol step 4 are therefore open. From the code, the change adds one flag test per scored quiet move and allocates nothing.

## Known mates

1,070 positions, 1,000,000 nodes, develop against the candidate.

| Evaluator | Found, develop | Found, candidate | Lost | Gained | Exact paired sign test |
|---|---|---|---|---|---|
| Classical | 729 of 1,050 | 735 | 3 (mates in 4, 5 and 6) | 9 | p = 0.146 |
| Empyrean I | 769 of 1,050 | 775 | 1 (mate in 4) | 7 | p = 0.070 |

No mate in 3 or less is lost. One is gained with each evaluator: with Classical the mate in 2 `mirror-9-of-ChestUCI_23102018.epd-L13`, with Empyrean I the mate in 3 `src-19-ChestUCI_23102018.epd-L23`. At 10,000,000 nodes both builds find both. No illegal move, no error and no accumulator desync in either build, and no checked line fails to deliver its mate score. The check is incomplete: 160 to 187 reported mate lines per build ended before the checkmate (`truncated`) and were not checked. Both solve 20 of 20 WAC positions with Classical and 19 of 20 with Empyrean I. Neither net gain is significant.

In the E5 depth probe, at depth 14, develop (the key off) reports mate in 9 with both evaluators. The candidate reports mate in 10 with Classical and **no mate with Empyrean I** (cp 1939).

## How often the rule acts

The candidate played both sides of 200 games per evaluator at 100,000 nodes a move, from the first 200 openings of `openings-v1.epd`. Only counters were recorded, no result. A node is counted when its move list holds a quiet queen promotion.

| | Classical | Empyrean I |
|---|---|---|
| Searches | 26,726 | 25,628 |
| Share of all entries, 95 percent over games | 0.395 (0.351 to 0.438) percent | 0.344 (0.302 to 0.388) percent |
| Share of all entries where the order differs | 0.298 percent | 0.244 percent |
| Share of nodes that order moves | 2.04 percent | 1.62 percent |
| Searches with at least one such node | 75 percent | 75 percent |
| Searches with at least 1 percent of entries such nodes | 13 percent | 11 percent |
| Games with at least one such node | 200 of 200 | 200 of 200 |

| Game ply | Classical, share of entries | Empyrean I |
|---|---|---|
| 0 to 39 | 0.023 percent | 0.031 percent |
| 40 to 79 | 0.161 percent | 0.148 percent |
| 80 to 119 | 0.732 percent | 0.649 percent |
| 120 to 179 | 0.879 percent | 0.775 percent |
| 180 and later | 0.425 percent | 0.407 percent |

The preregistered reading was: below 0.1 percent the rule cannot explain an effect of the old size, above 1 percent its reach leaves it open, between the two no verdict. **The result is between the two.** The rule is not so rare that the old estimate can be dismissed, and not so frequent that its size would be expected. Every game reaches it, mostly from ply 80 on. A share of nodes does not price a change either: one reordering changes the whole subtree below the node, and most positions of the fixed-depth sets search a different tree. The old screen therefore stays what it was registered as, a regression check on an older engine. Only a gain test can say what the change is worth.

The games are shorter searches than a match at 5+0.05 makes. A deeper search reaches promotions from further back, so the share in a match is probably higher. This is inferred and was not measured.

### Promotions that lose the queen

Of the quiet queen promotions searched in the games, the square is lost by the engine's exchange evaluation in 24.8 percent with Classical and 29.1 percent with Empyrean I. Those cut off in 16.8 and 18.4 percent of cases, the others in 90.5 and 76.4 percent. The new order therefore tries, ahead of the killers, a move that is often a plain loss of the queen. Ordering only the promotions that keep material would be a different candidate. It was not built and not measured.

## Proposed gain test

**Not authorized. No game was played. It waits for approval.** The candidate is stopped by its preregistered rule, so it also waits for the owner's decision on the failing expectation. Protocol step 3 asks that all suites pass.

| Item | Value |
|---|---|
| Question | Is the new order stronger than develop at equal time with Empyrean I? |
| New and old | NEW is this branch, the first `-engine`. OLD is the develop it is based on at launch. Both jars are built on the bench host from recorded commits and their SHA-256 recorded before the first game |
| Options | identical on both sides, no `-Dvex.off` on either. `EvalType=NNUE`, `StrictNnue=true`, `empyrean-1.nnue` with SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, `--add-modules jdk.incubator.vector` |
| Test | SPRT, elo0 = 0, elo1 = 10, alpha = beta = 0.05, bounds of the log likelihood ratio -2.944 and +2.944 |
| Hypotheses | H0: the gain is 0 Elo. H1: the gain is 10 Elo |
| Maximum | 8,000 games, about 5.3 hours |
| Conditions | native Windows or the qualified WSL2 setup, 5+0.05, concurrency 6, one thread, Hash 16, paired openings, the standard adjudication of the launcher |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, seed 20261853. The seed occurs in no commit and no file of any branch or tag on 2026-12-27. The match folders of the bench host are to be checked at launch |
| Host | exclusive reservation and the host gate of the testing policy, no memory allocated to pass it |
| Void when | a hash differs, the validator rejects the archive, or one side loses more than 5 games on time |
| Prediction | unknown effect. By the simulation of the protocol a true gain of 5 Elo passes about one time in three and 10 Elo five times in six |

The ends are read as `search-development.md` says. H1 leads to the Classical check at [-10, 0] under its own approval. H0 or the cap without a boundary means no demonstrated gain and no merge. If another search candidate or an engine change is merged first, the branch takes it and the identity check and the mate screen are repeated.

## Records

The compact outputs are in `2026-12-27-quiet-promotion-order-data/`. The scripts and the instrumentation are on the branch `lab/quiet-promotion` (commits `9e0806b7` and `788fc67d`), Actions runs 52169464752 and 52170233344. CI runs of the PR: 52169256779 and 52170141979.
