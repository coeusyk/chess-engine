# Search feature switches: native evidence manifest

Native Windows measurement of the search feature switches (#409; PR #436, commit d945aca), run with no `vex.*` property, against develop, on 2026-12-07 in one session that also measured two other candidates. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed. The driver `batch.ps1` refuses to start when a match engine is running, and checks each jar against the hashes below before any round runs. Five builds ran in every round, with the order rotated every round, and only the pair that concerns PR #436 is discussed here. A first attempt of the same driver was refused by its own preflight (16.2 percent CPU against the limit of 15 percent, 7,847 MiB free) before any round ran, and the session below is the retry.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| develop | the engine sources of develop 72bfd58 (the same jar as in `docs/engineering/investigations/2026-12-07-square-indexed-piece-lookup-data/MANIFEST.md`) | `9d6e0ed4ef4bfe00d7e466b219670369542af5a7b670457a625c13a29dbbe847` |
| switches | PR #436, `feat/search-feature-switches` at d945aca, run with no property | `c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf` |
| lookup | PR #434, `perf/square-piece-lookup` (not used for PR #436) | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |
| lazy | PR #440 at 30aa9d6, on the lookup sources (not used for PR #436) | `b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a` |
| budget | PR #438, `fix/first-search-budget` at cd534ee (not used for PR #436) | `373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b` |

The jars are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte. The switches jar is the one whose 31 position signature was checked against `sig-v070.tsv` in the PR.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `d13/runs.json` | 5146 | `ce098f9051608a9bf3c31e6b72cb5b7675303dd1382239995d7824fa896df41f` | 7 rounds of `--bench`, depth 13, all five builds |
| `d13/preflight.json` | 126 | `e6ddd6526a6223b0401c5421ba9a3478dbe896886ad8fcc8869278254c4aeeca` | host check before the depth 13 rounds |
| `d13/jar-sha256.json` | 426 | `66ff2d033f79d3921abee3c3d5fe1b6682172165c2e1d759e2f472791ef71d98` | jar hashes recorded by `tools/native-bench-pairs.ps1` |
| `batch.ps1` | 3418 | `6bc29aa3e0bbcd8a52d2a9f22bdedbe5997b9373bf3115e887206b43608691ba` | the session driver (jar check, depth 13 rounds, then the timed path and fresh-process starts of PR #438 and one JFR recording of the lazy build, which do not concern this PR) |
| `native-bench-pairs.ps1` | 5143 | `050b6b9b6f258d5b4e1c4863c088404dcdbec7cccb3cc54defd870dfa4bcd676` | the paired bench driver as run in the session; it differs from `tools/native-bench-pairs.ps1` by the `-Depth` parameter (default 13), which the driver passes through `--bench` and records in the preflight and the summary |
| `variants.json` | 275 | `cade51f240beb78422ca74d6d27ca75e23a2389d5f451a40f007d1a5c416cc7d` | variant list for `native-bench-pairs.ps1`; no variant carries a JVM argument, so the switches build ran with no property |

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
| `vex-switches.jar` | 2346713 | `c435c07483562e064d126497c019d6ec8f80422af023e131c9e12e59c08b64cf` |
| `vex-lookup.jar` | 2340265 | `9e87c16731be662902c5e3f43f0fdd4a8324724d6b6dd450ec0c6dd3a31f372f` |
| `vex-lazy.jar` | 2340850 | `b1c791642fba1b6c59d39345ca1b402c293ad4e1ed4140a476887e607be4f07a` |
| `vex-budget.jar` | 2340671 | `373bf38a35327837253a9a15d60a72bfe2e92bbbda7d0301c857a76804dcd72b` |

## Results

All ratios are medians over the rounds of the per-round ratio of two builds measured in the same round (a paired ratio), with the range of the per-round ratios in parentheses.

### Depth 13: `--bench`, 31 positions, 7 rounds

The preflight read 9 percent CPU and 7,894 MiB free, against the gate of 15 percent and the benchmark floor of 4,096 MiB. Both builds searched 4,466,430 nodes in every round.

| Build | Median time ms | Median NPS | NPS range |
|---|---|---|---|
| develop | 10,471 | 426,552 | 423,438 to 428,475 |
| switches | 10,530 | 424,162 | 422,637 to 432,249 |

Paired time ratio switches / develop 0.998 (0.985 to 1.011), paired NPS ratio 1.002. `python3 tools/bench_gate.py d13/runs.json --reference develop --candidate switches` gives PASS (fail above 1.05, warn above 1.03), with the per-round ratios 1.008, 0.993, 1.010, 1.011, 0.985, 0.989 and 0.998, the same nodes, and an `nps_ratio` of 0.9944.

With no property, the guards that `SearchSwitches` adds to `alphaBeta` and `quiescence` cost nothing that this gate can resolve. This is the paired native time to depth gate of #409 criterion 5. The measurement says nothing about the behaviour with a switch off, which is covered by the tests of the PR, and nothing about playing strength.
