# Endgame proficiency assessment

Approved on 2026-12-15 with a ceiling of two hours of compute, beginning with a pilot of 20 positions. The work stops after the pilot for a report, and the remainder needs a separate go-ahead. The result is a diagnosis of where Vex loses half points in endings. It is no strength measurement and no CI gate.

## Question

Given an ending with a known theoretical outcome, does Vex choose a first move that keeps the outcome, and does it then convert the win or hold the draw without tablebases?

## What exists

| Need | Reused | Missing |
|---|---|---|
| A UCI client that keeps one engine process through a game | `Uci` and `parse_info` in `x1_probe.py`, already shared by `tools/external_replay.py` | a game loop |
| Opponent and reference for larger positions | Stockfish 19, pinned in `tools/external-engines.json` | |
| Outcome of a position and of every legal move | the Lichess tablebase request in `kpk_tablebase_check.py` (evidence of 2026-12-02) | a cache, rate handling and a classifier |
| Legal play, fifty-move rule, repetition | python-chess 1.11.2, installed for the pyenv interpreter | |
| Leakage check | `canonical_key` in `tools/position_identity.py` | a call on the new set |

The existing endgame tests do not answer the question. `EndgameHandlingTest` mates with KQK and KRK and has KBNK disabled. The endgame rows of `SearchRegressionTest` expect one named move, although several moves often win.

Vex has no local tablebase access. The `SyzygyPath` option is stored and never used, and the online prober behind `SyzygyOnline` is off by default.

## Positions

The set is built independently. The Chess.com training positions considered at first are not used: the site's terms restrict automated and AI-assisted dataset creation and use for chess engine development. Nothing from that collection is ingested, sent to a service or published.

Each position has one of three kinds of origin, recorded in its row:

- **constructed**: composed for this set to show a named idea, then checked with the tablebase.
- **classical**: an established textbook position or a study old enough to be in the public domain, with its author and year.
- **licensed**: material with a license that allows this use, named with its source. None is in the pilot.

A position is accepted for what it asks. It must pose a recognizable task, such as winning the opposition, building a bridge or reaching a fortress. Random placements of pieces are not used. The set is balanced between wins and draws and spread over pawn, minor-piece, rook and queen endings, elementary mates and material imbalances. Selection uses the tablebase and the number of moves that keep the outcome. It does not use any result of Vex.

Vex always plays the side to move.

## Outcomes

**Tablebase.** For positions with at most seven pieces the Lichess tablebase gives a category and DTZ for the position and for each legal move.

- The category of a position is stated for its side to move. The category listed for a move is that of the position after the move, so it is stated for the opponent and has to be inverted: a move listed as `loss` wins.
- The service counts the halfmove clock of the FEN. KRK with DTZ 19 is a win with the clock at 0, and at clock 80 a slower move in it is listed as `blessed-loss`. Every request therefore carries the true clock.
- Under the fifty-move rule a cursed win and a blessed loss are draws. They are counted as draws, and the category is stored so that they can be listed separately.
- `maybe-win`, `maybe-loss`, `syzygy-win`, `syzygy-loss` and `unknown` do not settle the outcome under the fifty-move rule. They are unresolved.
- The tablebase does not know the game's repetitions. These are tracked on the board.

**Goal and outcome are separate.** The goal intended by the source is stored as given. The verified outcome comes from the tablebase alone. A conflict is reported, and the position is scored against the verified outcome.

**Larger positions.** Stockfish 19 searches the position at two node counts. Both scores at +300 cp or more give the band "winning", both within 50 cp of zero give the band "level", and anything else gives none. These are heuristic reference bands. They are no theoretical outcomes, and no threshold turns a score into one. Such positions are reported in a table of their own and never enter the counts of verified positions until a game reaches seven pieces.

## Measures

**First move.** Correct if the outcome under the fifty-move rule is the same after the move. Every such move counts. The number of moves that keep the outcome is listed beside it, because a position where all moves draw tests nothing. The first move of the game is the measured one, at the limit used for play. A second search in a new process at 20,000,000 nodes separates a lack of depth from a lack of knowledge.

**Play.** Vex plays the position out. One request per pair of moves tells the outcome after Vex's move and the replies. The result is one of:

