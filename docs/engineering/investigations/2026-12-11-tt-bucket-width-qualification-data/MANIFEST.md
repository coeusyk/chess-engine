# Data of the bucket width qualification (S0 to S2), 2026-12-11

Raw outputs of the staged qualification of the transposition table bucket widths 1, 2 and 4 (branch `perf/tt-four-way-bucket`), taken on native Windows on 2026-12-11. The design, the platform amendment, the selection rule and the reading of these data are in `docs/engineering/investigations/2026-12-09-chess22k-comparative-assessment.md` (sections "Platform amendment, version 2.1" and "Qualification results, S0 to S2"). Nothing here is a strength result.

## Builds

| Build | File (not committed) | SHA-256 |
|---|---|---|
| Reference, the frozen #489 baseline built from develop `51a56af` | `vex-reference-51a56af.jar` | `316641aba76718fcfb9bac761aa9b295ec248691f0408f1ab2659a2b8be86c29` |
| Candidate, built from branch commit `d359f00` (engine sources of every later commit of the branch are the same) | `vex-tt-bucket-d359f00.jar` | `3113a70bd1459109489a388b8111367bc3ff100c1c43f60cdace5d128991cd34` |

The width of the candidate is chosen per JVM by `-Dvex.tt.ways=<1, 2 or 4>`. The jar hash does not identify a width, so every record states its width flag in the stored command line. The `command` field of each `.meta.json` is the exact java command line as run, and `input_sha256` holds the SHA-256 of every file named on that line.

## Tools used

The experimental tools exist only in the annotated tag `archive/tt-bucket-width-qualification-20261211` (tip `45c7020`; the tool files are unchanged since `c544a99`), not on develop. `tools/TtWarmTableDriver.java`, `tools/tt-guarded-run.ps1` and `tools/tt_fen_sequences.py` are among them. The tools used were `tools/ReleaseComparisonHarness.java`, `tools/TtWarmTableDriver.java` (the version after the mate ended search fix; the first line for it in `SHA256SUMS.txt` is the superseded version and is expected not to match any run), `tools/tt-guarded-run.ps1`, `tools/native-bench-pairs.ps1` and `tools/bench_gate.py`. `SHA256SUMS.txt` lists the hashes of the two jars, the tools and the input files as they were copied into the run folder.

## Layout and naming

| Files | What they are |
|---|---|
| `bench-ref`, `bench-cand-noflag`, `bench-cand-w1`, `bench-cand-w2`, `bench-cand-w4` | `--bench 13` of the reference jar and of the candidate jar with no flag and with each width. `.out` is the bench output with the 31 per position node counts. |
| `sig-ref`, `sig-w1`, `sig-w2`, `sig-w4` | The signature of step 5, `ReleaseComparisonHarness` over `corpus.txt` (31 positions, depth 13, Hash 16): one TSV row per position. |
| `gate-pairs/` | Step 6, `tools/native-bench-pairs.ps1 -Pairs 7 -Depth 13 -MinFreeMiB 4096` over `variants.json` (reference, `w1`, `w2`, `w4`): `runs.json`, `summary.json`, `raw-runs.txt`, `preflight.json`, `jar-sha256.json`. It was judged with `bench_gate.py` for the five pairs of the plan. |
| `s0-counter-w<N>`, `s0-timing-w<N>` | Stage S0 smoke, the first sequence of `fens.txt` (`fens-s0.txt`), depth 6, Hash 16, a counter run and a timing run per width. Nothing here is a result. |
| `s1-warm-w<N>-d13-h<16 or 64>`, `s1-cold-w<N>-d13-h16` | Stage S1 counter runs (`-Dvex.nodeAccounting=true`), all three widths. |
| `s2-warm-w<1 or 4>-d<13 or 15>-h<H>`, `s2-cold-w<1 or 4>-d13-h<H>` | Stage S2 counter runs for the width that passed S1 (`w4`) and for `w1`. |
| `s2-timing-r<round>-h<16 or 64>-w<1 or 4>` | Stage S2 warm timing runs (`-Dttdriver.timing=true`, depth 13), five rounds, the order of the two widths alternated from round to round (`w1` first in rounds 1, 3 and 5). |
| `<name>.out`, `<name>.err`, `<name>.meta.json` | Standard output (the TSV), standard error (the CONFIG line, the TOTAL line, JVM warnings) and the run record of `tools/tt-guarded-run.ps1`: command, exit code, preflight reading, host free memory minimum during the run, the checks for an excluded desktop application (`excluded_app_before`, `excluded_app_during`, `excluded_app_after`), `discard` and input hashes. The tool wrote those three keys under names that named the application; they were renamed on 2026-12-20, values unchanged. |
| `fens.txt`, `fens-s0.txt`, `corpus.txt`, `variants.json` | Inputs. `fens.txt` is 6 sequences and 144 positions from the first 6 games of `docs/engineering/investigations/2026-11-27-manual-games/games` (plies 20 to 66, stride 2), made by `tools/tt_fen_sequences.py`. `corpus.txt` is the 31 position bench corpus. |
| `java-version.txt` | The `java -version` of the session (Zulu 21.0.10+7). |
| `attempt-1-driver-assertion/`, `attempt-2-tool-timeout/`, `attempt-3-wsl-restart/` | Incomplete attempts, kept as evidence. They carry no measurement result (below). |

## Valid runs and incomplete evidence

The record has 56 guarded runs, all with exit code 0 and none marked `discard` (the excluded desktop application was not running before, during or after any of them): 35 taken before the WSL restart of 2026-12-11 and 21 after it (the `w4` depth 15 Hash 256 counter run and the 20 timing runs). The bench, signature and gate runs are the other files above. The preflight of `tt-guarded-run.ps1` refused a start several times (mean host CPU of 18.6 to 44.3 percent against the limit of 15, with free memory above the floor); those refusals started no run and are not recorded as runs, and the start was retried with the same thresholds.

Incomplete attempts, none of which is used for any result:

- `attempt-1-driver-assertion/`: the first S0 attempt (width 1 and 2, counter and timing, exit code 1). The driver stopped at the last position of the first sequence, a forced mate in 3 that the search finds at depth 4, with "Incomplete search", because it accepted no search that ends before the requested depth. Fixed in `c544a99`, and S0 was repeated.
- `attempt-2-tool-timeout/`: the warm depth 15 Hash 16 `w1` run (`s2-warm-w1-d15-h16`) was cut by the time limit of the tool that launched it, and its java process was stopped by process id. Partial output only (no meta record). The run was repeated and its record is the one in the top folder.
- `attempt-3-wsl-restart/`: the warm depth 15 Hash 256 `w4` run (`s2-warm-w4-d15-h256`) was running when WSL was restarted to apply a new memory configuration, and its java process was stopped by process id first. Partial output only. The run was repeated after the restart.

## Host conditions

All runs: native Windows, `java` resolving to the Zulu 21.0.10+7 of the session, `--add-modules jdk.incubator.vector`, one search thread, contempt 0, one run at a time. Before the restart the minimum host free memory during a guarded run was 5,408 MiB and the highest preflight CPU mean was 13.5 percent. After it the minimum was 10,848 MiB and the highest preflight CPU mean was 6.3 percent. The restart applied `memory=12GB`, `swap=4GB`, `processors=16` and `autoMemoryReclaim=dropCache` to the WSL VM, which reads 11,959 MiB of memory afterwards. The gate thresholds were the same before and after: mean host CPU of at most 15 percent over 30 s and at least 4,096 MiB of free physical memory.
