# Informational 200-game match: Empyrean I against Classical at 20+0.2

Frozen before the first game. Authorized by the owner on 2026-12-19 as one informational internal match, allowed to run while the tactical and peak-memory gates of the Empyrean I qualification remain failed. It is a research measurement, not a waiver of production qualification. Its result applies to the jar named below only, and does not transfer to any later change of the candidate.

| Item | Value |
|---|---|
| Candidate | V8, commit `e5db07c7` on the local branch `fix/empyrean-output-layer-v8` (parent chain `e178d26f`, `0a1abb9d`), built with the Empyrean I network bundled: `assets/vex-v8-e5db07c7-bundled.jar`, SHA-256 `aa49aa650b5d753ad3b372685d6fc31da8f99ffc885f5dec90ed0eab6eda0c71`. Chosen by revision 5's rule fixed before M3: V8 if its correctness checks hold (they do) and its native network time to depth is within 1.05 of candidate C's (`0a1abb9d`). Measured at 2:04 AM IST: median paired ratio 0.984 over seven pairs. V8 fails step 4's peak-memory rule (+53.3 MiB against 30.52); this match does not waive that |
| NEW | `EvalType=NNUE`, `StrictNnue=true`, network `vex-own-1` (Empyrean I), SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| OLD | `EvalType=Classical` |
| Engine | the candidate jar above on both sides |
| Equal on both sides | one thread, Hash 64, PawnHashSize 1, MultiPV 1, Contempt 0, no book, no tablebases, Java 21 with `-Xms256m -Xmx512m` and the vector module |
| Games | 200, as 100 colour-reversed pairs from `noob_3moves.epd` in random order, seed 20261222 |
| Conditions | native Windows, 20+0.2, concurrency 6, Cute Chess 1.5.1 |
| Adjudication | none. Games end on the board or on the clock |
| Host | mean CPU at most 15 percent and at least 8,192 MiB free over 30 seconds, no other engine and no other Java application running, the pressure monitor recording during the match |

This is the registered internal match of step 5 of `docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`, with one disclosed difference. The registration loads the network bundled in the jar; here the NEW side loads it with `EvalFile` from `assets/empyrean-1.nnue`, a file with the same SHA-256. The match preflight (`nnue_preflight.py`) refuses `EvalType=NNUE` without an absolute `EvalFile`, because it pins the SHA-256 of the file the engine reads. The weights are byte-identical, so the measured strength is the same; the bundled load path itself is covered by the packaging checks of step 3 and by the bundled bench check of revision 5 (the jar reports the network's SHA-256 with the source "bundled" and searches the same node count).

The two games of an opening are one observation. The interval is the mean pair score plus or minus 1.96 standard errors with the sample variance, converted to Elo (`analyze.py RUN 200 0`).

- **Above 0:** the 95 percent interval lies entirely above 0 Elo.
- **Below 0:** the interval lies entirely below 0 Elo.
- **Inconclusive:** anything else.
- **Void:** the evaluator check fails (each side has to match its own evaluator in at least 90 percent of its first-move searches and the other evaluator in at most 20 percent), the 200 games are not complete, or more than 2 games (1 percent) end by time loss, crash, disconnect or illegal move. Up to 2 such games count as played and are listed.

All 200 games are played whatever the score. The only stops are for a hung host or the session deadline: 3 hours after the first game, or 4:45 AM IST on 2026-12-20, whichever comes first. A run stopped by either is void. There is no extension, no repeat and no further match without a new approval. The external matches against chess22k and Carballo are not part of this authorization.

The self-play result measures Empyrean I against Vex's own Classical evaluator on one jar. It is not a rating against other engines.
