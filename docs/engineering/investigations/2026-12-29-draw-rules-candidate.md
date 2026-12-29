# Draw rules in quiescence: one candidate from three corrections

2026-12-29. Refs #495. Branch `fix/draw-rules-in-quiescence`, which joins #617 and #618 on develop. It is a correctness correction by the [testing policy](../strength-testing-policy.md). **The registered screen was played on 2026-12-29 and passes, see [Result](#result-of-the-screen-2026-12-29).**

## What it corrects

| | Invariant | Violated on develop | Correction |
|---|---|---|---|
| 1 (#618) | A line that has made 100 half moves without a capture or pawn move is a draw, unless the last of them gave mate | Quiescence did not test the rule. A check evasion can be the hundredth half move, and the engine then announced a mate behind it: `8/8/8/3r2Q1/8/1K6/8/1k6 w - - 98 1`, `g5g1` with `score mate 2` instead of the winning `g5d5` | a node of quiescence at clock 100 is a draw when it has a legal move, and mate or stalemate when it has none |
| 2 (#617) | A side without a legal move that is not in check has drawn | The delta cut returned the static score before the stalemate test: `k7/P7/1K6/8/8/8/8/4RRRR b` scored -2747 | with 8 pieces or fewer the cut asks for a legal move first |
| 3 (#617) | A position in which no sequence of moves can mate is a draw | Two or more bishops on one square colour were not seen as dead: `4k3/8/8/8/8/4B3/8/2B1K3 w` scored as a win | `Board.isInsufficientMaterial` covers any number of bishops of either side on one square colour |

Details of the first are in [its own record](2026-12-29-quiescence-fifty-move.md), of the other two in `dev-entries/misc.md` (2026-12-28).

They are joined because they touch the same few lines of quiescence, answer the same question at a match, and are each too rare to be told apart by one.

## The independent check

Someone who did not write the change checked the candidate `0478f171` against develop `da1ae749` with programs of their own ([data](2026-12-29-draw-rules-candidate-data/check)). Nothing blocking was found.

- **Red and green.** With one correction taken out, exactly its own tests fail, in engine-core: 4 for the bishops, 2 for the stalemate, 4 for the fifty-move rule. With all in, engine-core 1,171 and engine-uci 212 tests pass, among them mirror symmetry and perft.
- **Dead material.** 3,000,000 random placements with up to 7 minor pieces against a separate mate test: no difference. Of 600,000 placements, develop missed 214,021 dead ones and called no live one dead.
- **Clock 100 in quiescence.** 300,000 random positions, 14,788 of them mates and 2,446 stalemates: none wrong.
- **Mates near the limit.** 150 positions with a mate within 3 at every clock from 92 to 99: no false claim and no missed mate. Develop makes 20 false claims with each evaluator.
- **Fuzz.** 60,000 searches at clocks 95 to 99, judged by a full-width search with python-chess: 691 mate claims, none false. Develop makes 12 false ones, and answers 12 true ones with a move that lets the mate go.

An independent review by Gemini Helium at high effort read the code and found nothing blocking either. Its three material findings were about the text and are corrected: a position with ten men was called a seven-man one, the reach of the table guard was described wrongly for deep iterations, and a fuzz result was attributed to a later build than the one it was run on.

## What stays wrong

- **A stalemate with 9 or more pieces** is still scored by the material in quiescence, as on develop. All of 1,800 random ones were. 3 of 10,717 games ended in such a stalemate, and it was 72 of 6.65 million quiescence nodes of the bench.
- **A stalemated side whose static score is above beta** gets that score. This was wrong in 1 of 600 stalemates with 7 or 8 pieces.
- **Dead material inside quiescence** is not tested, because that changes the tree of the bench.
- **A table score that depends on the clock** could be stored by an iteration of depth 16 or more whose extensions and quiet evasions reach 17 below one node. None of about 52 million stored scores had such a line.

## What changes in play

Counted over the 10,717 games of the three matches of the night before (1,270,857 positions), and searched at 20,000 nodes with the game history, develop against the candidate ([compare.txt](2026-12-29-draw-rules-candidate-data/check/compare.txt), [compare-uniform.txt](2026-12-29-draw-rules-candidate-data/check/compare-uniform.txt)). Develop against itself gave no difference.

| | Classical | Empyrean I |
|---|---|---|
| Another move, 4,000 random positions | 6 (0.15 percent) | 2 (0.05 percent) |
| Another move or score, the same positions | 7 | 6 |
| Another move in 1,260 positions of a stratified sample with a clock of 84 or more | 33 | 31 |
| Another move in the other 1,370 of that sample | 0 | 1 |

- 1,010 of the games (9.4 percent) reach a clock of 84, and 620 ended by the fifty-move rule. 26 had two or more bishops of one colour and nothing else.
- 116 of the 119 differences of the stratified sample come from the fifty-move rule, 3 from the stalemate and none from the bishops.
- **So the candidate is not kind 1 of the policy.** It plays other moves, if seldom. There is about one other move in 6 to 20 games.

## Cost

The main search visits the same nodes in all 31 bench positions at depth 13, 4,119,334 with Classical and 4,010,286 with Empyrean I. One quiescence node more is visited with Empyrean I (5,023,857), in position 25.

**Native time to depth, 2026-12-29:** production bench, 7 rounds with rotating order, exclusive host, the candidate `0478f171` against develop `da1ae749`.

| | Classical | Empyrean I |
|---|---|---|
| Median paired time ratio | 0.998 | 1.010 |
| Range of the seven rounds | 0.976 to 1.029 | 0.985 to 1.019 |
| develop against itself in the same session | 1.002 | 1.003 |

There is no cost to explain. The merge of develop `a13cfa2e` afterwards brought only the reporting changes of #624, whose own ratios are 1.004 and 1.007.

## Registration of the screen

This registration was written before any game. **The match is not approved by it and waits for the owner's word.**

| Item | Value |
|---|---|
| Question | Does the candidate lose a large amount of strength at equal time? |
| Kind | 2, bounded screen: a fixed number of games, no stopping rule, no `-sprt` group |
| NEW / OLD | `draw-rules.jar` / `develop.jar`, see [Identities](#identities). NEW is the first engine, so a positive Elo means that the change is stronger |
| Games | 1,000, that is 500 opening pairs. No extension, no second seed, no interim reading |
| Why 1,000 | It is the default of the policy. 2,000 are asked for when a change touches the root, time handling or anything else that scales with game length, or costs more than 5 percent. The candidate touches neither root nor time and has no such cost. The fifty-move rule does act late in a game: 9.4 percent of the games reach a clock of 84. This is read as a matter of rare positions and not as scaling with the length. The owner can ask for 2,000 instead |
| Pass rule | FAIL if the Elo estimate is below -1.645 times its standard error, both from the opening pairs as `pair_screen.py` of the [mate verification record](2026-12-25-mate-verification.md) computes them, otherwise PASS. From the earlier screens a standard error of about 8 is expected, so the threshold will be near -13 |
| PASS means | no large regression was detected. It is no proof of neutrality or of a gain, and it does not show the corrections at work. The tests and the independent check do that |
| FAIL means | evidence of harm at that threshold. The change is held until the owner decides |
| Evaluator | Classical on both sides (`EvalType=Classical`), the default of the released engine. The last three screens used Empyrean I, and in the random sample Classical changes more moves |
| Setting | 5+0.05, concurrency 6, one thread, Hash 16, native Windows, cutechess-cli 1.5.1 |
| Other options, equal on both sides | `PawnHashSize=1`, `MultiPV=1`, `Contempt=0`, `OwnBook=false`, `SyzygyOnline=false` |
| Adjudication | `-resign movecount=5 score=400 twosided=true` and `-draw movenumber=40 movecount=8 score=10`, as in the screens of #608 and #609 |
| Openings | `noob_3moves.epd`, random order, `-repeat`, seed 20261271, which no ref of the repository and no match folder had before this text |
| Before the start | the checks on GitHub of both commits have all completed and passed. `run_match.sh` asks `tools/ci_gate.py` and refuses otherwise |
| Host | exclusive reservation, no other match, the quiet host check, mean CPU at most 15 percent and at least 8,192 MiB free at the start, pressure and memory recorded during the match |
| Void | the validator does not report `COMPLETE_CAP`, a hash differs from the prepared record, more than 5 percent of the host samples are disturbed, or OLD loses more than 5 games on time |
| Held | a crash, stall or illegal move of either side, or more than 5 games that NEW loses on time, whatever OLD loses. It comes before the void rule, so that harm done by the change cannot pass as a void run |
| Stop | the watcher ends the match at the first crash, stall or illegal move, above 10 games lost on time, or 8 hours after the start |
| A void screen | has no result and none of its games is counted. It is repeated only with the owner's word |
| Prediction | an estimate that cannot be told from 0 |

**Chance of FAIL by the true difference,** from the normal approximation with a standard error of 8: 1.2 percent at +5 Elo, 5 at 0, 15 at -5, 35 at -10, 59 at -15 and 80 at -20.

### Identities

| Item | SHA-256 |
|---|---|
| NEW, `draw-rules.jar`: this branch at `f5d5e02c` (develop `a13cfa2e` with the three corrections) | `ff081e072e82458608d0ab3a54a7cc8ff8ae84ab98f3eac1c6821c9c2186f170` |
| OLD, `develop.jar`: develop `a13cfa2e` | `87c3978e5cc3512da96959c89ddac5cc0e2b93649f2485cb2d4ae87940e212a0` |
| `noob_3moves.epd` | `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` |
| `cutechess-cli.exe` 1.5.1 | `8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e` |
| `launch.ps1` | `bc76dac157ebe3794d1f1b7f86f201b3a8d2ce78bdd1188affc5ce597b23f6e6` |
| `run_match.sh` | `3e84ba5bc19763cb55b5d2da5a45c64189c07bace8ff50847ab15693e5654d48` |
| `watch_match.sh` | `360a33525a5890a8849f05c6d4a7a84e1fa9d1694469f0d2b2fb08a9b816d09e` |
| `judge_screen.sh` | `a16cd0e02532ab6b10637d3eb5ddc19398a4851d7f636160a734978a7184e8a9` |
| `arguments.json`, the prepared argument manifest | `da3bdcd5dfd0be9157aa0a8aa8f08c8f6baccae58630feb9eab3c65749411a2d` |
| `prepared.json`, the prepared record | `26b570a5655016c2fcb711ff24d2a03e4616858d462e23ba3f907b96961c6634` |

Both jars were built twice from clean source trees with the same bytes. The four scripts are in [`screen`](2026-12-29-draw-rules-candidate-data/screen). They are those of the screen of #608, except for the jars, the evaluator, the number of games, the seed and the question to GitHub before the start, which was tried with an unknown commit and refused.

### Start

The run folder `draw-rules-a13cfa2e` on the match host holds the jars, the book, the scripts and an export of develop's `tools`. `launch.ps1 -Prepare` was run there on 2026-12-29 and started no game. The printed arguments have NEW first, `-games 1000`, `-repeat`, `-srand 20261271`, `twosided=true`, equal option lists on both sides but for the jar, and no `-sprt`. `commits.txt` there names the head of this branch and develop. After the owner's approval, and only if develop still has the engine sources of `a13cfa2e`:

```bash
# QUIET_HOST, VEX_LOCK, VEX_PWSH, VEX_PYTHON_WIN, JAVA (the JDK folder) and CUTECHESS are set
bash run_match.sh screen          # asks GitHub, reserves the host, checks it, plays once
bash watch_match.sh "$PWD" screen # beside it: stops at a fault or at the limit, prints no score
bash judge_screen.sh              # after the end: complete, host, faults, time losses, then the pass rule
```

It takes about 40 minutes at the rate of the earlier screens.

## Result of the screen (2026-12-29)

The owner approved the match on 2026-12-29. It ran once, as registered, from 2:16 to 2:56 PM IST, after the checks on GitHub of both commits had passed. Develop was still at `a13cfa2e`.

**PASS: -6.6 Elo, standard error 8.8, against a threshold of -14.5.** No large regression was detected. The estimate is below zero and within one standard error of it. It is no proof of neutrality, and a loss of 5 to 10 Elo is not excluded.

| Item | Value |
|---|---|
| Games | 1,000 of 1,000, 500 complete pairs. NEW won 326, lost 345 and drew 329 |
| Estimate from the pairs | score 0.4905, -6.60 Elo, standard error 8.84, 95 percent interval -23.9 to +10.7. Threshold -14.55 |
| By colour | 0.500 with White, 0.481 with Black |
| Pairs that scored 0, 0.5, 1, 1.5 and 2 points | 54, 112, 192, 83, 59 |
| Validity | runner exit 0, `COMPLETE_CAP`, 0 of 74 host samples disturbed, least free host memory 6,662 MiB, no game lost on time by either side, no crash, stall or illegal move |
| Recount | a second count of the PGN, with code that shares nothing with the match tools, gives the same wins, losses, draws, pairs, estimate and standard error |
| Ended by the fifty-move rule | 40 games |

The screen says what it was registered to say and nothing about the corrections at work. The tests and the independent check do that. A true effect of this size is not expected from a change that plays another move in about 0.15 percent of the positions, but the match cannot tell.

`match.pgn` has SHA-256 `1126c566e8b630d8d3b5fb691567aa84c401ba79515b2bd96eaeb28a8c5bc446`, `match.log` `e00b6172d951a5b26e4123339bcdf998dcfe238ba64a3bff19e3fdfaee7c80bf` and `provenance.json` `cff74f46c64e8ed000f28e3f71a7375fc1310d8677f136b92870f115934f834f`. They are kept in the run folder on the match host and in the second drive backup. The printed verdict and the host judgement are in [`screen`](2026-12-29-draw-rules-candidate-data/screen).

By the owner's conditional approval of the same day the change is merged with #625.

## Not checked

- MultiPV and helper threads were not exercised with the corrections.
- 7 of 200 mates in two at clock 99 are announced by neither build at depth 8. This was not looked into.
