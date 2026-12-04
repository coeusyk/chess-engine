# Phase 22 research evidence that lives outside develop

This note records where the evidence for the Phase 22 research lines is kept, and which code stayed on its branch on purpose. The write-ups and data for these lines are on develop. The code that produced them is not, and it should not be merged without its own review and validation.

How the unique commits are kept reachable depends on the status of the branch:

- Active or deferred research keeps its branch. That branch is the only reference to the code, so it should not be deleted while the line is open.
- A retired branch (the experiment was rejected or withdrawn and the issue is closed) is preserved by an annotated tag under `archive/`, and the branch itself is no longer needed.

None of the tips below is reachable from develop, and none of them contains another.

| Line | Status | Kept by | Tip | On develop now | Left on the branch |
|---|---|---|---|---|---|
| NNUE corrected-label ladder (#353) | Active | Branch `research/nnue-corrected-label-ladder` | af26f3f | The eval scoreboard and data ablation, ladder calibration, failure mechanism and F1 seed reproduction write-ups with their data folders | `trainer/trainer/model/train.py` (CUDA path), `trainer/scripts/ladder_corrected_labels.py`, `eval_scoreboard.py`, `ablation_quiet_filter.py`, `extract_stage1_game_positions.py` and their tests |
| Classical self-play corpus (#354) | Active | Branch `research/classical-selfplay-corpus` | 04f498d | The scalar reversion triage and corpus inventory write-ups, and the `tools/corpus/classical-2026-12-02` manifest, reservation and runs files | `tools/classical_corpus.py`, its test, and the changes to `tools/pgn_pipeline/archive.py` and `extraction.py` |
| Side-aware persistent history (#352) | Deferred | Branch `feat/persistent-side-history` | 8107116 | The shared-row write-up and its mate and KPK check data | The side-aware arm in `QuietHistory.java`, `MoveOrderer.java` and `Searcher.java` |
| Quiescence capture ordering (#267) | Deferred | Branch `feat/qsearch-capture-ordering` | 2f4cfa7 | The Phase 22 log entries | The candidate (SPRT inconclusive, stopped by hand at -1.8 over 5,005 games) |
| History-aware LMR | Deferred | Branch `feat/lmr-history-aware` | ef68bd8 | The Phase 22 log entries, including the mate depth probe | The candidate with its `-Dvex.lmrhist` switch, not SPRT tested |
| RFP mate loss (#351) | Retired | Tag `archive/rfp-mate-loss` | ea8c8a4 | `2026-12-03-rfp-mate-loss.md` | The diagnostic switches in `Searcher.java` and `tools/rfp_mate_suite.py`, `rfp_variant_eval.py`, `tactics_eval.py` |
| 4-entry TT bucket policy (#266, #290) | Retired | Tag `archive/tt-collision-policy` | 3d236ce | The Phase 22 log entries | The candidate, closed after H0 (-1.66 Elo, 3,552 games) |
| Singular guard for mate TT scores (#267, #296) | Retired | Tag `archive/singular-mate-guard` | 9445a42 | Nothing in the repository; the result is recorded on #267 and #296 | The candidate, which broke two `MateTtRepetitionRegressionTest` cases and had an inconclusive SPRT |

The trainer sigmoid overflow fix from the ladder branch (5e5d5fd) was split out and merged separately for #359. The CUDA path was not part of that.

Two things are worth knowing before using the preserved evidence. The corpus manifest files are data only, and the script that reads them is not on develop. The investigation folders include small Python and Java analysis scripts that were run once to produce the recorded numbers. They are kept as the record of how the numbers were made, not as maintained tooling.
