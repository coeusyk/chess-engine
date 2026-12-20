# Where should the next playing-strength effort go? (2026-12-17)

**Result: success. With a good network, Vex beats its own Classical evaluation by 446 Elo (95 percent interval 394 to 517) over 400 games, well above the +100 required in advance.** The network came from another engine, Leorik 3.0, and was loaded into the unchanged v0.8.1 jar. The existing NNUE evaluator and search can use a good network. What this match left open is whether Vex can make one. That was approved separately and answered afterwards in `2026-12-17-first-own-network.md`.

Nothing was trained, the default evaluator is still Classical, the imported network is not in the repository, and no production code or repository tool was changed. The rules under "The match" were frozen by hash at 18:51:03 UTC on 2026-12-17, before the first game, which began at 18:53:38 by the PGN. The frozen text is kept as `decision-record-frozen.md` in the match folder. This version adds the result and corrects statements outside that section that the match has overtaken.

## Result of the match

| | |
|---|---|
| Games | 400 of 400, 200 complete colour-reversed pairs |
| Network wins, draws, losses | 356, 31, 13 |
| Score | 92.9 percent (90.6 to 95.1) |
| Elo | **+446 (+394 to +517)** |
| Points per pair (2, 1.5, 1, 0.5, 0) | 160, 27, 10, 2, 1 pairs |
| As White, as Black | 93.8 and 92.0 percent |
| Endings | 369 mates, 19 repetitions, 9 by the fifty-move rule, 3 with insufficient material |
| Time losses, illegal moves, disconnects, crashes | none |

**The intended evaluators played.** All 200 repeated first searches of the network side gave the network's score, and 196 of 200 of the Classical side gave Classical's (5 and 4 matched the other evaluator). The network file had the same hash after the run, and no output mentions a strict-mode stop or a fallback.

**Classical searched slightly deeper, so the gain is in the evaluation.** The network side averaged 10.9 plies per move and Classical 11.1 (both a median of 11), at 0.117 and 0.119 seconds. These figures come from `match/move-stats.txt`. `result.json` gives 11.0 for both, because its script can give a move's figures to the wrong side after a move without a comment. The native bench gave medians of 418,000 nodes per second for the network and 460,000 for Classical, a ratio of 0.91. WSL had shown 0.94.

**Host.** A desktop application was open with the owner's approval. The check before launch passed at 13.2 percent mean CPU and 10,660 MiB free. During the match the host averaged 52 percent CPU, and free memory never fell below 7,147 MiB. The run took 16 minutes on native Windows.

Two cautions. At scores this far from 50 percent the size of an Elo gap is imprecise (resampling the pairs gives 392 to 512), and a gap between two versions of one engine is usually larger than the gain against other engines. Neither matters for the threshold. How much of the gap to chess22k it closes was not tested.

## What was measured

Leorik 3.0 (MIT) ships a (768 to 256) x 2 to 1 network with clipped ReLU, scale 400, QA 255 and QB 64, trained on 622 million positions of its own self-play. Vex evaluates with the same formula and the same feature layout. Only the square numbering and the byte order differ, so the file was re-encoded without touching a weight. Vex's output equals an independent calculation of Leorik's formula on 600 of 600 positions. The incremental updates were checked as well, because this network's weights are far larger than those of any earlier one: 30 searches to depth 11 in debug mode, with at least 4,500 sampled comparisons against a full rebuild, showed no difference.

The yardstick is the one used for the king-pressure question: 41,045 positions with Stockfish 19 depth-16 labels, mean squared error of the expected score, in millionths, scale fitted per evaluator, lower is better.

| Evaluator in Vex 0.8.1 | Static score | After a search of 10,000 nodes |
|---|---:|---:|
| Bare material count | 45,524 | not run |
| Best of the 17 distinct networks trained in this project | 46,876 | 28,093 |
| Classical | 32,279 | 18,495 |
| Leorik 3.0 network | **20,123** | **10,994** |

- The gain over Classical is 12,154 (11,709 to 12,592) static and 7,501 (7,201 to 7,802) after the search.
- More search does not close the distance. On every seventh position (5,864), Classical reached 18,013 with 10,000 nodes, 15,409 with 40,000 and 12,948 with 160,000. The network reached 10,873 with 10,000.
- For comparison, refitting every existing Classical term was worth 675 after a depth-8 search, and king pressure, piece quality, pawn structure, passers and threats together at most another 501.
- Speed, WSL, four rotating rounds of the 31-position bench at depth 13: the network runs at 94 percent of Classical's nodes per second (medians 427,000 and 456,000) and needs 1.03 times its time to the same depth. The 46.7 percent of #218 is out of date. #313 alone made the network path about 65 percent faster.
- The network's scores are about 2.4 times as large as Classical's, which would distort the centipawn pruning margins. Vex's file format has an output scale field, so it was set to 166 instead of 400. That is the only value changed, and the search and speed figures above use it. At 400 the same bench searched 2.43 million nodes in 0.67 times Classical's time, which shows how strongly the scale drives the pruning and says nothing about quality.

