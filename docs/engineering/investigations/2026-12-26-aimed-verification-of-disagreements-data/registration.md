# Registration: aimed against ordinary computation on disputed moves (issue #581, processor side only)

Written on 2026-12-25 before any outcome of an arm was examined. The only engine runs before this text used ids 0, 1 and 2 of `roots.tsv`, chosen as the first three rows: the reproduction checks listed below, one MultiPV search and one 768,000-visit search on id 0 to check output and the node limit, and timing runs whose moves were not printed. These three positions stay in the set.

Revised once after review and before the first run of any arm: the reading rule for a negative result and the note on two resolvers were added, and `analyse.py` was changed to compute both. The text approved for review had SHA-256 `2d274d15d6d110bacba796960ab68d5fcf78015395ef09c99bb23ca1eb318785`.

## Question and limit

Question: on positions where Vex and a neural search choose different moves, do visits of Vex aimed at the two moves resolve the choice better than the same visits spent on an ordinary deeper search of the root?

The lc0 program and its network are not on this computer. Only its saved outputs are. No new network evaluation exists in this study, so the network side stays at 400 evaluations in every arm and can verify nothing. This is not stage 0 or stage 1 of the issue. No result here passes a stage of the issue, and no result is an Elo statement or an equal-time statement.

| Arm of the issue | Status |
|---|---|
| Vex alone, 512,000 visits | run |
| Network alone, 800 and 1,600 evaluations | cannot be run. The saved 400 evaluation search is the comparator and is handicapped against the issue's budget |
| Static selection 1 to 3 | run, with Vex at 512,000 and the network at 400 |
| Existing hybrid at 800 evaluations and 512,000 visits | cannot be run. The saved hybrid (256,000 visits, 400 evaluations) is listed as a base-budget reference |
| Network, extra on disputes only | cannot be run |
| Ordinary extra search on disputes | run, the Vex half only |
| Other trigger | run |
| Random switch | computed as an expected value |
| Resolver 1, pairwise check | the Vex half only. The network's side is either left out or taken from its saved root values |
| Resolver 2, exchanged refutations | cannot be run: the saved data names no reply and the network cannot search one |
| Break-even exchange rate | cannot be computed |

A second pair (Vex with Classical against Vex with Empyrean I) was considered and rejected: the two are about 308 Elo apart in the recorded self-play, and they share the search, so disagreements would mostly be errors of the weaker side.

## Frozen inputs (SHA-256)

| Input | Hash |
|---|---|
| `roots.tsv`, 962 development positions, used several times before | `5c4320b8106fe0ad760882beece87ab67d41c474cea5b7306943a3a5dee3adad` |
| `net_0.jsonl` (network visits, values and priors per root move) | `87d80df35a2e845a3551bf272c6eb750c0901281f537c10c359a3aa458361ef7` |
| `net_1.jsonl` | `185de1e14595a5f3ec96768356f3dc9ccf676fc3c3c98baa8d8d8023020a5e99` |
| `ids.json` | `2311a88e2ee4f5d1b760e1411c22974db32b74707bb96a3a8e541299c6c88ab1` |
| `empyrean-1.nnue` | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Vex jar, unchanged develop `722c336a` | `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda` |
| Stockfish 19, Windows universal build | `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0` |
| Stockfish 11, Windows BMI2 build | `271b62dce0226789433a86cbad8a5a14a1dd06e846974d9501cfd82dd1da5b02` |
| `run.py` | `ee81926c5404b93330da351743add54dea4fe1f3d23e1ed325e4eb81dfa00b38` |
| `analyse.py` | `53379c8145b35d258e567d7c9ff9fa4935725e225ebee80e3bfd80146ee21cc7` |

## Searches and budgets

Every search: UCI, one thread, Hash 16, `ucinewgame` first, `go nodes`. The position is given as `position fen R` (plus `moves m` for a child search), so the halfmove clock comes from the FEN and only repetitions of positions on this line are seen, as in the saved data. Network evaluations and Vex visits are never converted into each other.

| Search | Where | Visits | Extra visits charged, average per position |
|---|---|---|---|
| base | all 962 | 256,000 | 0 (base) |
| alone | all | 512,000 (contains the base search) | 256,000 |
| ordinary | disputes | 768,000 at the root (contains the base search) | 512,000 per dispute, about 231,000 |
| aimed | disputes | 256,000 on the position after each of the two moves | 512,000 per dispute, about 231,000 |
| other trigger | all, then as many positions as there are disputes | MultiPV 2 at 256,000, then two child searches | about 487,000, more than the aimed arm, which favours this control |

A visit is one unit of the `go nodes` budget (ordinary and quiescence entries), as in the record. The node count on Vex's info lines is a smaller internal counter and is not used.

A dispute is a position where the base move of this run differs from the saved 400 evaluation move. The saved 256,000 moves of the record came from a 0.9.0 build and are used only as a reproduction count.

## Reproduction checks done before this text was final

On ids 0, 1 and 2: Vex at 256,000 visits played the saved move in all three. Stockfish 19 at depth 16 gave 77, 42, 79, 571 and 442 centipawns on the five distinct saved moves, against 77, 43, 84, 560 and 442 saved (the record kept the table between moves of one position, this run does not). Stockfish 19 and 11 report `mate 0` on a mated position and Vex reports no score there. All 962 saved network records name the same 400 evaluation move as `roots.tsv`.

## Scores

