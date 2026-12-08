# Square-indexed piece lookup: native evidence manifest

Native Windows measurement of the square-indexed piece lookup (Flux, #400; PR #434, commit d4b6dd4) against develop, and of develop against the published v0.7.0 jar, run on 2026-12-07. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed. The driver refuses to start when a match engine is running, and checks each jar against the hashes below before any round runs. Rounds alternate the three builds, with the order rotated every round.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| v070 | the published v0.7.0 release, commit 94cf0ed | `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e` |
| develop | develop e0db9ad (the engine sources are equal to those of 72bfd58, the develop head that PR #434 was merged with) | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| lookup | develop e0db9ad plus the `Board.java` of d4b6dd4 | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |

The develop and lookup jars are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte. Against `origin/develop` (72bfd58), the merged branch differs in exactly three files: `Board.java`, the new `SquareLookupDifferentialTest.java` and `dev-entries/phase-23.md`, so the only engine main source that differs is `Board.java`, and it is byte for byte the one of d4b6dd4.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `d13/runs.json` | 3078 | `219d54fde5b5eb617fca8335fdcbc3592d67dc693399fca13d173941e6d3878e` | 7 rounds of `--bench`, depth 13, three builds |
| `d13/preflight.json` | 129 | `8be173af6ae026b055e48f1ddd0b1d6669f43c8f3485bb4989b6fe23e5e8c312` | host check before the depth 13 rounds |
| `d13/jar-sha256.json` | 256 | `b7164ae4732dea2bb75e674810975fd30a34c4ba1f2bad598881e728d4b67624` | jar hashes recorded by `tools/native-bench-pairs.ps1` |
| `d16/runs.json` | 2225 | `a00aa1f2045d4ad0f2317834223dad699a06e9e61c99289e07623b35a4de0f61` | 5 rounds of `--bench`, depth 16, three builds |
| `d16/preflight.json` | 128 | `9148faff6eba1325f2a5254918c9c385b3cafef18078a4c5c516ecbfb9c06cf8` | host check before the depth 16 rounds |
| `d16/jar-sha256.json` | 256 | `b7164ae4732dea2bb75e674810975fd30a34c4ba1f2bad598881e728d4b67624` | jar hashes recorded by `tools/native-bench-pairs.ps1` (same content as the depth 13 file) |
| `variants.json` | 163 | `2217a1a22b0a42f056cd10170681bd3f2648c1153645129dba73f27a7b5f6cf7` | variant list for `tools/native-bench-pairs.ps1` |
| `cumulative.ps1` | 1704 | `26b5e8317a93114ded4613b9077950c025190fcb1c7da7d50d07cc0e7b6b10aa` | the session driver (depth 13, depth 16, then one JFR recording each of develop and lookup) |
| `jfr-develop.txt` | 1396 | `24dbe1bde64d93bef4345a12b19224d5c6af6eb5ccd58648d4f76d81aa0ab573` | `jfr_report.py` output for the develop recording |
| `jfr-lookup.txt` | 1422 | `dbab9ce18f2202b781f38f2b1454e09f6902dfc8b432c9544a89b2dfa1df2afb` | `jfr_report.py` output for the lookup recording |
| `sig-v070-d16.tsv` | 3705 | `c32e0fdabf76870a9f4203028105a01f37fe09c37fe75aef196f09d8e7fedd47` | per position signature of the published v0.7.0 jar at depth 16, same columns and CRLF line endings as `sig-v070.tsv` of the Flux baseline folder |

## Not committed

The raw run logs embed local paths in the PowerShell error trace, and each summary is derived from the corresponding `runs.json`:

| File | Bytes | SHA-256 |
|---|---|---|
| `d13/raw-runs.txt` | 42238 | `ce59be16b3ca2c303269ca080b65cf846b195078fa4b4146cda4f86931e34785` |
| `d13/summary.json` | 10859 | `3ab3a03a1fbb0a80cab41f31190e2b73c54d6c20fd73aebcd7b3383040445344` |
| `d16/raw-runs.txt` | 30195 | `5715304d064084bb30333c2033bbe6a40d32c54aa524c838614bbd008b5f9d93` |
| `d16/summary.json` | 9588 | `ff491075047dd2310f1d4df06e3fb24d86153ddd4b599e710d5796c6a0312c37` |

The JFR recordings and the jars are listed by hash only:

| File | Bytes | SHA-256 |
|---|---|---|
| `develop.jfr` | 804854 | `3dbe5ecbf8e60fb2efb8b909e216b071a5c8eda6e327050d15cbf4c60c5eb5f8` |
| `lookup.jfr` | 811050 | `045cb2200326ed96e0f26242f62f6eae92670e0822ede798439b81fa8ed400d0` |
| `vex-v070.jar` | 2335284 | `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e` |
| `vex-develop.jar` | 2340147 | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| `vex-lookup.jar` | 2340265 | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |

The two text profiles were produced from copies of the recordings with `jfr_report.py` from the Flux evidence folder (`docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/`).

## Results

All ratios below are medians over the rounds of the per-round ratio of two builds measured in the same round (a paired ratio), with the range of the per-round ratios in parentheses. `tools/bench_gate.py` reports its own `nps_ratio` as the ratio of the two median NPS values, which differs slightly from the paired median (for lookup against develop 1.112 at depth 13 and 1.118 at depth 16). The time ratio and the verdict are the same in both. All three builds searched the same node count in every round, so the NPS ratios compare the cost of a node.

### Depth 13: `--bench`, 31 positions, 7 rounds

The preflight read 11.4 percent CPU and 8,186 MiB free, against the gate of 15 percent and the benchmark floor of 4,096 MiB. Every build searched 4,466,430 nodes in every round.

| Build | Median time ms | Median NPS | NPS range |
|---|---|---|---|
| v070 | 14,713 | 303,570 | 299,499 to 309,138 |
| develop | 10,449 | 427,450 | 417,892 to 434,181 |
| lookup | 9,398 | 475,253 | 471,839 to 478,768 |

| Pair | Paired time ratio | Paired NPS ratio |
|---|---|---|
| lookup / develop | 0.897 (0.879 to 0.911), PASS | 1.115 (1.098 to 1.138) |
| develop / v070 | 0.719 (0.698 to 0.726) | 1.391 (1.377 to 1.434) |
| lookup / v070 | 0.639 (0.626 to 0.651) | 1.564 (1.536 to 1.599) |

`python3 tools/bench_gate.py d13/runs.json --reference develop --candidate lookup` gives PASS, with the per-round ratios 0.911, 0.890, 0.904, 0.895, 0.903, 0.879 and 0.897 and the same nodes.

### Depth 16: `--bench`, 31 positions, 5 rounds

The preflight read 8.9 percent CPU and 8,201 MiB free. Every build searched 36,863,295 nodes in every round.

| Build | Median time ms | Median NPS | NPS range |
|---|---|---|---|
| v070 | 115,442 | 319,323 | 315,326 to 324,703 |
| develop | 80,214 | 459,561 | 455,501 to 463,975 |
| lookup | 71,767 | 513,652 | 506,037 to 516,828 |

| Pair | Paired time ratio | Paired NPS ratio |
|---|---|---|
| lookup / develop | 0.899 (0.883 to 0.909) | 1.112 (1.100 to 1.132) |
| develop / v070 | 0.691 (0.683 to 0.710) | 1.448 (1.408 to 1.465) |
| lookup / v070 | 0.626 (0.610 to 0.639) | 1.599 (1.564 to 1.639) |

`tools/bench_gate.py` needs a depth 13 bench to be a gate; at depth 16 it was run for the paired ratios only (PASS, same nodes, per-round lookup / develop 0.900, 0.883, 0.892, 0.909 and 0.899).

### Profile: depth 13, one JFR recording per build

Execution samples: 791 for develop and 717 for lookup. Shares are of samples, read with the method of `jfr_report.py`.

| Method | develop | lookup |
|---|---|---|
| `Board.getPieceFromBitboards`, self | 5.6 | not in the list |
| `Board.getPiece` | 6.3 inclusive | 1.7 (self, and a leaf) |

The largest self times on lookup are `Searcher.alphaBeta` 11.0, `MoveOrderer.orderMoves` 9.2, `TranspositionTable.probeData` 8.4, `Evaluator.evaluate` 6.1 and `Evaluator.computeMobilityAndAttack` 5.3 percent. On develop the largest are `TranspositionTable.probeData` 9.2, `MoveOrderer.orderMoves` 9.0 and `Searcher.alphaBeta` 7.1 percent, with `Board.getPieceFromBitboards` fourth at 5.6.

### Signatures (WSL)

The 31 position signature of the lookup jar, produced on WSL with `tools/ReleaseComparisonHarness.java` (hash 16, columns 1 to 7 and 9), equals the develop jar on all 31 rows at depth 13 and at depth 16 (4,466,430 and 36,863,295 nodes), and at depth 13 equals `sig-v070.tsv` of the Flux baseline folder as well. The v0.7.0 jar, run the same way at depth 16 (31 positions, hash 16, WSL), equals the develop jar and therefore the lookup jar on all 31 rows (columns 1 to 7 and 9), 36,863,295 nodes. That record is `sig-v070-d16.tsv`, produced with the harness `elapsed_ns` column removed, as in `sig-v070.tsv`. The depth 13 and depth 16 signature files of the develop and lookup jars are not committed here.

## Reproduce

Put the three jars beside `cumulative.ps1` with `tools/native-bench-pairs.ps1` (with `-Depth`), and `flux.ps1`, `corpus.txt` and `ReleaseComparisonHarness.java` as described in the Flux evidence manifest, then run `cumulative.ps1`. The gate verdicts are reproduced with `python tools/bench_gate.py d13/runs.json --reference develop --candidate lookup`.
