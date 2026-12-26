# Depth reduction without a table move, at PV and expected cut nodes only

Date: 2026-12-26. Branch `feat/node-type-depth-reduction` from develop `ae50e6bc`, rule built in `57112b8b`. The [plan](2026-12-26-node-type-depth-reduction-data/plan.md) with the justification and the criteria was committed before the new build existed (`66be8205`, SHA-256 `222eb80a0a9811195b695a53ec8f36c41af0c3a39a2276f986f9d620623a29d4`). Results are in the [data folder](2026-12-26-node-type-depth-reduction-data/). This is direction 5 of the [search development](../search-development.md) order, taken out of order.

Nothing here measures playing strength. No game was played and no timing was taken. Every search used one thread on a shared WSL2 host, limited by depth or nodes.

## Verdict

**Update of 2026-12-26: criterion C2 does not hold in CI, and the registration below is on hold.** `UciGoMateTest` fails there on one position ([section](#the-go-mate-failure-in-ci)). The other six criteria hold. The rule is built and unplayed.

The known mates found at 1,000,000 nodes rise from 729 to 757 with Classical and from 769 to 795 with Empyrean I. One mate in 5 that develop reports as a mate in 6 is still missed at 10,000,000 nodes with Classical. An independent review found no defect in the engine code, and its findings on the tests and the registration are taken in below. Native time to depth is open.

## The rule

A node of remaining depth 4 or more with no move from the transposition table is searched one ply shallower when it is a PV node or an expected cut node. A node in check keeps its depth, as do a singular verification reply and a node whose result the fifty-move rule could shape. A reduced node updates its quiet history at the depth it was searched at. The switch is `-Dvex.off=iir`.

`alphaBeta` receives the expected node type as a parameter, so every child search has to state it. A test seam (`NodeTypeListener`, null in play) lets the tests see every node the search enters.

The unrestricted form (draft PR #587) also reduced expected all nodes. It fails the ply 109 mate assertion, and the [study of that failure](https://github.com/coeusyk/chess-engine/blob/80a3961a/docs/engineering/investigations/2026-12-26-ply-109-under-internal-iterative-reduction.md) kept the restricted form as an unplayed candidate, built as research code. No research code is reused here.

## Why these node types

A missing table move means weak move ordering. At a PV node that costs re-searches, and at an expected cut node it costs full subtrees before the refutation. There the shallower search saves that cost and leaves a move for the next visit. An expected all node searches every move in any order, and its fail low is the proof of a cutoff one ply up, so a reduction there mostly weakens a proof. The plan has the argument by node type with its limits.

Stockfish leaves expected all nodes out of the same rule in `sf_16`, `sf_17`, `sf_17.1` and `sf_18` (`src/search.cpp`, places in the plan). In `sf_18` it is step 10, lines 929 to 933: `!allNode && depth >= 6 && !ttData.move && priorReduction <= 3`.

The minimum depth of 4 has no such support. At expected cut nodes every cited version starts at depth 6 to 8 (8 in `sf_16`, 7 in `sf_17` and `sf_17.1`, 6 in `sf_18`). At PV nodes `sf_16` and `sf_17` have no minimum, `sf_17.1` starts at 4 and `sf_18` at 6. The single minimum of 4 is inherited untuned from the research variant, and no other value was tried here.

The restriction was first picked with the ply 109 case in view, since the node that carried that failure is an expected all node. Passing that assertion is therefore no evidence for it. The independent support is the search theory and the Stockfish form, which is older than the case. Nothing measured in Vex shows that the restricted rule plays better than the unrestricted one.

## Criteria and results

| | Criterion, fixed before the build | Result |
|---|---|---|
| C1 | Key off gives develop's lines on the 31 bench positions, both evaluators | Holds: 31 of 31 with each, same node totals |
| C2 | No suite failure other than tree shape pins | **Does not hold in CI.** On the development host: engine-core 1,069 tests with 0 failures and 6 skipped, engine-uci 176 with 0 failures and 9 skipped, search-regression 3 of 3. In CI one test of `UciGoMateTest` runs out of its 30 seconds, see below |
| C3 | The ply 109 test class and every mate assertion unchanged and passing | Holds: `MateTtRepetitionRegressionTest` is byte for byte develop's and passes 5 of 5 |
| C4 | Known mates: gained at least lost, each evaluator | Holds: 32 gained and 4 lost with Classical, 35 and 9 with Empyrean I |
| C5 | No illegal move, error or false mate, and no mate in 3 or less that stays missed | Holds: none. No mate in 3 or less was newly missed even at 1,000,000 nodes |
| C6 | Net gain at least +13 and +11 | Holds: +28 and +26 |
| C7 | No new allocation in the search, bytes per node within 10 percent, live heap within 1 MB | Holds: see below |

## Tests

`NodeTypeReductionTest` rebuilds the tree of one depth 12 search and checks the node type of every child against its parent: root children, null move children, first moves, late move reduction probes, the re-searches and the verification replies. It requires each kind to occur, with the root and the interior full window re-searches counted apart, and it requires that no expected all node and no verification reply is reduced. It also checks the gate, the stored depth of a reduced PV node, expected cut node and node in check, and that an expected all node keeps its depth. One test compares the quiet history of a reduced node of depth 4 with that of an unreduced node of depth 3, bonus and penalties.

Eight deliberate breakages were tried, one at a time, and each failed the class. The first four were tried on the first version of the class and the other four after the review (`mutants.txt`):

| Breakage | Failing test |
|---|---|
| Node type condition removed from the gate | the gate test and the whole tree test |
| Verification replies allowed to reduce | the gate test only: no verification reply of that search lacked a table move at a reducible depth |
| Late move probe passed as `!expectedCutNode` | the whole tree test |
| Verification reply given its parent's type | the whole tree test |
| History updated at the depth asked for | the history test |
| Only the history penalty at the depth asked for | the history test |
| Root full window re-search passed as a cut node | the whole tree test |
| Gate given PV nodes only | the history, stored depth and whole tree tests |

Pins recaptured, all of them descriptions of the tree shape:

| Pin | Change | Reason |
|---|---|---|
| Node counts, `NodeCountRegressionTest` | 5536, 1052, 9579, 3893, 1467 to 5224, 1052, 9840, 3446, 1792 | The tree changed. The old counts are now pinned with the rule off |
| Fourth position, move and score | Ka5-a6 with 0 to Rb4xf4 with -2 | The position already played Rb4xf4 at depths 6, 7, 9, 10 and 12 |
| Node count in `SearchSwitchEffectTest` | 9579 to 9840 | Same position as the third count |
| E5 best move, `SearchRegressionTest` | a2a6 to a2e2 | Both win in the Syzygy and distance to mate tables, a2e2 faster (mate 16 plies after the move against 20). a2e2 is the choice at depths 9 to 12 with and without the rule |

Four test files call `alphaBeta` or the verification search by reflection and now pass the new parameter, with no assertion changed. The switch key list and the exclusivity test gain the new key.

## Known mates

1,070 positions, 1,050 with a known mate, 1,000,000 nodes, Hash 64 (`screen.tsv`, `screen.txt`, `changed-mates.tsv`). Develop's totals are one below the earlier record with Classical and two below with Empyrean I, which is develop after #584.

| Evaluator | Develop | Candidate | Lost, gained | Sign test p | Mates in 3 or less of 586 | Proved longer than known |
|---|---|---|---|---|---|---|
| Classical | 729 | 757 | 4, 32 | 1.9e-06 | 554 to 560 | 21 to 20 |
| Empyrean I | 769 | 795 | 9, 35 | 0.00011 | 558 to 562 | 18 to 27 |

No build produced an illegal move, an engine error or a wrong mate line, and none announced a mate shorter than the known one. With Empyrean I the number of mates reported as longer than the known one rose from 18 to 27. With Classical it went from 21 to 20. No criterion judges this figure.

Every lost mate again at 10,000,000 nodes (`recheck-lost.tsv`):

| Evaluator | Position | Mate in | Develop | Candidate |
|---|---|---|---|---|
| Classical | `mates-163` | 5 | mate 5 | mate 5 |
| Classical | `mates-347` | 5 | mate 6 | **missed**, +1672 |
| Classical | `mates-493` | 5 | mate 6 | mate 5 |
| Classical | `mates-508` | 4 | mate 4 | mate 4 |
| Empyrean I | `mates-97` | 4 | mate 4 | mate 4 |
| Empyrean I | `mates-195` | 5 | mate 5 | mate 5 |
| Empyrean I | `mates-217` | 5 | mate 5 | mate 5 |
| Empyrean I | `mates-386` | 5 | mate 5 | mate 5 |
| Empyrean I | `mates-508` | 4 | mate 4 | mate 4 |
| Empyrean I | `mates-834` | 4 | mate 4 | mate 5 |
| Empyrean I | `mates-868` | 5 | mate 5 | mate 5 |
| Empyrean I | `mates-944` | 5 | mate 5 | mate 5 |
| Empyrean I | `mates-950` | 6 | mate 6 | mate 6 |

`mates-347` (`6Q1/6p1/6k1/8/8/1B6/8/6K1 w`) was traced once with Classical. Develop reports a mate in 6 at depth 8 and stops. The candidate has +1672 at depth 8. Searched to depth 11 without a node limit it reports the mate in 5 at depth 9, and with the 10,000,000 node limit that iteration does not finish.

## Bench positions, allocation and heap

| Measure | Classical | Empyrean I |
|---|---|---|
| Nodes to depth 13, develop to candidate | 4,387,839 to 3,843,053 (0.876) | 4,660,948 to 3,865,417 (0.829) |
| Positions of 31 with another move at depth 13 | 8 | 5 |
| Mean depth completed in 1,000,000 nodes | 14.10 to 14.29 | 14.13 to 14.35 |

Fewer nodes to the same depth number is less work behind that number, and it is no speedup.

Allocation was measured in one JVM with Classical (`alloc.txt`). Over 36 short searches it is 14.76 bytes per reported node for develop and 15.37 for the candidate (4 percent more, mostly setup per search spread over fewer nodes). Over one search to depth 16 it is 2.39 and 2.34. The live heap grows by 83,096 and 82,968 bytes across that search. The two searches to depth 16 are of very different size, 15,253,516 reported nodes for develop and 2,058,849 for the candidate, so these two pairs of figures compare different amounts of work. The diff adds no allocation in the search.

## The go mate failure in CI

`UciGoMateTest.goMateKeepsSearchingWhenOnlyALongerMateExists` sends `go mate 2` where only a mate in 3 exists, and waits at most 30 seconds for the search to go two depths past the first mate it finds. With the rule the second position does not get there in time on the CI machine. It passes on the development host, close to the limit (`go-mate/`).

| `1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w`, Classical, Hash 64 | Develop | Rule |
|---|---|---|
| First mate in 3 | depth 9, 135,662 nodes | depth 11, 1,569,388 nodes |
| Two depths later | 2,678,952 nodes, 5.7 s | 11,771,821 nodes, 23.1 s |

- **The behaviour under test is right.** The search goes on after the longer mate and claims no shorter one. What fails is the time it needs.
- **It is no accident of one table layout.** With Classical the rule finds a mate later at each of five table sizes (1 to 256 MB), by one to three depths and with 4 to 36 times the nodes. With Empyrean I both builds find a mate at depth 8, where develop reports the mate in 3 and the rule first a mate in 6.
- **The screen did not hold this position.** It would have been a newly missed mate in 3 at 1,000,000 nodes there. It is found well below 10,000,000 nodes, so C5 still holds, but the statement that no mate in 3 is newly missed is true of the screen only.
- **The late quiet rule of #588 does not show it.** It finds this mate at depth 9 like develop.

**Decision of the owner, 2026-12-26:** the candidate stays on hold. The time limit does not grow, the assertion is not weakened, and no further variant is built. Twelve times the nodes for a mate in 3 is a substantive concern about the search, although the right mate is found in the end. The rule is looked at again only after the match of the late quiet candidate (#588).

## Builds for native timing

These are the builds of the parity runs and the screen, from before develop `63c497ad` was merged into the branch. They are not the match jars.

| Jar | From | SHA-256 |
|---|---|---|
| `vex-base.jar` | develop `ae50e6bc` | `75f248dfefaf7c23e25a24a5b8008b788007a42e892cee9a5afed5ae29d9b6b6` |
| `vex-iir.jar` | `57112b8b` | `5e1ca4f0f73286476aaf83187e271f277c1bfc91569d7da98e853441d91f5944` |

Both are in the evidence folder `vex-nnue-work/qualification-20261226/nodetype/`, outside the repository, with the harnesses and logs. Network: `empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.

**The match jars** were built after develop took #592 (`go movetime 0`): `develop-63c497ad.jar`, SHA-256 `cfd8e2ffca73b512847179a8b403b2c970fc1689c03c34400ac68b70844e9838`, and `node-type.jar` from `65d01f24`, SHA-256 `5bdcefa5a0c3b041c6f20ff24fc56e6c6803b47cd721b522784ac2d72c348b92`. Later commits of the branch change tests and documents only. Between each match jar and its counterpart above only `UciApplication` differs. Parity and the screen were run again with them (`match-build/`): 31 of 31 bench positions are develop's with the key off, and all 1,070 screen positions give the same move, score, depth, line and node count as before, with both builds and both evaluators. The results above therefore hold for the match jars. The late quiet candidate uses the same develop jar.

## Proposed match registration

**Not authorized, and on hold with the candidate. No game was played.** The match follows the gain test of [search development](../search-development.md) and starts only after the owner approves it by name.

| Item | Value |
|---|---|
| Question | Is the rule stronger than develop at equal time with Empyrean I? |
| New and old | NEW is the jar of this branch at `65d01f24`, which holds develop `63c497ad`, and is the first `-engine`. OLD is the jar of develop `63c497ad`. The hashes are given above under the match jars, and the launch script pins them (`match-build/launch.ps1`). A positive Elo means that the rule is stronger |
| Options | identical on both sides, no `-Dvex.off` on either. `Hash=16`, `EvalType=NNUE`, `StrictNnue=true`, `EvalFile` naming `empyrean-1.nnue` (hash above, network id `vex-own-1`), one thread, `--add-modules jdk.incubator.vector` |
| Test | SPRT, elo0 = 0, elo1 = 10, alpha = beta = 0.05, bounds of the log likelihood ratio -2.944 and +2.944 |
| Hypotheses | H0: the gain is 0 Elo. H1: the gain is 10 Elo |
| Maximum | 8,000 games, about 5.3 hours. The run cannot be resumed, so it needs one undisturbed window of that length |
| Conditions | native Windows, 5+0.05, concurrency 6, the default draw adjudication of the launcher and resignation judged by both sides |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, each opening with both colours, seed 20261239. A search of every branch, the evidence folders and the match folders found no earlier use of the seed |
| Host | exclusive reservation, quiet host check, mean CPU at most 15 percent and at least 8,192 MiB available at the start, memory and pressure recorded during the match. No memory is allocated to pass the check |
| Void when | a hash differs from the launch script, the validator rejects the archive, or one side loses more than 5 games on time |
| Prediction | unknown effect. By the simulation in the protocol a true gain of 5 Elo passes about one time in three, 8 Elo two times in three and 10 Elo five times in six. At a true 0 or 10 Elo about 4,750 games are expected |

**Launch parameters** of `tools/sprt.ps1`:

| Parameter | Value |
|---|---|
| `-New`, `-Old` | `node-type.jar` and `develop-63c497ad.jar`, hashes above |
| `-Elo0`, `-Elo1` | 0 and 10 |
| `-Alpha`, `-Beta` | 0.05 and 0.05 |
| `-TC` | `5+0.05` |
| `-Concurrency` | 6 |
| `-EngineThreads` | 1 |
| `-MaxGames` | 8000 |
| `-StrictInputs` | set |
| `-OpeningsFile` | `noob_3moves.epd` with the hash above, always passed, not left to detection |
| `-OpeningOrder` | `random` |
| `-Seed` | 20261239 |
| `-ResignTwoSided` | set |
| `-NewOptions`, `-OldOptions` | `Hash=16`, `EvalType=NNUE`, `StrictNnue=true`, `EvalFile` with the absolute path of the network on the match host |
| `-NewNnueUuid`, `-OldNnueUuid` | `vex-own-1` |
| `-NewNnueSha256`, `-OldNnueSha256` | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| `-Tag` | `node-type-reduction` |
| `-LogPath`, `-PgnPath`, `-ArgumentManifestPath` | set by the launch script |
| Not passed | `-BonferroniM`, `-MinGames`, `-AllowStartpos`, `-NewJvmArgs`, `-OldJvmArgs`, `-NewEngineDir`, `-OldEngineDir`, `-PrepareOnly`, `-ExpectedArgumentManifestPath` |

The launcher itself adds `plies=4`, `-repeat`, `-recover`, `-draw movenumber=40 movecount=8 score=10`, `-resign movecount=5 score=400 twosided=true` and `-ratinginterval 10`. It does not check the host, so the quiet host check and the memory record belong to the launch script.

**How each end is read, fixed now.** Void comes before every end below: a void run has no result, even if it reached a boundary. A void run is repeated only with the owner's word, from the first game and with this same registration.

1. **H1 accepted:** a gain is shown, and it is not a gain of 10. The Classical check at [-10, 0] with at most 8,000 games and a new seed comes next, under its own approval. Nothing is merged before it.
2. **H0 accepted:** a gain of 10 Elo is not supported. The rule is not merged. That does not show harm.
3. **8,000 games without a boundary:** inconclusive. The rule has no demonstrated gain and is not merged.
4. **Stopped early for any other reason:** no result, whatever the ratio was at that moment.

No interim reading decides anything, and there is no extension or second seed.

**Before the start:** if develop has moved in engine code, build settings or the network, the branch takes it, and parity with the key off and the mate screen are repeated. This applies now: develop moved to `63c497ad` (`go movetime 0`, `engine-uci`), and the parity runs and screen above are from before that. They have to be repeated on the match jars before the first game. The same holds for a later merge of the late quiet rule (#588) or another search candidate, and the question is then asked against the engine that contains it. The two rules are not combined in one match.

## Limits and open points

- Strength is not measured. Known mates and node counts are not evidence of Elo.
- The screen ran in one table layout. The harness has no layout option, and another layout needs a research build. The earlier study found the gain of its research variant in two other layouts (+29 and +25 with Classical, +20 and +24 with Empyrean I), on an older develop.
- Long time controls and several threads were not tested.
- The unrestricted rule was not measured again on this develop.
- The allocation probe uses Classical only.
- Native time to depth is not taken and is advisory for this change.
- The whole tree test reaches no verification reply that lacks a table move at a reducible depth, so only the gate test covers that guard.
