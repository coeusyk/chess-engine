# What is missing from the evaluation that the search does not repair? (2026-12-17)

The evaluator undercounts pressure on the king. It records only whether a piece touches the king zone, gives the queen nothing, and ignores how many pieces attack together or which squares beside the king are left undefended. A correction for this still lowers the error after a search to depth 8 or 10, and it predicts how real games of v0.8.1 against two other engines go on. Whether it gains Elo is not known. One change with a similar offline gain won nothing in games, so only a match can decide.

The candidate was then implemented (`a26b6223`), stopped at its first gate and was rejected on 2026-12-17, see "Result of the gates" and "Disposition". Its code is not in develop and is kept under the tag `archive/king-pressure-rejected`. No game was played. Plan for the candidate: `docs/superpowers/plans/2026-12-17-king-pressure.md`.

## Data and method

The positions are the 41,045 of the TEMPO audit, which already carry a Stockfish 19 score at depth 16 (`2026-12-08-reference-label-audit-data/labels.tsv`). Nothing was labelled again. The error is the mean squared difference between the expected score from Vex and from Stockfish, with the scale fitted each time. Intervals are 95 percent and resample games. The second source is the 200 external games of #414.

The rules were written before each computation and are in [RULES.md](2026-12-17-king-pressure-evidence-data/RULES.md), including the steps that were added later. Errors below are in millionths, and negative is better.

## Can an offline error be trusted?

Six earlier evaluation changes have known game results, so they were scored first.