| Result | Meaning |
|---|---|
| completed win | Vex gave mate |
| completed draw | a draw on the board (stalemate, insufficient material, threefold repetition or the fifty-move rule) in a verified draw |
| preserved at the cap | the ply cap was reached and the tablebase still gives the outcome of the start |
| degraded | a move of Vex changed the outcome for the worse, or a verified win ended in a drawn repetition. The move, the old and the new category are recorded, and the game ends there |
| unresolved | a request or an engine failed, the category does not settle the outcome, the budget ran out, or the game ended without mate by Vex or reached the cap above seven pieces |

Conversion is completed wins over verified wins. Draw preservation is completed draws plus draws preserved at the cap over verified draws, with the two parts shown. Unresolved positions stay in the denominator and are listed.

**Opponent.**

- In a verified win Vex faces tablebase-optimal defence: the first move of the service's list, which is sorted best first and resists longest by DTZ.
- In a verified draw all drawing moves are equal to a tablebase, and the first of them need not set any problem. Stockfish 19 therefore chooses, restricted to the moves that keep the draw, and among these to moves that do not repeat a position where one exists. The opponent can never lose the draw, and it keeps the game going.
- Above seven pieces Stockfish 19 plays freely.

**Settings.** Vex is a frozen jar over UCI with one thread, Hash 64, `OwnBook=false`, `SyzygyOnline=false`, an empty `SyzygyPath`, `Contempt=0` and 2,000,000 nodes a move. The run fails if Vex does not list one of these options. Vex does not report tablebase hits, so the isolation rests on the options: the online prober is its only tablebase access and is created only when `SyzygyOnline` is true. Stockfish has one thread, Hash 64, no `SyzygyPath` and 200,000 nodes a move. The cap is 200 plies. Fixed node counts with one thread make the moves independent of the host load, so this is not a timed measurement.

The plan first named 200,000 nodes a move for Vex and 2,000,000 for the deeper first move, meant as about 0.4 seconds a move. That was a wrong estimate. The limit of `go nodes` in Vex includes quiescence nodes, while the reported count leaves them out, and 200,000 last about 0.06 seconds. At 2,000,000 a move takes about 0.45 seconds. The numbers were changed before the pilot, after a trial with three positions that are not in the set. These limits are frozen since the pilot and change only with approval.

## Tablebase requests

Requests are sequential, at least one second apart. Every response is cached on disk by the full FEN with its clock, so scoring can be repeated offline and a position is never requested twice. Lichess asks clients to wait a full minute after status 429, and the client does so. Other failures wait 2 and then 4 seconds. After three attempts the position is unresolved. A run has a limit on requests and a deadline. The requests carry a FEN and a generic client name only.

## Implementation

One script, `tools/endgame_assessment.py`, one position file and one unit test file. No engine change, no new dependency, no new CI job. The classification and the request handling use the standard library, so their tests run in the existing CI job within milliseconds. The tests of the game loop need python-chess and are skipped where it is missing, CI included. A change to the outcome logic therefore needs the complete suite run locally with python-chess. The 31-position bench in `BenchRunner` is not touched.

## Data handling

- Illegal and duplicate positions are rejected before anything runs.
- The keys of all positions are compared, colour-mirrored as well, with the EPD corpora used for Texel tuning. A match stops the run before any search.
- The positions are never used for Texel tuning, SPSA or NNUE training. The position file is the list to exclude when a new corpus is built.

## Execution

| Step | Work | Estimate for 20 positions |
|---|---|---|
| Labels | one request each, Stockfish for the larger positions | under 1 minute |
| First moves at 20,000,000 nodes | 20 searches | 2 minutes |
| Play | 20 games, mostly limited by one request per second | 10 to 30 minutes |

The pilot runs under the shared host lock, the host preflight and the pressure monitor, and not beside another measurement. It reports reference correctness, conversion, draw preservation, the number of requests and the measured time. The size of the remainder follows from the measured time, within the ceiling of two hours for everything. The remaining positions are collected after the pilot under the same rules.

## After the result

A group with clear failures becomes one issue with its positions as evidence. A position can be promoted to a small regression test together with the change that fixes it, scored by outcome. Twenty positions can show a failure. They cannot give a rate for an ending type, so the pilot reports counts.
