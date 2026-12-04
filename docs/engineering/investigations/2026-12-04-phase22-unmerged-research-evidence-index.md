# Phase 22 research evidence that lives outside develop

This note records where the evidence for four Phase 22 research lines is kept, and which code stayed on its branch on purpose. The write-ups and data for these lines are on develop. The code that produced them is not, and it should not be merged without its own review and validation.

Each branch tip is preserved by an annotated tag under `archive/`, so a branch cleanup cannot lose it. The tags point at the tip commits listed below.

| Line | Tag (tip) | On develop now | Left on the branch |
|---|---|---|---|
| RFP mate loss (#351) | `archive/rfp-mate-loss` (ea8c8a4) | `2026-12-03-rfp-mate-loss.md` | Diagnostic switches in `Searcher.java`, `tools/rfp_mate_suite.py`, `tools/rfp_variant_eval.py`, `tools/tactics_eval.py` |
| NNUE corrected-label ladder (#353) | `archive/nnue-corrected-label-ladder` (af26f3f) | The eval scoreboard and data ablation, ladder calibration, failure mechanism and F1 seed reproduction write-ups with their data folders | `trainer/trainer/model/train.py` (CUDA path), `trainer/scripts/ladder_corrected_labels.py`, `eval_scoreboard.py`, `ablation_quiet_filter.py`, `extract_stage1_game_positions.py` and their tests |
| Classical self-play corpus (#354) | `archive/classical-selfplay-corpus` (04f498d) | The scalar reversion triage and corpus inventory write-ups, and the `tools/corpus/classical-2026-12-02` manifest, reservation and runs files | `tools/classical_corpus.py`, its test, and the changes to `tools/pgn_pipeline/archive.py` and `extraction.py` |
| Side-aware persistent history (#352) | `archive/persistent-side-history` (8107116) | The shared-row write-up and its mate and KPK check data (already there) | The side-aware arm in `QuietHistory.java`, `MoveOrderer.java` and `Searcher.java` |

The trainer sigmoid overflow fix from the ladder branch (5e5d5fd) was split out and merged separately for #359. The CUDA path was not part of that.

Other unmerged candidates that were tagged for the same reason, each with its result recorded in the Phase 22 log or on its issue:

- `archive/tt-collision-policy` (3d236ce): the 4-entry bucket candidate, #290, closed after H0.
- `archive/qsearch-capture-ordering` (2f4cfa7): SPRT inconclusive and stopped by hand.
- `archive/lmr-history-aware` (ef68bd8): not merged.
- `archive/singular-mate-guard` (9445a42): #296, closed. It broke two `MateTtRepetitionRegressionTest` cases and its SPRT was inconclusive.

Two things are worth knowing before using the preserved evidence. The corpus manifest files are data only, and the script that reads them is not on develop. The investigation folders include small Python and Java analysis scripts that were run once to produce the recorded numbers. They are kept as the record of how the numbers were made, not as maintained tooling.