| Change | Elo in games | Static score | After a depth-8 search |
|---|---|---|---|
| Blocked passer (#475, accepted) | +16.2 (+6.9 to +25.5) | -179 (-274 to -79) | **-153 (-268 to -45)** |
| Queen king-zone weight (#472) | -5.0 (-16.5 to +6.4) | -146 (-179 to -115) | -30 (-119 to +62) |
| Queen pawn threat (#470) | -7.1 (-18.8 to +4.5) | -2 (-5 to +1) | not run |
| Drawish endgame scaling (#469) | -3.9 +/- 6.4, H0 | -158 (-235 to -92) | **-279 (-377 to -196)** |
| King weights before the CLOP bake | -12.5 (-24.0 to -1.1) | +374 (+310 to +438) | +77 (-49 to +201) |
| Rook behind passer predicate (#386) | -24.4 +/- 8.5 | +46 (+10 to +82) | 0 (-79 to +80) |

The static score calls #472 and #469 improvements, and neither gained in games. After a search #472 is no longer a clear improvement, but #469 still is. Asking for an interval wholly below zero after a search would have passed the accepted change and stopped three of the other four that were searched. The conclusion fixed in advance for that case applies: **the measure can reject a candidate, and it cannot rank candidates or promise Elo.**

## Does selective search create the error?

The same 5,864 positions were searched with the production search and with null move, reverse futility, razoring, futility, late move pruning, late move reduction and SEE pruning switched off.

| Search | Error | Mean nodes |
|---|---:|---:|
| No search | 32,182 | |
| Production, depth 6 | 17,000 | 5,944 |
| Production, depth 8 | 14,654 | 20,806 |
| Production, depth 10 | 12,372 | 138,461 |
| Unpruned, depth 6 | 14,801 | 180,185 |

Pruning does cost accuracy at equal depth: 2,199 (1,804 to 2,632) at depth 6. The production search buys that back with two more plies at about a ninth of the nodes. On these positions the selective rules are a good trade, and nothing here supports loosening them.

The external games point the same way. In the 85 losses to chess22k, its score goes from below +1 to +3 over a median of 9 Vex moves, and 22 of the 85 contain a single step of 200 cp or more. Most of these games drift away. The hidden refutation of #519 is real and not the usual pattern.

## Which knowledge is missing?

Feature families were fitted on top of the Vex score, with five folds split by game. Gains are on positions the fit had not seen.

| Family | Static | After depth 8 | After depth 10 (5,864 positions) |
|---|---:|---:|---:|
| Refit of the existing terms | 1,359 | 675 | 440 |
| King pressure and safe checks, beyond the refit | 796 | **157** (115 to 200) | **124** (37 to 214) |
| Piece quality, beyond the refit | 363 | 139 (95 to 183) | 107 (14 to 197) |
| Pawn structure, beyond the refit | 443 | 138 (91 to 186) | 91 (10 to 181) |
| Passers, beyond the refit | 417 | 51 (17 to 87) | -6 (-70 to 56) |
| Threats, beyond the refit | 448 | 16 (0 to 31) | -56 (-128 to 11) |

Threat terms look valuable on the static score and the search already finds nearly all of it, which fits the result of #470. Passer terms, including the distance of the kings, do not survive depth 10.

The largest gain is the refit of terms that exist. It is spread over material, mobility, king, pawn and passer weights with no single source. That is a statement about parameter quality. Acting on it would need a new broad fit on reference labels. The earlier campaign (#481) failed on game labels, so it says nothing for or against that route.

Inside the king family the checks were not the main part:

| Terms alone, after depth 8 | Gain |
|---|---:|
| Queen touches the king zone (the idea of #472) | 29 |
| Safe checks by all four pieces | 53 |
| Extra attackers, hits beside the king and undefended squares beside the king, middlegame only | **188** (140 to 238) |
| The same three with fixed weights 12, 5 and 3 | **185** (135 to 239), and 164 (75 to 248) after depth 10 |

This split was chosen after looking at the data, so it is a description and not a test.

## Does it show in real games?

For about 9,100 positions before a Vex move in the 200 external games, the opponent's score four Vex moves later was regressed on Vex's own score and on the corrections. Nothing but one coefficient per correction was fitted on these games. The opponent's score was used because scores Vex printed up to v0.8.1 can come from discarded iterations.

| Correction | Coefficient | chess22k | Carballo |
|---|---|---:|---:|
| King pressure, three terms | +0.84 (+0.50 to +1.21) | +0.98 | +0.76 |
| King centralisation | +0.81 (+0.12 to +1.51) | +1.25 | +0.39 |

A coefficient of 1 means that the later score moves by the full correction. Both hold against both engines. King pressure has the larger effect by the rule set beforehand, 12.7 cp against 7.7 cp per standard deviation. King centralisation (worse in the middlegame and better in the endgame than the king tables say) is the runner-up. It corrects existing tables and adds no knowledge.

The corrections of the refit and of the other families predict the later score as well. This test shows that the corrections carry over to real games. It does not show that a structural term is better than a refit.

## Limits

- The labelled positions come from self-play of builds before v0.7.0. The sample favours rare kinds of position by design and was not weighted back.
- The reference is one engine at depth 16.
- The corrections were added to finished search scores. A term inside the evaluator also changes pruning, and nothing here measures that.
- Three terms and their weights were chosen on the same positions. Only the external games are independent.
- #469 shows that a clear offline gain can be worth nothing.

## Result of the gates

**Gate 1 did not pass, so gates 2 and 3 were not run.** The candidate (`a26b6223`) was compared with develop (`bdc77be7`, the same engine code as `bb984213`). The offline error on the independent positions and the time to depth are therefore unknown for the implemented term.

What held: the three counts equal those of the feature script on all 41,045 positions (the term is not zero in 30,369 of them). The symmetry, allocation, `explainEval` and tuner parity tests pass. The whole suite fails in six assertions, all of which stay as they were:

| Assertion | Develop | Candidate | Deeper probe |
|---|---|---|---|
| `MateTtRepetitionRegressionTest`, ply 123 with a forced move, warm table, must find the mate in 8 by depth 14 | depth 13 | +1151 at depth 14, same mate at depth 16 | same mate and distance. From an empty table both find it at depth 13 |
| `UciApplicationIntegrationTest`, ply 109, warm table, must report mate in 6 | mate in 6 | mate in 7 at depth 11 with `e6e5` | not probed deeper, so unclear. The move still mates and is not the trap `e6f6` |
| `NodeCountRegressionTest`, exact node counts | 5,536 for the first position | 5,195 | same move in all five positions at depths 10 and 14 |
| `SearchSwitchEffectTest`, exact node count | 9,579 | 6,076 | the third position above |
| `UciInfoLineTest`, two sweeps of cut-off searches | hit the case they look for | never hit it | the checks on every cut passed, only the guard that the case occurs failed |

The first two come from one game, a bishop ending without queens at phase 2 of 24, where the term is nearly switched off. With every move allowed at ply 123 both builds play `f7f5` and mate. The candidate does so with fewer nodes, but from an empty table its mate is one move longer (7 instead of 6).

By the rule written beforehand, a case is a degradation if a mate, win or draw is lost at the deeper probe, and an unclear case counts as one too. The ply 123 mate is not lost, but it is a real cost: the test asks for it by depth 14, and the candidate needs depth 16 and about 19 times the nodes (302,739 against 15,626). The ply 109 case was not probed deeper and therefore counts as a degradation. Whether the candidate would still find the mate in six there when the search goes on is not known. Together they show slower mate discovery in one ending. How common that is elsewhere was not measured.

**The comparison on 3,000 mate positions was aborted and is inconclusive.** Both builds were to search each position at depth 10. One of the eight processes, a develop one, stayed on a single position for about two and a half hours, and the run was stopped by hand. No limit had been set beforehand, so this was a manual abort and not a capped observation. Some of these positions have many queens, where the capture search grows very large, and the script had no node or time limit, which is a likely cause and was not checked. The other seven processes had ended by then, but no comparison was computed and their outputs were not read. Whether the candidate loses mates in general is therefore open.

**Two faults in the gate itself.** The rule "no existing assertion may fail" includes exact node counts, which nearly every evaluation change moves, so the gate was close to impossible to pass as written. The mate comparison needed a node limit. Neither was repaired after the fact, because the gates were to be run once.

**Independent review.** Another model read the code, the tests and the records without running them. It found the implementation equal to the frozen definition and no change to an existing term. It confirmed these gaps:
- An earlier version of this report cleared both mate cases, although only one had been probed. This is corrected above.
- The board tests have no position without queens that has ring hits, and the endgame test position has no pressure at all, so it would not notice a wrong taper. The plan says both are pinned. Only the formula test covers the case without queens. The tuner test pins the taper for the feature objective.
- For the 41,045 positions `gates9.sh` would have printed a stricter verdict than the rules ask for, because it also applies the 0.5 percent minimum. That step never ran.
- The invalid tuning runs behind the queen weight also had draws and losses swapped, which the plan now says.

The reviewer would close the candidate under the frozen plan.

## Disposition

**Rejected on 2026-12-17 and closed.** The reasons are the failed qualification that was fixed beforehand and the slower mate discovery at ply 123, about 19 times the nodes. The offline error gate, the speed gate and all matches were not run. The weights were not changed and no other variant follows from this work.

Two conclusions are not supported and are not drawn:
- The implementation is not shown to be wrong. It equals the frozen definition on every position checked.
- The candidate is not shown to be weaker. No game was played.

The king-pressure hypothesis and the offline screening method both stay exploratory. This rejection does not show that either is invalid.

## Lessons for later experiments

- **Exact node counts belong to changes that should keep the tree.** For a change to the evaluation a different tree is expected, so an unchanged node count is no general requirement. Here it was made one by accident.
- **A changed search shape is not a defect by itself.** A severe tactical regression has to be assessed on its own, with its size stated. The ply 123 mate is such a case, and the moved node counts are not.
- **Diagnostic searches need limits that are enforced,** one per position and one for the whole run. A position that reaches such a limit is reported as capped and is not dropped or read as a result. A run stopped by hand without a limit is reported as aborted.
- **The screen at 60+0.6 in the plan rejects many equal candidates.** At about 11.5 Elo standard error, a candidate of equal strength passes only about 54 times in 100. It was written for this candidate and is not adopted as a rule for the project.

## Reproduction

The scripts take their folders as arguments. `build.sh` compiles fixed commits, `SearchDump.java` runs the searches and `FeatureDump.java` writes the features, with a check that swapping colours negates every one. `controls.py` and `controls8.py` give the first table, `step2.py` the second, `families.py` the third, `split.py`, `mini.py` and `frozen.py` the fourth, and `step7.py` and `step8.py` the last. `pick9.py`, `gates9.sh` and `gates9.py` hold the gates, `CountCheck.java` the comparison of the counts, `redundancy.py` the overlap with existing terms and `MateTrace.java` and `PinProbe.java` the deeper probes, with their outputs in `gate1-probes.txt`. `gate1-failures.txt` has the failed assertions, and `plan-first-draft.md` is the plan as first proposed, before the approval added requirements. `CountCheck.java` compiles only against the archived candidate. The searches ran as two to eight single-threaded processes at low priority.

## What is preserved and what is not

**The original raw search outputs were not preserved.** They were written to temporary storage and are not part of this record. This covers the static scores, the extracted features, the scores and node counts of every fixed-depth search, and the partial outputs of the aborted mate comparison. The tables above are the figures read from them. Running the scripts again would be a new execution with its own outputs, and not a recovery of the original evidence.

Preserved are the rules, the scripts, the hashes of the three gate samples, the failed assertions, and the outputs of the two deeper probes as copied from the runs, with repeated rows grouped. The tag `archive/king-pressure-rejected` holds the candidate with its history. The report in that tag still calls the aborted position a capped observation, and the wording here replaces it.

**The Lichess positions** were not downloaded for this work. They come from a file made earlier for the network trainer, which git ignores:

| Item | Value |
|---|---|
| Source | `https://database.lichess.org/lichess_db_eval.jsonl.zst`, read as a stream from its start |
| Dataset id | `stage1-lichess-evals-2026-12-02-ladder-1p3m-mover-relative` |
| Manifest written | 2026-12-02 18:20:09 UTC |
| Rows | 1,300,000, the first usable records of the stream |
| Local file | `trainer/outputs/datasets/stage1-lichess-ladder-1p3m/stage1.csv`, 73,977,007 bytes |
| SHA-256 | `52ce9117376f0d4724e02c7b3e4b9701b0569b01ba28a8bac8b94c1afb27fd81`, recomputed on 2026-12-17 and equal to the manifest |
| Script | `trainer/scripts/acquire_stage1_lichess.py` at trainer commit `ede0394a204222e4aacaa6787a3f1becf7c5eadd`, the same text as in develop |
| Label | the deepest evaluation stored for the position, first line, relative to the side to move |

The version or date of the Lichess dump itself was not recorded, and neither was its checksum. Lichess updates that file, so a new download may give other rows. The exact samples can only be rebuilt from the local file with the checksum above.
