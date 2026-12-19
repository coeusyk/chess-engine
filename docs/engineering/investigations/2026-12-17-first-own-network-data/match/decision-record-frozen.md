# One 400-game match: Vex's own network against Classical

Frozen before the first game. The owner approved this match on 2026-12-17, on the condition that both offline gates pass. They passed: the error on the 41,045 labelled positions is 19,050 against 32,279 without a search (difference -13,229, 95 percent interval -13,884 to -12,554) and 10,501 against 18,495 after 10,000 nodes (-7,994, -8,449 to -7,513).

| Item | Value |
|---|---|
| NEW | `EvalType=NNUE`, `StrictNnue=true`, network `vex-own-1`, output scale 444, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| OLD | `EvalType=Classical` |
| Engine | the published v0.8.1 jar on both sides, SHA-256 `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843` |
| Equal on both sides | one thread, Hash 16, PawnHashSize 1, no book, no tablebases, Java 21 with `-Xms256m -Xmx512m` and the vector module |
| Games | 400, as 200 colour-reversed pairs from `noob_3moves.epd` in random order, seed 20261218, not used before |
| Conditions | native Windows, 5+0.05, concurrency 6, Cute Chess 1.5.1 |
| Adjudication | none. Games end on the board or on the clock |
| Host | mean CPU at most 15 percent and at least 8,192 MiB free over 30 seconds, no other engine and no other Java application running, pressure recorded during the match |

The setup is that of the feasibility match of 2026-12-17 except for the network, the seed and the success threshold, and the desktop application allowed then is refused again. That exception was given for the earlier match only.

The two games of an opening are one observation. The interval is the mean pair score plus or minus 1.96 standard errors with the sample variance, converted to Elo (`analyze.py RUN 400 0`).

- **Success:** the 95 percent interval lies entirely above 0 Elo.
- **Failure:** the interval lies entirely below 0 Elo.
- **Inconclusive:** anything else.
- **Void:** the evaluator check fails (each side has to match its own evaluator in at least 90 percent of its first-move searches and the other evaluator in at most 20 percent), the 400 games are not complete, or more than 4 games end by time loss, crash, disconnect or illegal move. Up to 4 such games count as played and are listed.

All 400 games are played whatever the score. The only stop is a two-hour limit for a hung host, and a run stopped by it is void. There is no extension, no repeat and no further match without a new approval.
