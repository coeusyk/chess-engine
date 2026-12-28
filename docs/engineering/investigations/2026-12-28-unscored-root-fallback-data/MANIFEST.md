# Data of the unscored root fallback

Record: [2026-12-28-unscored-root-fallback.md](../2026-12-28-unscored-root-fallback.md). Checksums: `SHA256SUMS`.

## Inputs

- Baseline: `a417664c`. Change: the tree of `94454de6`. Both built with `mvn -pl engine-core,engine-uci -am package -DskipTests`, JDK 21.
- `bench31.fens`: the 31 positions of `BenchRunner`.
- `match.pgn`, not copied here (6 MB): `lab/g1/match.pgn` of commit `08a2036e` on `origin/lab/g1-clock`, git blob `299eec53`, SHA-256 `0dcec3ec8fdf721c2223838efebe8b8580c391a50762f7beb8905e4272978379`.
- Network: `networks/empyrean-1/empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.

## Scripts

- `d2_parity.py JAR bench31.fens 13 Classical|NNUE OUT [NETWORK]`
- `Lab.java`, compiled against either jar and run with `--add-modules jdk.incubator.vector`:
  - `Lab sweep NETWORK bench31.fens OUT SHARD 8` (D3, one run per jar)
  - `Lab answers NETWORK match.pgn OUT SHARD 10` (D4, one run per jar)
  - `Lab judge NETWORK match.pgn ANSWERS OUT SHARD 20`, where `ANSWERS` is both answers files concatenated
- `d3_check.py BASE_SWEEP FIX_SWEEP`
- `d4_check.py answers-base.tsv answers-fix.tsv judged.tsv`
- `uci_nodes1.py JAR`
- `d4_by_game.py answers-base.tsv answers-fix.tsv judged.tsv` (added after review)
- `uci_stops.py JAR` (added after review)

## Records

- `d2-classical.txt`, `d2-empyrean.txt`: every depth line without time and nps. The baseline and the change wrote identical files, so one copy of each is kept.
- `d3-summary.txt`: the sweep of the change against the baseline. `d3-variant.txt`: the same for the build that orders the list again after the abort.
- `answers-base.tsv`, `answers-fix.tsv`: position, evaluator, polls of the earlier search, answer, whether the table held a root move.
- `judged.tsv`: position, evaluator, score of the unrestricted depth 9 search, then the score of the search restricted to each answer.
- `d4-summary.txt`: output of `d4_check.py`.
- `uci-nodes1.txt`: `go nodes 1` through both jars.
- `d4-by-game.txt`: output of `d4_by_game.py`.
- `uci-stops.txt`: `stop`, a stopped ponder search and `movetime 1` through both jars.
- `suites.tsv`: test counts. The search row is from the run after review.

The three sweep files (4 MB each) are not kept. `Lab sweep` writes them again from the same inputs.

## Repeated on develop `7b347c2b` and the screen (added 2026-12-28)

- `integrated/`: `parity.txt` (fixed depth, move, score, nodes and line), `d3-summary.txt`, `uci_nodes1.txt` and `uci_stops.txt` (outputs of the scripts of this folder on the jars of the screen), `tactics.txt` (output of `tools/mate_moves.py` of develop on the rows of both jars, judge Stockfish 16), `timing-classical.json` and `timing-empyrean.json` (every run of the native time to depth session, for `tools/bench_gate.py`). In the timing files `longgame` is the reference jar and `fallback` the changed one.
- `screen/`: the scripts of the registered match. They are copies of the files in the run folder on the match host. `verdict.txt` is what `judge_screen.sh` printed after the match of 2026-12-29, and `host.json` is the judgement of the host samples.

## How often games reach the answer (added 2026-12-28, after review)

None of this is a criterion. Nothing here was timed, and no game was played.

### Inputs

- Every `.pgn`, `.pgn.gz` and `.zip` blob in the history of all refs, listed in `exposure-sources.tsv` (blob, date, first commit, path). Blobs that only a `lab/` branch holds need that branch.
- `match.pgn` of D4, above.
- The counts of polls use the baseline jar of `a417664c` (SHA-256 `f10fd431072e3aa9ae97928fa49f9b969ddcbf151e3f41fa9f4dd1e00fc6f6b1`) and the network above.

### Scripts

- `exposure_count.py list REPO`, then `exposure_count.py count REPO exposure-sources.tsv OUT SHARD 12` for each shard, then `exposure_count.py report OUT`. Needs python-chess (run with 1.11.2).
- `poll_positions.py match.pgn positions.tsv` (python-chess).
- `FirstMovePolls.java`, compiled against the baseline jar: `FirstMovePolls NETWORK positions.tsv first-move-polls.tsv`, run with `--add-modules jdk.incubator.vector`.
- `reach.py first-move-polls.tsv.gz`
- `workload.py match.pgn`, which reads `exposure-summary.txt` and the D4 records beside it.

### Records

- `exposure-summary.txt`: counts by time control and by match record, the exact upper limits and how the games ended.
- `exposure-moves.tsv`: every depth 1 answer and every answer without a score that had a choice.
- `exposure-files.tsv`: every PGN read, with its checksum and its number of games.
- `first-move-polls.tsv.gz`: per position, the polls before the first root move is scored and until depth 1 is complete, for both evaluators. `reach.txt`: output of `reach.py`.
- `workload.txt`: output of `workload.py`.

## Position study (frozen 2026-12-28, not run when committed)

Preregistration: [2026-12-28-unscored-root-fallback-study.md](../2026-12-28-unscored-root-fallback-study.md). Scripts, sample and their checksums are in `study/`, with its own `SHA256SUMS`. `SHA256SUMS` here does not list them.

Run later on 2026-12-28, verdict PASS: [result](../2026-12-28-unscored-root-fallback-study-result.md). Its rows, output, manifest, checksums and `recompute.py`, which rebuilds the output from the rows with `study/study.py`, are in `study-result/`, with its own `SHA256SUMS`. `SHA256SUMS` here does not list them either.
