# First search budget: native evidence manifest

Native Windows measurement of the first search budget (#424; PR #438, commit cd534ee) against develop, run on 2026-12-07 in one session that also measured two other candidates. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed. The driver `batch.ps1` refuses to start when a match engine is running, and checks each jar against the hashes below before any round runs. Five builds ran in every round, with the order rotated every round, and only the pairs that concern PR #438 are discussed here. A first attempt of the same driver was refused by its own preflight (16.2 percent CPU against the limit of 15 percent, 7,847 MiB free) before any round ran, and the session below is the retry.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| develop | the engine sources of develop 72bfd58 (the same jar as in `docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/MANIFEST.md`) | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| budget | PR #438, `fix/first-search-budget` at cd534ee | `373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b` |
| lookup | PR #434, `perf/square-piece-lookup` (not used for PR #438) | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |
| lazy | PR #440 at 30aa9d6, on the lookup sources (not used for PR #438) | `b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a` |
| switches | PR #436 at d945aca, run with no property (not used for PR #438) | `c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf` |

The jars are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `d13/runs.json` | 5146 | `ce098f9051608a9bf3c31e6b72cb5b7675303dd1382239995d7824fa896df41f` | 7 rounds of `--bench`, depth 13, all five builds |
| `d13/preflight.json` | 126 | `e6ddd6526a6223b0401c5421ba9a3478dbe896886ad8fcc8869278254c4aeeca` | host check before the depth 13 rounds |
| `d13/jar-sha256.json` | 426 | `66ff2d033f79d3921abee3c3d5fe1b6682172165c2e1d759e2f472791ef71d98` | jar hashes recorded by `tools/native-bench-pairs.ps1` |
| `timed-runs.json` | 2056 | `5513cc523f9f1632711ff87d4a6d71f4832c70541a9288210e2600b64aac131d` | 7 rounds of the timed path (`TimedDepth.java depth`), develop and budget |
| `timed-preflight.json` | 109 | `691cfd2166fc512c75c5b1d9b643c66e4572675c6cdbd4117ce7133d26b0b6bd` | host check before the timed rounds |
| `coldstart.tsv` | 8347 | `a7194e52c5273aca30d852a9ae581071ee9b10fb5c479b8c1624a53dd4c04012` | 20 fresh-process starts per limit and jar (develop and budget), plus the `SUMMARY` rows written by `ColdStart.java` |
| `batch.ps1` | 3418 | `6bc29aa3e0bbcd8a52d2a9f22bdedbe5997b9373bf3115e887206b43608691ba` | the session driver (jar check, depth 13 rounds, timed rounds, fresh-process starts, one JFR recording of the lazy build) |
| `native-bench-pairs.ps1` | 5143 | `050b6b9b6f258d5b4e1c4863c088404dcdbec7cccb3cc54defd870dfa4bcd676` | the paired bench driver as run in the session; it differs from `tools/native-bench-pairs.ps1` by the `-Depth` parameter (default 13), which the driver passes through `--bench` and records in the preflight and the summary |
| `variants.json` | 275 | `cade51f240beb78422ca74d6d27ca75e23a2389d5f451a40f007d1a5c416cc7d` | variant list for `native-bench-pairs.ps1` |
| `TimedDepth.java` | 2312 | `1cc8c9daeaabc6a00337ab7aec9f137a4f778093193d5715714b3e3e13840dbb` | the timed UCI search path over the bench corpus |
| `ColdStart.java` | 4041 | `23dda4483d5ea690c8e23051bf6829309d0774bb47aa758130a23c28bbddcb8a` | time from `go` to `bestmove` of the first search of a fresh engine process |
| `corpus.txt` | 1745 | `a5d884c312dc519f4a6c173d456cadf6c7a2ab59a42d5e80cbe2c328299169c8` | the 31 FENs of `BenchRunner.BENCH_FENS`, one per line, read by both Java drivers |

## Not committed

The raw run log embeds local paths in the PowerShell error trace, and the summary is derived from `d13/runs.json`:

| File | Bytes | SHA-256 |
|---|---|---|
| `d13/raw-runs.txt` | 70486 | `e821769471e2ceff9e0b062ab7b48a5a0f17f3710810f9964af99539561b4ea6` |
| `d13/summary.json` | 18206 | `336f92f6092bde718b255a329b61ec903587500590793530e223d4599f6b88e9` |

The jars are listed by hash only:

| File | Bytes | SHA-256 |
|---|---|---|
| `vex-develop.jar` | 2340147 | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| `vex-budget.jar` | 2340671 | `373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b` |
| `vex-lookup.jar` | 2340265 | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |
| `vex-lazy.jar` | 2340850 | `b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a` |
| `vex-switches.jar` | 2346713 | `c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf` |

## Results

All ratios are medians over the rounds of the per-round ratio of two builds measured in the same round (a paired ratio), with the range of the per-round ratios in parentheses. `tools/bench_gate.py` reports its own `nps_ratio` as the ratio of the two median NPS values, which differs slightly from the paired median.

### Depth 13: `--bench`, 31 positions, 7 rounds

The preflight read 9 percent CPU and 7,894 MiB free, against the gate of 15 percent and the benchmark floor of 4,096 MiB. Every build searched 4,466,430 nodes in every round.

| Build | Median time ms | Median NPS | NPS range |
|---|---|---|---|
| develop | 10,471 | 426,552 | 423,438 to 428,475 |
| budget | 10,402 | 429,381 | 425,739 to 431,247 |

Paired time ratio budget / develop 0.9945 (0.982 to 1.001), paired NPS ratio 1.006. `python3 tools/bench_gate.py d13/runs.json --reference develop --candidate budget` gives PASS (fail above 1.05, warn above 1.03), with the per-round ratios 0.994, 0.982, 0.994, 1.001, 0.987, 0.994 and 0.995, the same nodes, and an `nps_ratio` of 1.0066.

### Timed path: `TimedDepth.java depth`, 7 rounds

`TimedDepth` runs the bench corpus through `searchWithTimeManager` at depth 13 under a one hour movetime, so the clock is polled at the same sites as in a game and never expires. A warm-up pass at depth 10 runs first, and the time is the sum over the 31 positions. The preflight read 8.8 percent CPU and 8,085 MiB free. Both builds searched 4,466,430 nodes in every round.

| Build | Median time ms | Median NPS | NPS range |
|---|---|---|---|
| develop | 9,281 | 481,244 | 455,247 to 484,218 |
| budget | 9,359 | 477,234 | 463,323 to 481,972 |

Paired time ratio budget / develop 1.004 (0.969 to 1.011), with the per-round ratios 0.999, 1.004, 1.005, 1.011, 1.009, 0.969 and 0.983, and a paired NPS ratio of 0.996. The unthrottled clock reads of the first 1024 polls therefore cost nothing that this measurement can resolve.

### Fresh-process starts: `ColdStart.java`, 20 per limit and jar

Each run starts a new engine process, sends `uci`, `isready`, `position` and `go`, and measures from `go` to `bestmove` (the harness and the pipes are included). Round n uses position n + 1 of the corpus, and the two jars alternate within each round and limit. The depth is the last `info depth`, and depth 0 means that no iteration finished and the first legal move was played. The median column is the value written in the `SUMMARY` rows of `coldstart.tsv`, which takes `sorted[n / 2]` of the 20 values (the upper of the two middle ones); the average of the two middle values is lower by up to 0.6 ms.

| Limit | Build | Depth reached | Median ms | Max ms |
|---|---|---|---|---|
| `wtime 1000 btime 1000` | develop | 1 in all 20 | 61.9 | 68.6 |
| `wtime 1000 btime 1000` | budget | 7 to 13, mode 8 | 65.5 | 98.6 |
| `wtime 100 btime 100` | develop | 0 in all 20 | 59.7 | 65.2 |
| `wtime 100 btime 100` | budget | 6 to 12, mode 7 | 35.6 | 37.3 |
| `movetime 50` | develop | 0 in all 20 | 53.0 | 58.6 |
| `movetime 50` | budget | 5 to 10, mode 6 | 21.1 | 23.5 |
| `movetime 150` | develop | 6 to 12, mode 7 | 106.4 | 123.4 |
| `movetime 150` | budget | 8 to 17, mode 9 | 118.8 | 122.3 |

At `movetime 150` the budget build reached depth 8 in two runs, 9 in eight, 10 in five, 11 in three, 14 in one (round 12) and 17 in one (round 2), and develop reached 6 once, 7 ten times, 8 seven times, 10 once and 12 once. No budget run exceeded its limit: the longest were 23.5 ms at `movetime 50`, 122.3 ms at `movetime 150` and 98.6 ms at `wtime 1000`.

## Reading

The time to depth gate passes on both paths, so the budget change costs nothing measurable on a search that is allowed to finish. At every short limit the develop build either plays its first legal move (depth 0, at `wtime 100` and `movetime 50`) or stops at depth 1 (at `wtime 1000`), and the budget build completes several iterations inside the same limit with a shorter elapsed time at `wtime 100` and `movetime 50`. These are fresh-process timings on one host and say nothing about playing strength.
