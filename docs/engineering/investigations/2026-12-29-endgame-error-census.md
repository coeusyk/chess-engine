# Endgame errors in the committed games, and their causes

2026-12-29. Every committed game was replayed against exact Syzygy tables of up to 5 men, and the errors were searched again with current develop (`7b347c2b`). The question was which endgame weaknesses come from the evaluation, which from the search and which from missing exact knowledge, and what local Syzygy tables would change. No game was played for this and nothing was trained.

## Result

- **Errors with 5 men or fewer change few results here.** Play after the first checkable position of that size changed the result in 282 of 42,081 completed games (0.67 percent), or 324 (0.77 percent) with the larger set of tables described below. With 4 men or fewer it was 42 (0.10 percent). Of the games whose exact value at that point is known, 4.5 percent were changed.
- **When they do go wrong, it is mostly rook and pawn against rook.** 818 of the 1,208 errors are in KRPvKR.
- **More nodes fix some of the errors and not most.** Of the errors Classical made, develop no longer makes 35 percent with 200,000 nodes. Another 23 percent disappear with 2 million, and 42 percent stay. How much of that rest is the evaluation could not be measured.
- **Empyrean I makes far fewer of them** in the one campaign that has both: 2 errors in 4,801 checked KRPvKR moves against 28 in 1,175 for Classical. The two sets of games are not paired.
- **Local tables with up to 5 men would remove every error measured here** when they are probed at the root with the distance table and the halfmove clock. That follows from the method, because the same tables define the errors. 4 men are not enough: they reach 15 percent of the errors.
- **Resignation rules hide and distort endings.** 126 drawn endings with 5 men or fewer were awarded as wins, 77 of them rook and bishop against rook.

So exact tables are justified by correct play and correct scores in small endings, by the analysis of finished games, and by users who expect `SyzygyPath` to work. These games give no reason to expect a gain in match strength that a test could see.

## The games

The repository tracks 182 PGN files with 42,802 records. 295 fixtures and 384 exact duplicates were left out, which leaves 42,123 games, 42,081 of them completed. Most are Vex against Vex at 5+0.05 with resignation and draw rules.

| Men on the board | Games that get there | Share |
|---|---:|---:|
| 7 or fewer | 12,739 | 30.2 % |
| 6 or fewer | 10,025 | 23.8 % |
| 5 or fewer | 7,155 | 17.0 % |
| 4 or fewer | 4,789 | 11.4 % |
| 3 or fewer | 2,491 | 5.9 % |

57.9 percent of the completed games ended by resignation, 71.8 percent of those with 8 or more men still on the board. What happens after such a verdict cannot be seen.

## The errors

An error is a move that makes the exact outcome worse under the fifty-move rule, with the real halfmove clock and the repetitions of the game. Of the 215,009 moves made from positions with 5 men or fewer, 153,945 were checked: all with 3 or 4 men and 56 percent of those with 5, because only 26 tables of 5 men were ready at that point.

| Men before the move | Checked moves | Errors |
|---|---:|---:|
| 3 | 11,528 | 22 (0.19 %) |
| 4 | 63,421 | 160 (0.25 %) |
| 5 | 78,996 | 1,026 (1.30 %) |
| Together | 153,945 | 1,208 (0.78 %), in 446 games |

541 of them turned a win into a draw and 667 a draw into a loss.

| Material | Checked moves | Errors | Won positions spoiled | Drawn positions lost |
|---|---:|---:|---:|---:|
| KRPvKR | 50,395 | 818 (1.62 %) | 363 of 6,689 | 455 of 37,456 |
| KQPvKQ | 8,319 | 170 (2.04 %) | 79 of 1,453 | 91 of 5,503 |
| KRvKN | 9,471 | 86 (0.91 %) | 39 of 258 | 47 of 8,998 |
| KRvKB | 4,536 | 54 (1.19 %) | 25 of 77 | 29 of 4,419 |
| KPvK | 9,909 | 22 (0.22 %) | 13 of 1,192 | 9 of 7,364 |

**With 58 tables of 5 men** the check reaches 199,293 moves, 93 percent of all, and finds 1,417 errors in 522 games. The 209 new ones are not in the analysis of causes.

In the first set, 438 errors changed the recorded result alone and 305 together with later ones. 457 were given back by the opponent. All 22 KPvK errors come from builds without the king and pawn table that develop has now.

## Causes

Each position was searched by develop from an empty table with 200,000 nodes, which gives about the depth the games had, and again with 2 million. A search succeeds when its move keeps the outcome.

| Errors made by | Do not recur at 200,000 | Fixed at 2 million | Fail at 2 million |
|---|---:|---:|---:|
| Classical, 1,182 | 414 (35 %) | 273 (23 %) | 495 (42 %) |
| Empyrean I, 22 | 7 | 4 | 11 |

