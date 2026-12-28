# Continuation history on develop with late quiet pruning: checks without games

Date: 2026-12-28. Candidate: commit `741f1e60` of `feat/continuation-history-22735a51` (PR #602). Baseline: develop `a417664c`, which contains late quiet pruning (#588).

**Status: ready to play but for one stop condition, which is met by its letter.** Parity, suites, context check and native timing pass, and no mate is lost on balance. Condition 3 of the [preregistration](2026-12-28-continuation-history-requalified-data/prereg.md) is met on two positions. Whether the match goes ahead is the owner's decision. No game was played.

The first gain match of this rule (frozen build of `feat/continuation-history`) stays void. None of its games or numbers is used here, and its files are unchanged.

## What was merged

The engine diff against develop is line for line the one of the earlier build `4da982fe`. Late quiet pruning and this rule meet in one place, the move loop of `alphaBeta`:

- **What the pruning reads.** It skips a quiet from the fifth move on, with a margin that depends on the index of the move. Continuation history decides which quiets come that late, so it now also decides which quiets are skipped and not only which are reduced.
- **What a skipped move leaves behind.** Nothing. It is skipped before its line key is written, and it is not in the list of tried quiets, so no history lowers a move that was not searched.
- **How much is skipped.** About the same: 4,378,893 against develop's 4,765,893 quiets with Classical and 4,044,977 against 4,044,989 with Empyrean I on the 31 bench positions.

Five pins of the shape of the tree moved and are recaptured. Three are best moves at depth 8 (P7, E1, E5), and both the old and the new move win in the tablebase in each. With `cont_hist` off the pinned counts are develop's, and with `late_quiet_static` off they are those of `4da982fe`.

## Results

All with one thread. The scripts and outputs are in the [data folder](2026-12-28-continuation-history-requalified-data/).

| Check | Classical | Empyrean I |
|---|---|---|
| Key off against develop, 71 positions, every info line | identical | identical |
| `late_quiet_static` off against `4da982fe`, 71 positions | identical | identical |
| Mating moves played, 1,550 known mates, 1,000,000 calls | 1,499 to 1,499 (5 gained, 5 lost) | 1,523 to 1,521 (2 gained, 4 lost, p 0.69) |
| Mates reported | 1,063 to 1,072 (25 gained, 16 lost, p 0.21) | 1,140 to 1,138 (17 gained, 19 lost, p 0.87) |
| False mate lines, illegal moves | 0, 0 | 0, 0 |
| Calls to depth 13, bench positions, geometric mean (95 percent) | 0.949 (0.808 to 1.122) | 0.862 (0.673 to 1.034) |
| Calls to depth 12, 40 middlegame positions | 1.022 (0.907 to 1.153) | 1.111 (0.959 to 1.279) |
| Native time to depth 13, median of 7 rounds | 0.957 (0.947 to 0.977), pass | 0.977 (0.954 to 1.005), pass |
| Develop against itself in the same rounds | 0.997 | 1.006 |

- **Context check:** a second record of the moves agreed with the history context at 102,319,951 nodes, 2,864 second passes and 36,479,942 history updates. No update fell inside a second pass, so that path is covered by reading the code only. A planted defect was reported.
- **Suites:** CI run 52230339800 on `741f1e60` passes.
- **Middlegame calls with Empyrean I:** the sum is 1.36 times develop's. Three positions carry most of it, 22 positions need more calls and 18 fewer. It is a cost seen at one depth, not a measure of strength.
- **Nodes per second** are 0.930 and 0.975 of develop's. The time is still lower, because fewer nodes are searched.

## The stop condition that is met

Condition 3 says that the build is not qualified when a mate in 3 or less that develop reports or plays at 1,000,000 calls is still missed by the same measure at 10,000,000. No reported mate meets it. Two played ones do:

| | `mates-801`, Classical | `src-29-L33`, Empyrean I |
|---|---|---|
| Moves that force mate in 3 (every legal move tried) | g4g3 only | f2a7 only |
| Develop at 1,000,000 and 10,000,000 | c6d4, no mate reported | f2f3, no mate reported |
| Candidate at the same | e5d4, no mate reported | b1a2, no mate reported |
| Stockfish 18 on develop's move | mate in 9 | mate in 8 |
| Stockfish 18 on the candidate's move | +7.99, no mate found | mate in 8 |
| Develop at 40,000,000 | g4g3, mate in 3 | f2f3, no mate reported |
| Candidate at 40,000,000 | g4g3, mate in 3 | f2a7, mate in 3 |

- **Neither build finds the mate in 3 at either budget.** Develop got the credit because its move, chosen on an ordinary score, leads to a longer mate.
- **`src-29-L33` is an error of the judge.** Both moves mate in 8 by the longer search. The judge's 3,000,000 nodes did not prove the candidate's.
- **`mates-801` is a real difference.** The candidate's move wins, and no mate was found for it. With `late_quiet_static` off the candidate plays develop's move, so the two rules together cause it.

The condition was written before the run and is not changed after it. By its letter the build is not qualified. The standing protocol asks for less in this case, that a missed short mate is searched again and explained before a match is proposed.

## Deviations

- The judge of moves played was Stockfish 18 and not 17.1 as in the earlier runs. Both builds were judged the same way, but the totals are not exactly comparable with the earlier ones.
- Stockfish 18 crashed on one composed position with more pieces than a game can have. That third of the screen ended without results and was run again, with Stockfish 16 as the judge of the two moves in question. No result of it had been seen.

## Proposed registration of the gain match

**Not authorized.**

| Item | Value |
|---|---|
| Question | Is continuation history stronger than develop at equal time with Empyrean I? |
| New | jar of `741f1e60`, first `-engine`, SHA-256 `f69787201848fddc4597f3c05a72017d3b1a1bf95c9f9e66ccfdc66dcd3bd328` |
| Old | jar of develop `a417664c`, SHA-256 `f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1` |
| Evaluator, both sides | Empyrean I, `StrictNnue=true`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, with the vector module |
| Test | SPRT, elo0 = 0, elo1 = 10, alpha = beta = 0.05, bounds of the log likelihood ratio -2.944 and +2.944 |
| Maximum | 8,000 games |
| Conditions | native Windows, 5+0.05, one thread, Hash 16, six games at once, paired openings |
| Adjudication | resignation at 400 cp for 5 moves, agreed by both engines. Draw from move 40 at 10 cp for 8 moves |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, seed 20261246, which was in no branch, tag or match folder |
| Prepared files | `arguments.json` `34f372f73a317466`, `launch.ps1` `7928180cc1c81cab` (first 16 digits of SHA-256, copies in the data folder). The arguments equal those prepared for `4da982fe` but for the folder, the jars and the seed |
| Host | exclusive reservation, start check and 8,192 MiB free. More than 5 percent disturbed samples make the match void |
| Stops | a crash, a stall or an illegal move, more than 10 losses on time, or 8 hours |
| H1 accepted | a gain is shown, and not a gain of 10. A Classical check at [-10, 0] with its own seed and approval comes next |
| H0 accepted, or the maximum without a boundary | no demonstrated gain, no merge |

If develop takes another change of the engine before the start, the branch takes it and the checks are repeated.
