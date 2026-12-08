# Lazy move selection: native evidence manifest (candidate rejected)

Native Windows measurement of lazy move selection (#400; PR #440, commit 30aa9d6, `perf/lazy-move-selection`) against its parent, the square-indexed piece lookup build (PR #434), run on 2026-12-07 in one session that also measured two other candidates. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector` for the timing rounds, Cute Chess closed. The driver `batch.ps1` refuses to start when a match engine is running, and checks each jar against the hashes below before any round runs. Five builds ran in every round, with the order rotated every round, and only the pairs that concern PR #440 are discussed here. A first attempt of the same driver was refused by its own preflight (16.2 percent CPU against the limit of 15 percent, 7,847 MiB free) before any round ran, and the session below is the retry.

The candidate was preregistered to be kept only if the median paired time ratio candidate / reference against the lookup build was 0.97 or better. It measured 1.060 and is rejected. PR #440 is closed without merging and its branch `perf/lazy-move-selection` is kept.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| lookup | PR #434, `perf/square-piece-lookup` (the reference) | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |
| lazy | PR #440, commit 30aa9d6 on the lookup sources (the candidate) | `b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a` |
| develop | the engine sources of develop 72bfd58 (the same jar as in `docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/MANIFEST.md`) | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| budget | PR #438, `fix/first-search-budget` at cd534ee (not used for PR #440) | `373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b` |
| switches | PR #436 at d945aca, run with no property (not used for PR #440) | `c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf` |

The jars are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `lazy-move-selection-rejected.patch` | 12643 | `a38c64bb6231c737c36ad1f8d43345a7136ba119d2abaa8915f5af458c051ab8` | `git diff origin/perf/square-piece-lookup...origin/perf/lazy-move-selection -- engine-core` as of the rejection: `MoveOrderer.java`, `Searcher.java` and the new `MoveOrdererLazySelectionTest.java` |
| `d13/runs.json` | 5146 | `ce098f9051608a9bf3c31e6b72cb5b7675303dd1382239995d7824fa896df41f` | 7 rounds of `--bench`, depth 13, all five builds |
| `d13/preflight.json` | 126 | `e6ddd6526a6223b0401c5421ba9a3478dbe896886ad8fcc8869278254c4aeeca` | host check before the depth 13 rounds |
| `d13/jar-sha256.json` | 426 | `66ff2d033f79d3921abee3c3d5fe1b6682172165c2e1d759e2f472791ef71d98` | jar hashes recorded by `tools/native-bench-pairs.ps1` |
| `jfr-lazy.txt` | 1422 | `cb11c6fdedc826114e1d84b9574fa9720d84a72b0e2701921c3cd47f72fd64cc` | profile summary of the recording of the lazy build, same format as `jfr-lookup.txt` of the lookup evidence folder (742 execution samples, self and inclusive shares of the top methods) |
| `lazy-jfr-bench.txt` | 1828 | `e16cd0a11c2058e1b6d7f993d39da6e64e68d0a291f377705a987b43c859c7ff` | the output of the bench run under the recording (profiled, so not a timing result) |
| `batch.ps1` | 3418 | `6bc29aa3e0bbcd8a52d2a9f22bdedbe5997b9373bf3115e887206b43608691ba` | the session driver (jar check, depth 13 rounds, then the timed path and fresh-process starts of PR #438, then the recording of the lazy build) |
| `flux.ps1` | 1513 | `c87c90bbcf1747166dc3af5ed09115e268bb31b87547d039b1f64ae3d3ffc747` | the recording driver called by `batch.ps1` (`-Mode jfr -Name lazy`: `DebugNonSafepoints`, `settings=profile`, execution sample period 2 ms, `--bench-raw 13 --bench-timing`) |
| `native-bench-pairs.ps1` | 5143 | `050b6b9b6f258d5b4e1c4863c088404dcdbec7cccb3cc54defd870dfa4bcd676` | the paired bench driver as run in the session; it differs from `tools/native-bench-pairs.ps1` by the `-Depth` parameter (default 13), which the driver passes through `--bench` and records in the preflight and the summary |
| `variants.json` | 275 | `cade51f240beb78422ca74d6d27ca75e23a2389d5f451a40f007d1a5c416cc7d` | variant list for `native-bench-pairs.ps1` |

## Not committed

The raw run log embeds local paths in the PowerShell error trace, and the summary is derived from `d13/runs.json`:

| File | Bytes | SHA-256 |
|---|---|---|
| `d13/raw-runs.txt` | 70486 | `e821769471e2ceff9e0b062ab7b48a5a0f17f3710810f9964af99539561b4ea6` |
| `d13/summary.json` | 18206 | `336f92f6092bde718b255a329b61ec903587500590793530e223d4599f6b88e9` |

The recording and the jars are listed by hash only:

| File | Bytes | SHA-256 |
|---|---|---|
| `lazy.jfr` | 770531 | `f455da617bedfbb447fd7f1cb411de2af8585cc13f394e36e1433e1d29fdb241` |
| `vex-lookup.jar` | 2340265 | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |
| `vex-lazy.jar` | 2340850 | `b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a` |
| `vex-develop.jar` | 2340147 | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| `vex-budget.jar` | 2340671 | `373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b` |
| `vex-switches.jar` | 2346713 | `c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf` |

## Results

All ratios are medians over the rounds of the per-round ratio of two builds measured in the same round (a paired ratio), with the range of the per-round ratios in parentheses.

### Depth 13: `--bench`, 31 positions, 7 rounds

The preflight read 9 percent CPU and 7,894 MiB free, against the gate of 15 percent and the benchmark floor of 4,096 MiB. Every build searched 4,466,430 nodes in every round, so the NPS ratios compare the cost of a node.

| Build | Median time ms | Median NPS | NPS range |
|---|---|---|---|
| develop | 10,471 | 426,552 | 423,438 to 428,475 |
| lookup | 9,349 | 477,744 | 469,113 to 479,796 |
| lazy | 9,971 | 447,942 | 443,230 to 453,997 |

| Pair | Paired time ratio | Paired NPS ratio |
|---|---|---|
| lazy / lookup | 1.060 (1.038 to 1.078), FAIL | 0.943 |
| lazy / develop | 0.950 (0.934 to 0.962) | 1.052 |
| lookup / develop | 0.893 (0.886 to 0.909) | 1.120 |

`python3 tools/bench_gate.py d13/runs.json --reference lookup --candidate lazy` gives FAIL (fail above 1.05, warn above 1.03), with the per-round ratios 1.058, 1.072, 1.078, 1.063, 1.038, 1.060 and 1.054, the same nodes, and an `nps_ratio` of 0.9376. The ratio of the lookup build against develop in the same session (0.893) is consistent with the 0.897 of the earlier session recorded in the lookup evidence folder.

### Profile: depth 13, one JFR recording of the lazy build

The recording holds 742 execution samples; the bench ran 9,138 ms at 488,775 NPS under the recording. Shares are of samples. For the lookup build (717 samples, `jfr-lookup.txt` of the lookup evidence folder) `MoveOrderer.orderMoves` is 9.2 percent by self time and 14.5 percent inclusive.

| Method (lazy build) | Self | Inclusive |
|---|---|---|
| `MoveOrderer.selectNext` | 8.8 | 9.8 |
| `MoveOrderer.scoreMoves` | not in the top list | 6.1 |
| `MoveOrderer.scoreMove` | 2.6 | 5.9 |
| `Searcher.alphaBeta` | 8.0 | 82.3 |

`MoveOrderer.selectNext` alone is 8.8 percent by self time against 9.2 percent for `orderMoves`, and `selectNext` plus `scoreMoves` is 15.9 percent inclusive against 14.5 percent for `orderMoves`. At these sample counts a share near 9 percent has a standard error of about 1 point, so the two are the same within the noise.

## Reading

The scan and the shift that `selectNext` does for every selected move cost about as much as the insertion sort did, with the scoring now shown separately. The deferral therefore removes no work that the profile can see, which is consistent with a build that searches the same nodes about 6 percent slower. This is native paired time to depth on one host and says nothing about playing strength.
