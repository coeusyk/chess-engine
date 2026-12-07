# Flux baseline and first candidates: evidence manifest

Evidence for the native baseline of v0.7.0 and for the Flux candidates measured against it (Flux, issue #400), run on 2026-12-07. The plan being followed is `docs/engineering/investigations/2026-12-05-post-v070-performance-research.md`. The write-up is the Phase 23 entry of the same date.

## Host and binaries

Native Windows on a Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed.

| Variant | Source | Jar SHA-256 |
|---|---|---|
| v070 | published v0.7.0 jar, commit 94cf0ed | `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e` |
| dev | develop 548527a | `77917579b7f63916b091f8f673a5185c20b07b82208802990aadece2991dec0a` |
| 415 | PR #419, commit a1519cc | `f4be81223c29dd287d2064fe851ff60ca183c520e2b4d648aa084bb781c79010` |
| b2a | commit a8d1437 on parent 1bca74c, rejected, local branch `perf/square-attacked-cheap-first`, not pushed | `0d161ab13f9b7cd23c11c104138922b7d836e036dbde964fb70301618c8cb830` |
| b1 | PR #420, commit 6c517b4 | `8e9a12481584c61dde598caa1d1571b5641ec69817000f6f16bebcfb911ec78e` |
| b4 | PR #421, commit 7b89e7a | `6a6ccdac92c28d76a1c9d5706a65679d459a7013e1ad8e62b490b79557f68a9f` |

The `dev`, `415`, `b2a`, `b1` and `b4` jars are local Maven builds and are not published. Their hashes identify the files that were measured. A rebuild is not expected to reproduce them byte for byte. B2a branched from 1bca74c and is compared with the `dev` jar of 548527a. The commits between the two (#418) changed no engine source.

## B2a, rejected candidate

Commit `a8d143787ca6dce4136877047b8567901db95242` on parent `1bca74cb190352a8606a6d952fdb58e132e2e24b`. It is kept on the local branch `perf/square-attacked-cheap-first` and deliberately not pushed. `b2a-a8d1437.patch` (8525 bytes, SHA-256 `a1de8c3f6d9ec885cc7bb5b12aa45458dec64a657fd3017775080435033d70a0`) is the whole change against that parent, so it can be rebuilt without the branch.

**Change.** `Board.isSquareAttackedBy` tests knights, king and pawns before the sliders, and does a slider lookup only when a slider of that kind shares a line with the square. `SquareAttackDifferentialTest` compares every square and both colors with an independent walker.

**Why it was rejected.** No speed was gained. The method held 4.6 percent inclusive time in the v0.7.0 profile, yet the median paired time ratio against develop 548527a was 1.004. The gate verdict is PASS, which only says the build was not slower, and that does not justify added code.

**Evidence.** `candidates-runs.json`, variants `dev` and `b2a`, 7 rounds, 4,466,430 nodes in every run. Per round ratios 0.979, 1.027, 0.983, 1.020, 1.004, 0.877 and 1.008. Signature identical to `sig-v070.tsv`. Jar SHA-256 in the table above.

**Reproduce.** Apply the patch to a checkout of `1bca74c` (the result has the tree of `a8d1437`), build with `mvn -pl engine-core,engine-uci -am package`, copy the jar to `vex-b2a.jar`, then run the `variants-candidates.json` session below with `--candidate b2a` for the gate and `flux.ps1 -Mode signature -Name b2a` for the signature.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `baseline-runs.json` | 817 | `bd7ff9258ae36c2c24210fa13bb04b784de15dd294f16c22362cc8ba1197788b` | 7 rounds of the v0.7.0 baseline |
| `candidates-runs.json` | 5045 | `1864c378cf2c3b0b4c81a0811818c0962610b19a228d965a841746bf4514bded` | 7 interleaved rounds of v070, dev, 415, b2a and b1 |
| `timed-runs.json` | 2014 | `b2b19a4d175b80c0bad0c216d68c12903271c35e568ac8ee694449ec82d01b9d` | 7 alternating rounds of dev and b4 on the timed path |
| `b4-bench-runs.json` | 2014 | `68745093090557cef7a27852b11cae7b3353af47b6a79c96ce7ff744a3f42f04` | 7 rounds of dev and b4 through `--bench` |
| `sig-v070.tsv` | 3165 | `16e3b7f5173242b6380eb0fb71468c12beb870aeff634aee34ce41e3ba3ffe36` | per position signature at depth 13 |
| `variants-candidates.json` | 283 | `ebe32ce1cd19712acce2a9a8bfd2c45ddfaf5afbc56dbdc408797dee56dd0877` | variant list for `tools/native-bench-pairs.ps1` |
| `variants-baseline.json` | 63 | `1e1b87d062f36cd492b99348968e52c9d3ce99b1ae95c8c00c89d64ec049c15b` | variant list of the baseline session |
| `variants-b4.json` | 113 | `290eb4989857d3bba929d965e1ad0537e74188571e6b496845f4c96a2384ca61` | variant list of the b4 `--bench` session |
| `flux.ps1` | 1513 | `c87c90bbcf1747166dc3af5ed09115e268bb31b87547d039b1f64ae3d3ffc747` | signature and JFR driver |
| `timed.ps1` | 1621 | `24ecea08778385ecf0a56136d73d60aebd09c31c882ef46d67e571d008cfc6b4` | timed path runner with preflight |
| `TimedDepth.java` | 2312 | `1cc8c9daeaabc6a00337ab7aec9f137a4f778093193d5715714b3e3e13840dbb` | timed path depth and `movetime` overshoot |
| `PollCount.java` | 1074 | `365caf5f8f83485c458340028d4d9338c294448a55739e19cd3fa79af85a6364` | counts hard stop polls |
| `PollCost.java` | 1156 | `60d15c8d4160f86579e09a77d58a5feff4adfe28a34b461dad849be786affccc` | cost of one poll |
| `jfr_report.py` | 1462 | `24bd02bd046f61640f0eaab5767e92ed7f915b6f7fb774f5098b7dad1073dc57` | self and inclusive shares of a recording |

The raw run logs are not committed because they embed local paths. The two JFR recordings are not committed either: `v070.jfr` is `b064ad0b700ed8eb61453d1fdecc22b9674ec3e74324d7c063d4e14c33d8d754` and `b1.jfr` is `fbf92b2e5e1880825895c69b648142e59a40c644793de68260a8b93ac324ac96`.

`flux.ps1 -Mode signature` was run for v070, dev, 415, b2a, b1 and b4. All six files have the SHA-256 of `sig-v070.tsv`, so that one file stands for all of them. The harness calls `searchDepth`, which never builds a time manager, so for b4 it says nothing about the changed path. On that path the first session recorded only equal node totals (`timed-runs.json`).

## Combined candidate

develop 548527a with the diffs of PRs #419 (a1519cc), #420 (6c517b4) and #421 (7b89e7a) applied to one tree, built locally and not committed. Jar SHA-256 `94f3d1792caee2e019b6643a2e72773e1e9b1bad10c25e56d526b307c1eb53d7`. The signature and mate files were produced under WSL, where the result does not depend on the host. The timings and cold starts are native Windows, in the same host setup as above, with the `dev` jar of the first session.

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `timedsig-depth13.tsv` | 3034 | `f831a1b95e50cc5297c373af728943acff9f793276f84f43e17db86926ee645a` | per position signature on the timed path, byte identical for develop and combined |
| `mate-depth8.tsv` | 1307 | `c8cf1ef6886f91170012468d3bcfc9a1ba09f944ed32a28c997d6783c1b1dd6d` | all 50 mate suite positions, byte identical for develop, #419 and combined |
| `TimedSignature.java` | 2268 | `4d1396abe3acb91c93b604a0a28c3635b9f524c5e73d1b5838872398834fdeea` | writes the timed path signature |
| `MateDump.java` | 1586 | `7b4e08907cdfb5922a859efe3e8261a0e17af434f522701417a1538fc1f26ff0` | writes the mate suite dump |
| `combined.ps1` | 3230 | `6493450ad7db00d230943528e5af260a21c75054bdf208bf773733e9a9d53865` | native session driver |
| `coldsearch.ps1` | 1049 | `2861b679a381fc348b095559d14fd420f77c3f50a23949f8515156c5f0aa092d` | second cold start run, with limits that reach the search |
| `ColdStart.java` | 4041 | `23dda4483d5ea690c8e23051bf6829309d0774bb47aa758130a23c28bbddcb8a` | first search of a fresh process |
| `combined-bench-runs.json` | 2056 | `e1eba4590b7b1401068fbd40a5247df18b0a51625d8cbdc0f2416d85d754d9b0` | repository gate, dev and combined, 7 rounds |
| `combined-timed-runs.json` | 2056 | `45449b8a6a59c14795703c75187c031a6faccc9b88d3e3232ccba4ccf629e5bd` | timed path, dev and combined, 7 rounds |
| `b2b-bench-runs.json` | 2014 | `d1e7144d041f23d6605da518516648e9cea25373b461d6c1ee2064514a2ef350` | B2b against its parent B1, 7 rounds |
| `combined-overshoot.txt` | 605 | `d9452bee9d7257c98607b6127876cd736d2e46a21f3b18a26ab3935952fe970e` | `movetime 100` end to end overshoot, 5 alternating rounds |
| `coldstart-short-limits.tsv` | 12000 | `b4ff547c3a890232c1d069321c3f0f17ab90c6cf72f5399b9298c5bcb3ccce8e` | 40 fresh processes per build at limits too short to search |
| `coldstart-search.tsv` | 11221 | `1e463556a7578ba2a47d9b88f3276ebf2a0e6ba8e6ec4cca83ce5b5b8f1624f4` | 40 fresh processes per build at `movetime` 150, 300 and 600 |

All 31 rows of the combined jar's fixed depth signature equal `sig-v070.tsv`.

```
java --add-modules jdk.incubator.vector -cp vex-combined.jar TimedSignature.java
java --add-modules jdk.incubator.vector -cp vex-combined.jar MateDump.java mate_2_3_50.epd mate-depth8.tsv
```

### Native results

| Comparison | Median paired ratio | Rounds | Gate |
|---|---|---|---|
| combined against develop, `--bench` | 0.941 | 0.932 to 0.964 | PASS |
| combined against develop, timed path | 0.930 | 0.905 to 0.993 | PASS |
| B2b against B1, `--bench` | 0.872 | 0.861 to 0.887 | PASS |

Every run searched 4,466,430 nodes. Preflights: `--bench` 3.8 percent CPU and 15,150 MiB free, timed path 4.9 and 14,957, B2b 4.3 and 13,974, cold start with search 5.3 and 13,543. A first attempt was refused at 24.2 percent CPU and 2,023 MiB free because the host was in other use, and nothing was measured then.

`movetime 100` through `TimedDepth` (setup included): the worst case was 1.65 to 1.74 ms over on develop and 1.97 to 2.67 ms over on combined, higher in every one of 5 rounds.

Cold start: at `movetime` 150, 300 and 600 every search finished at least depth 4, and none of the 240 runs took longer than its `movetime` (which includes the move overhead). At `movetime 1`, `wtime 100` and `wtime 1000`, no iteration finished on either build and both sent the first legal move. That behavior is on develop and is not changed by these pull requests, and those rows say nothing about clock polling.

The cause was checked on the develop jar under WSL with `-Dvex.time.diagnostics=true` and `go wtime 1000 btime 1000`. In three fresh processes the diagnostic line showed `completed_depth=0` at 62 to 64 ms elapsed, with a soft limit of 50 ms and a hard limit of 100 ms. The soft limit is checked before depth 1 (`Searcher.java:624-626`), so no iteration starts. In four further runs the second `go` of the same process reached depth 7 or 8.

B2b is commit `63bad70` on the local branch `perf/direct-legality` (parent 6c517b4), not pushed. Its measured jar is `65197feae497c91e2aeed6e845ab5930c9adc341f017de8f31ed2a1c7df2e6c2`.

## Preflight

| Session | Mean CPU percent | Free MiB | Free MiB required |
|---|---|---|---|
| baseline | 2.4 | 17,357 | 4,096 |
| candidates | 10.1 | 12,237 | 8,192 |
| b4 through `--bench` | 9.8 | 11,277 | 8,192 |
| b4 on the timed path | 4.2 | 12,749 | 8,192 |

The last row was read from the console. `timed.ps1` does not save it.

The 8,192 MiB floor was not chosen for these benchmarks. It is the default of `tools/native-bench-pairs.ps1` (and the floor for matches), and the sessions after the baseline did not override it. The timed path drivers copied the same number. The documented command in `docs/engineering/performance-regression-gates.md` passes `-MinFreeMiB 4096`, as the Phase 22 paired benchmarks and the baseline session here did. A floor only decides whether a run starts, so the stricter value does not affect any measured ratio.

## Figures with no saved record

These were printed during the session and not written to a file, so the committed drivers can produce them again but nothing here proves the quoted value.

- The `movetime 100` overshoot of 1.96 ms against 1.70 ms. `TimedDepth` starts its timer before it builds the searcher and the table, so the figure is end to end time over 100 ms and not stop latency. It was one run per build.
- The 24.1 million polls (`PollCount.java`) and the 23 ns against 0.76 ns poll cost (`PollCost.java`).
- The 680 stale negative scores over the bench in #419. The instrumented copy of the sources was not kept.

## Reproduce

Copy this folder's drivers into a working folder with the jars named `vex-<variant>.jar`, `tools/ReleaseComparisonHarness.java`, `tools/native-bench-pairs.ps1` and `corpus.txt` holding the 31 FENs of `BenchRunner.BENCH_FENS`, one per line.

```
native-bench-pairs.ps1 -Variants variants-baseline.json -OutDir baseline -MinFreeMiB 4096
native-bench-pairs.ps1 -Variants variants-candidates.json -OutDir candidates
native-bench-pairs.ps1 -Variants variants-b4.json -OutDir candidates-b4
python tools/bench_gate.py candidates/runs.json --reference dev --candidate b1
flux.ps1 -Mode signature -Name b1
flux.ps1 -Mode jfr -Name b1
python jfr_report.py b1.jfr Board.makeMove Board.unmakeMove
timed.ps1
java --add-modules jdk.incubator.vector -cp vex-dev.jar PollCount.java
java PollCost.java
```

## Methodology notes

- A JFR recording of this engine needs `-XX:+UnlockDiagnosticVMOptions -XX:+DebugNonSafepoints`. The first recording without them charged 15.9 percent of samples to a trivial castling rights method and was discarded.
- The `jdk.ExecutionSample#period=2ms` override gave about a thousand samples, fewer than that period implies. Shares are read against the sample count.
- `--bench` searches without a time manager, so no cost of clock polling shows in it.
- Medians of different sessions differ by several percent (v0.7.0: 14,557 ms in the baseline session, 15,485 ms in the candidate session). Only ratios paired within one session are used.
