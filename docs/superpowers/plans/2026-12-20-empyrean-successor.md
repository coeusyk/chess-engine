# Empyrean successor: targeted endgame and mating data

Status: revision 2, 2026-12-20, under the Synapse epic (#405), tracked in #546. The owner accepted revision 1 in principle and asked for the amendments listed in section 12. Execution starts when the owner sends the execution prompt that names this file and revision 2; that prompt is the approval of this revision. Any change to the objective, the arms, the acceptance criteria, the stopping conditions or the authorization boundaries is a new revision and needs the owner's approval first.

This plan is self-contained and assumes no knowledge of the conversation that produced it. Paths are relative to the repository root. `INV` means `docs/engineering/investigations`. Two evidence files belong to it and are cited by section:
- `docs/superpowers/plans/2026-12-20-empyrean-successor-evidence.md` ("internal evidence"): Empyrean I's corpus, filters, labels, schedule, the qualification records, the causal findings for the missed mates, the Classical handover, the position-set ledger.
- `docs/superpowers/plans/2026-12-20-empyrean-successor-data-sources.md` ("data sources"): external datasets checked on 2026-12-20, with URLs, licences, schemas, label meaning and overlap risk.

## 1. Objective and non-goals

Objective: find out whether training data aimed at endgames and mating patterns improves a network's practical endgame and mating play, with the same architecture as Empyrean I, without losing general playing strength or inference speed. The answer may be no. A well-measured null result is a valid outcome.

Non-goals:
- Empyrean I is the released, immutable baseline. Its file (`490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`), checkpoints and records are not changed.
- No new architecture, no wider layer, no king buckets, no output buckets, and no hyperparameter sweep. An architecture or capacity change needs evidence from this plan and a new owner decision.
- No search change. The reverse futility, null move and razoring margins stay as they are; margin experiments against these failures were closed on 2026-12-19 (internal evidence 2.2).
- No release, no default change, no publication of weights.

## 2. What is already established

Read internal evidence sections 1 to 3 first. The facts that shape this plan:

- Training data: Hugging Face `Lichess/chess-position-evaluations`, revision `8c5285259fdbf3218bf2582de9775dd1378f520b`, CC0, 416.4 million positions from the Lichess analysis board. One label per position (deepest search, first line), mover-relative.
- Filters removed whole classes before training: every mate-labelled position (51.5 million), positions in check (25.1 million), positions whose best move is a capture (81.8 million) or a promotion (0.7 million). Forcing positions and every position labelled as a forced mate are therefore absent. The network never saw a mate target. No depth, piece-count or phase filter or weighting was applied.
- Coverage that is known: before deduplication, 2 to 7 men were 5.22 percent of kept positions and 2 to 3 men 0.04 percent; a material imbalance of 4 pawns or more 5.96 percent. No count exists by ending type, for KPK, for mate distance, or for the final `train.bf` (internal evidence 1.10).
- Training: bullet `d8a6bee2`, inputs 768 to 256 times 2 to 1, clipped ReLU, target sigmoid(cp/400), squared error, AdamW, learning rate 0.001 with steps of 0.1 after superbatches 18 and 36, 40 superbatches of 6,104 batches of 16,384 (15.76 passes), seed 20261217, QA 255, QB 64, output scale 444 fitted afterwards. The whole run took under 8 minutes on an RTX 4060. Training is not bit-repeatable on the GPU (internal evidence 1.1).
- The missed short mates: the proximate cause is pruning. For mates-60, mates-438 and src-3, switching reverse futility off finds the mate at Classical's depth or below, and null move off also fixes mates-60. The network's static scores at the cut nodes clear the margins where Classical's do not (mates-60: +256 against +195; src-3: -64 against -347). Whether the data or what the network learned causes those scores has never been tested. src-3 also loses part of its search to node-budget accounting. mates-438 is unreachable in a game (eight white bishops). In mates-60 both evaluations misjudge a zugzwang (internal evidence 2.3).
- The network's own scores in bare-king endings have no gradient towards the edge, and in KPK it misjudges many drawn positions as good for the pawn side (internal evidence 2.2). On the production path Classical scores KPK and any pawnless position with a bare king (`NnueEvaluator.classicalOwns`), so production-path gates do not see the network's own competence there. Every measurement in this plan states whether it read `networkScore` (the network alone) or `evaluate` (the production path).
- Tablebases: Vex has no local Syzygy reader (`SyzygyPath` is a stub, #524). Labels and checks for 7 or fewer men go through python-chess with local files or the rate-limited Lichess API (internal evidence 5).
- The filters' reason is not written down. The plan that set them (`docs/superpowers/plans/2026-12-17-first-own-network.md`, "Data rules") lists the rules without a rationale. They match the common practice of training a static evaluator on quiet positions: a position whose best move is a capture or promotion, or whose side to move is in check, has a score that depends on the next exchange rather than on the static picture, and a mate label has no centipawn value under the sigmoid(cp/400) target. This plan does not assume the filters were wrong. Slice 1 establishes their effect before any arm uses the dropped positions.
- The "124 unique manually curated endgame positions" collection could not be found. A bounded search on 2026-12-20 covered the repository's text and its issues and PRs, the public Veyrath export, every file in every git ref (branches, remote branches and archive tags) holding 118 to 130 unique FENs, the work folder beside the repository, the native tools folder and checkout, and the local agent session records. Nothing matched. This plan does not depend on the collection. If the owner supplies it later, it enters slice 1 under the same contamination checks as every other set, with its provenance recorded first.

## 3. Hypotheses

Each arm or measurement below is tied to one of these. None is assumed true. The first three are the experimental hypotheses, each tested by its own isolated arm; the last three are the alternative explanations the measurements must be able to tell apart from them.

- HM, mating-pattern knowledge: the network never saw a position labelled as a forced mate (51.5 million dropped), so it underrates positions where one side has a forced mate. Data: the mate-labelled positions the filter dropped, with a bounded target.
- HU, tactically unstable positions: positions whose best move is a capture or promotion, or whose side to move is in check (about 107.6 million dropped), are the ones the search reaches on mating and attacking lines, and the network scores them poorly because it never saw them. Data: those dropped positions with their labels as they are.
- HE, endgame knowledge: endings with few men, and lopsided material, are rare in the corpus (2 to 7 men 5.22 percent, 2 to 3 men 0.04 percent before deduplication), so the network's endgame scores are poor. Data: low-man and lopsided positions already in the corpus, raised to a share set by the audit, and if the corpus cannot supply a class, generated positions labelled by Syzygy WDL.
- H3, calibration: the network's scale is wrong where the advantage is large (five positions with Classical scores of 4,000 or more were scored at 0.09 to 0.72 of Classical's value), which tips the pruning margins.
- H4, capacity: a 256-wide single layer cannot represent the needed distinctions. This plan tests H4 only indirectly: if the HM, HU or HE arms improve the targeted metrics without general loss, capacity is not the binding limit for them. A direct capacity test is out of scope (section 1).
- H5, search: the failures are interactions of pruning with ordinary score noise, and no data change fixes them. A candidate that improves static scores on the targeted sets but leaves the diagnostic cut-node clearances and the missed mates unchanged supports H5.

## 4. Data sources and what each is for

Order of use: the locally available dropped positions come first. Generated positions labelled by Syzygy are used where the corpus cannot supply a class the audit shows is needed. An external dataset is acquired only when slice 1 records a demonstrated gap that neither the local corpus nor generated positions can fill, with the gap named in the record. The one planned exception is the reserved mate validation set (slice 1): the Lichess evaluation data has no game identifiers, so a validation set drawn from it cannot be split by game against its own training neighbours, and the puzzle database's game split is what makes that set independent.

From the data sources file (sections 0 to 6):

| Source | Status | Use in this plan |
|---|---|---|
| Positions dropped from Empyrean I's own source by the filters (mate labels, captures, promotions, checks) | Already on disk in the work folder beside the repository (`../vex-nnue-work/mirror`, about 42 GB of the pinned parquet, and `../vex-nnue-work/full`, about 7.6 GB of prepared files). Verify the parquet's LFS hashes again before use. | The main enrichment source for HM and HU, and for HE where the corpus has the classes. No download needed. Same licence (CC0) and the same population as the original corpus, so a matched control is clean. |
| Syzygy 3 to 5 men (145 tables, 939 MiB), probed with python-chess | Not downloaded. Data files carry no explicit licence statement; the generator is GPL-2.0 | Exact WDL labels for generated legal positions, for the reserved endgame validation set and, if slice 2 justifies it, a small enrichment. WDL is from the side to move under the 50-move rule; cursed wins and blessed losses (plus or minus 1) need a stated mapping. DTZ is distance to zeroing, not distance to mate, and must never be used as a mate distance. |
| Lichess puzzle database (CC0, about 6.2 million puzzles, 311 MB compressed) | Not downloaded | Reserved validation of mating play (themes `mateIn1` to `mateIn5`, named mates, endgame themes). The position to evaluate is the FEN after applying the first move of `Moves`. Split by game. Training use only after the validation reserve is cut and frozen. |
| Lichess tablebase API | Live, single requests only | Spot checks and DTM values for a few positions (its `dtm` field), one request at a time, with a User-Agent, waiting a minute after a 429. Never for bulk labelling. |
| Gaviota tablebases (DTM, up to 5 men) | Not verified (files, checksums, probing-code licence) | Only if verified mate distances are needed in bulk. Escalate before downloading or using. |
| IgorRigolon/chess.endgames (GitHub, MIT, 1.4 GB, 3 to 5 men from June 2025 Lichess games, WDL only) | Not downloaded | Optional, as a realistic game-distribution of small endings. A piece-count filter bug probably drops black-to-move 5-man positions. Rows are every ply of a game, so split by game `id` and deduplicate. Likely to overlap the original corpus. |
| avewright/endgame-dataset (MIT, 300,017 rows) | Not used | Stockfish 100k-node soft labels on engine self-play positions, no FEN and no tablebase labels. Weaker labels than the original corpus. |
| avewright/chess-soft-syzygy (MIT, 498,401 rows) | Not used | Undocumented position provenance and inconsistent `cp` for draws. Not trustworthy enough as a label source. |

## 5. Contamination rules (apply before any training)

- Every validation and test set is cut, hashed and committed (or its generator and seed committed with the hash of the output) before any candidate is trained. A set that has been used for a decision is spent and cannot validate a later correction (internal evidence 4.2).
- Overlap checks use the canonical key that Empyrean I's preparation used (a position, its colour flip and its file mirror are one key; castling and en passant ignored). Each validation set is checked against: the original training file, every enrichment set, the 1,000,000-position holdout, the 41,045-position yardstick, and all earlier spent position sets listed in internal evidence 4.1 to 4.4.
- Near-duplicates: also exclude a validation position when a position one ply before or after it on its own line (for puzzles, the line in `Moves`; for mate sets, the principal variation) is in a training set. Report how many positions each rule removed.
- Puzzles and mates: split by source game (`GameId`) so that positions from one game never fall on both sides.
- Generated endgame positions: stratify by material class and side to move, and record the generator and seed.
- The known failing positions (mates-60, src-3, mates-438, and the other registered misses) are diagnostic regression cases. They are reported for every candidate and are never an acceptance criterion and never used to choose between candidates.

## 6. Slices, in dependency order

### Slice 0: freeze

- Record the frozen evaluation jar: the develop commit at the start (develop was `a2955e28` at the time of writing; use the commit after the v0.9.0 back-merge if it has happened) built as in section 11. Record its SHA-256. All engine-level comparisons in this plan use this jar with `EvalFile` set to the candidate network, so the search is identical for every arm.
- Verify the recovery folder of Empyrean I against its `SHA256SUMS` (the folder and procedure are in `INV/2026-12-20-empyrean-1-distribution-readiness.md`, section 10.10). The final checkpoint with optimizer state is the starting point of the fine-tune arms.
- Verify the trainer: bullet at `d8a6bee2654fa47c2ac826a5562d72287d703016` and the programs in `INV/2026-12-17-first-own-network-data/` (`vexnet/`, `run.py`, `calibrate.py`, `qualify.sh`).
- Acceptance: hashes match; a dry run of the training command on the pilot data finishes.

### Slice 1: audit and reserved sets (CPU only, no training)

The audit of the locally available dropped positions comes first and is finished before any external data is downloaded. For each filter class (mate labels, best-move captures, best-move promotions, side to move in check), from the pinned parquet with the original program's label selection:
- Counts: recompute them and reconcile with the recorded 51,466,824, 81,778,973, 685,631 and 25,097,699. A position can fail more than one filter; report the overlaps between classes, because the recorded counts follow the program's filter order.
- Overlap with the training file: canonical-key collisions with `train.bf` and the holdout (a colour flip or file mirror of a dropped position may have been kept).
- Label quality: search depth and node distribution, agreement between variations of the same position, and for mates whether the shortest mate is stable across depths. Compare with the kept positions.
- Position character: men, material class, imbalance, phase, and for mates the distance. Check whether positions resembling the recorded weaknesses (lopsided mating attacks, zugzwang, KPK, bare-king endings) are present.
- Provenance: the same dataset and revision as the original corpus; record any subset whose origin differs.
- Trainer compatibility: what each class needs from the preparation program and bullet's data format (a bounded target for mates; nothing extra for captures, promotions and checks), and whether the existing program can emit them behind a flag without changing its default output.
- The filters' rationale and effect: state what each filter was protecting against and measure it (for example the label noise of best-move-capture positions against their quiet neighbours), so that an arm that restores a class has a reason recorded for why it could help or hurt.

Then:
- Audit the final `train.bf`: counts by men, by material class (at least KPK, KPPK, KRK, KRPKR, KRKP, KQK, KQKR, KBNK, minor-piece endings, pawn endings with 2 or more pawns), by material imbalance and by score band. Audit the dropped positions the same way, by filter reason.
- Measure how the original corpus compares with a reference of positions that occur in play: Vex's own self-play positions (`data/wdl-selfplay.epd`) and the 7,255-game frame behind the yardstick. This comparison is the evidence for the enrichment mixture of slice 2, so the mixture is not chosen arbitrarily.
- Cut and freeze the reserved sets, with the rules of section 5:
  - V-general: the existing 1,000,000-position holdout (`holdout.bf`), unchanged.
  - V-endgame: generated legal 3 to 5 man positions labelled by Syzygy WDL, stratified by material class, at least 200 per class (sized in the slice from the class count so that a 5-point accuracy difference is detectable; record the computation).
  - V-mates: positions with a verified forced mate in 2 to 5 for the side to move, from the puzzle database (`mateIn2` to `mateIn5`) and, if the external `pick9.py` ordering is available, its unused entries from 4,501 on. Include the mirror case: the same positions from the defender's side.
  - V-defence: positions where an attacking-looking move fails (puzzle positions before the opponent's refutation, lopsided material that is a tablebase draw such as KRKB, KNNK, wrong-bishop endings). This tests that a candidate has not learned "more material means mate".
  - Diagnostics: the 1,070 registered tactical positions, the 20 positions of `tools/endgame-positions.csv`, the simple mates at a fresh seed, and the named failures.
- Acceptance: all sets committed or reproducible from committed generators, with hashes and overlap counts in a short record under `INV/`.

### Slice 2: the minimum informative experiment

Training is cheap (about 8 minutes per full run on the RTX 4060); evaluation is the expensive part. Every arm uses the same architecture, the same quantization and the same calibration procedure (`calibrate.py`, K fixed to Classical's, on the same 200,000 holdout positions).

The interventions are isolated first and combined only when isolated arms justify it:

| Arm | Start | Data | Purpose |
|---|---|---|---|
| E1 | Empyrean I (no training) | none | Baseline |
| C1 | Fine-tune from Empyrean I's final checkpoint, N superbatches | Original training file only | Matched control: the same amount of additional training, same data |
| C1b | As C1, different seed | Original training file only | Noise band of the fine-tune itself |
| TM | As C1, same N, same schedule | Original plus the mate-labelled positions (HM) at fraction fM | Mating-pattern knowledge alone |
| TU | As C1 | Original plus the capture, promotion and in-check positions (HU) at fraction fU | Tactically unstable positions alone |
| TE | As C1 | Original plus the endgame enrichment (HE) at fraction fE | Endgame knowledge alone |
| TC | As C1 | Original plus the enrichments of the isolated arms that passed slice 3, each at its own fraction | Run only if two or more isolated arms pass; tests whether their effects add up or interfere |
| S1 | From scratch, Empyrean I's full schedule | Original plus the best passing configuration | Run only for a configuration that passed; fine-tune against retrain, and whether forgetting comes from fine-tuning |
| S0 | From scratch, Empyrean I's full schedule, a new seed | Original training file only | Control for S1 |

Every targeted arm is compared with C1 and C1b, which received the same additional training on the original data. That separates the effect of the enrichment from the effect of more training.

Rules for the arms:
- N, the fine-tune learning rate and its schedule are fixed once, before the first targeted arm runs, and justified by C1's own holdout loss curve (for example the point where C1 stops improving). C1, C1b, TM, TU, TE and TC use the same N and schedule.
- Each fraction (fM, fU, fE) is fixed by a rule written down after slice 1 and before training, derived from the audit: for example restore a dropped class at its share in the source, or raise an under-represented material class to its share in the play reference. One fraction per class. A second fraction needs the owner's approval and a result that justifies it.
- Mate and tablebase targets: a mate for the side to move maps to a bounded target, and tablebase WDL maps to a target by a stated rule (cursed and blessed results treated as draws unless the slice records a reason). The mapping is written down before training and is the same in every arm that uses it. No target ever uses DTZ as a mate distance.
- Output scale: fit it for each candidate with the same calibration procedure. The scale must be reported, because a changed scale alone moves the pruning margins (H3).
- The trainer program's filter changes, if any, are new programs or flags beside the original `prep.rs`. The original program and its outputs are not changed.

### Slice 3: offline evaluation (no engine games)

For every arm, on the frozen sets of slice 1:
- V-general: holdout loss and calibration error. Non-inferiority is judged against C1 and C1b (fine-tune arms) or S0 (scratch arm): a candidate is worse when its loss exceeds the control's by more than the larger of the C1 to C1b difference and 1 percent relative.
- V-endgame: WDL agreement of `networkScore` by material class, and the ordering of scores (wins above draws above losses).
- V-mates and V-defence: sign and size of `networkScore` for the side with the mate, and for the defender.
- The scale study of `INV/2026-12-18-empyrean-1-short-mates-and-pruning.md` (score ratio to Classical by advantage band), to test H3.
- The diagnostic cut nodes: the static scores at the recorded cut nodes of mates-60 and src-3 (`INV/2026-12-19-empyrean-1-rfp-trace.md`, `INV/2026-12-19-empyrean-1-rfp-interventions.md`), reported for every arm, to test H5.

An arm passes the offline stage when it is not worse on V-general and improves at least one targeted measure (V-endgame or V-mates) beyond the noise band without making V-defence worse beyond it. If no arm passes, stop (section 7).

### Slice 4: engine-level evaluation of at most two candidates

On the frozen jar, with `EvalFile` set to each candidate, `EvalType` NNUE, one thread, the same protocols as the Empyrean I records:
- Tactical find rate on V-mates at 1,000,000 nodes with a one-sided sign test against Empyrean I, and the registered 1,070-position suite as a diagnostic.
- Simple mates at a fresh seed (KQK, KRK, KBBK, KBNK), the endgame assessment of `tools/endgame-positions.csv`, and KPK cases, both on the production path and with the network scoring everything (a diagnostic build or flag that bypasses `classicalOwns`, which must not be merged).
- Numerical correctness: parity script, accumulator check, golden evaluations regenerated for the candidate, mirror and colour-flip symmetry.
- Inference cost: same architecture, so the bench node rate must be within the measured noise of Empyrean I on the same host and session, and peak memory unchanged. A diagnostic on WSL is enough to show this; a native measurement is needed only if a difference appears.

### Slice 5: strength against Empyrean I (needs the owner's approval)

A candidate that passes slice 4 is compared with Empyrean I on the frozen jar under a preregistered match: a non-regression SPRT with bounds [-10, 0] (kind 3 of `docs/engineering/strength-testing-policy.md`), on native Windows or the qualified WSL2 setup, one thread, the shared opening pool. A gain claim needs a separate kind-4 SPRT. The preregistration is written and the owner approves it before the first game. No match runs beside training or a benchmark.

### Slice 6: record and decision

A case study under `INV/` with every arm's numbers, including the nulls and any disproven hypothesis, plus a decision entry in `dev-entries/misc.md`. Whether a candidate becomes a released network is a separate owner decision with its own qualification.

## 7. Acceptance criteria and stopping conditions

A candidate is a success for this plan when all of these hold:
1. V-general not worse than its control (slice 3 rule).
2. A targeted improvement beyond noise on V-endgame or V-mates, with V-defence not worse.
3. On the engine: V-mates find rate not lower than Empyrean I's (one-sided sign test, p below 0.05 counts as lower), endgame assessment and simple mates not worse by more than one position each, KPK cases all pass.
4. Numerical checks pass and inference cost is unchanged.
5. The slice 5 SPRT accepts H1 (no regression), if the owner approves running it.

Stop and report when any of these holds:
- Slice 1 shows that a hypothesis has no basis (for example the dropped class holds nothing resembling the demonstrated weaknesses, or its labels are too noisy to use): its arm is not run without the owner's decision. If all three lack a basis, stop.
- No isolated arm passes slice 3. Report the null result; do not try further mixtures.
- A fine-tuned configuration passes but its retrain S1 fails, or the reverse: report it as the finding and ask before more arms.
- Every candidate improves static scores but leaves the diagnostic cut nodes and the missed mates unchanged (support for H5). Report it; data work is then the wrong lever for those failures.
- The budget is reached: 10 training runs, 3 GPU hours in total, 150 GB of new disk use, or 20 working days. Ask before exceeding it.

## 8. Resources

- GPU: RTX 4060, 8 GB. A full 40-superbatch run took 471 seconds; fine-tunes take less. Expected total for the at most nine arms: about one GPU hour.
- CPU and memory: data preparation of the original corpus took about 4 minutes and 12 GB of memory; enrichment sets are smaller.
- Disk: the original parquet (about 42 GB) and prepared files (about 7.6 GB) already exist outside the repository. New: Syzygy 3 to 5 men about 1 GB, puzzles about 0.3 GB compressed, one enriched training file of a similar size to `train.bf` (about 8 GB) per mixture, checkpoints. Large data stays outside the repository in the work folder beside it, never committed.
- 6- and 7-man tablebases (149 GiB and 16.7 TiB) are out of scope; escalate if a result depends on them.

## 9. Coordination with the throughput plan

The computational plan (`docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md`) is a separate workstream.
- Branches and folders: this plan uses `research/empyrean-successor-*` branches, its own worktrees, and a data folder outside the repository (for example `../vex-nnue-work/successor/`). It does not touch `perf/*` branches.
- Frozen identities: Empyrean I (`490f8216...`) and the frozen jar of slice 0. If the throughput work merges into develop during this plan, this plan keeps its frozen jar for all comparisons unless the owner decides otherwise, and the decision is recorded in both plans. Throughput changes must keep Empyrean I's outputs bit-exact, so the network files of this plan stay compatible with any later develop build.
- Host contention: one machine (Ryzen 7 7700X, RTX 4060, WSL2). Both workstreams follow the host reservation contract in `docs/engineering/host-reservation.md`. GPU training, heavy data preparation, the slice 4 engine runs and any match take the exclusive host lock for their whole duration, so they cannot start beside the other workstream's native benchmarks or profiles, and the other workstream's measurements cannot start beside them. The lock is atomic: neither agent starts work because it observed an idle machine.
- What can run together: reading, editing and records need no reservation. Builds, test suites and light offline evaluation scripts take the shared reservation and may run beside the other workstream's light work, never during an exclusive reservation. Never two matches at once (CLAUDE.md section 6).
- Shared tooling (`parity.py`, `accumulators.sh`, the match and benchmark scripts) is used read-only. A change to it is its own PR.

## 10. Authorization boundaries and decisions

Authorized by the execution prompt for this revision:
- Creating `research/empyrean-successor-*` branches and worktrees; writing tools, records and tests there.
- Downloading: Syzygy 3 to 5 man WDL and DTZ files, the Lichess puzzle database, and optionally the chess.endgames parquet, within the disk budget. Single spot-check requests to the Lichess tablebase API.
- CPU data preparation and audits; GPU training within the budget of section 7; offline evaluation; engine-level fixed-node tests (slice 4) on WSL.
- Pushing the research branch and opening a PR for the records and tools, assigned to the owner.

Not authorized without a new owner decision:
- Any match or SPRT (slice 5 needs approval of its preregistration).
- Publishing, uploading or committing network weights or checkpoints; committing large data.
- Changing Empyrean I or its records' conclusions; merging into develop or master; any release or default change.
- Engine code changes other than a diagnostic flag that never merges; any change to search margins.
- Architecture, width or capacity changes; a second mixture fraction; more training runs or disk than the budget.
- Downloading Gaviota or 6- and 7-man tablebases.

Helium may decide alone, recording each decision and its reason: the audit method and categories, the generators and seeds of the reserved sets, the class sizes (by the computation recorded in slice 1), the exact enrichment rule within the evidence of slice 1, N and the fine-tune schedule from C1's curve, the mate and WDL target mapping within section 6's constraints, tooling design, and the order of offline measurements.

Escalate, with the evidence, and wait: anything in the list above; a contamination check that fails or cannot be run; a result that depends on the 6- or 7-man tables; an unexplained difference between the frozen jar and the records; a licence question for any data or tool (including the Syzygy data files, before any candidate trained on Syzygy labels is proposed for release); any conflict with the throughput workstream.

## 11. Verification commands (summary)

```
mvn -B -pl engine-core,engine-uci -am clean package -DskipTests -Dvex.networkDir="$PWD/networks/empyrean-1"
sha256sum engine-uci/target/engine-uci-<version>.jar
printf 'uci\nsetoption name EvalType value NNUE\nsetoption name EvalFile value <absolute candidate path>\nisready\nquit\n' | java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-<version>.jar
java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-<version>.jar --bench 13 --eval-type NNUE --eval-file <absolute candidate path>
mvn -B -pl engine-core -am test -Dtest='Nnue*' -Dsurefire.failIfNoSpecifiedTests=false
```

The parity and accumulator checks are run as described in `INV/2026-12-17-first-own-network-data/` (`parity.py`, `accumulators.sh`, `qualify.sh`). The `-Dvex.networkDir` folder must be an absolute path. On WSL use `/usr/bin/mvn` if a wrapper rewrites `mvn`.

## 12. Revision 2 amendments (2026-12-20)

- The locally available dropped positions (51.5 million mate labels, 81.8 million best-move captures, plus promotions and in-check positions) are audited first: counts, overlaps, label quality, position character, provenance, trainer compatibility, and the filters' rationale and effect (slice 1). The original filtering is not assumed wrong.
- Three experimental hypotheses are tested separately: mating-pattern knowledge (HM), tactically unstable positions (HU) and endgame knowledge (HE). Each has its own isolated arm, compared with the same fine-tune controls. A combined arm runs only if two or more isolated arms pass; retrains run only for a passing configuration (slice 2).
- External datasets are acquired only for a demonstrated gap that the local corpus and generated positions cannot fill, except the puzzle database for the independent reserved mate set (section 4).
- The bounded search for the 124-position collection found nothing; the limitation is recorded and is not a blocker (section 2).
- Host contention follows the shared reservation contract `docs/engineering/host-reservation.md` (section 9).
- Unchanged: Empyrean I immutable, the architecture, the reserved sets cut before training, the failing positions as diagnostics only, and the authorization boundaries.

## 13. Execution record

- Approved revision and approval reference: revision 2 (merged in #549, commit `1bce639f`), approved by the owner's execution prompt on 2026-12-20. Execution checkpoint agreed in session: pause after Slice 1 for owner review before Slice 2 GPU training; keep commits local on `research/empyrean-successor-s1` until after that review.
- Slice progress and verification evidence:
  - Slice 0: done (2026-12-20). Frozen jar built from `af6c507f` (`400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725`), UCI load confirmed `vex-own-1` (`490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`), recovery folder passed 20/20 `SHA256SUMS` and `bullet-d8a6bee2.bundle` verification, `train.bf`/`holdout.bf` and 20/20 parquet LFS hashes verified, 154 `Nnue*` tests passed (5 skipped), 1-superbatch pilot dry run completed on RTX 4060 under exclusive `VEX_LOCK` (`2026-12-20T12:25:23Z` to `2026-12-20T12:25:27Z`).
  - Slice 1: done (2026-12-20). Full record in `docs/engineering/investigations/2026-12-20-empyrean-successor-slice1-audit.md` and `docs/engineering/investigations/2026-12-20-empyrean-successor-data/`.
    - Local dropped-position and `train.bf` audit ran under exclusive `VEX_LOCK` (`2026-12-20T12:27:48Z` to `2026-12-20T12:42:37Z`, exit 0) and reconciled exactly (0 difference) with `data/full-audit.txt` across 1,003,347,246 rows and 416,442,401 positions. All three hypotheses (HM, HU, HE) have empirical basis in the local corpus; no external training dataset is needed. Notable finding: `capture_seq` is more stable across depths than `kept` (30.1 vs 40.6 cp mean abs diff), while `in_check_cp` (86.4 cp) and `promo_seq` (200.6 cp) are noisier.
    - Recovered 114-position endgame collection (supplied inline by the owner; Chess.com provenance, restricted from public commit and external services) stored locally outside git (`4ce174ce...009`). Verified strictly locally (49 Syzygy 3 to 5 man proven outcomes incl. conflict `KPE-027`: intended Draw, Syzygy Loss `wdl=-2`; 65 Stockfish 19 heuristic reference assessments). Found **72/114 (63.2%) in `train.bf`** by canonical key (65 exact, 7 mirror/flip), 3/114 in `tools/endgame-positions.csv`, 1/114 in `par.fens`, 0 in `holdout.bf`. Excluded from all new training data and reserved sets.
    - Existing set overlaps with `train.bf`: `tools_endgame_20` 9/20, `parity_2000` 1,217/2,000 (+4 in `holdout.bf`), `mates_registered_1070` 0, `mates_1001_1500` 0.
    - Downloads (pinned HF revisions after direct Lichess throttling at ~37 to 55 KB/s): `Lichess/chess-puzzles` rev `46172596...bfbd` (3/3 LFS SHA-256 OK) and `jshriver/syzygy` rev `9b16e57a...10c7` 3 to 5 man (290/290 LFS SHA-256 and `3-4-5-6.md5` OK; 6/6 differences vs `andygun111` matched `tablebase.lichess.ovh`). `pick9.py` / `stage1.csv` unavailable on disk.
    - Reserved validation sets cut, hashed, verified zero-overlap, and staged under `reserved-sets/`: `v-endgame.jsonl` (9,100, `3d8b74ab...521`), `v-mates.jsonl` (2,000, `6daa0bc9...d8f`), `v-defence.jsonl` (1,320, `29587f19...d7b`), plus `V-general` (`holdout.bf`, unchanged). New disk used: 5.6 GB of 150 GB budget.
- Outstanding work and next action: **Section 7 stop triggered at Slice 3 (2026-12-20).** Full record in `docs/engineering/investigations/2026-12-20-empyrean-successor-slice2-slice3-result.md` and `docs/engineering/investigations/2026-12-20-empyrean-successor-data/slice2-slice3-results/`.
  - Slice 2: done (2026-12-20). Methodological decisions (`slice2-methodology.md`) resolved all 8 post-Slice 1 checks and the independent pre-GPU review (2 BLOCKER, 5 MATERIAL, 7 MINOR/NOTE). Five exclusion-verified training files (`R = 253,793,432`, `excl_hits = 0` against `1,059,248` canonical keys; `parity_2000` not excluded) built under exclusive `VEX_LOCK` (`13:42:41Z` to `13:51:44Z`). Five RTX 4060 fine-tune runs (`vex1-40` + `optimiser_state`, `N = 8`, `ConstantLR(1e-5)`, `save_rate = 1`) ran cleanly under exclusive `VEX_LOCK`: `C1` (`200 s`, scale `445`), `C1b` (`194 s`, `443`), `TM` (`164 s`, `398`), `TU` (`196 s`, `463`), `TE` (`164 s`, `444`); `918 s` pure training (`1,070 s` = `0.30 GPU-hr` total GPU reservations incl. pilot and Slice 3 eval, of `3.0 GPU-hr` budget; `5/10` runs; `46.9 GB` decimal / `43.7 GiB` binary disk of `150 GB` budget).
  - Slice 3: done (2026-12-20, exclusive `VEX_LOCK` `14:08:56Z` to `14:10:35Z`). **No isolated arm passed the preregistered Slice 3 gate:**
    - `TM`: FAIL (`V-general` `+9.15%` raw400 / `+7.07%` cal; `V-endgame acc_100cp` `-3.82 pp`, `-348/9,100`, `p = 1.979e-30`; `V-defence tb_draw <=100` collapsed `0.4167 -> 0.0806`, `mean|cp| 165.0 -> 405.9`), despite `V-mates att>0` `+15.5 pp`, positive bare-king edge rho, and `mates-60` cut node `+278 -> +158`.
    - `TU`: FAIL (`V-general` `+8.38%` raw400 / `+6.73%` cal; `V-endgame d>l` `0.9370 -> 0.9184`, `KQK 1.000 -> 0.949`), despite `V-mates att>0` `+7.7 pp`, `tac_ref >0` `+10.3 pp`, and `src-3` cut node `-50 -> -187`.
    - `TE`: FAIL (`V-general` PASS `+0.26%` raw400 / `+0.19%` cal; `V-endgame` AUC `w>d +0.0026 [+0.0019, +0.0034]`, `d>l +0.0030 [+0.0020, +0.0039]`, `KPK +15 p = 7.286e-4`, `V-mates def<0 +13 p = 9.766e-4`; **but** `V-endgame acc_100cp` `-0.27 pp` (`-25/9,100`) with `KRKN -36 p = 3.184e-6`, `V-mates att>0` `-8 p = 0.007812`, and `V-defence` regressed beyond the `C1` to `C1b` noise band: `tb_draw <=100` `0.4167 -> 0.4000` (`p = 0.08843`), `mean|cp| +4.16 cp` 95% CI `[+2.60, +5.71]` vs `C1b - C1 = -0.87 cp`, `tac_ref >0` `0.1883 -> 0.1800` (`p = 0.1250`)).
  - Decision: retain Empyrean I (`490f8216...`) unchanged. Do not run `TC`, `S1`, `S0`, Slice 4, Slice 5, or further mixtures under revision 2. Next action: deliver final checkpoint report on draft PR #557 (against `master`) and await owner decision on whether to close or propose a revision 3 plan.
- Integrated verification and final review status: Slice 0/1 checks complete; pre-GPU methodological review complete (resolved in `slice2-methodology.md`); Slice 2/3 prep, GPU training, offline eval, paired stats, `slice2_tools` release tests (`3/3`), Python syntax checks, checksum checks, double-hyphen prose scan (`0` hits), and `recovered_114` leak scan (`0` hits) complete; final independent read-only review complete (0 BLOCKER, 0 MATERIAL, 5 MINOR fixed).
