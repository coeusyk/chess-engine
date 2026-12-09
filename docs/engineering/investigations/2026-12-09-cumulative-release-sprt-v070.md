# Cumulative strength SPRT: develop against the published v0.7.0 (2026-12-09)

This note records one native Windows SPRT of the develop build at `c2ea26d` against the published v0.7.0 jar. The preregistration below was written and committed before the first game (`1a48165`). The result is in section 4, taken from the run's own records.

## 1. Preregistration

**Engines.** NEW is develop `c2ea26d` (the merge of #460), built with `mvn -o -B -q -pl engine-core,engine-uci -am package -DskipTests` after the reactor test run on the identical tree (engine-core 887, engine-uci 156, chess-engine-api 44, engine-tuner 202 tests, 0 failures). Jar SHA-256 `fd70847988407953a9d1f83bf1efd57dcd7577cbe804b6ff23a57e8eea7763ee`. OLD is the `engine-uci-0.7.0.jar` asset of the v0.7.0 release, downloaded from the release and checked against its published `.sha256` file: `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`. The OLD jar is not a rebuild.

**Test.** `tools/sprt_linux.py` run by native Windows Python, chosen over `sprt.ps1` because only the Python launcher has the graceful stop (`tools/match_stop.py`). `-sprt elo0=0 elo1=5 alpha=0.05 beta=0.05`, so the LLR bounds are -2.944 and +2.944. H0: NEW is no stronger than OLD (0 Elo). H1: NEW is stronger by 5 Elo. A positive Elo means NEW is stronger. The cap is `-games 10000`. Reaching the cap or the hard stop without a boundary is recorded as inconclusive, as the strength testing policy requires, and its interim numbers are not read as support for either hypothesis.

**Conditions.** 5+0.05, one thread per engine, concurrency 6, `-repeat` (each opening played twice with colours reversed), `tools/noob_3moves.epd` (SHA-256 `2011193b...3347`), random opening order with `-srand 20261209`, a seed fixed before the run. Both sides get the same option list: Hash 16, PawnHashSize 1, MultiPV 1, Contempt 0, OwnBook false, SyzygyOnline false, EvalType Classical. These are the options of the 2026-12-03 v0.6.0 release comparison. The validity rules are those of `tools/match_validation.py` (#181, #319): only `COMPLETE_BOUNDARY` or `COMPLETE_CAP` is a finished result, and a stopped run that validates is an interrupted run with its evidence kept.

**Host.** One preflight through `tools/run_with_monitor.py`: 30 one-second samples of the Windows counters, mean CPU at most 15 percent, free host memory at least 8,192 MiB at every sample. A failed preflight is recorded as a blocker. It is not retried in a loop, and the floor is not lowered. The host is sampled every 30 s during the run. No other match runs at the same time, native or WSL.

**Stop rules.** A watcher writes the stop file of the match log 7 hours (25,200 s) after the first game, if the SPRT has not reached a boundary or the cap by then. The launcher then stops Cute Chess gracefully, validates the archive and exits with status 2.

**Prediction.** At 1,500 games an hour the 10,000 game cap needs about 6.7 hours, so the cap and the 7 hour stop are close. The policy's approximation gives about 47,600 / |theta - 2.5| games to a decision: a true gain of +20 Elo decides in about 2,700 games, +10 in about 6,300, and anything between about -2 and +7 Elo is likely to reach the cap without a boundary.

## 2. What the candidate contains

The candidate is develop as merged. Every change to `engine-core/src/main` or `engine-uci/src/main` since v0.7.0 came in through an approved merge with its own gate or strength evidence. Nothing outside develop was added and nothing in develop was removed.

| Merge | Change | Evidence recorded in the PR |
|---|---|---|
| #417 | fail-closed `--param-overrides` | option handling only, no search or evaluation path change |
| #419 | no prune of a sole legal capture on a stale score | native time to depth, same nodes, PASS |
| #420 | prune before making the move | native time to depth 13, ratio 0.944, same nodes (4,466,430) |
| #421 | clock read once in 1,024 stop polls | ratio 0.981, same nodes |
| #425 | direct legal move filtering | native time to depth 13, ratio 0.854, same nodes |
| #427 | soft limit no longer stops the first iteration | native time to depth 13, same nodes |
| #431 | static exchange evaluation from bitboards | native time to depth 13, ratio 0.885 |
| #434 | square-indexed piece lookup (entered develop through the #438 integration merge) | the Flux cumulative comparison, section 3 |
| #436 | fail-closed search feature switches | default search unchanged |
| #438 | warm-up at `isready`, hard limit enforced inside depth 1 | same nodes |
| #448, #451 | bare `go` searches until `stop`; `go mate N` | UCI command handling |
| #452 | named search constants in the override file | default equivalence, native time to depth gate |
| #453 | a PV node no longer takes an exact table cutoff inside its window | native time to depth median ratio 0.991; non-regression SPRT [-10, 0] on qualified WSL2, H1 accepted after 1,280 games |
| #460 | isolated and doubled pawn terms as parameters | bench 4,439,253 nodes on both builds, identical signature, native ratio 1.0156, PASS |

#453 is the only change in the list that alters the search tree at fixed depth. At depth 13 the 31 position bench searches 4,466,430 nodes on v0.7.0 and 4,439,253 on develop.

## 3. Throughput, from the Flux measurement

The Flux comparison of 2026-12-07 (`dev-entries/phase-23.md`, records in `2026-12-07-square-indexed-piece-lookup-data/MANIFEST.md`) timed the published v0.7.0 jar against develop `e0db9ad` plus the square-indexed lookup of #434, natively, in the same rounds, on identical search trees (4,466,430 nodes at depth 13 and 36,863,295 at depth 16). The paired time ratios were 0.639 at depth 13 and 0.626 at depth 16, so that build reaches a fixed depth 1.565 times as fast as v0.7.0 at depth 13 and 1.597 times as fast at depth 16. The paired NPS ratios on the same trees were 1.564 and 1.599. A cumulative speed figure of 1.24x reported earlier for this comparison does not match these measurements and is withdrawn.

The ratios belong to the build that Flux measured, which predates #453. #453 changes the tree, so the 1.565x and 1.597x figures are not a throughput claim about the candidate of this SPRT. #453 was measured on its own against its develop parent: native time to depth 13 median ratio 0.991 (`2026-12-08-pv-node-tt-gate-data`). The two measurements are not combined into one number here. The candidate's own time to depth against v0.7.0 was not measured.

## 4. Result

H1 was accepted. The SPRT reached the upper bound after 439 finished games: LLR 2.95 against +2.944. The launcher's validation state is `COMPLETE_BOUNDARY`.

| Item | Value |
|---|---|
| NEW (develop `c2ea26d`) against OLD (v0.7.0) | 200 wins, 76 losses, 163 draws over 439 games, score 64.1 percent |
| Elo of NEW (Cute Chess) | +100.9 +/- 26.2, LOS 100.0 percent, draw ratio 37.1 percent |
| Pairs | 219 complete colour-reversed pairs, 1 opening whose twin was in flight at the boundary, 0 abandoned games. 5 games were still running when the boundary was reached and carry no result (`*`), as the validator notes |
| First game, end | 17:08:16Z, match finished 17:25:27Z (17.2 min). The 10,000 game cap and the 7 h stop were far away; the stop watcher never fired |
| Host | preflight mean CPU 3.10 percent, free host RAM minimum 14,174 MiB against the 8,192 MiB floor, passed at the first and only attempt. During the run (33 samples): mean CPU 41.5 percent, free host RAM at least 10,963 MiB, no swap |
| Platform (`provenance.json`) | Windows 11, Python 3.13.8, `wsl: false`, Cute Chess 1.5.1, Java 21 |

Reading of the result. The test was preregistered to tell 0 Elo from +5, and it accepted +5 against 0 in 439 games, far faster than the roughly 2,700 games predicted for a +20 Elo gain. The estimate of +100.9 +/- 26.2 Elo is large and its interval is wide. The SPRT supports the claim that develop is stronger than the published v0.7.0 at 5+0.05 with one thread. An SPRT that stops early on a boundary overstates the effect on average, so the point estimate is not the size of the gain. No game was lost on time, ended by an illegal move or by a disconnect. The 444 endings in `match.log` are 270 adjudicated wins, 6 mates, 163 draws (repetition 116, adjudication 23, fifty moves 13, insufficient material 10, stalemate 1) and the 5 games in flight. The candidate holds every change of section 2. Besides the roughly 1.5 times faster search measured by Flux (section 3) and the #453 PV change, #427 and #438 change timed play (the first iteration's soft limit, warm-up at `isready` and the hard limit inside depth 1) without changing fixed-depth trees. This match cannot separate the contributions of any of these changes.

Two records need a note:

- `provenance.json` carries `authoritative: false` with the reason "The Linux/WSL launcher is not qualified for authoritative SPRTs". Section 5 shows that this classification is wrong for this run. The committed record is kept as it was written.
- The light PGN post-processing pass failed (`ModuleNotFoundError`) because the run folder's copy of the tools lacked one module. The launcher records that pass as separate from the verdict, and the validation state is unaffected.

Records: `2026-12-09-cumulative-release-sprt-v070-data/` (`MANIFEST.md`, `SHA256SUMS`).

## 5. Native execution and the `authoritative: false` record

Checked on 2026-12-09 against the release-testing rules: CLAUDE.md section 6 (SPRTs and release comparisons on native Windows) and the launch checklist of `docs/engineering/strength-testing-policy.md`. The match was not rerun for this check.

| Requirement | Evidence |
|---|---|
| Native Windows, not WSL | `provenance.json`: `platform.system` Windows, release 11, AMD64, `wsl: false`, `wsl_distro` null. The launcher ran under Windows Python 3.13.8, Cute Chess was the Windows build 1.5.1 (`cutechess-cli.exe`, SHA-256 `8889f9582dc688c567704cf083f6025baf77f791cde903698c70b3420caf5d7e`, hashed after the run), and the engines ran on the Windows Zulu JDK (`openjdk version "21.0.10" 2026-01-20 LTS`, read after the run) |
| Launcher identity | `launcher.sha256` `78d3f513334e00b9...` equals `tools/sprt_linux.py` at develop `c2ea26d`. The helper modules it loads (`match_validation.py`, `nnue_preflight.py`, `match_stop.py`) are byte-identical to `c2ea26d` as well |
| Which engine is new, the test, the cap | the prepared argument manifest (hash `81b57eaa...` in both provenance records): first `-engine` NEW, `-sprt elo0=0 elo1=5 alpha=0.05 beta=0.05`, `-games 10000` |
| Identities | both jar SHA-256, book SHA-256, `-srand 20261209`, identical option lists (section 1) |
| Unchanged constraints | concurrency 6, Threads=1, 5+0.05, `-repeat`, Hash 16 |
| Host gate | one preflight, mean CPU 3.10 percent, free host memory 14,174 MiB against 8,192, passed |
| One match at a time | SPSA stage 3 ended at 17:02:12Z and the Texel rerun at 17:04:44Z (an offline job, no match). The SPRT preflight record is stamped 17:08:07Z, after its 30 one-second samples, and the match ended at 17:25:27Z (wrapper exit 17:25:37Z). The preflight record of SPSA stage 4 is stamped 17:26:37Z |
| Valid completion | `COMPLETE_BOUNDARY` from `match_validation.py` |

Every native qualification requirement was met, so the run is a native Windows SPRT in the sense of section 6. The `authoritative: false` value came from a constant in `sprt_linux.build_provenance`, written when the launcher was meant only for Linux and WSL, and the record ignored the platform it had just recorded. `fixed_count_match.py` and `external_match.py` already set the flag from the platform. The launcher now does the same (native Windows and not WSL means authoritative), and `test_authoritative_follows_the_platform_native_windows_only` covers the four platform cases. That test fails against the old constant.

Two provenance gaps of this launcher on Windows, recorded and not fixed here. `java_version_line` holds the `NOTE: Picked up JDK_JAVA_OPTIONS` line that the JVM prints before its version when that variable is set, so the Java version is taken from the host check above. `sprt_linux.py` does not hash the Cute Chess binary (`fixed_count_match.py` does), so its hash is the post-run reading above.
