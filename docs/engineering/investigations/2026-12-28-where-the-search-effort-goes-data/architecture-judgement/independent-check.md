# Judgement of the three architecture studies

2026-12-28. Judged: `d1-hybrid/REPORT.md`, `d2-search-redesign/REPORT.md` and `d3-simple-baselines/REPORT.md` in `../vex-nnue-work/overnight-20261228/`. Paths are relative to the main checkout `chess-engine`. No engine, build, test, match or Actions run was made and nothing was committed. Claims were checked against repository records, the saved study records, issue #581 and the commit history of three engine repositories. The running match was not looked at.

## Verdict

**No new experiment is worth running in the free window tonight.**

- Hybrid search: the conclusion of the study holds. Its one proposal is excluded by the limits (a download) and by an owner decision.
- Search redesign: the single price for a late quiet move does not survive as proposed. Most of the signal it rests on is already taken by the static late quiet rule that is in the running match (#588). Hindsight depth has little to act on in this engine.
- Simple baselines: the standing feature queue survives as the default. It is not new, and it is a match programme, not a feasibility experiment.

## 1. What held in the primary sources

| Claim | Checked in | Result |
|---|---|---|
| The owner decided on 2026-12-26 that nothing is installed for #581 at present (hybrid study) | `2026-12-26-aimed-verification-of-disagreements.md`, `dev-entries/misc.md` | holds |
| The network at 400 evaluations beat Vex at 1,000,000 visits by 0.0068 and 0.0082 (hybrid study) | external research review, section 6 | holds as recorded |
| Stockfish 17.1 changes a child's depth from the two static values (redesign study) | `src/search.cpp`, tag `sf_17.1` | holds |
| The static value should be the first term of the reduction, after the model of Stockfish 17.1 (redesign study) | same file | not supported. There the static value against alpha is a pruning test on the reduced depth (`futilityValue <= alpha`), not a term of the reduction. That is the shape of the #588 rule |
| Inputs known before the move cut held-out log loss by 24 to 25 percent (redesign study) | the study's records | holds against its baseline, which omits the #588 rule. See section 2 |
| Self-play figures of other engines (baselines study) | commits of `TerjeKir/weiss` and `mhouppin/stash-bot` | `1405ec82`, `514cbe83`, `dcc25ed6`, `415ca437` and `a43164ae` match. `02bfa43d` and `c86b3bc3` (history pruning, +9.1 and +6.3) did not resolve through the GitHub API and are unverified |

## 2. What is left of the late quiet signal after the static rule

The redesign study measured on develop, without #588. Its records (run 52163914382) allow the rule's condition to be applied afterwards, with the reduction formula of `Searcher.java`. Models here are cell frequencies over depth band, index band and improving, plus one signal, fitted on half of the root positions and scored on the other half. Values are held-out log loss as a ratio to the model without the signal. On all Classical records this method gives 0.858 for the static value, against 0.850 in the study's logistic fit, so it is close enough to compare.

| | Classical | Empyrean I |
|---|---|---|
| Sampled late quiets | 426,762 | 427,179 |
| Skipped by the rule | 73.8% | 71.9% |
| Raises of alpha among the skipped | 153 of 1,135 (13.5%) | 116 of 1,315 (8.8%) |
| Static value against alpha, records left | 0.975 | 0.975 |
| Destination hangs and pawn attack, records left | 0.984 | 0.975 |
| Histories, records left | 0.982 | 0.986 |
| Expected node type, records left | 0.997 | 0.994 |
| Value after the move, records left | 0.886 | 0.833 |

- Each signal known before the move now adds 0.3 to 2.5 percent. If the four added in full they would give about 6 to 7 percent, against 24 to 25 percent claimed (inference; the joint fit was not run).
- The study counts moves and not calls. It holds no cost per move, so it cannot say how many calls a further reduction of any move could save. The #588 record says that most skipped children would have been cut at once by reverse futility pruning.
- Its stop rules do not fit. "Calls fall by less than 5 percent" assumes a saving, while the proposed price moves reductions both ways. "More than 10 percent more calls" is a limit of the kind that would have stopped persistent history, which used 18.7 percent more nodes and gained 21 Elo.
- Limits of this check: no intervals, one signal at a time, records from a tree without the rule, and three guards of the rule are not in the records (pawns only, mate alpha, mated best score). Histories in the study were cold (a new game per position and a continuation table cleared at each root), so the small history figure is weak evidence against history terms.

## 3. Hindsight depth

In Vex only late quiet moves are reduced, so the study's records are the whole domain of the mechanism. Counts on the records the static rule leaves, with the threshold of Stockfish:

| | Classical | Empyrean I |
|---|---|---|
| Already reduced to depth 1 | 77.6% | 78.0% |
| Deeper condition (reduction 3 or more, child no worse than the parent thought) | 4.1%, raise rate 3.46% against 0.88% | 1.8%, raise rate 6.39% against 1.00% |
| Shallower condition (worse by more than 188 cp) | 0.4% | 16.9% |
| The same with reduced depth 2 or more, where it can act | 0.1% | 3.1% (7 of 1,199 raises) |

The shallower side can act on at most the 22 percent with a reduced depth of 2 or more, whatever the threshold is set to. The deeper side is a small addition of depth, which costs calls, and only a match can say whether it pays. The idea is not refuted, and nothing gives it priority. The child value in the records is the raw evaluation.

## 4. Proposals

| Order | Proposal | Verdict |
|---|---|---|
| 1 | Standard feature queue at [0, 10] (baselines) | Survives as the default. It is the ledger's own order in other words. The prior N(4, 7) is judgement: the SPRTs for #468, #480, #267 and #290 gave +0.6, +3.1, -1.8 and -1.7, though none of those was a missing standard feature. A higher cap (about 9 percent more expected gain by the study's simulation) needs a qualification of the segmented runner and an owner decision. Groups assume additive effects |
| 2 | Screen of 4 threads against 1 (baselines) | The only item in the three studies measured in games. It is a match and needs approval. 1,000 games take about 4 hours at the study's rate, more than the window. A per-side thread option in the match tool is not verified. The 66 Elo is an extrapolation from an old speedup, and the last recorded two-thread match gave -8 +/- 16. A question for the owner for a later night |
| 3 | Staged move generation (redesign) | Open speed item. The part that keeps the tree has a ceiling of about 4 percent of time, under the noise line. Full staging changes the tree and needs generator work with perft and native timing. Not for tonight |
| 4 | One price for a late quiet move (redesign) | Fails as proposed (section 2). Look again after the #588 result. A gain leaves only small history and board terms. A failure would be a failure of the static value in its simplest form, which lowers the hope for a softer form (inference) |
| 5 | Hindsight depth (redesign) | Not now (section 3) |
| 6 | Network data volume (baselines) | Needs training, excluded tonight. The repository holds no evidence either way |
| 7 | Time lc0 on this GPU (hybrid) | Rejected. It is a measurement of another engine, needs a download and a reversed owner decision, and says which engine leads, not how Vex improves |

## Why nothing runs tonight

- A search change here is decided by games. Calls at fixed depth, mate counts and move quality on fixed positions can at most reject, and such rejections run on the Actions lab without the free machine.
- What needs the free machine is native timing or a match. No candidate of these studies is built for timing, and no match of these studies is approved.
- The queued continuation history match is governed by the programme ledger and not by this report. A fresh build, screen and native timing of continuation history on current develop would be routine use of a free window, at the lead's choice. It is not an experiment of these studies.

One cheap desk check remains for after the #588 result, with no engine and about a minute of one core: run `lab/d2_fit.py` of the redesign study again without the skipped records. If the inputs known before the move then give a ratio above 0.95, the study's own first hypothesis fails and the price is dropped.

## Files

`skip.awk`, `surv.awk` and `hind.awk` in `../vex-nnue-work/overnight-20261228/d-judge/`. Each runs as `zcat records-classical.csv.gz | awk -f surv.awk` on the records in `d2-search-redesign/run-52163914382/lab-out-classical/` (and the `nnue` folder), in about one second.