These are tendencies and not counts of defects. The choice at one position can change with any budget: 17 of 150 sampled successes at 200,000 nodes failed at 2 million. Counted with those losses, and asking for progress in won positions too, ten times the nodes raises the share of successes from 31 to about 50 percent. Of the 495 a sample of 133 was searched with 6 million nodes, and 31 succeeded.

In the drawn positions that were lost, Classical often cannot tell the losing move from a holding one. Searched alone at 200,000 nodes, the two score within 12 centipawns of each other in 48 percent of the 667 cases and within 50 in 79 percent. The median difference is 0.

**A label that did not hold.** The first version of this analysis called 83 of the sampled failures limited by the evaluation, because the static score of random won positions of the same material does not rise as the win gets closer (rank correlation below 0.1). The independent check rejected that. The test looks at a kind of ending and not at the failing position, 45 of the 83 are drawn positions to which it does not apply, and it does not predict which evaluator succeeds: Empyrean I has the lower correlation in KRPvKR and holds the outcome in 765 of 813 of these positions where Classical holds 257. Better evidence that the evaluation has a part is that Empyrean I keeps the outcome in 73 of the 83 with 200,000 nodes. The positions were chosen because Classical failed, so that is no comparison of the two.

The 200 committed four-man positions were played out against a table defence:

| Evaluator | Won positions that failed before | Converted at 200,000 | At 2 million | Only at 6 million | Still not |
|---|---:|---:|---:|---:|---|
| Classical | 22 | 7 | 8 | 4 | 3 |
| Empyrean I | 31 | 5 | 6 | 3 | 17, of which 12 were not played at 6 million |

Most are queen against rook. The next capture is 25 to 53 plies away there, and the search reaches 9 to 17.

**Bishop and knight against king.** Develop converts none of 25 positions at 200,000 nodes against a table defence, and none of the 8 that were tried again at 2 million. The mate can only be forced in a corner of the bishop's colour, `MopUp` drives the king to any edge, and in the 25 games of the first run the king ended within two squares of a wrong corner. So a term for the right corner was tried on a scratch build: 20 centipawns for each step of the king towards it, in place of the edge bonus. **It mates in 2 of 25, against 0 of 25.** That simple term is not the fix. A better one was not looked for. With tables of 4 men the proof of concept of #524 mates in all 25. The patch and the games are in the data folder.

## What local tables would change

These figures assume a correct probe of the root by distance, with the halfmove clock.

| Tables up to | Errors of the census that go away | Also covered |
|---|---|---|
| 3 men | 22 (1.8 %), all of them gone in develop already | |
| 4 men | 182 (15.1 %) | all failures of the 200 four-man positions, bishop and knight, two bishops |
| 5 men | all 1,208, by construction | the drawn endings lost to resignation, if the reported score is the table's (the proof of concept reports the score of the search) |
| 6 men | the same, and errors with 6 men that cannot be measured here | |

Probing inside the search added little in one test, while the root has one man more than the tables. With 4-man tables probed below the 1,022 roots with 5 men, Classical holds the outcome in 349 instead of 340 and Empyrean I in 898 instead of 884, with fixes and new errors nearly balanced (102 and 93 for Classical). It used one budget and one flat score for every table win. What probing inside the search does at the change from 6 or 7 men into complete 5-man tables was not measured.

Outside any table of practical size are the games that end before 7 men, which are most of them, and every error with 7 or more men. Nothing here measures those.

## The resignation rule and rook and minor against rook

77 of the 78 KRBvKR endings that were resigned were drawn. The Classical score sits near 4.07 there, just above the limit of 400 centipawns, on which one side alone decides. In 67 of the 126 both sides had shown more than 4 pawns for five moves, so asking both to agree would have stopped only about half of them. Together with 15 KRNvKR endings that is 92 of the 126 wrong verdicts. For a match between two Vex builds the error can fall on either side. It concerns 0.3 percent of the games. The screen of #609 already asked both sides to agree.

## Limits

- The positions were chosen because a build, mostly Classical, failed on them. The table of causes does not compare the evaluators.
- Develop is not the build that played. Search changes, the king and pawn table, an empty hash table and a missing game history can all make an error disappear.
- The files `classes.txt`, `classify_a.txt` and `fourman_classification.tsv` still carry the evaluation label. They also count a kept win without progress as a failure, which gives 369, 268 and 545 in place of the first line of the table. `check/keepsplit.txt` has the split used here.
- Nothing with 6 men or more was measured.
- Distance to the next capture or pawn move is not distance to mate.
- `h512_s8_a` was not examined.
- One agent produced this and a second one of the same model family checked it. The second wrote its own replay and found the same 1,208 errors, and 20 of them agree with Fathom. It read the outputs of the margin, probe and four-man runs without repeating them. An external review is outstanding.

## Records

[Data folder](2026-12-29-endgame-error-census-data/README.md): all errors with position, move, clock and outcome, the scripts and the raw search results.
