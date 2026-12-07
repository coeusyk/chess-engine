# First Iteration Time Limit: native evidence manifest

Native Windows measurement of the first-iteration time limit fix (PR #427, issue #424, under Invariant #399) against develop, run on 2026-12-07. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, power scheme Balanced, no JVM argument beyond `--add-modules jdk.incubator.vector`, Cute Chess closed.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| develop | merged develop 082364c, whose engine sources equal those of bc9fd94 | `2919d20a2f49d1bc8d03d852f5bd9e722f680a858ee8729d2bbda6c75aedb5ab` |
| firstsearch | PR #427, commit 3dfc46a (the later merge commit 05be86f has the same engine sources) | `f71720be63b23f37060acd35f671f9836ff9e69183d3c97318bd35e020182012` |
| legality | PR #425, commit 8e697e2 (main sources equal to the branch head) | `5919cf1176d9962a12dc91519c1bede2c9d7b6e6f6d023f272faae7adcd1a798` |

All three are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte. The driver checks each jar against these hashes before any round runs. The legality jar was in the session only to measure the timed path for PR #425, and its records are copied into the evidence of that PR.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `gate/runs.json` | 2105 | `aab20de3dd711f9a85128c51fe5fbf792cf19834ff655a5157dee5086859f972` | 7 alternating rounds of `--bench`, depth 13, develop and firstsearch |
| `gate/preflight.json` | 109 | `a058db1c5270ae81114398ac2e40f66631b40214cd1ee572bb6c72ca8f101e6a` | host check before the `--bench` rounds |
| `gate/jar-sha256.json` | 179 | `8f0c661aaefb56c0d6fa236e183b2dfbdf53dd14521f56f65ad7938557d7caf3` | jar hashes recorded by `tools/native-bench-pairs.ps1` |
| `timed-runs.json` | 3148 | `048698721810a67095c575419060276cfecce69a2af6a10f8408692a36a6f1ab` | 7 rounds of fixed depth 13 on the timed path, three builds rotated |
| `timed-preflight.json` | 109 | `bb4eec273a71d51f46f5de199762a81330d6fb0b2072c22c10cee0e2147f6aba` | host check before the timed rounds |
| `coldstart.tsv` | 8757 | `1836ac70c2b72d1f36792707ad7280f14ca40bda268eb2c9dd9be50818a3258f` | first search of 20 fresh processes per limit and jar, with SUMMARY lines |
| `variants-firstsearch.json` | 123 | `861a1f60f6f3c9d4c4d6b643c0cf9ea550e758850f4866f3a62a76c08e43b6ec` | variant list for `tools/native-bench-pairs.ps1` |
| `firstsearch.ps1` | 2996 | `5b6a24bd247017d1811d72483053ede09b7e5c8dc86b65359d236fb32405b12f` | the session driver |
| `TimedDepth.java` | 2312 | `1cc8c9daeaabc6a00337ab7aec9f137a4f778093193d5715714b3e3e13840dbb` | timed path driver (fixed depth 13 under a one hour movetime) |
| `ColdStart.java` | 4041 | `23dda4483d5ea690c8e23051bf6829309d0774bb47aa758130a23c28bbddcb8a` | fresh process first search driver |

Not committed, because it embeds local paths in the PowerShell error trace: `gate/raw-runs.txt` (28,224 bytes, `bc097231445e7b68f2a225de25774dba13f6e7c2bfdb6b5818d3ebd466ec3e6a`). `gate/summary.json` (7,615 bytes, `34e1c00fd1cfb7218b02a6d7826c8358f2a6e34d0cf44cf778fe8a70fc244042`) is derived from `gate/runs.json` and is not committed either.

## Results

### Gate: `--bench`, depth 13, 31 positions

7 alternating rounds against develop. The preflight read 3.7 percent CPU and 9,724 MiB free, against the gate of 15 percent and the documented benchmark floor of 4,096 MiB. Both builds searched 4,466,430 nodes in every round.

| | Median time ms | Min | Max | Median NPS | NPS range |
|---|---|---|---|---|---|
| develop | 14,821 | 14,580 | 15,125 | 301,358 | 295,301 to 306,339 |
| firstsearch | 14,843 | 14,274 | 15,117 | 300,911 | 295,457 to 312,906 |

Median paired time ratio 1.002, with per-round ratios 1.009, 1.030, 0.981, 0.987, 1.002, 1.012 and 0.971 (0.971 to 1.030). `tools/bench_gate.py` gives PASS with the same nodes. The change is on the timed path only, so a ratio near 1 is the expected result here.

### Timed path, fixed depth 13 under a one hour movetime

7 rounds, the three builds in a rotating order, 4,466,430 nodes in every run. The preflight read 7.7 percent CPU and 9,260 MiB free. This path creates a time manager and polls the clock, so it exercises the changed code.

| | Median time ms | Min | Max | Median NPS | NPS range |
|---|---|---|---|---|---|
| develop | 12,871 | 12,646 | 13,777 | 347,015 | 324,195 to 353,189 |
| firstsearch | 12,792 | 12,505 | 13,480 | 349,158 | 331,338 to 357,172 |
| legality | 10,836 | 10,630 | 11,185 | 412,184 | 399,323 to 420,172 |

firstsearch against develop: median ratio 0.996 with per-round ratios 1.049, 1.012, 0.974, 0.966, 0.997, 0.974 and 0.996 (0.966 to 1.049), PASS, same nodes. The first round is the highest. legality against develop: median ratio 0.838 with per-round ratios 0.833, 0.853, 0.826, 0.838, 0.855, 0.787 and 0.841 (0.787 to 0.855), PASS, same nodes, paired NPS ratio 1.194 (1.169 to 1.271). The legality figures are recorded for PR #425.

### Fresh process first search

20 fresh processes per limit and jar, one position per round from `corpus.txt`, jars alternating within each round and limit. "Searched" means a completed iteration (depth 1 or more) before `bestmove`. Elapsed is the time from `go` to `bestmove`, medians from the SUMMARY lines of `coldstart.tsv`.

| Limit | develop searched | develop elapsed ms | firstsearch searched | firstsearch elapsed ms |
|---|---|---|---|---|
| `wtime 1000 btime 1000` | 0 of 20 (depth 0, fallback move) | 69.9 | 20 of 20 (depth 1) | 74.5 |
| `wtime 100 btime 100` | 0 of 20 | 70.2 | 0 of 20 | 69.8 |
| `movetime 50` | 0 of 20 | 61.4 | 0 of 20 | 61.0 |
| `movetime 150` | 20 of 20 | 122.1 | 20 of 20 | 122.2 |

At `wtime 1000` the first iteration now completes in every run, for a median of about 4.6 ms more elapsed time. At `wtime 100` and `movetime 50` the soft limit equals the hard limit and the fresh process setup is already longer than it, so both builds answer with the fallback move. This is the limit of the change that the pull request discloses, and #424 stays open for it. At `movetime 150` both builds search.

## Reproduce

Put the three jars as `vex-develop.jar`, `vex-firstsearch.jar` and `vex-legality.jar` in a folder with `firstsearch.ps1`, `TimedDepth.java`, `ColdStart.java`, `tools/native-bench-pairs.ps1` and `corpus.txt` (the bench corpus, as in the Flux evidence manifest), then run `firstsearch.ps1`. The gate is read with `python tools/bench_gate.py gate/runs.json --reference develop --candidate firstsearch`, and the timed path with `python tools/bench_gate.py timed-runs.json --reference develop --candidate firstsearch`.
