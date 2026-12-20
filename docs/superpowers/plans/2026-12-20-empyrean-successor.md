# Empyrean successor: targeted endgame and mating data

Status: proposed 2026-12-20 under the Synapse epic (#405). Revision 1. Execution starts when the owner sends the execution prompt that names this file; that prompt is the approval of this revision. Any change to the objective, the arms, the acceptance criteria, the stopping conditions or the authorization boundaries is a new revision and needs the owner's approval first.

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
- The "124 unique manually curated endgame positions" collection was not found in the repository, its issues and PRs, or the public Veyrath export (internal evidence 4.7). This plan does not depend on it. If the owner supplies it, it enters at slice 1 under the same contamination checks as every other set, and its provenance is recorded before any use.

## 3. Hypotheses

Each arm or measurement below is tied to one of these. None is assumed true.

- H1, coverage: the filters and the source mix leave the network with too few lopsided, endgame and mating positions, so its scores there are poor.
- H2, labels: removing every mate-labelled and forcing position, rather than giving it a bounded target, leaves the network without a signal for won-by-force positions.
- H3, calibration: the network's scale is wrong where the advantage is large (five positions with Classical scores of 4,000 or more were scored at 0.09 to 0.72 of Classical's value), which tips the pruning margins.
- H4, capacity: a 256-wide single layer cannot represent the needed distinctions. This plan tests H4 only indirectly: if H1 to H3 arms improve the targeted metrics without general loss, capacity is not the binding limit for them. A direct capacity test is out of scope (section 1).
- H5, search: the failures are interactions of pruning with ordinary score noise, and no data change fixes them. A candidate that improves static scores on the targeted sets but leaves the diagnostic cut-node clearances and the missed mates unchanged supports H5.

## 4. Data sources and what each is for

From the data sources file (sections 0 to 6):

| Source | Status | Use in this plan |
|---|---|---|
| Positions dropped from Empyrean I's own source by the filters (mate labels, captures, promotions, checks) | Already on disk in the work folder beside the repository (`../vex-nnue-work/mirror`, about 42 GB of the pinned parquet, and `../vex-nnue-work/full`, about 7.6 GB of prepared files). Verify the parquet's LFS hashes again before use. | The main enrichment source for H1 and H2. No download needed. Same licence (CC0) and the same population as the original corpus, so a matched control is clean. |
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

| Arm | Start | Data | Purpose |
|---|---|---|---|
| E1 | Empyrean I (no training) | none | Baseline |
| C1 | Fine-tune from Empyrean I's final checkpoint, N superbatches | Original training file only | Matched control: more training, same data |
| C1b | As C1, different seed | Original training file only | Noise band of the fine-tune itself |
| T1 | As C1, same N, same schedule | Original training file plus the enrichment set at fraction f | Targeted data (H1 and H2) |
| S1 | From scratch, Empyrean I's full schedule | Original plus enrichment at fraction f | Fine-tune against retrain; also tests whether forgetting comes from fine-tuning |
| S0 | From scratch, Empyrean I's full schedule, a new seed | Original training file only | Control for S1 (a new Empyrean I-like network) |

Rules for the arms:
- N, the fine-tune learning rate and its schedule are fixed once, before T1 runs, and justified by C1's own holdout loss curve (for example the point where C1 stops improving). C1, C1b and T1 use the same N and schedule.
- The enrichment set and f are fixed by a rule written down after slice 1 and before training, derived from the audit: for example raise each under-represented material class to its share in the play reference, and restore mate-labelled positions at their share in the source. One f only. A second f needs the owner's approval and a result from T1 that justifies it.
- Mate and tablebase targets: a mate for the side to move maps to a bounded target, and tablebase WDL maps to a target by a stated rule (cursed and blessed results treated as draws unless the slice records a reason). The mapping is written down before training and is the same in T1 and S1. No target ever uses DTZ as a mate distance.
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
- Slice 1 shows the targeted classes are not under-represented and the dropped forcing positions are few: H1 and H2 have no basis, so T1 is not run without the owner's decision.
- No arm passes slice 3. Report the null result; do not try further mixtures.
- T1 passes but S1 fails, or the reverse: report it as the finding and ask before more arms.
- Every candidate improves static scores but leaves the diagnostic cut nodes and the missed mates unchanged (support for H5). Report it; data work is then the wrong lever for those failures.
- The budget is reached: 10 training runs, 3 GPU hours in total, 150 GB of new disk use, or 20 working days. Ask before exceeding it.

## 8. Resources

- GPU: RTX 4060, 8 GB. A full 40-superbatch run took 471 seconds; fine-tunes take less. Expected total for the six arms: under one GPU hour.
- CPU and memory: data preparation of the original corpus took about 4 minutes and 12 GB of memory; enrichment sets are smaller.
- Disk: the original parquet (about 42 GB) and prepared files (about 7.6 GB) already exist outside the repository. New: Syzygy 3 to 5 men about 1 GB, puzzles about 0.3 GB compressed, one enriched training file of a similar size to `train.bf` (about 8 GB) per mixture, checkpoints. Large data stays outside the repository in the work folder beside it, never committed.
- 6- and 7-man tablebases (149 GiB and 16.7 TiB) are out of scope; escalate if a result depends on them.

## 9. Coordination with the throughput plan

The computational plan (`docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md`) is a separate workstream.
- Branches and folders: this plan uses `research/empyrean-successor-*` branches, its own worktrees, and a data folder outside the repository (for example `../vex-nnue-work/successor/`). It does not touch `perf/*` branches.
- Frozen identities: Empyrean I (`490f8216...`) and the frozen jar of slice 0. If the throughput work merges into develop during this plan, this plan keeps its frozen jar for all comparisons unless the owner decides otherwise, and the decision is recorded in both plans. Throughput changes must keep Empyrean I's outputs bit-exact, so the network files of this plan stay compatible with any later develop build.
- Host contention: one machine (Ryzen 7 7700X, RTX 4060, WSL2). GPU training and data preparation load the CPU and memory heavily. They never run during the other workstream's native benchmark or profiling sessions, and never beside a match. Check that the other workstream is idle before starting a training run or a heavy preparation job, and record it.
- What can run together: GPU training here while the throughput workstream only edits code or reads; offline evaluation scripts here while the other side is idle. Never two matches at once, and never a match beside training or a benchmark (CLAUDE.md section 6).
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

## 12. Execution record

- Approved revision and approval reference: none yet (revision 1 proposed 2026-12-20).
- Slice progress and verification evidence: none.
- Outstanding work and next action: slice 0.
- Integrated verification and final review status: not started. One independent read-only review of the final record and any candidate is required before a candidate is proposed for release.