Everything is an expected score in [0, 1] for the player who moves at the root. Vex and grader centipawns: 1 / (1 + 10^(-cp / 400)), a mate is 3200 cp. A child search or a grade is one minus the value for the side to move after the move. Network values: (Q + 1) / 2 from its saved root search. No calibration is fitted. A terminal child takes the Stockfish 19 value.

## Arms and rules

`n` is the network's move, `b` the Vex base move, `dV` the value of `b` minus the value of `n` from the two child searches, `dN` the same difference from the saved network values. Every rule plays `n` unless it says otherwise.

| Arm | Rule | Fitted |
|---|---|---|
| AIMED, Vex only | on disputes play `b` if `dV > t` | t from {0, .01, .02, .03, .05, .075, .1, .15, .2, .3, never} |
| AIMED, Vex and network values | on disputes play `b` if `(dV + dN) / 2 > t`. Never when the network did not visit `b` | t from {always, -.1, -.05, -.03, -.02, -.01, 0, .01, .02, .03, .05, .1, never} |
| ordinary, best rule | the ordinary search's move `o` under one of: never, always, only when `o = b`, only when the network's move changed between 100 and 400 evaluations, both | one of the five |
| ordinary with network values | play `o` if `dN(o) > t` | second grid |
| static, network values only | play `b` if `dN(b) > t`, no extra computation | second grid |
| other trigger (two variants) | the two AIMED rules on the positions with the smallest gap between Vex's two best moves (MultiPV 2), candidate = `b`, or, where `b = n`, the best MultiPV move that is not `n` | as the matching AIMED rule |
| static 1, 2, 3 | 512,000 move when it equals the 256,000 move; when the network's move changed between 100 and 400; both | none |
| Vex alone, saved hybrid, base, unfitted ordinary members, AIMED with t = 0 | as named | none |

Fitting: the 962 positions are split by the parity of SHA-256 of the first four FEN fields. An option is chosen on one half to maximise the mean over the two primary graders of the gain over `n`, and read on the other half, then the other way round. Ties take the option that switches least. No grid point, rule or arm is added after results are seen.

## Graders and metric

Primary graders, both on the position after the move, from an empty table for every grading, one thread, Hash 64: Stockfish 19 at depth 16, and Stockfish 11 at 1,000,000 nodes. Stockfish 11 replaces Stockfish 12, which is not available. The saved Stockfish 12 grades are reported as a third reading only where every move of a comparison has one. The saved Stockfish 19 grades are compared with the new ones: if the mean absolute difference in value exceeds 0.01, the results are not read until the cause is known.

Metric: gain in expected score per position over `n`, averaged over all 962 positions (0 where the move is `n`). Intervals are paired percentile bootstraps over positions, 4,000 rounds, seed 581. Match positions come from one game each. The source game of the other positions is unknown, so each is its own unit. Fitted thresholds are held fixed in the bootstrap, so the intervals do not include the fitting variance.

## Primary comparisons and stops

1. **Mechanism, no fitted number.** AIMED with t = 0 against "ordinary, always": same positions, same extra visits, each follows its own verdict. Aimed computation is read as resolving better only if the paired interval is above zero under both primary graders. Reported beside it: on disputes where both graders differ by more than 0.02 with the same sign, how often each verdict names the better of the two moves, with an exact paired sign test. Positions where the ordinary search chooses a third move are counted and left out of that test.
2. **Decision, the stage 1 rule of the issue on the arms that exist.** At least one of the two AIMED arms gains at least 0.0015 over `n` under both primary graders and has a positive estimate against every other arm. Otherwise stop.
3. **Stop for no aim.** If an AIMED arm's estimate against its matched ordinary arm ("ordinary, best rule" for Vex only, "ordinary with network values" for the other) is zero or negative under either grader, that arm has failed. If both fail, the result is negative and is preserved as such.
4. **Room.** One primary grader chooses between Vex at 512,000 and the network, the other scores. A value below 0.0020 in either direction closes the question for this network budget. A value above it does not show room at equal budgets, because the network never received its extra 400 evaluations.

All arms are reported.

**Reading a negative result.** A stop is a stop whatever the wording. "Aiming is not better" is written only when the upper end of the paired interval of comparison 1 is below +0.0015 per position, the smallest effect the issue cares about, under both primary graders. Otherwise, when the interval is not above zero under both, the words are "not demonstrated, the sample cannot exclude a useful effect". For comparisons 1 and 2 the smallest effect that the sample could have detected with 80 percent power is reported: 2.80 times the standard error of the per-position difference, from the observed spread.

**Two resolvers.** Either may pass comparison 2, which doubles the chances of a pass on development data that have been used before. Comparison 2 is reported for each resolver on its own, and "every other arm" leaves out only the other AIMED arm. A pass is a reason for a held-out test and never a conclusion.

## What a result would mean

Positive: on these development positions, visits of Vex spent on the two disputed moves ranked them better than the same visits at the root, and, if comparison 2 also passes, improved on the 400 evaluation search. It would justify asking for lc0 and its network, to run stages 0 and 1 as written. It would not show that two-sided verification works, that anything survives a network at 800 evaluations, any gain at equal time, or any Elo.

Negative on comparison 1 or 3: on the processor side, aiming the visits bought no better choice than a plain deeper search. That removes one half of the mechanism. It does not test the network verifying Vex's move, nor exchanged refutations.

Negative on comparison 2 only: the aimed evidence may rank better than ordinary evidence and still be too weak to overrule the stronger search profitably.
