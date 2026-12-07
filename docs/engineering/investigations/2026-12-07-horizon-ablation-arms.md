# Horizon ablation (#412): runnable arms, offline checks and launch configuration

Phase 23. 2026-12-07. This note turns the selected ablations of [2026-12-07-horizon-ablation-preparation.md](https://github.com/coeusyk/chess-engine/blob/3fee5c8/docs/engineering/investigations/2026-12-07-horizon-ablation-preparation.md) (branch `research/horizon-ablation-prep`, commit 3fee5c8, not merged) into configurations that can be launched, now that the switches of PR #436 exist. Nothing in it was played: no match, SPRT, Cute Chess run, tuning run or native benchmark was started. Every number is from an offline fixed-depth run on WSL2 and is labelled with its source.

Files, all under `docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/`:

| File | Content |
|---|---|
| `arms.json` | The arms: name, switch keys, tier, feature number of the preparation note, the jar, the echo order, the placebo arms. The single source for the other files. |
| `arm_offline_checks.py` | The offline check runner (handshake, depth 13 harness, `--bench`, `SearchRegressionSuite`, mate suite and perft), with a wall-clock budget per step and the shared host lock around every Java and Maven command. |
| `arm_commands.py` | Prints the exact SPRT or fixed-count command of every arm from `arms.json`. It launches nothing. |
| `bench-corpus.txt` | The 31 FENs of `BenchRunner.BENCH_FENS`, one per line (the `corpus.txt` the preparation note could not find). Checked equal to the source. |
| `placebo-tempo16.txt`, `placebo-tempo18.txt` | Override files of the two placebo arms of the fixed-depth protocol. |
| `offline/` | Raw results of the offline checks (`offline-results.jsonl`, `offline-results.md`, `node-ratios.tsv`, `jar.json`). |

## 1. The arms

Every arm is the same jar as the default arm plus one JVM property, `-Dvex.off=<keys>` (comma separated, no spaces, keys matched exactly). The jar is `engine-uci/target/engine-uci-0.7.0.jar`, built with `mvn -o -pl engine-core,engine-uci -am package -DskipTests` from the switch branch. Two arms of one experiment must use byte-identical jars, so the SHA-256 of the jar is part of every run record. The default arm is the same jar with no property. An engine started with a key that is not on the list stops with `error: ...` and status 2, and with a non-empty list it prints `info string search switches off: <keys in fixed order>` in reply to `uci` and at the start of `--bench`. Only `arm_offline_checks.py` compares that line with the keys of an arm. The match launchers do not read it, so a `uci` echo check of the arm (the line must list exactly the keys of the arm, and no line for the default) is a launch precondition that is run by hand before each screen. No launcher code does it.

| Arm | Property | Tier | Feature (preparation note) | What is off |
|---|---|---|---|---|
| `nmp` | `-Dvex.off=nmp` | core | 5 | null move pruning |
| `rfp` | `-Dvex.off=rfp` | core | 2 | reverse futility pruning (also `-Dvex.rfp=off`) |
| `razoring` | `-Dvex.off=razoring` | core | 3 | razoring, on its own flag (the bundle flag still gates RFP) |
| `futility` | `-Dvex.off=futility` | core | 4 | futility pruning of quiet moves at depth 1 and 2 |
| `lmp` | `-Dvex.off=lmp` | core | 6 | late move pruning (also `-Dvex.lmp=off`) |
| `lmr` | `-Dvex.off=lmr` | core | 8 | late move reductions |
| `see_prune` | `-Dvex.off=see_prune` | core | 7 | losing capture pruning at depth 2 or less (quiescence SEE and the pawn push extension stay on) |
| `singular` | `-Dvex.off=singular` | core | 9 | singular extension, verification search and extra ply |
| `check_ext` | `-Dvex.off=check_ext` | core | 10 | check extension |
| `aspiration` | `-Dvex.off=aspiration` | supplementary | 16 | aspiration windows |
| `corr_hist` | `-Dvex.off=corr_hist` | supplementary | 15 | correction history, read and update |
| `quiet_hist` | `-Dvex.off=quiet_hist` | supplementary | 13 | quiet history reward and malus (killers stay) |
| `q_delta` | `-Dvex.off=q_delta` | supplementary | 18 | quiescence delta pruning |
| `q_see` | `-Dvex.off=q_see` | supplementary | 19 | quiescence SEE filter |
| `grp_rfp_nmp` | `-Dvex.off=rfp,nmp` | interaction | 2 and 5 | RFP and null move together |
| `grp_razoring_futility` | `-Dvex.off=razoring,futility` | interaction | 3 and 4 | razoring and futility together |
| `grp_futility_lmp` | `-Dvex.off=futility,lmp` | interaction | 4 and 6 | futility and late move pruning together |

The three interaction arms exist because the preparation note (section 2, interactions) shows that the single arms are partly masked by a neighbor that takes over the same nodes: null move behind RFP at depth 4 to 6, futility behind razoring (margins 300 and 600 against 150 and 300), and late move pruning ahead of futility in the move loop. A group arm answers "what do the two features do together" and the single arms answer "what does each add on top of the other"; an effect that appears only in the group arm is an interaction and is reported as one. They are optional and are not part of the core ranking.

Two placebo arms belong to the fixed-depth protocol of the preparation note (section 5) and are not search switches: `tempo16` and `tempo18` pass `--param-overrides` with `TEMPO=16` or `TEMPO=18` as a program argument of the jar (production 17). They perturb the tree without touching a search feature and give the base rate of leader changes. They need the fixed-depth driver, see section 5.

## 2. Offline checks

Source: `offline/591f5ea6c19d/` (named by the first 12 hex digits of the jar's SHA-256), produced by `arm_offline_checks.py run`. Jar: `engine-uci-0.7.0.jar` built from commit b3d5e33, which is the switch branch of #436 at 6c8197d (it contains the exclusivity tests and the `q_see` fix of d945aca, and develop 72bfd58) plus the launcher change of this branch, which touches no engine file. SHA-256 `591f5ea6c19dc364378a337eedfb03125ea109f23f036d6b3f39c4e532024ee7`. Host: WSL2, one JVM per step, the shared host lock held per arm, nothing else of this work running. All numbers are measured, except where marked.

The same run was made earlier on the jar of the switch branch at d945aca before develop was merged into it (SHA-256 `72fe47f1e44a9b6041696741d924535260f29c139751e7e46133f42bcac4b7ed`). Nodes, quiescence nodes, leading moves, scores, evaluated totals, `SearchRegressionSuite` and mate suite counts are identical on every arm and position between the two jars, as expected for a merge that changes the timed path only. The time ratios are not: the same arm differed by up to 0.06 between the two runs (`corr_hist` 1.053 and 1.113, `q_delta` 1.014 and 1.050), which is the noise of a one JVM, WSL2 timing and is the reason the time column is indicative only. The table below is the later run.

**Budgets.** Wall-clock limit per step, counted from the moment the lock is held: handshake 120 s, depth 13 harness 900 s, `--bench` 600 s, `SearchRegressionSuite` 1,500 s, mate suite 1,500 s, the Maven control 900 s. Longest steps observed: harness 210 s and `--bench` 216 s (both `lmr`, the largest tree), mate suite 414 s, and no other harness or `--bench` step above 121 s. No step reached its limit. The 17 arms took about 1 hour of lock time together (the default arm is extra).

**What each step checks.**

- *Handshake.* The `uci` reply of every arm carries exactly the expected `info string search switches off: ...` line and `uciok`, and the default reply carries no such line. 17 of 17 arms and the default pass. The `--bench` output of every arm starts with the same echo (17 of 17).
- *Perft.* The switches are read only by `Searcher`, so perft cannot depend on them. `PerftHarnessTest` (5 tests) passed with no property and with all 14 keys off.
- *Property reaches the Maven test JVM.* A deliberately unknown key (`-Dvex.off=bogus`) given to Maven stops the test JVM with `unknown key 'bogus'`, so the property of an arm is seen by the suites. Passed.
- *Default equivalence.* The default arm's 31 position signature at depth 13, hash 16, is equal to `sig-v070.tsv` on all 31 rows (index, depth, move, score, nodes, qnodes, tt_hits, pv), 4,466,430 nodes. The `--bench` default node count is 4,466,430 as well.
- *Dead arm check.* No arm is dead: every arm changes the node count on at least 28 of the 31 positions (`see_prune` and `q_delta` 28, `nmp`, `lmp`, `q_see` 29, all others 31).
- *`SearchRegressionSuite`* (`-Psearch-regression`, 3 tests: depth stability, WAC pass rate, SEE blunder gate) ran without error and passed in every arm: WAC 20 of 20 at depth 7, depth stability 0 flips in 20.
- *Mate suite* (`mate_2_3_50.epd`, the set of #419 and `mate-depth8.tsv`, 50 positions, depth 8, solved by move or by a mate score within the distance; the test run with its minimum pass rate set to 0 so that it only counts).

| Arm | Nodes, 31 positions, depth 13 | Ratio to default | Per position ratio: geometric mean (min, max), positions above 1 | Quiescence nodes ratio | Evaluated total ratio (`--bench`) | Time ratio (harness) | Mate suite solved |
|---|---|---|---|---|---|---|---|
| default | 4,466,430 | 1.000 | - | 1.000 | 1.000 | 1.000 | 42 of 50 |
| `nmp` | 8,205,316 | 1.837 | 1.712 (0.70, 7.77), 26 | 1.550 | 2.303 | 1.822 | 45 |
| `rfp` | 17,403,105 | 3.896 | 2.611 (0.85, 12.24), 26 | 3.930 | 1.689 | 3.224 | 41 |
| `razoring` | 5,581,834 | 1.250 | 1.214 (0.44, 2.23), 21 | 1.040 | 1.093 | 1.156 | 40 |
| `futility` | 4,372,369 | 0.979 | 0.959 (0.57, 1.69), 14 | 1.031 | 0.997 | 0.965 | 42 |
| `lmp` | 4,661,638 | 1.044 | 1.032 (0.45, 2.03), 16 | 2.280 | 1.519 | 1.315 | 41 |
| `lmr` | 101,257,788 | 22.671 | 12.276 (1.13, 87.70), 31 | 18.818 | 19.436 | 21.142 | 42 |
| `see_prune` | 4,701,354 | 1.053 | 1.021 (0.50, 1.71), 15 | 1.286 | 1.051 | 1.134 | 40 |
| `singular` | 3,584,058 | 0.802 | 0.787 (0.36, 1.47), 9 | 0.732 | 0.828 | 0.815 | 42 |
| `check_ext` | 2,925,500 | 0.655 | 0.630 (0.18, 1.43), 7 | 0.763 | 0.658 | 0.727 | 37 |
| `aspiration` | 4,523,595 | 1.013 | 0.942 (0.30, 3.22), 14 | 1.134 | 0.979 | 1.026 | 41 |
| `corr_hist` | 4,829,390 | 1.081 | 1.071 (0.60, 2.00), 18 | 1.218 | 0.988 | 1.113 | 41 |
| `quiet_hist` | 5,289,944 | 1.184 | 1.178 (0.49, 2.87), 23 | 1.282 | 1.125 | 1.124 | 42 |
| `q_delta` | 4,386,793 | 0.982 | 0.961 (0.41, 2.26), 13 | 1.172 | 1.004 | 1.050 | 40 |
| `q_see` | 4,383,708 | 0.981 | 0.966 (0.41, 1.56), 17 | 2.923 | 0.975 | 1.341 | 42 |
| `grp_rfp_nmp` | 70,997,526 | 15.896 | 8.850 (0.99, 43.02), 30 | 12.549 | 6.886 | 12.003 | 43 |
| `grp_razoring_futility` | 5,282,287 | 1.183 | 1.158 (0.55, 3.32), 21 | 1.150 | 1.105 | 1.143 | 39 |
| `grp_futility_lmp` | 4,851,465 | 1.086 | 1.072 (0.53, 1.93), 20 | 2.615 | 1.808 | 1.494 | 40 |

The per position node ratios of every arm against the default are in `offline/591f5ea6c19d/node-ratios.tsv`, and the raw per position nodes, quiescence nodes, table hits, moves, scores and times in `offline-results.jsonl`. The time ratio is the sum of the per position search times of one JVM that had searched the whole corpus once at depth 10 before the timed pass, on WSL2, and is indicative only: native timing and the paired gate are not replaced by it. The `--bench` node count of every arm equals its harness node total, which is a consistency check of the two runs.

**Reading of the table, with its limits.** These are the 31 bench positions at depth 13, not the 34 external-loss positions at depth 16, so none of it assigns a tier of the preparation note, and a nodes ratio is not a strength statement.

- Three single arms are large at this depth: `lmr` (22.7 times the nodes, 21.1 times the time), `rfp` (3.9 times the counted nodes, 1.7 times the evaluated total) and `nmp` (1.8 times the nodes, 2.3 times the evaluated total). They are the only single arms that meet the screening conditions of Tier C on these positions (geometric mean node ratio at least 1.25, a ratio above 1 on at least 75 percent of the positions, evaluated total ratio at least 1.10). `razoring` comes closest and misses all three (1.214, 21 of 31 positions, 1.093), and `quiet_hist` misses two (1.178, 23 of 31, 1.125). Whether the same holds at depth 16 on the X1 positions is what the fixed-depth measurement is for.
- The counted node figure and the evaluated total diverge as the preparation note expected. `rfp` is 3.9 times in counted nodes and 1.7 times in evaluated nodes. `lmp` is 1.04 times in counted nodes and 1.5 times in evaluated nodes and 1.3 times in time. `q_see` moves 2.9 times the quiescence nodes for 0.98 times the counted nodes.
- The interaction the note describes is large: null move and RFP off together cost 15.9 times the nodes, against 3.9 and 1.8 times alone (the product of the two single ratios is 7.2). Null move masks RFP and the reverse holds. `grp_razoring_futility` (1.18) and `grp_futility_lmp` (1.09) show no large interaction at this depth.
- Five arms (`singular`, `check_ext`, `futility`, `q_delta`, `q_see`) give a smaller counted tree with the feature off at this depth. That is a cost ratio only, and says nothing about the quality of the lines they stop searching. `check_ext` solves 5 fewer of the 50 mate positions at depth 8 (37 against 42 for the default); `nmp` solves 3 more (45 against 42). The records hold counts, not position sets, so which positions differ is not recorded. The mate counts are fixed-depth pass counts of one search per position and are not a comparison of strength.
- Every arm changes the leading move on 6 to 10 of the 31 positions at depth 13 (the default leaves 0 by definition) and the score on 24 to 31. There is no placebo arm at this stage, so this is not read as a decision effect: it is the base rate that the placebo arms of the fixed-depth protocol exist to measure.

## 3. Launch configuration of the strength screens (nothing launched)

The preparation note defines #412 as a fixed-depth measurement and fixes its decision rules on node ratios and leader changes (its sections 5 and 7). A strength screen is an addition to that measurement: it asks, per arm, whether removing the feature costs playing strength at a realistic time control, which the fixed-depth ratios cannot show. The screens use the existing drivers and one frozen set of settings, so that every arm differs from the baseline in nothing but its property.

| Setting | Value | Source |
|---|---|---|
| Both sides | the same jar bytes, SHA-256 recorded in the provenance of each run | the arm design, section 1 |
| NEW | the jar with the arm's `-Dvex.off=<keys>` | `arms.json` |
| OLD (baseline) | the same jar, no property, which is the default arm | `arms.json` |
| Content of the baseline | develop `72bfd58` (which includes #427, the first iteration time limit, and #433) plus the switch commits of #436, which has merged that develop. The default arm reproduces the 31 position signature of v0.7.0 on all rows (section 2), so the default arm is the same search as develop at fixed depth. If develop moves before a launch, the switch branch is brought up to date, the jar rebuilt and section 2 repeated. The comparison itself does not depend on this, because both sides run one jar. | `git log` |
| Drivers | `tools/sprt_linux.py` (WSL2, Threads=1, recorded as "WSL, qualified") or `tools/sprt.ps1` (native Windows), both with the new opt-in JVM argument option (section 4). `tools/fixed_count_match.py` takes the same option for a fixed game count. | CLAUDE.md section 6 |
| Time control | 10+0.1 | Phase 23 probe control; the qualified WSL2 runs used 5+0.05 |
| Engine settings | Threads=1, Hash=16, EvalType=Classical on both sides, concurrency 6 | WSL2 qualification record, Phase 23 gates |
| Openings | `tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd` (tracked copy, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, equal to the ignored `tools/noob_3moves.epd`), random order, colours swapped for every opening by the drivers' `-repeat` | existing launchers |
| Opening seed | 4120001, the same for every arm, so all arms see the same opening sequence | `-srand` of the launchers |
| Adjudication | the launchers' own (resign at 400 cp for 5 moves, draw below 10 cp from move 40 for 8 moves), unchanged | existing launchers |
| SPRT bounds | elo0 = -10, elo1 = 0, alpha = beta = 0.05, game cap 20,000 | this note |
| One match at a time | yes, including a WSL job beside a native one | CLAUDE.md section 6 |
| Launch precondition: arm echo | before each screen, `uci` is sent by hand to the exact jar with the arm's property, and the reply must contain `info string search switches off: <keys of the arm>` before `uciok`. The default arm must print no such line. The launchers do not read this line, so nothing else in the run proves that the property took effect. No launcher code does this check. | section 1 |

**What the bounds test.** NEW is the arm (feature off) and OLD is production. H0 is "removing the feature costs 10 Elo", H1 is "removing it costs nothing". Acceptance of H0 means the feature earns its keep at that bound, and acceptance of H1 means no cost was detected, which makes the feature a candidate for removal or for a retune of its constants. A run that reaches the cap is inconclusive and is reported with its Elo estimate and interval and its final LLR, and not as either outcome. The bounds are a screening choice and not derived from any measured effect size: no cost of any of the arms has been measured, and the expected number of games per arm is not estimated here. Large effects (null move, RFP and LMR are expected to be large, which is an assumption) should end early at H0. Features with a small true effect will run toward the cap. The nine core arms are screened one by one and each verdict is per arm, so no multiple comparison correction is applied (`BonferroniM` stays 1); an owner who wants a family level claim sets `--bonferroni-m 9`.

**How the screens relate to the preparation note.** The tiers C and D, the placebo gate and the group rules of its section 7 are decided from the fixed-depth measurement and are not changed by a strength screen. A screen result is reported next to the tier of the same feature. A Tier C feature whose screen accepts H1 is the clearest candidate for a retune, and a feature whose screen accepts H0 and which is also Tier D is the clearest case of a feature that matters on the external-loss positions. No other combination rule is fixed in advance.

Commands. `arm_commands.py --driver linux|ps1|fixed [--arms a,b] [--tier core] [--jar PATH] [--run-dir DIR]` prints the line of every arm (17 lines per driver, `<JAR>` and `<RUN_DIR>` when not given). The line of the `lmp` arm for each driver, as printed, is:

```
python tools/sprt_linux.py --new <JAR> --old <JAR> --new-jvm-arg=-Dvex.off=lmp --tag horizon-lmp --elo0 -10 --elo1 0 --alpha 0.05 --beta 0.05 --tc 10+0.1 --concurrency 6 --engine-threads 1 --max-games 20000 --openings-file tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd --opening-order random --seed 4120001 --new-option Hash=16 --old-option Hash=16 --new-option EvalType=Classical --old-option EvalType=Classical --log-path <RUN_DIR>/lmp.log --pgn-path <RUN_DIR>/lmp.pgn --provenance-path <RUN_DIR>/lmp.provenance.json

.\tools\sprt.ps1 -New <JAR> -Old <JAR> -NewJvmArgs '-Dvex.off=lmp' -Tag horizon-lmp -Elo0 -10 -Elo1 0 -Alpha 0.05 -Beta 0.05 -TC 10+0.1 -Concurrency 6 -EngineThreads 1 -MaxGames 20000 -StrictInputs -OpeningsFile tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd -OpeningOrder random -Seed 4120001 -NewOptions 'Hash=16','EvalType=Classical' -OldOptions 'Hash=16','EvalType=Classical' -LogPath <RUN_DIR>/lmp.log -PgnPath <RUN_DIR>/lmp.pgn

python tools/fixed_count_match.py --new <JAR> --old <JAR> --new-jvm-arg=-Dvex.off=lmp --games 4000 --seed 4120001 --tc 10+0.1 --concurrency 6 --engine-threads 1 --openings-file tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd --opening-order random --new-option Hash=16 --old-option Hash=16 --new-option EvalType=Classical --old-option EvalType=Classical --log-path <RUN_DIR>/lmp.log --pgn-path <RUN_DIR>/lmp.pgn --provenance-path <RUN_DIR>/lmp.provenance.json
```

The `sprt_linux.py` and `fixed_count_match.py` lines were checked with `--prepare-only` against a stand-in executable for Cute Chess (which is not started by that mode) and produce the argument array with `arg=-Dvex.off=lmp` between `arg=jdk.incubator.vector` and `arg=-jar` on the NEW side only. The `sprt.ps1` line is typed at a PowerShell prompt in the project root (with `pwsh -File` the comma separated option lists arrive as one string) and has not been run. The fixed-count line is the alternative to an SPRT when an effect estimate is wanted instead of a verdict (4,000 games is the count of the #260 characterization). `<RUN_DIR>` is outside the tracked tree or ignored, because a run folder is evidence that belongs in its own evidence PR.

Suggested order if the screens are approved: the core arms first, in the order of the fixed-depth cost ranking once it exists, then the supplementary arms, then the interaction arms only if the single arms leave an interaction question open. A screen is stopped when its verdict is reached, and `tools/match_stop.py` handles an early stop of a `sprt_linux.py` run.

## 4. Change to the drivers

None of the launchers could pass a JVM system property to one engine: `sprt.ps1`, `sprt_linux.py` and `fixed_count_match.py` build `cmd=java arg=--add-modules arg=jdk.incubator.vector arg=-jar ...` and the only per engine inputs were UCI options, while the switches are JVM properties by design (a UCI `setoption` for an unknown name is ignored). `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS` reach both engines alike. The launchers therefore gained an opt-in option, with the default arguments unchanged:

- `tools/sprt_linux.py` and `tools/fixed_count_match.py`: `--new-jvm-arg=-Dname=value` and `--old-jvm-arg=-Dname=value`, repeatable. The `=` form is required for a value that starts with `-`.
- `tools/sprt.ps1`: `-NewJvmArgs` and `-OldJvmArgs`, string arrays.
- The argument is placed between `arg=jdk.incubator.vector` and `arg=-jar`. Anything that is not a `-Dname=value` with a non-empty name, a non-empty value and no whitespace of any kind (tabs and newlines included) is refused before launch, so a typo cannot become another JVM flag. `sprt_linux.py` and `fixed_count_match.py` share one check (tested in Python). `sprt.ps1` applies the same rule with `-cnotmatch '^-D[^=\s]+=\S+\z'` (case sensitive, anchored with `\z` so that a trailing newline cannot pass), and that side is covered only by a static test of its text, because `pwsh` is not available here. The given arguments are part of the Cute Chess argument array and so of the argument manifest and its hash, and the provenance record lists them under `new_jvm_args` and `old_jvm_args` only when given.
- With no JVM argument the argument array is token for token the former one. Checked by the existing differential tests of `tools/tests/test_sprt_linux.py` (the golden list, and the builder against the argument statements of `sprt.ps1`, whose parser was extended for the two new variables) and by new tests in `tools/tests/test_sprt_linux.py` and `tools/tests/test_fixed_count_match.py`.

The `sprt.ps1` change was not run: `pwsh` is not installed on this host, so the differential test against the real script is skipped here and the new statements are checked only by the static parser test. A `-PrepareOnly` run on the native host, with and without `-NewJvmArgs`, is the check still to be done there.

## 5. Fixed-depth protocol (the measurement of #412 itself)

The arms above are what the fixed-depth protocol of the preparation note needs for its stages 1 and 2 (patched jar, `--bench 13` per arm) and, with the two placebo arms, for the leader change base rate. The stage 0 arms of that note (`rfp` and `lmp` on the pinned v0.7.0 jar through `-Dvex.rfp=off` and `-Dvex.lmp=off`) need no new jar and no switch branch. What is still missing for the 34 position runs is the driver of section 5 of the note (`ablation_probe.py` and `ablation_summarize.py`: jar identity, per run arm definition with `-D` flags and program arguments, the echo handshake that refuses a mismatch, `hashfull`, per arm stop rules, a Linux host gate). It was not written here; its arm definitions are `arms.json`. No fixed-depth search of the 34 X1 positions was run, since that is the measurement whose compute window needs approval.

## 6. Corrections to the preparation note

Checked against the source of #436 and against runs on this host. Items 1 to 6 are changes of status since the note was written and items 7 to 10 are inconsistencies.

1. **Switch reach.** The note counts 2 of the 9 core arms as usable from the jar and 7 as needing work. With #436 all 14 arms (the 9 core and the 5 supplementary ones) have a key in `-Dvex.off`, and `rfp` and `lmp` also keep their older spelling.
2. **Fail open is closed.** The note records `-Dvex.rfp` and `-Dvex.lmp` as failing open. In #436 any value other than `on` or `off` stops startup. The comparison of the value ignores case, as it did before (`OFF` and `On` are accepted for the three older properties), while the keys of `vex.off` are matched exactly. The note's wording "accept only `on` or `off`" is therefore true up to case. Whether case should be rejected as well is not decided.
3. **`corpus.txt`.** The 31 FEN list the note could not locate is committed as `bench-corpus.txt` in the data folder and is checked equal to `BenchRunner.BENCH_FENS` line by line.
4. **Evaluated total.** The note (section 9) did not know whether `--bench` still prints it. It does: the default `--bench` prints `PV evals` and `Cut evals`, and the runner uses their sum (section 2 gives the default arm's value).
5. **Startup errors.** The note (section 9) did not know whether `BenchMain` and `UciApplication` can fail with a named key. Both do in #436 (status 2, `error: ...` on stderr); on this host `-Dvex.of=lmr` printed `error: unknown property -Dvex.of (allowed: ...)` and exited with status 2, and `-Dvex.off=lmr,nmp` printed `info string search switches off: nmp,lmr` before `uciok`.
6. **Mate suite.** The note's tactical set for #419 is the 50 position mate suite `engine-core/src/test/resources/tactical/mate_2_3_50.epd` (`MateDump.java` and `mate-depth8.tsv` of the Flux data folder use it at depth 8). The offline checks use the same set at depth 8.
7. **No driver could give one engine a property.** The note's driver section covers `x1_probe.py` only. The match launchers had no per engine JVM argument, which blocked every game based screen (section 4).
8. **Third `q_see` site.** The note lists two quiescence SEE filter sites (2270 and 2319). A review of #436 found a third, `shouldIncludeInQuiescence`, which the first version of the switch did not cover. Commit d945aca of the switch branch closes it. The results of section 2 are measured on a jar that contains that commit.
9. **Exclusivity was not shown.** The note asks for a test per key that shows the key changes the tree. The first version of #436's test showed that each key changes the tree and zeroes its own counter, which does not show that it leaves every other feature alone. Commit d945aca adds `SearchSwitchExclusivityTest`, which gives each of the 14 keys an observable of its own and checks that switching one key off silences exactly that one. The arms are attributable to one feature on that basis, and only on a jar that contains that commit.
10. **Source line numbers** in the note refer to develop 9302f37. `Searcher.java` has changed since (#427, #436) and the numbers were not refreshed.

Not corrected, because the note was right: the arithmetic of the feature inventory, the interaction list, the placebo design, and the rule that an arm whose node counts equal production on all positions at depth 12 or more is dead (section 2 applies the same test at depth 13 to the bench positions).

## 7. What blocks a strength test

In the order in which they stop a launch.

1. **Scope of #412.** The issue's acceptance criterion 5 reads "No production code or default changes. No match." The strength screens of section 3 are matches. They are prepared and not launched, and they need an explicit decision that #412 (or a sibling issue) may include them. The fixed-depth measurement itself, which is what #412 asks for, does not need that decision.
2. **Route of the switches.** #436 is not merged. The preparation note proposes carrying the switches as an unmerged measurement patch, and #436 itself says the choice between that and merging (which brings #409 criterion 5, the native paired time to depth gate) is not decided. Every arm is the jar of that branch, so no arm can be run from develop until the choice is made.
3. **Approval of a compute window and host.** One match at a time, Cute Chess closed, the host gates of CLAUDE.md section 6 (for the qualified WSL2 path: headroom check, recorded identities and checksums, resource monitoring; `sprt_linux.py` records the provenance but does not run the headroom gate). The settings of section 3 (10+0.1, bounds -10 and 0, seed, game cap) are proposals and are not approved.
4. **The `sprt.ps1` option is unrun.** `pwsh` is not installed on this host, so `-NewJvmArgs` is covered only by the static parser test. A native `-PrepareOnly` run with and without the option is needed before the native command is used.
5. **The fixed-depth driver** of the preparation note (section 5) does not exist, so the 34 position protocol, including the placebo arms, cannot start. The arms are defined for it in `arms.json`.
6. **Jar identity.** The results of section 2 belong to one jar (SHA-256 above). Any change on the switch branch, and bringing it up to date with develop when develop moves, gives a different jar and needs section 2 repeated: `arm_offline_checks.py run` writes to a folder named by the jar's hash, so nothing is mixed. Both sides of every match must use byte-identical jars.
7. **Different table sizes.** The fixed-depth protocol uses a 64 MB table and the screens use Hash=16, as the qualified match runs did. Arms with a larger tree fill the table sooner, which belongs to what a match measures and not to what the fixed-depth ratios measure.

Not blockers: the 34 position records (local only, not needed for the screens), the king safety replay, #410 harness qualification and the spin options of #409.
