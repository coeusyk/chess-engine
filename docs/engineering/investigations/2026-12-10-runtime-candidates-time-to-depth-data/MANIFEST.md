# Runtime candidates of the chess22k assessment: native time to depth (2026-12-10)

Native Windows qualification of the three behaviour-preserving runtime candidates tracked under Flux (#400), run serially with `tools/native-bench-pairs.ps1` (production `--bench`, 31 positions, depth 13, one thread, Hash 16, 7 alternating rounds, 4,096 MiB benchmark floor) and judged by `tools/bench_gate.py`. The SHA-256 of every file except this manifest is in `SHA256SUMS` (SHA-256 of that file `7a3229b9c8934705cc2110705f32d1be195e2b3017d3e6dfe770971fad5f3a18`).

Baseline in every run: develop `95c3fde` (the v0.8.0 back-merge, engine identical to develop), jar `cb5da768c84eafc9...`. Before timing, the per-position node counts of all 31 positions of each candidate were compared with the baseline and were identical (4,439,253 in total).

| Folder | Candidate | Jar | Median time ratio (per round) | NPS ratio | Gate | Decision |
|---|---|---|---|---|---|---|
| `ttfirst/` | #474 staged TT-first move generation, `273f262` | `4d07dea9...` | 0.9943 (0.976 to 1.010) | 1.0057 | PASS | rejected: the keep rule written before the change was 0.97 or better |
| `pawnhash/` | #471 incremental pawn key and single-array pawn cache, `8b181c3` | `ca72eee9...` | 0.9739 (0.931 to 0.988) | 1.0451 | PASS | merged |
| `nodeacct/` | #473 node accounting, default build (counters compiled out), `af37ab9` | `73bc6e31...` | 0.9922 (0.971 to 1.025) | 1.0067 | PASS | merged |
| `combined/` | #471 and #473 integrated on develop `1e7bd5a` (integration `be0d9a6`, the tree develop `f757868` now has) | `c500cc3c...` | 0.9681 (0.945 to 0.983) | 1.0350 | PASS | the integrated result |

Full jar hashes are in each folder's `gate.ps1` and `jar-sha256.json`.

Move-execution throughput, reported apart from the historical node count. The reported nodes (`Nodes searched`, UCI `info nodes`) are unchanged and count alpha-beta calls that reach move generation. With `--bench-node-accounting` on the combined build the bench makes 19,500,605 moves (root, move loop, singularity and quiescence makes, the count that corresponds to a count of every `doMove`), 4.39 per reported node. At the combined build's median time of 10,035 ms that is about 1.94 million moves per second, against 442,376 reported nodes per second. The two rates measure different things and are not comparable with another engine's node rate without knowing what that engine counts.

Each folder holds `gate.ps1` (pinned hashes and the exact command), `variants.json`, the preflight, raw and per-round records, `summary.json` and `gate-verdict.json`. The jars are not kept here.
