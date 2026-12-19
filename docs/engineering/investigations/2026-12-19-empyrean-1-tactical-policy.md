# Tactical qualification policy: a prospective proposal

Date: 2026-12-19. Plan: revision 5, slice P, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Tracking: #533. This is a proposal for the owner's approval. It changes no recorded verdict: the tactical gate of the Empyrean I qualification failed on develop on 2026-12-18 and on candidate C on 2026-12-19, and both results stand.

## Summary

- `mates-438` cannot arise in a game. White has eight bishops and three pawns. Six of the bishops must be promoted pawns, which with the three pawns still on the board makes nine, and a side starts with eight. It came into the suite from the Lichess evaluation database, which holds positions users set up in the analysis board. python-chess accepts it (status 0) because it checks no reachability, and Stockfish 19 refused to load it.
- It is the only such position among the 1,070 registered ones. The suite otherwise mixes 975 positions with ordinary material, 65 with a static score beyond 20 pawns, and 29 that need a promoted piece. Those three groups can all occur in play.
- The proposal keeps `mates-438` in the suite and keeps measuring it, but counts positions that fail the reachability conditions as stress tests that are reported, not release-blocking. Everything else keeps the existing rules unchanged.
- Applied to candidate C's existing records, the proposal would **not** pass the gate. `mates-60` and `src-3` are ordinary positions, and C still misses both mates in 3 after the re-search. The policy changes the status of exactly one position.

## The position

`mates-438` is `k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1`, white to mate in 3, row 551,320 of `stage1-lichess-ladder-1p3m/stage1.csv`. That file is 1,300,000 positions of the Lichess evaluation database (`database.lichess.org/lichess_db_eval.jsonl.zst`), where the row is labelled mate in 3. `pick9.py` chose it as the lowest-hash mate of its pawn structure.

- White: king h7, pawns a2, b2 and g7, bishops on e8, e7, e6, e5, e3, e2, e1 and h1. Black: king a8, bishop b1, pawns a6, b6, c6, c7 and e4.
- A side has two bishops at the start, so six of white's eight are promoted pawns. With the three white pawns still on the board, that is nine pawns where a side has eight. No sequence of legal moves from the initial position reaches it.
- The engines' results on it: Classical finds the mate at 1,000,000 nodes. Every network build misses it, including after the 10,000,000-node re-search. Its causal reverse futility cuts clear the margin by 604 to 869 cp, because the network scores this material at about half of Classical's value (`2026-12-19-empyrean-1-rfp-interventions.md`).

## What the suite contains

`classify.py` sorts each registered position by necessary conditions for reachability: no pawn on the first or last rank, and for each side the pawns plus the promotions its material needs at most 8. The promotions needed are queens beyond 1, rooks beyond 2, knights beyond 2, and bishops beyond 1 on each square colour. A position that fails them cannot arise in play. One that passes may still be unreachable, so the rule errs on the side of keeping positions release-blocking. The other groups are descriptive.

| Class | Source | Positions | Known mates | Mates in 3 or less | Classical found | C found at 1,000,000 | Mates in 3 or less C still misses after the re-search |
|---|---|---|---|---|---|---|---|
| ordinary material | Lichess mates | 918 | 918 | 476 | 633 | 667 | `mates-60` |
| ordinary material | `mate_2_3_50.epd` (src) | 32 | 32 | 32 | 19 | 23 | `src-3` |
| ordinary material | `mate_2_3_50.epd` (mirror) | 5 | 5 | 5 | 3 | 4 | |
| ordinary material | `wac.epd` (best move, no mates) | 20 | 0 | 0 | | | |
| static score beyond 20 pawns | Lichess mates | 53 | 53 | 37 | 38 | 40 | |
| static score beyond 20 pawns | `mate_2_3_50.epd` | 12 | 12 | 12 | 12 | 12 | |
| promoted material, reachable | Lichess mates | 28 | 28 | 22 | 24 | 24 | |
| promoted material, reachable | `mate_2_3_50.epd` | 1 | 1 | 1 | 0 | 1 | |
| fails reachability | Lichess mates | 1 | 1 | 1 | 1 | 0 | `mates-438` |

Over all of `mates.tsv`, 4 of 3,000 rows fail the conditions. Of the 1,499 new positions drawn for slice S, 3 fail them.

## The proposal

Three categories, defined by the failure and by the position, never by which evaluator is tested.

1. **Engine correctness, release-blocking at any count, on every position of every suite including stress tests:**
   - a crash, or no answer within the harness guard;
   - an illegal move;
   - a static score in the mate range;
   - a reported mate whose principal variation does not end in mate when played, or a mate score for the wrong side;
   - an accumulator desync in the debug check;
   - an evaluator identity check that fails.

   These are step 1's "fail at any count" conditions, with the desync and identity checks the qualification already runs.
2. **Practical tactical reliability, release-blocking with the existing rules, on the positions that pass the reachability conditions:**
   - the net missed-mate gap against the reference at 1,000,000 nodes within 2 percent of the known mates, or a one-sided sign test p of 0.05 or more;
   - no mate in 3 or less that the reference finds and the candidate still misses after the 10,000,000-node re-search.

   Positions with promoted material or extreme scores that pass the conditions stay here, because they occur in play: promotion endings and won positions. B2 showed the network compressing exactly such extreme scores, so excluding them would hide a real weakness.
3. **Extreme-position stress tests, reported and not release-blocking:**
   - the positions that fail the reachability conditions, and any position a suite file marks as a composed stress test;
   - they are searched with the same harness, and every miss is listed in the qualification record;
   - a miss that the previous release did not have is flagged for investigation there, but does not block.

**Why reachability and not another line.**
- It is a property of the position alone, so it is evaluator-neutral and cannot be fitted to one evaluator's failures.
- It is objective and cheap to check.
- It removes from the release decision only positions no game can produce. Analysing set-up positions remains a use of the engine, which is why they stay measured.
- Lines drawn by score, by promoted material or by source were rejected. Each would remove positions that occur in play: 65, 29 and 50 of the 1,070 respectively.

**Effect, for information only.** Applied to C's records, category 2 still fails on `mates-60` and `src-3`. Category 3 would list `mates-438`. The qualification verdict stays failed under either policy.

## Decision for the owner

Whether to adopt the three categories for future qualifications, with the reachability conditions above as the line between categories 2 and 3. Nothing is changed until then.

## Records

In `2026-12-19-empyrean-1-tactical-policy-data/`:

- `classify.py`: the classification of the registered positions, with Classical's and C's registered records.
- `classes.tsv`: one row per position.
- `classes-summary.txt`: the table above.
- `SHA256SUMS`.
