# Direct Static Exchange Evaluation: native evidence manifest

Native Windows measurement of the direct static exchange evaluation change (Flux, #400; historically B3, PR #431) against its parent, direct legal move filtering (PR #425), run on 2026-12-07. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed. The reference is the parent and not develop, so that the effect of this change is separate from that of PR #425.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| legality | PR #425, commit 8e697e2 (the branch head a27a00f adds documentation only, and the later merge commit 9c54aaa has the same engine sources) | `5919cf1176d9962a12dc91519c1bede2c9d7b6e6f6d023f272faae7adcd1a798` |
| see | PR #431, commit e38719f (the later merge commit a03584e has the same engine sources) | `ef69d26aad89294a9d0b692c9e749d0b066d8c58499b073d19b89cbbd408dc24` |

Both are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte. The legality jar has the same hash as the one in `docs/engineering/investigations/2026-12-07-direct-legal-move-filtering-data/`. The driver checks each jar against these hashes before any round runs.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `gate/runs.json` | 2056 | `b72596ba6c99a221e34af91c8200d916818d3dfd43ee0970fd4a37af9ebbe368` | 7 alternating rounds of `--bench`, depth 13 |
| `gate/preflight.json` | 109 | `c5a298b012fdf4d6c30f38da17529f1fe72fd5bdcbcab99c30e9fb7e4710da0a` | host check before the rounds |
| `gate/jar-sha256.json` | 172 | `6596f21eeb36731a9317631175c5150c492afd4cf8716ae110a3e1fb4d07aabe` | jar hashes recorded by `tools/native-bench-pairs.ps1` |
| `variants-see.json` | 109 | `5e79ee50da7bb26e5d1f96923503360dbbb56f7bbb7fc2b47a5c8d41464241e3` | variant list for `tools/native-bench-pairs.ps1` |
| `see.ps1` | 1259 | `801e6393df33bce69c6b4afb5be212644ca895ae9a42ac8c5359efc25ec2dcaa` | the session driver (gate, then one JFR recording per build) |
| `jfr-legality.txt` | 1983 | `57ae66963a00e29c28e486031a17b21af18774ccb5c4880a83fac8fdc9ac1e5a` | `jfr_report.py` output for the legality recording |
| `jfr-see.txt` | 1903 | `0596701b98cee660f8d7e9157a399e63858f2a57e8da3c64903443dc2dc6b417` | `jfr_report.py` output for the see recording |
| `sig-see.tsv` | 3165 | `16e3b7f5173242b6380eb0fb71468c12beb870aeff634aee34ce41e3ba3ffe36` | per position signature of the see jar at depth 13, same columns as `sig-v070.tsv` |

Not committed, because it embeds local paths in the PowerShell error trace: `gate/raw-runs.txt` (28,161 bytes, `42895f8959468c53ff49d54718d86fba830e18b27d7c1dfa81b1e7c50789018c`). `gate/summary.json` (7,234 bytes, `9bf97957b1dab462ec3a0986f1ad5c3be47981c6f079905627cb130324d81fd4`) is derived from `gate/runs.json` and is not committed either.

The JFR recordings are not committed. `legality.jfr` is 816,697 bytes, `ed353c440149f8e7fc4ddca6c5967a984fcb5f25891ab094c6be53ed326678d0`, and `see.jfr` is 795,766 bytes, `3c0b2d91e55a5e492f742f0dfc940cbc2aa2eeb6fe88afa2155f65a4f82d5c45`. They were made with `flux.ps1 -Mode jfr` from the Flux evidence folder, and are new recordings, not the ones listed in the evidence of PR #425. The two text files were produced from copies of them with `python3 -I jfr_report.py <file>.jfr Board.makeMove Board.unmakeMove Board.getPiece`, where `jfr_report.py` is the one in the Flux evidence folder.

`sig-see.tsv` was produced on WSL, where the result does not depend on the host, by running the see jar through `tools/ReleaseComparisonHarness.java` (31 positions, depth 13, hash 16, under the benchmark lock). The harness output has an `elapsed_ns` column. It was removed, as in `sig-v070.tsv`, and the line endings are CRLF. The file is byte for byte equal to `sig-v070.tsv`, which has the same SHA-256, so all 31 rows (index, depth, move, score, nodes, qnodes, tt_hits, pv) equal the v0.7.0 record, with 4,466,430 nodes.

## Results

### Gate: `--bench`, depth 13, 31 positions

The preflight read 4.1 percent CPU and 9,854 MiB free, against the gate of 15 percent and the documented benchmark floor of 4,096 MiB. Both builds searched 4,466,430 nodes in every round.

| | Median time ms | Min | Max | Median NPS | NPS range |
|---|---|---|---|---|---|
| legality | 12,749 | 12,726 | 13,026 | 350,335 | 342,885 to 350,968 |
| see | 11,259 | 11,187 | 11,422 | 396,698 | 391,037 to 399,251 |

Median paired time ratio 0.885, with per-round ratios 0.885, 0.877, 0.859, 0.893, 0.877, 0.896 and 0.889 (0.859 to 0.896). `tools/bench_gate.py` gives PASS with the same nodes. The median paired NPS ratio is 1.130 (1.116 to 1.164). The timed search path was not measured for this change.

### Profile

Inclusive share of execution samples (907 for legality, 803 for see), read with the method of `jfr_report.py`:

| Method | legality | see |
|---|---|---|
| `StaticExchangeEvaluator.evaluate` | 15.8 | 6.0 |
| `Board.makeMove` | 15.1 | 6.5 |
| `Board.unmakeMove` | 7.9 | 4.6 |
| `Board.makeMove` called from SEE (`evaluate` and `bestReplyGain`) | 8.8 | none |
| `Board.unmakeMove` called from SEE | 5.1 | none |
| `Board.getPiece` | 8.3 | 8.3 |
| `Board.getPieceFromBitboards`, self | 7.6 | 8.1 |
| `MovesGenerator.filterLegal` | 6.3 | 5.9 |

`Board.getPieceFromBitboards` is reached through `Board.getPiece`, whose largest caller is `MoveOrderer.isCapture` (3.4 percent of samples for legality and 3.0 for see). In the see recording it is third by self time, after `Searcher.alphaBeta` (9.5) and `MoveOrderer.orderMoves` (8.8).

## Reproduce

Put the two jars as `vex-legality.jar` and `vex-see.jar` in a folder with `see.ps1`, `tools/native-bench-pairs.ps1`, and `flux.ps1`, `corpus.txt`, `ReleaseComparisonHarness.java` and `jfr_report.py` as described in the Flux evidence manifest, then run `see.ps1` and `python tools/bench_gate.py gate/runs.json --reference legality --candidate see`.
