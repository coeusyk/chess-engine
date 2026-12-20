# Qualify Empyrean I for production use

**Goal:** qualify Empyrean I on current develop and in a production build, measure it against Classical and two external engines, and recommend whether it should become the default evaluator. Switching the default is not part of this work.

Status: **revision 2, approved.** The owner accepted the training result and approved production qualification on 2026-12-18 with the decisions below, which this revision records. Revision 1 was the unapproved proposal of the same day. Its default switch, the network commit and the replay of the Classical baselines are withdrawn. Network: `empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` (`docs/architecture/research/nnue/empyrean-1.md`). Its weights, its output scale and the identifier stored in it (`vex-own-1`) stay as they are.

## Boundaries set by the owner

- Classical stays the default throughout. Empyrean I is used only when `EvalType=NNUE` is selected explicitly.
- Checksum-verified bundled-network packaging may be implemented and tested locally. The network is not committed or pushed to a public repository, no release is published and no bundled jar is distributed without a separate authorization. Production changes are not merged without further approval.
- No new network, no larger network, no search retuning, no removal of Classical and no default switch during this qualification.
- Correctness assertions keep their meaning. Expected changes in search shape are reported, not fixed by editing tests. Acceptance rules are fixed by this revision before any result exists and are not relaxed afterwards.
- Approved matches, each conditional on the earlier gates: one 200-game match at 20+0.2 against Classical, one 100-game match against chess22k 1.14 and one against Carballo 1.8. No automatic repeat or extension. Bounded, rate-limited Lichess tablebase requests are approved.
- An off-machine backup is recommended in the report, and nothing is uploaded.
- #405 becomes P1. #353 is inspected and reported on, and not closed or rewritten.
- One focused independent review covers the production integration and the qualification evidence, not the accepted training experiment.

## What is already known

- **Exact KPK knowledge changed play since v0.8.1** and is applied only inside the Classical evaluator (`Evaluator.java:280`). Empyrean I should otherwise search on develop as in the match, which step 1 confirms with one bench.
- **Rules are not the network's job.** Mate, repetition, the fifty-move rule and insufficient material are handled in the search for both evaluators.
- **The network has no exact endgame knowledge.** KPK and the mop-up term for bare-king endings are bypassed. In 16 of the 34 draws of the match Empyrean I had scored itself at +3 or more earlier in the game. This is a reading of the PGN and says where to look, not what it costs.
- **A missing network is easy to overlook.** Without `StrictNnue` a failed `EvalFile` falls back to Classical with one info line (`UciApplication.java:735-760`). No checksum is verified, and the engine prints only the stored name `vex-own-1`.
- **Speed depends on a launch flag.** Without `--add-modules jdk.incubator.vector` the network runs about 29 percent slower (older measurement at this width) without any message, and a jar manifest cannot set the flag.
- **The REST API and its Docker image** create their own `Searcher` and stay on Classical.
- **Empyrean I scores run about 1.3 times larger** than Classical's on Vex's own positions. The search's margins are in centipawns and are not retuned here.

## Decisions in force

1. **Packaging.** The network goes into the UCI jar at build time from a folder outside the repository, through an opt-in Maven property. A plain build, including CI, produces a jar without it. The file is never placed under the checkout, because `*.nnue` is not ignored (test fixtures are committed).
2. **Selection and failure.** `EvalType=NNUE` with an empty `EvalFile` selects the bundled network. If the jar has no bundled network, or its SHA-256 differs from the one in the code, the engine prints the reason and exits with status 2, with or without `StrictNnue`. It never continues on Classical.
3. **A network named in `EvalFile`** keeps today's rules: without `StrictNnue` a load failure falls back to Classical with one info line, and with it the engine exits. This path is not changed here, because the PRD (US-2) defines it and the approval covers the bundled path. It remains a reported risk.
4. **Identity.** The engine keeps printing `NNUE network loaded: <stored name>` and adds one line with the SHA-256 of the loaded file, for bundled and named networks alike.
5. **KPK is shared.** The NNUE evaluator applies the same `Kpk.adjust` as Classical, on its own score. Classical's evaluation and node counts do not change.
6. **No mop-up for the network.** If the simple mates fail, that is reported and the work stops there. Adding mop-up needs a new decision.
7. **The fixed matches replace the SPRT** at 0 and +10 Elo that the NNUE requirements document asks for before a default change. At this size an SPRT ends early and says little about longer time controls.
8. **External baselines are the historical ones.** Classical's results against chess22k (9 percent) and Carballo (53 percent) were played with the published v0.8.1 jar, whose Classical lacks KPK. They are not replayed, and that difference is disclosed.

