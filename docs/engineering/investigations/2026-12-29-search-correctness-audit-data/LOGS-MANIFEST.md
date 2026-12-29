# Raw logs of #622

The 31 logs that `.gitignore` (`*.log`) kept out of [#622](https://github.com/coeusyk/chess-engine/pull/622). This branch adds them at their original paths and changes nothing else.

Check them in this folder with `sha256sum -c LOGS.sha256`. Times in the logs come from a shared cloud machine and mean nothing.

"Source" is the engine code that was measured. "Sanitized" compares with the output of the program: the only change is the removal of the line in which the Java launcher repeats its options, which held proxy settings. No measurement was changed.

- (A) The fault itself is not in the repository. It removes the block after a searched move that returns when the search was aborted.
- (B) The trial fix was an uncommitted patch in `quiescence`, switched on by a system property. It is not the final correction of #618.
- The `prefix_*` logs without a line `abort sites` were made before the instrumentation counted those sites. `instrumentation.patch` is its last state.
- `7b347c2b` is develop `7b347c2b0176e1ad3cc6994d2e038d0ccc0c6359`.
- `NOT-COMMITTED.sha256` in this folder has the same 31 hashes. Its statement that the logs are missing is true for #622 and is answered here.

| Log | Experiment | Source | Sanitized | SHA-256 |
|---|---|---|---|---|
| `interruption/cuts_classical_budget_2500_211_30000.log` | Interrupted searches, `CutHarness.java`: classical budget 2500 211 30000 | `7b347c2b` | launcher line removed | `e2f86d98b2638beed332795601c4bbdeaa55d7aaf7dcc45551a202c78fab8f6b` |
| `interruption/cuts_classical_budget_2500_97_60000_reuse.log` | Interrupted searches, `CutHarness.java`: classical budget 2500 97 60000 reuse | `7b347c2b` | launcher line removed | `00634c946d37d562f7d673bc962bb05c9548525ee096f51060284316e74c3681` |
| `interruption/cuts_classical_stop_2500_211_30000.log` | Interrupted searches, `CutHarness.java`: classical stop 2500 211 30000 | `7b347c2b` | launcher line removed | `094f8023d1a75052eb3636a6a87877661be5c32142b5dd036517889a40bc582f` |
| `interruption/cuts_classical_uci_1500_401_30000.log` | Interrupted searches, `CutHarness.java`: classical uci 1500 401 30000 | `7b347c2b` | launcher line removed | `0bb6a64ca2a667ae883d48b2fe99e55e3c18196c62c8f0276a419248a6b2e177` |
| `interruption/cuts_nnue_budget_1500_397_30000_reuse.log` | Interrupted searches, `CutHarness.java`: nnue budget 1500 397 30000 reuse | `7b347c2b` | launcher line removed | `b0b28142fa606b983cd3cbac7bdc835c63b6fa33fed084b9369759f188eba1ce` |
| `interruption/cuts_nnue_budget_2500_211_30000.log` | Interrupted searches, `CutHarness.java`: nnue budget 2500 211 30000 | `7b347c2b` | launcher line removed | `b1d2198d3dbb470d2f1eec6293d86198bb60c41a15e65f38ae77a0982c1dc6c1` |
| `interruption/cuts_nnue_stop_2500_211_30000.log` | Interrupted searches, `CutHarness.java`: nnue stop 2500 211 30000 | `7b347c2b` | launcher line removed | `e473b3bc1ec5021b77e989cfb3fd92488ac0f0a2912c22c7ae3c8f08adb1ebfa` |
| `interruption/prefix_classical_budget_4000_1000_101.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: classical budget 4000 1000 101 | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `f9a2a740c73bec82fed28a3c84e3b4b168106d6d3dd11c20a14a238b6de703d6` |
| `interruption/prefix_classical_stop_4000_1000_101.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: classical stop 4000 1000 101 | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `ebe9d4c1789bfa347866799049eda77b9cf5a775c372492d31133992e85d6b50` |
| `interruption/prefix_deep_classical.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: deep classical | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `1ccd9205fae663bebf110a11e50e63ca2bbed4a58e9162a4a4c9b539f6443149` |
| `interruption/prefix_deep_classical_stop.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: deep classical stop | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `dba0a939409ecff19cf82ea80fde9095e5db1ae3474dc6e4af9aeeaec8eb8886` |
| `interruption/prefix_deep_nnue.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: deep nnue | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `c625452dd545d87c0c18962054f1d8dd39b122fc18f573bf0e8fd45d4fe720a1` |
| `interruption/prefix_mutant.log` | Control for `PrefixHarness.java`: the abort check after a searched move was removed, 55 failures are the expected result | `7b347c2b` + `interruption/instrumentation.patch` + planted fault (A) | launcher line removed | `854915f15d754be6e629ba282e140b16601181549a7712f17c1ee4e2f826f188` |
| `interruption/prefix_nnue_budget_3000_600_101.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: nnue budget 3000 600 101 | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `c659f8c63a1be5c34d884bb8fc5e2008663ada7574ec59cacf3715ad1657bc58` |
| `interruption/prefix_verify.log` | Table and history writes of a cut search against the full one, `PrefixHarness.java`: verify | `7b347c2b` + `interruption/instrumentation.patch` | launcher line removed | `a09c0b61aa78082475f3d09e64a259b1b99257a7722ec991c59103d05508a6ff` |
| `interruption/ttstress.log` | Concurrent table access, `TtStress.java` | `7b347c2b` | launcher line removed | `05788d352a1bf97c9f0498aa01c5511d8d51dd2b0abc20f368220d984b069c27` |
| `interruption/uci_fuzz_2.log` | 900 random UCI runs, `uci_fuzz.py`, seed 2 | `7b347c2b` | none | `83fddedd964a5d8016afbdeb9c6fc0b049f873a7833374b668628c9946d3f6ce` |
| `interruption/uci_fuzz_3.log` | 900 random UCI runs, `uci_fuzz.py`, seed 3 | `7b347c2b` | none | `8486ffa682c66abf8af12a19166f042e418b59494b6dad830980f3f7d2606645` |
| `mate-and-table/out/fix_Classical_hi_21.log` | Mate search `fuzz.py`, Classical, high clocks, seed 21, with a trial fix for the fifty-move gap | `7b347c2b` + trial fix (B) | none | `ddff1d625a41bf455635b593d6a362a20a6a906283bb7cac2e756bde35701b3f` |
| `mate-and-table/out/fz_Classical_cold_11.log` | Mate search `fuzz.py`, Classical, mode cold, seed 11 | `7b347c2b` | none | `f7a4a980a24cf2003d6b383cdf08c245f220fb7e0583a435d313e1df74701af9` |
| `mate-and-table/out/fz_Classical_hi_21.log` | Mate search `fuzz.py`, Classical, mode hi, seed 21 | `7b347c2b` | none | `cdf58ffad592e69657457eb89cb302a959c5b318ebdcf43efdf08bddee052d40` |
| `mate-and-table/out/fz_Classical_warm_13.log` | Mate search `fuzz.py`, Classical, mode warm, seed 13 | `7b347c2b` | none | `2f5a2fc8bfaf2f65f9dc2e347df31ad5762e7c49ada82682376ee5931815eff0` |
| `mate-and-table/out/fz_NNUE_cold_12.log` | Mate search `fuzz.py`, NNUE, mode cold, seed 12 | `7b347c2b` | none | `170d6575f407e8eb5356748ff0f1f662e663cad6d2e0256db1ab6a606aa3a1fd` |
| `mate-and-table/out/fz_NNUE_hi_22.log` | Mate search `fuzz.py`, NNUE, mode hi, seed 22 | `7b347c2b` | none | `04e8fc00e127c06d57eea2dc26f76731ff4e9af37ad147c37849f7c6d10c9cfc` |
| `mate-and-table/out/fz_NNUE_warm_14.log` | Mate search `fuzz.py`, NNUE, mode warm, seed 14 | `7b347c2b` | none | `1ae988cbfede9fa130961b9fabd0e7e55e40827066f1961334e75e417cbb84bf` |
| `mate-and-table/out/mpv_31.log` | Mate search `mpv.py`, Classical, MultiPV, seed 31 | `7b347c2b` | none | `afcf7e0fc30bbd2f4ee4228136a4c8509d58db0a50d161931a4dd54135dfb87e` |
| `mate-and-table/out/smp_32.log` | Mate search `mpv.py`, NNUE, several threads, seed 32 | `7b347c2b` | none | `2b80ed88f99f8e19819eaa2c611ea71b9e2eaec80d4b275a1db384cc1c6773b7` |
| `mate-and-table/out/verify_1.log` | `verify.py`: proof of the mate lines of `fz_*_cold_*` and `fz_*_warm_13` | `7b347c2b` | none | `8f1dad7bd554c6f12814d4425552e220ef0a219903cb9184d4322707329607cb` |
| `mate-and-table/out/verify_1b.log` | `verify.py`: the 51 left open by `verify_1`, larger limit | `7b347c2b` | none | `3cc7c75757a4221a453084c408d97969e4696cc498d3ce76ad9a2ca04f2351ec` |
| `mate-and-table/out/verify_2.log` | `verify.py`: proof of the mate lines of `fz_*_hi_*` and `fz_NNUE_warm_14`; the 23 false ones are defect 1 | `7b347c2b` | none | `ec47904bf3bbd8b3f92b257d70072290379016ae3fd63b0e5f3eeb4afb2b415a` |
| `mate-and-table/out/verify_2b.log` | `verify.py`: the 8 left open by `verify_2`, larger limit | `7b347c2b` | none | `7b72a192a0de58df2cc5be423d3691d24e148dc4e92065d873979ef6e117dbc7` |