## What this says about the three directions

**NNUE.** The engine side is usable: loader, incremental updates, vector inference and strict mode all worked with this network. The training side is what failed. The best network made here is no better than counting material. Those networks saw at most 1 million positions, mostly unfiltered, against 250 million (Calvin 4.0.0) and 622 million (Leorik 3.0) for first networks of this shape, and they were selected by a correlation on which a material count already scores 0.555. Two reasons for deferring no longer hold, inference speed and the scale mismatch. Data was never the obstacle in itself, since the Lichess evaluations are CC0 and hold 418 million positions. The amount used, the filtering and the recipe were. The main reason still stood at the time of this match: the project had not shown that it can train a good network.

**Classical evaluation.** The error splits into three parts. Poor parameter values are the largest identified one (675), missing knowledge of the tested kinds is at most 501, and the rest of the distance to the network is out of reach for either. That rest is representation: one hand-written term per idea cannot express how pieces work together. This does not disprove the king-pressure hypothesis, which never reached a game. It suggests, without proving it, a limit on what its whole family can return.

**Search.** Vex lacks several things stronger engines have (internal iterative reduction, ProbCut, continuation and capture history). They are refinements and not a design fault. The same search produced 41 percent less error when only the evaluation was exchanged, pruning already repays its cost at about a ninth of the nodes, and most losses to chess22k are slow drifts with no single blunder.

| | NNUE | Classical | Search | No further work |
|---|---|---|---|---|
| Expected strength | About +250 to +300 for Leorik (rating lists, 2.5 to 3.0, less the 50 its author credits to search) and +417 in self-play for Calvin, also written in Java. Vex unknown | +5 to +20 per accepted change. One recent structural change was accepted (+16) | Similar per change. Recent results: +0.6, inconclusive, rejected | 0 |
| Evidence | Direct measurement in Vex, plus two engines. No Vex games | Offline gains that did not predict games | Ablations and matches, mostly null | Not applicable |
| Cost to a decisive answer | Under an hour of host time, no new code | Several hours per candidate, about 1 in 4 succeeds | The same | None |
| Main risk | The gain does not survive Vex's search, or Vex cannot train its own network | Many small campaigns that end null | The same | The gap of about 400 Elo to chess22k stays |
| Maintenance | One evaluator file and a training recipe, and later less hand-written evaluation | More interacting terms and weights | More interacting margins | None |
| Opportunity cost | One short match window | The host, for weeks | The host, for weeks | Low |

Doing nothing is a fair choice if strength is no longer a goal. The table was written before the match, which then removed the first half of the NNUE risk: the gain survives Vex's search.

## The match

This section is the text that was frozen before launch.

| Item | Value |
|---|---|
| Engines | NEW is the Leorik 3.0 network at output scale 166 (`EvalType=NNUE`, `StrictNnue=true`). OLD is `EvalType=Classical`. Both run the published v0.8.1 jar |
| Equal on both sides | one thread, Hash 16, PawnHashSize 1, no book, no tablebases, Java 21 with `-Xms256m -Xmx512m` and the vector module |
| Games | 400, as 200 colour-reversed pairs from `noob_3moves.epd` in random order, seed 20261217, not used before |
| Conditions | native Windows, 5+0.05, concurrency 6, Cute Chess 1.5.1 |
| Adjudication | none. Games end on the board or on the clock |
| Host | `tools/run_with_monitor.py`: mean CPU at most 15 percent and at least 8,192 MiB free over 30 seconds, no other engine running, pressure recorded during the match |

**Why adjudication is off.** The launcher normally ends games on printed scores: resignation at 400 centipawns and a draw within 10. The first proposal kept these in a form where both engines must agree. That is symmetric, but the two scales were only fitted to each other on average (fitted K 1.32 for the network and 1.30 for Classical on the labelled positions), and the draw rule would also cut games that one side still plays to win. Removing both costs a few minutes and leaves nothing to argue about. The launcher itself is unchanged. `no_adjudication_match.py` removes the two options from its argument list, and the recorded argument manifest shows the result.

**Checks before launch.** The launcher's own preflight started both exact command lines. The network side reported the pinned network by name and hash, and strict mode ends the process instead of falling back. Natively, the bench at depth 13 gave 4,360,731 nodes for Classical and 4,225,580 for the network, the same as on WSL, so each side runs the evaluator it names. The speeds of that bench are not used, because other programs started on the host while it ran. Native speed is measured again under the host preflight, into a separate file. After the match, `evaluator_check.py` repeats the first search of each game with both evaluators and compares the printed score with the PGN. On an earlier match its control side, production Classical, matched Classical in 30 of 30 searches and the network in 1 of 30. The other side of that match ran Classical with changed weights and matched 2 and 0 of 30, so the check also notices a changed evaluator.