## Step 1: checks on develop at `bfc08c9b` (no production change)

The network is loaded with `EvalFile` and `StrictNnue=true`. Searches run on WSL, which is fine for node-limited correctness checks. Python with python-chess is the pyenv 3.12.8 interpreter.

| Check | Rule |
|---|---|
| Same search on develop | `--bench 13 --eval-type NNUE --eval-file empyrean-1.nnue` gives 3,776,737 nodes, as on v0.8.1. Otherwise the cause is found before going on |
| Build and existing tests | `mvn -B clean verify` green, plus the CI groups `regression`, `nnue-mode` and `nnue-golden` |
| Network integrity | `parity.py` exact on the 2,000 recorded positions and their colour flips. No desync in 100 searches to depth 11 (`accumulators.sh`) |
| Tactics and mates | About 1,100 positions: `regression/wac.epd` (47), `tactical/mate_2_3_50.epd` (54) and the first 1,000 of `mates.tsv`, which `pick9.py` writes again from the local Lichess file and which is used only if its SHA-256 is `4074329b...1efd81`. Both evaluators, a new process state per position (`ucinewgame`, empty table), `go nodes 1000000` with a 20-second guard. Every result is written as it arrives. A total limit of 90 minutes for both evaluators: a run that reaches it gives no verdict and is not extended |
| Simple mates | 25 random legal positions each of king and queen, king and rook, two bishops, and bishop and knight against a bare king, drawn with seed 20261218, written with their SHA-256 before the first search. The defender is not in check and cannot capture at once. The attacker is the evaluator under test at 200,000 nodes a move, the defender is Classical from the same jar at 200,000 nodes. Queen and rook mate within 50 moves in every position. Bishops and bishop and knight do no worse than Classical as attacker by more than one position |
| Endgame proficiency | The 20 positions of `tools/endgame_assessment.py`, run once per evaluator with an evaluator option added to the tool. Its tablebase requests are sequential, cached and capped at 600 per run. No verified win or draw is lost on the first move. Outcomes are no worse than Classical's by more than one win and one draw |
| Four threads | 50 positions from the parity set, 5 seconds each, `Threads=4`, `NnueDebug=true`. No crash, no desync, a legal move every time. This does not qualify multi-threaded strength |

**How tactical results are judged.** Different node counts, depths and preferred moves are expected from another evaluator and are only reported. The exact node-count tests keep testing Classical. These fail at any count: a crash, an illegal move, or a static score in the mate range. A reported mate is checked by playing its principal variation: a line with all of its moves that does not end in mate is a failure, and a line that is cut short is reported as truncated for both evaluators and is not a failure by itself. Missed mates are a regression when Classical finds the mate in more than 2 percent of the positions with a known mate more than Empyrean I does, net, and a one-sided sign test on the positions where only one evaluator finds it gives p below 0.05. Each mate that only Classical finds is searched again with 10,000,000 nodes, and a mate in 3 or less that is still missed fails the gate on its own.

## Step 2: the drawn games of the Empyrean I match

Source: `match/match-pgn-log.zip` of `2026-12-17-first-own-network-data`, read from the per-move comments that Cute Chess writes (score and depth of the mover).

1. List the 34 draws and, for each, the highest score Empyrean I reported for itself and where. Confirm or correct the count of 16 with a peak of +3.00 or more.
2. In each of those games, query the Lichess tablebase for every position with 7 or fewer pieces in which Empyrean I was to move or had just moved, sequentially, with an on-disk cache, at most one request a second and at most 400 requests in total.
3. Classify each game by the first rule that applies:
   - **Failed conversion:** a tablebase position won for Empyrean I occurred and the game was drawn. The move that gave up the win and the draw rule that ended the game are recorded.
   - **Theoretical draw scored as won:** every tablebase position was drawn and Empyrean I scored at least one of them at +3.00 or more. This is a score-calibration problem in that ending.
   - **Not decidable by the tablebase:** the peak came only in positions with more than 7 pieces and the first tablebase position was already drawn, or the game never reached 7 pieces. No verdict is inferred for these.
