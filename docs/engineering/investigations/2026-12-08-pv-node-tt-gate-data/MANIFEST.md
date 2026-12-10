# Native time-to-depth gate of the PV node table cutoff (#267 item 2, PR #453)

One native Windows session on 2026-12-08: production `--bench`, 31 positions, depth 13, 7 paired rounds with the order rotated, run by `tools/native-bench-pairs.ps1` through `gate.ps1` (which refuses to start unless both jars match the hashes below) and judged by `tools/bench_gate.py` (`bench_gate_verdict.json`). Preflight: mean CPU 10.9 percent, 5,502 MiB free, against the limits of 15 percent and 4,096 MiB (the benchmark floor, `-MinFreeMiB 4096`).

| Build | Source | Jar SHA-256 |
|---|---|---|
| develop | 6bce67d (built fresh from origin/develop) | `a729c68a56bb8383a287512770bc579c9e97acc85f3fbadd07aae0fa6cfa4089` |
| pvtt | 54584ea (PR #453, develop 6bce67d merged in) | `286e1d0e1c2f882157861cc757bd15e507835ed2f4beb84e867c287e72fba4cc` |

Both jars were built with `mvn -o -pl engine-core,engine-uci -am package -DskipTests` on WSL. A rebuild is not expected to match them byte for byte.

Result: the trees differ by design, because the fix changes the search. develop searched 4,466,430 nodes in every round and pvtt searched 4,439,253 (minus 0.61 percent), so `same_nodes` is false and the time ratio is a comparison of time to the same depth, not of time per node. Paired time ratios (pvtt over develop) per round were 1.044, 0.991, 0.991, 1.008, 1.020, 0.976 and 0.937; median 0.9909, verdict PASS (warn above 1.03, fail above 1.05), no warning. Median time 10,604 ms for develop and 10,598 ms for pvtt. Median NPS 421,202 for develop and 418,876 for pvtt; the paired NPS ratio reported by `bench_gate.py` is 0.9945. NPS is diagnostic only here, since the two builds search different node counts.

`raw-runs.txt` contains the PowerShell stderr lines of the session, which name the session folder script (`native-bench-pairs.ps1:65`). They hold no user profile path.

| File | SHA-256 |
|---|---|
| gate.ps1 | `991e4d443b8971e4f2bcb5d30a3e0a577c6af81884a68f4f367f962374e553a1` |
| jar-sha256.json | `2c1fff7d165a6386347a05062d65ee73398fb85be45d70be94987b7bdd1476d4` |
| preflight.json | `f2779f0f04ddc25207ebd9fe783e4b204768e1a851ee8695db0ba937decb2e67` |
| raw-runs.txt | `926fe481984259f0e181232e1ab1d2c9444b6c7bc87cbe907f3b1d0c618ade82` |
| runs.json | `96a4bf72455bb2cb6905cbc96989099973df66eed503ccd42c3424db8673d5ee` |
| summary.json | `4ce1b3a82e897e8cbc6c4cf618250f33b548b626d87bca703d2e15829b456f90` |
| variants.json | `7ff4bc8f80e7e28c2398978349b2e0531e70184a684cd72952ebd2f1d4dfb70e` |
| bench_gate_verdict.json | `d87edaa4f9aa6211a8f3c40f2d8415a08b0d11691806d82aed7dda6955e30cde` |
