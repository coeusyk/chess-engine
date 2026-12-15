# Endgame proficiency assessment: proposal

Proposed, nothing has run. The dataset is not in yet, and the full assessment needs the dataset and an approved compute budget. The result would be a diagnosis of where Vex loses half points in endings. It is no strength measurement and no CI gate.

## Question

Given an ending with a known theoretical outcome, does Vex choose a first move that keeps the outcome, and does it then convert the win or hold the draw without tablebases?

## What exists

| Need | Reused as it is | Missing |
|---|---|---|
| Search from a FEN over UCI with a fixed node count | `tools/uci_driver.py`, or the client in `tools/external_replay.py` | a loop over a FEN set |
| Pinned opponent and fallback reference | Stockfish 19 in `tools/external-engines.json` | |
| WDL and DTZ for every legal move | the Lichess tablebase request in `kpk_tablebase_check.py` (evidence of 2026-12-02) | a cache and a classifier |
| Legal play, fifty-move rule, repetition | python-chess 1.11.2, installed for the pyenv interpreter | |
| Leakage check | `canonical_key` in `tools/position_identity.py` and the key comparison in `tools/corpus_audit.py` | a call on the new set |

The existing endgame tests do not answer the question. `EndgameHandlingTest` mates with KQK and KRK and has KBNK disabled. The endgame rows of `SearchRegressionTest` expect one named move, although several moves often win.

Two findings affect the setup. Vex stores `SyzygyPath` and never uses it, so `docs/ccrl-submission.md` describes an option that does nothing. Its only tablebase access is the online prober behind `SyzygyOnline`, which is off by default. Local Syzygy files on this machine cover four pieces at most.

## Design

**Engine under test.** A frozen jar over UCI with one thread, Hash 64, `OwnBook=false`, `SyzygyOnline=false` and `Contempt=0`. The options are read back and logged. The run stops if a search reports a tablebase score, since none can occur natively.

**Reference.** For positions with at most seven pieces, the Lichess tablebase gives a category and DTZ for the position and for every legal move in one request. Responses are cached to a file with its hash, so scoring is repeatable offline. The cache is independent of Vex's own prober code, though the service is the same. For larger positions two Stockfish 19 searches at different node counts give a provisional label: win from +300 cp, draw within 50 cp, anything else or any disagreement unresolved. A provisional label is never called verified.

**Goal and outcome are separate columns.** The source's win or draw goal is stored as given. The verified outcome comes from the tablebase alone. A conflict between them is reported and the position is scored against the verified outcome. Cursed wins and blessed losses are kept as their own categories. They count as draws under the fifty-move rule, and they are listed so that a source goal of "win" is not silently marked wrong.

**Measures**

1. **First move.** Correct if it keeps the verified category. Any such move counts, including several per position. A winning move that loses DTZ is still correct and its DTZ loss is noted.
2. **Conversion.** Verified wins are played out by Vex against Stockfish 19 at a fixed node count. Success is mate. Draws by rule and losses are failures.
3. **Draw preservation.** Verified draws are played out the same way. Success is a draw by rule or a game that reaches the ply cap with the tablebase still showing a draw.
4. **Unresolved.** No verified outcome, a reference failure or the ply cap without a decided result. Unresolved positions stay in the denominator and are listed.

Every failed game with at most seven pieces on the board is checked afterwards for the first move that changed the category. Results are reported by ending type and by outcome, with counts next to every percentage. Groups below ten positions get counts only.

**Budget per move.** 200,000 nodes for Vex, about 0.4 seconds, near a middle-game move at 10+0.1. First moves are also searched at 2,000,000 nodes, which separates a lack of depth from a lack of knowledge. Fixed node counts with one thread make the result independent of host load, so this is not a timed measurement.

## Implementation

One script, `tools/endgame_assessment.py`, with the steps `label`, `first-move`, `play` and `report`, and one unit test file with a handful of hand-checked positions and a recorded tablebase response. About 300 lines in total. No engine change, no new dependency, no new CI job. The 31-position bench in `BenchRunner` is not touched.

## Data handling

- The input is a CSV or EPD with id, FEN, ending type, source goal and source reference. Illegal or duplicate positions are rejected by a report before anything runs.
- Keys of all positions are compared, exact and colour-mirrored, with the Texel corpora, the self-play corpus and the NNUE shards. Matches are listed. The keys go into a held-out list, so that later corpus builds can exclude them.
- The repository is public and the positions come from a commercial training site. The dataset stays outside the repository until its terms have been checked. Reports refer to positions by id, and the aggregate results can be published.

## Execution and budget

For 150 positions on this host:

| Step | Work | Estimate |
|---|---|---|
| Labels | 150 tablebase requests at one per second, Stockfish for the larger positions | 10 minutes |
| First moves | 300 searches, about 12 minutes of single-thread work | 3 to 12 minutes |
| Play-outs | 150 games of at most 200 plies, 0.3 to 0.4 seconds a move, four at a time | 20 to 45 minutes |
| Failure checks | about ten requests per failed game | 10 minutes |

The proposed cap is two hours in total. It starts with a pilot of 20 positions across all ending types, which takes about 15 minutes and is checked by hand before the rest. The games use four threads, so they do not run beside a clocked measurement.

## Decisions needed

1. Whether sending the FENs to the Lichess tablebase service is acceptable. The alternative is a local five-piece set of about 1 GB, which leaves six and seven pieces to Stockfish.
2. Whether the positions may be committed, or only their ids and results.
3. The two hour cap.

## After the result

A group with clear failures becomes one issue with its positions as evidence. Positions can be promoted to a small regression test one at a time, together with the change that fixes them, and scored by outcome. The set is never used for Texel tuning, SPSA or NNUE training.
