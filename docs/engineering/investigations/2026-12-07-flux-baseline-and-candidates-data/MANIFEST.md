# Flux baseline and first candidates: evidence manifest

Evidence for the native baseline of v0.7.0 and for the Flux candidates measured against it (Flux, issue #400), run on 2026-12-07. The plan being followed is `docs/engineering/investigations/2026-12-05-post-v070-performance-research.md`. The write-up is the Phase 23 entry of the same date.

## Host and binaries

Native Windows on a Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed.

| Variant | Source | Jar SHA-256 |
|---|---|---|
| v070 | published v0.7.0 jar, commit 94cf0ed | `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e` |
| dev | develop 548527a | `77917579b7f63916b091f8f673a5185c20b07b82208802990aadece2991dec0a` |
| 415 | PR #419 | `f4be81223c29dd287d2064fe851ff60ca183c520e2b4d648aa084bb781c79010` |
| b2a | commit a8d1437 on parent 1bca74c, rejected, local branch only | `0d161ab13f9b7cd23c11c104138922b7d836e036dbde964fb70301618c8cb830` |
| b1 | PR #420 | `8e9a12481584c61dde598caa1d1571b5641ec69817000f6f16bebcfb911ec78e` |
| b4 | PR #421 | `6a6ccdac92c28d76a1c9d5706a65679d459a7013e1ad8e62b490b79557f68a9f` |

The `dev`, `415`, `b2a`, `b1` and `b4` jars are local Maven builds and are not published. Their hashes identify the files that were measured. A rebuild is not expected to reproduce them byte for byte. B2a branched from 1bca74c and is compared with the `dev` jar of 548527a. The commits between the two (#418) changed no engine source.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `baseline-runs.json` | 817 | `bd7ff9258ae36c2c24210fa13bb04b784de15dd294f16c22362cc8ba1197788b` | 7 rounds of the v0.7.0 baseline |
| `candidates-runs.json` | 5045 | `1864c378cf2c3b0b4c81a0811818c0962610b19a228d965a841746bf4514bded` | 7 interleaved rounds of v070, dev, 415, b2a and b1 |
| `timed-runs.json` | 2014 | `b2b19a4d175b80c0bad0c216d68c12903271c35e568ac8ee694449ec82d01b9d` | 7 alternating rounds of dev and b4 on the timed path |
| `b4-bench-runs.json` | 2014 | `68745093090557cef7a27852b11cae7b3353af47b6a79c96ce7ff744a3f42f04` | 7 rounds of dev and b4 through `--bench` |
| `sig-v070.tsv` | 3165 | `16e3b7f5173242b6380eb0fb71468c12beb870aeff634aee34ce41e3ba3ffe36` | per position signature at depth 13 |
| `variants-candidates.json` | 283 | `ebe32ce1cd19712acce2a9a8bfd2c45ddfaf5afbc56dbdc408797dee56dd0877` | variant list for `tools/native-bench-pairs.ps1` |
| `flux.ps1` | 1513 | `c87c90bbcf1747166dc3af5ed09115e268bb31b87547d039b1f64ae3d3ffc747` | signature and JFR driver |
| `timed.ps1` | 1621 | `24ecea08778385ecf0a56136d73d60aebd09c31c882ef46d67e571d008cfc6b4` | timed path runner with preflight |
| `TimedDepth.java` | 2312 | `1cc8c9daeaabc6a00337ab7aec9f137a4f778093193d5715714b3e3e13840dbb` | timed path depth and `movetime` overshoot |
| `PollCount.java` | 1074 | `365caf5f8f83485c458340028d4d9338c294448a55739e19cd3fa79af85a6364` | counts hard stop polls |
| `PollCost.java` | 1156 | `60d15c8d4160f86579e09a77d58a5feff4adfe28a34b461dad849be786affccc` | cost of one poll |
| `jfr_report.py` | 1462 | `24bd02bd046f61640f0eaab5767e92ed7f915b6f7fb774f5098b7dad1073dc57` | self and inclusive shares of a recording |

The raw run logs are not committed because they embed local paths. The two JFR recordings are not committed either: `v070.jfr` is `b064ad0b700ed8eb61453d1fdecc22b9674ec3e74324d7c063d4e14c33d8d754` and `b1.jfr` is `fbf92b2e5e1880825895c69b648142e59a40c644793de68260a8b93ac324ac96`.

## Reproduce

Copy this folder's drivers into a working folder with the jars named `vex-<variant>.jar`, `tools/ReleaseComparisonHarness.java`, `tools/native-bench-pairs.ps1` and `corpus.txt` holding the 31 FENs of `BenchRunner.BENCH_FENS`, one per line.

```
native-bench-pairs.ps1 -Variants variants-candidates.json -OutDir candidates
python tools/bench_gate.py candidates/runs.json --reference dev --candidate b1
flux.ps1 -Mode signature -Name b1
flux.ps1 -Mode jfr -Name b1
python jfr_report.py b1.jfr Board.makeMove
timed.ps1
java --add-modules jdk.incubator.vector -cp vex-dev.jar PollCount.java
java PollCost.java
```

## Methodology notes

- A JFR recording of this engine needs `-XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints`. The first recording without them charged 15.9 percent of samples to a trivial castling rights method and was discarded.
- The `jdk.ExecutionSample#period=2ms` override gave about a thousand samples, fewer than that period implies. Shares are read against the sample count.
- `--bench` searches without a time manager, so no cost of clock polling shows in it.
- Medians of different sessions differ by several percent (v0.7.0: 14,557 ms in the baseline session, 15,485 ms in the candidate session). Only ratios paired within one session are used.