**Known load.** A desktop application (a `javaw` process) was open on the host and the owner approved running beside it, before the first game. The launch script therefore no longer refuses a running `javaw` process. The processor and memory limits and the refusal of other engines did not change. Load from that application reaches both sides, but it can add time losses and lower the depth of both.

**Statistic.** The two games of an opening are one observation. The interval is the mean pair score plus or minus 1.96 standard errors with the sample variance, converted to Elo, from `tools/release-sprt-analyze.py`. `analyze.py` applies it together with the completion check of `tools/match_validation.py`, and reproduces the recorded result of an earlier 2,000-game match.

Rules, fixed before the first game:

- **Success:** the 95 percent interval lies entirely above +100 Elo. The evaluator and the search can use a good network, and the open question is whether Vex can train one. A separate bounded proposal for one own network follows. No training starts.
- **Below target:** the interval lies entirely below +100 Elo. Even a very good network then leaves too little room to justify training one.
- **Inconclusive:** anything else.
- **Void:** the evaluator check fails (each side has to match its own evaluator in at least 90 percent of its first-move searches and the other evaluator in at most 20 percent), the 400 games are not complete, or more than 4 games end by time loss, crash, disconnect or illegal move. Up to 4 such games count as played and are listed.

All 400 games are played whatever the score. The only stop is a two-hour limit for a hung host, and a run stopped by it is void. Below target and inconclusive both end the work: the evidence is kept, #405 and #353 stay deferred, and there is no second network, no other scale, no new threshold and no extension. A void run is reported and not repeated without a new approval.

An own network would have the same shape and use filtered public or self-play data. The yardstick above then gives a gate that needs no games. An own network that does not beat Classical's 32,279 static and 18,495 after the search is dropped before it plays. All 17 earlier networks would have failed it.

## Limits

- Offline error has approved a change that gained nothing in games (#469), so it can reject and cannot promise Elo. The difference here is about 27 times the largest one any earlier candidate showed after a search (279, from #469 itself), which was the reason to play the match and not a substitute for it.
- The positions come from Vex self-play, the labels from one engine. Positions in check were kept, unlike in the king-pressure check, and intervals resample 400 blocks of consecutive rows and not games. The Classical family figures were measured at depth 8 (20,806 nodes on average), so they compare in size and not exactly.
- The output scale of 166 was chosen here, from the fitted scales of the two evaluators. Other values were not tested.
- The first game of each engine process starts cold, which costs the network more than Classical. That touches about 6 of the 400 games and works against the network.
- The speed figures under "What was measured" are a WSL comparison of two modes of one jar. The native figures are in the result section.
- The match tested whether Vex can use a good network. It did not test whether Vex can make one.
- The borrowed network is a measuring instrument. It is not committed, shipped or used to label data. The MIT licence of the repository appears to allow reuse, but it does not mention network files, and using it in a release would make the evaluation Leorik's and not Vex's. That would be a separate decision.

## Reproduction

The measurement scripts are in `2026-12-17-playing-strength-direction-data/`, and `offline-scores.zip` there holds every offline score of Classical, Leorik's network and the best earlier own network: `convert.py` (re-encoding), `reference.py` (Leorik's formula on the original file), `score.py` (drives the engine) and `err.py` (error and intervals). The match files are in its `match/` folder. Labels: `2026-12-08-reference-label-audit-data/labels.tsv`.

| File | SHA-256 |
|---|---|
| `Leorik.Core/256HL-3B5083B8.nnue` at tag 3.0 (commit `1da4cacd125796d0d0fc9fa001596121565c7ad0`, 2024-02-05) of `lithander/Leorik`, MIT, Copyright (c) 2023 Thomas Jahn (394,816 bytes) | `160bae077dbe49836d94ec2509fdec4188837642acdd9815740940d3d28b10ef` |
| The re-encoded network with scale 166 | `094ee0d6d78bf436035d7ef0f620a76fcff1c7340a831c8e44314d4308b3ea13` |
| `convert.py` | `33089d4fea2772e3d2e6ea2e8e10c2fb605bf1877a8e398e65d3a07bf4662e95` |
| The published `engine-uci-0.8.1.jar`, used for the match | `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843` |
| The local 0.8.1 build used for most of the measurements | `13ffe837af4868e6af86bc69445b0538511c3e0efd065ff085a50c77fd5f2b70` |

The published jar gave the same static Classical error, 600 of 600 matches with the reference and the same node counts (4,360,731 for Classical and 4,225,580 for the network at depth 13).

Sources: [Leorik](https://github.com/lithander/Leorik) and its [releases](https://github.com/lithander/Leorik/releases), [Calvin](https://github.com/kelseyde/calvin-chess-engine) and its [4.0.0 release](https://github.com/kelseyde/calvin-chess-engine/releases/tag/4.0.0), [Lichess open database](https://database.lichess.org/). Earlier evidence: `2026-12-17-king-pressure-evidence.md`, `2026-12-02-nnue-ladder-failure-mechanism.md`, `2026-11-27-nnue-strength-assessment.md`, `2026-12-15-external-assessment-data/README.md`.