4. Report the classes with the endings involved, the draw rules, and the share of peaks explained by the 1.3 scale ratio (a peak below +3.90 is below +3.00 at Classical's scale). No game is assumed to be an endgame defect without this evidence.

## Step 3: integration on `feat/empyrean-bundled-network` (local branch)

| Change | Where | Test |
|---|---|---|
| Load the bundled network from the class path, compare its SHA-256 with the constant, load it | new `BundledNetwork` in `engine-uci` | Unit test with generated network bytes: the right hash loads, a changed byte is refused with both hashes in the message, a missing resource is refused |
| `EvalType=NNUE` with empty `EvalFile` uses it, any failure exits with status 2 and a reason, and the SHA-256 line is printed for every loaded network | `UciApplication` | UCI test in a child process: with the resource present it loads and prints the checksum; without it the engine exits with status 2 and never searches. Existing `StrictNnueIntegrationTest` and `UciApplicationIntegrationTest` unchanged and green |
| One info line when a network is loaded without the vector module | `UciApplication` | Local start with and without the flag |
| Opt-in profile: `-Dvex.networkDir=DIR` copies `DIR/empyrean-1.nnue` to `nnue/` in the jar | `engine-uci/pom.xml` | Jar listing with and without the property |
| KPK on the NNUE score, converted to White's view and back | `NnueEvaluator.evaluate` | Unit test with a committed fixture network: a drawn KPK scores 0 for either side to move and either colour, a won KPK scores the network's own output plus 400 for the strong side, other positions are unchanged. Classical's bench node count unchanged. Mirror symmetry tests green |
| Tool options | `tools/endgame_assessment.py` (evaluator), `tools/native-bench-pairs.ps1` (program arguments) | Their existing tests |

**KPK compatibility, checked locally with Empyrean I** (the network is not in CI): every won KPK position stays above 0 for the strong side after the adjustment; the network's score of a won KPK plus 400 is compared with its score after promotion, and `promotionOutOfAWonPawnEndingIsPreferredToKeepingIt` and the other `KpkSearchTest` cases hold with Empyrean I; no adjusted score comes near the mate or tablebase ranges; the accumulators are only read by `evaluate`, so the incremental contract is unchanged, and a desync run repeats `accumulators.sh` on the branch.

**Packaging, checked locally with the bundled jar:** a copy of the jar alone in an empty folder starts on Classical, `EvalType=NNUE` loads Empyrean I and prints its SHA-256, `--bench 13 --eval-type NNUE` uses it, a jar with one changed byte in the network and a jar without it exit with status 2 and a reason, a named `EvalFile` behaves as on develop, and the start works with and without the vector flag. The REST API build and its tests stay green, and its Docker image does not include the UCI jar.

The `Searcher` default stays Classical, so the test classes that construct it keep their meaning. No other search or pruning change belongs in this branch.

Verification on the branch: `mvn -B clean verify`, `mvn -B -pl engine-core -Dgroups=regression test`, the same for `nnue-mode` and `nnue-golden`, the bench node counts for both evaluators, and the local checks above.

## Step 4: speed and memory, native Windows

1. **Repository gate.** Classical on the branch jar against Classical on the develop jar, `tools/native-bench-pairs.ps1 -Pairs 7 -Depth 13 -MinFreeMiB 4096`, judged by `tools/bench_gate.py`: a median time ratio above 1.05 fails and above 1.03 warns.
2. **Network against Classical, the same bundled jar, seven rounds at depth 13:** nodes per second at least 0.80 of Classical's (0.90 measured before, the requirement document asks for 0.40). Time from start to the first `bestmove` of `go depth 1` at most 300 ms more, median of 10, since the network loads at the first `isready` or `go`. Peak working set at most 32 MB more at one thread. Time to depth and depth reached are reported without a limit, and so are the same figures without the vector flag.

No native measurement starts while Cute Chess or another engine runs on the host.

## Step 5: matches, on the final jar only

The final jar is built from the branch head with the network injected, and its SHA-256 and commit are recorded before the first game. Each match gets a frozen decision record and a `FROZEN.sha256` in its run folder before launch.

| Match | Setup | Rule |
|---|---|---|
| Internal | 200 games as 100 colour-reversed pairs, 20+0.2, `EvalType=NNUE` with the bundled network and `StrictNnue=true` against `EvalType=Classical`, the same jar on both sides, one thread, Hash 64, no book, no tablebases, Java 21 with the vector module and `-Xms256m -Xmx512m`, concurrency 6, `noob_3moves.epd` in random order with seed 20261222, no adjudication | The 95 percent interval of the mean pair score, converted to Elo, lies above 0 |
| External, chess22k 1.14 | 100 games through `tools/external_match.py` with the historical conditions: 10+0.1, one thread, Hash 64, concurrency 6, `noob_3moves.epd` random with seed 176428391, no adjudication, the Vex side on the final jar with `EvalType=NNUE` and `StrictNnue=true` | Together, below |
| External, Carballo 1.8 | The same, seed 208731649 | Together, below |

**External rule.** The purpose is to measure progress, not to beat either engine. For every opening the pair score of Empyrean I is compared with the pair score of Classical in the baseline with the same seed. Over the 100 pairs of both opponents the mean difference, with a 95 percent interval of 1.96 standard errors, has to lie above zero. Each opponent is also reported alone. If the openings do not match the baseline's, the difference is computed unpaired and that is disclosed. Differences from the baselines, disclosed with the results: the jar (develop with this branch against the published v0.8.1), Classical's lack of KPK in the baseline, and the host state on the day.

**Void and stop rules.** A match is void when the evaluator check fails (each Vex side matches its own evaluator in at least 90 percent of its first-move searches and the other one in at most 20 percent), the games are not complete, or more than 1 percent of them end by time loss, crash, disconnect or illegal move. Host gates as before: mean CPU at most 15 percent and at least 8,192 MiB free over 30 seconds, no other engine and no other Java application running, the pressure monitor recording. Hard stops for a hung host only: 3 hours after the first game for the internal match and 1 hour for each external one. A stopped run is void. No match is repeated or extended, and only one runs at a time.

## Step 6: licence, provenance and preservation

- Verify the licence of the Lichess evaluation dataset at the pinned revision, of bullet at the pinned commit, and the origin of the labels (Stockfish evaluations published by Lichess). Write an attribution and licence note in `empyrean-1.md` that says what the network was trained from and with, and that no Leorik weight or output was used in its training.
- Identify the minimal recovery bundle and its size, and recommend an off-machine copy. Nothing is uploaded.

## Step 7: project direction

- #405 gets the P1 priority label and a short comment with the evidence.
- #353 is read against the new evidence and reported on, with no edit to its body and no closure.

## Recommendation rule

Recommend Empyrean I as the default when steps 1 to 5 all pass. Recommend keeping Classical when any of these happens: a correctness failure not fixed within the branch, a tactical or simple-mate regression, a failed performance gate, an internal interval that includes 0, or no external gain. An internal gain without an external one is a finding to explain, not a reason to play more games. The decision is the owner's.

## Cost

| Work | Estimate |
|---|---|
| Step 1 | about 2 hours of host time, mostly unattended. The endgame tool takes about 22 minutes per evaluator |
| Step 2 | under 1 hour, up to 400 tablebase requests |
| Step 3 | 1 to 2 hours with full builds |
| Step 4 | about 30 minutes on a quiet host |
| Step 5 | about 35 minutes internal and 9 minutes per external match on a quiet host |

## Execution record

**Approved revision:** this revision 2, from the owner's decision of 2026-12-18. Its commit on the local branch is the frozen record of the criteria above.

**Slice progress and evidence** (report: `docs/engineering/investigations/2026-12-18-empyrean-1-qualification.md`, records in its `-data/` folder):

| Step | Result | Verdict |
|---|---|---|
| 1, bench | 3,776,737 nodes on develop, as on v0.8.1 | pass |
| 1, build and tests | `mvn -B clean verify` and the three CI groups green on develop | pass |
| 1, network integrity | parity 2,000 of 2,000 exact with colour flips; 100 searches, 0 desync | pass |
| 1, tactics | no crash, illegal move, wrong line or static mate score; missed mates net 2.10 percent with p = 0.0244, and four mates in 3 or less still missed at 10,000,000 nodes | FAIL |
| 1, simple mates | rules run: KQK 24 of 25, KRK 25, KBBK 13 against 25, KBNK 0 against 17 | FAIL |
| 1, endgame assessment | first moves 18 of 18 for both; wins kept 5 of 9 against Classical's 8 (at most one fewer allowed); draws 8 of 9 for both | FAIL |
| 1, four threads | 50 of 50, no error, illegal move or desync | pass |
| 2, drawn games | 1 failed conversion, 1 theoretical draw scored as won, 14 not decidable; 261 requests | reported |
| 3, integration and packaging | every packaging case as required; Classical bench unchanged (4,393,349); 0 desync on the branch jar | pass |
| 3, KPK compatibility | one won KPK position at -36 for the strong side; the promotion case scores 826 against more than 900 with the right move | FAIL |
| 4, speed and memory | the host preflight refused at 18.7 percent mean CPU (limit 15) while a game ran on the host; deferred, not retried | not run |
| 5, matches | not played: their approval depended on the earlier gates | not run |
| 6, licence and recovery | written in `docs/architecture/research/nnue/empyrean-1.md` | done |
| 7, #405 and #353 | #405 is P1; #353 reported on, not edited | done |

**Done before this revision:** PR #532 merged as `bfc08c9b` after its head `f89f3d49`, green CI and evidence-only scope were confirmed. Its branch was deleted locally, and the remote branch was already gone. Both copies of the network match the SHA-256 above.

**Deviations, each recorded before the data it affects was read:**

- Step 2, tablebase selection. The 16 games hold 776 positions with the network to move and at most 7 pieces, above the ceiling of 400 requests. The queried positions became: the first of each game, every one the network scored at +3.00 or more, every change of piece or pawn count, and every fourth. Where a queried win is followed by a queried draw, the positions between are bisected to find the move that gave the win up. A win that appears and is lost between two sampled positions can be missed, and the report says so. The classes and the ceiling are unchanged.

**Deviations recorded after the data they concern was read** (none changes a rule or a threshold):

- Step 1, simple mates. The first run ended a game when a draw could be claimed, which python-chess also reports one move before a third repetition, so some games were cut short. The harness was changed to end games only by the rules (mate, stalemate, insufficient material, threefold repetition, the fifty-move rule, or no mate within 50 moves) and both evaluators were played again on the same 100 positions. The verdict comes from the second run. Both runs are kept, and the verdict is the same in both.
- Step 3, KPK. After the scale check, commit `3e0e4daa` replaced decision 5 with sharing the KPK draws only. The registered KPK checks favour the approved variant, so `d2117c2a` restored it. Both variants are reported side by side for an owner decision, and the final jars carry the approved variant.
- Step 3, the KPK cases over UCI compare the best move by its from and to squares, as `KpkSearchTest` does, so `e7e8q` meets `e7e8`. The move checks and the score thresholds are reported apart, because the thresholds are on Classical's scale.
- Step 3, tests. Decision 2 replaces the Classical fallback for an empty `EvalFile`, so the tests that asserted that fallback could not stay unchanged as the step 3 table says. `evalTypeNnueWithoutEvalFileFallsBackAtGoTime` and `evalCommandInNnueModeWithoutEvalFileFallsBackToClassicalBreakdown` were removed, the empty-file half of `nonStrictFallbackBehaviorIsUnchanged` was removed and its named-file half kept, and the fallback step of `theTableIsClearedOnlyWhenTheEffectiveEvaluatorChanges` now uses a missing named file. New tests assert the exit for an empty `EvalFile`. No assertion about a named file changed.
- Step 3, an addition. GUIs send the advertised default `<empty>` literally. It is read as an empty `EvalFile`, so it selects the bundled network and never falls back.
- Step 7. #405 got the P1 label without a comment.
- Step 1, tactics. The quiescence share of the stalled searches was first estimated as the node budget minus the reported main nodes. The independent review showed that the method is wrong, and the share was measured with the engine's own counters instead. The verdict does not depend on it.
- Step 2, the classifier. The code would have put a game with a lost tablebase position into "theoretical draw scored as won", which the registered rule forbids, and a retry after HTTP 429 did not count against the ceiling. Both were fixed, and the corrected code reproduces the recorded classification from the cached answers without a request.
- Step 3, three packaging defects found by the review were fixed in `b0591ede`, and the KPK cases gained the two fresh winning controls of `KpkSearchTest`. The KPK scale check leaves out the 98 promotions that end the game at once.

**Recommendation by the rule above:** keep Classical as the default. Steps 1 and 3 failed, so the recommendation does not depend on step 4. The decision is the owner's.

**Owner decision of 2026-12-18 on the result:** accepted. Classical stays the default until every production gate passes. Neither KPK variant goes to production. The KPK conflict, the reuse of Classical's mop-up and the short-mate failures are investigated under `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md` before any experiment is proposed. The three matches stay blocked, the criteria above stay as they are, and the remaining work is tracked in the GitHub milestone `Empyrean: Ascension` under #405.

**Next action:** none in this plan. Step 4 was not run and belongs to the production build without KPK, which the milestone tracks.

**Integrated verification and final review:** the independent review (Codex, `--fresh --model gpt-6.2-sol --effort medium`) covered `bfc08c9b..d2117c2a` and the evidence. Its findings were addressed in `b0591ede`, in the harnesses and in the report, and the affected checks were run again on the final jars.
