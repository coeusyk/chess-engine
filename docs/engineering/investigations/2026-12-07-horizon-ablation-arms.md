# Horizon ablation (#412): runnable arms, offline checks and launch configuration

Phase 23. 2026-12-07. This note turns the selected ablations of [2026-12-07-horizon-ablation-preparation.md](https://github.com/coeusyk/chess-engine/blob/3fee5c8/docs/engineering/investigations/2026-12-07-horizon-ablation-preparation.md) (branch `research/horizon-ablation-prep`, commit 3fee5c8, not merged) into configurations that can be launched, now that the switches of PR #436 exist. Nothing in it was played: no match, SPRT, Cute Chess run, tuning run or native benchmark was started (the one native command, `sprt.ps1 -PrepareOnly` in section 4, starts no engine and no Cute Chess). Every number is from an offline fixed-depth run on WSL2 and is labelled with its source. Section 5 holds the fixed-depth measurement of #412 on the 34 positions, which was added once the driver existed.

Files, all under `docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/`:

| File | Content |
|---|---|
| `arms.json` | The arms: name, switch keys, tier, feature number of the preparation note, the jar, the echo order, the placebo arms. The single source for the other files. |
| `arm_offline_checks.py` | The offline check runner (handshake, depth 13 harness, `--bench`, `SearchRegressionSuite`, mate suite and perft), with a wall-clock budget per step and the shared host lock around every Java and Maven command. |
| `arm_commands.py` | Prints the exact SPRT or fixed-count command of every arm from `arms.json`. It launches nothing. |
| `bench-corpus.txt` | The 31 FENs of `BenchRunner.BENCH_FENS`, one per line (the `corpus.txt` the preparation note could not find). Checked equal to the source. |
| `placebo-tempo16.txt`, `placebo-tempo18.txt` | Override files of the two placebo arms of the fixed-depth protocol. |
| `offline/` | Raw results of the offline checks (`offline-results.jsonl`, `offline-results.md`, `node-ratios.tsv`, `jar.json`). |
| `ablation_probe.py` | The fixed-depth driver of section 5 of the preparation note: one fresh JVM per search, the `uci` echo handshake, node and wall caps, per arm and total wall budgets, the shared host lock held per arm. Records go to `fixed-depth/<first 12 hex digits of the jar SHA-256>/records.jsonl`. |
| `ablation_summarize.py` | The summarizer: node ratios, leader classes, placebo gate and tiers on completed data only, the default equivalence comparison of two jars, and the manifest of hashes. Tested by `tools/tests/test_ablation_summarize.py`. |
| `fixed-depth/` | Raw records, `summary.json`, `summary.md`, `MANIFEST.md` and the depth 12 equivalence comparison of section 5, one folder per jar. |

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

**Native check of `sprt.ps1`.** On the WSL host `pwsh` is not installed, so the differential test against the real script is skipped there and the new statements were covered only by the static parser test. They were then run on the native Windows host with `-PrepareOnly`, which resolves the inputs and writes the Cute Chess argument manifest and starts neither Cute Chess nor an engine. The needed files (`sprt.ps1`, `match_validation.py`, `nnue_preflight.py`, `sprt_pgn_pipeline.py`, the tracked opening file and the jar) were copied into a new session folder, `horizon-launcher-validation`, under the benchmark tools folder of the native host. The native checkout was not touched, and the shared lock was held. The first two preflight attempts failed on host load (2,291 and 2,537 MiB free, 18.2 and 16.0 percent mean CPU, against a floor of 4,096 MiB and a ceiling of 15 percent) and nothing was run then. A later attempt passed (6,721 MiB free, 6.1 percent mean CPU over 30 s). Both sides were the integrated jar of section 5 (SHA-256 `5160fc2012c1086c457f12f0ac7b0eb7a97ba277a093d270d2d26e3e36406088`), arm `lmp`, with the line of section 3.

| Run | Exit | Manifest | Result |
|---|---|---|---|
| `-NewJvmArgs '-Dvex.off=lmp'` | 0 | 54 entries | `arg=-Dvex.off=lmp` occurs once, at index 5, inside the `-engine` block `name=NEW`, between `arg=jdk.incubator.vector` and `arg=-jar`. The block `name=OLD` has no `-D` argument. |
| no JVM argument | 0 | 53 entries | no `-Dvex.` entry anywhere |
| `-NewJvmArgs '-Xmx1g'` | 1 | none | refused before any launch: "A JVM argument must be a -Dname=value system property with a non-empty name and value and no whitespace" |

The manifest with the option, minus that one entry, equals the manifest without it (same executable, same 53 remaining entries). The property reaches NEW only, the default argument array is unchanged, and a value that is not a `-Dname=value` is refused, on the real script.

## 5. Fixed-depth protocol (the measurement of #412 itself)

The arms above are what the fixed-depth protocol of the preparation note needs for its stages 1 and 2 (patched jar, `--bench 13` per arm) and, with the two placebo arms, for the leader change base rate. The stage 0 arms of that note (`rfp` and `lmp` on the pinned v0.7.0 jar through `-Dvex.rfp=off` and `-Dvex.lmp=off`) need no new jar and no switch branch, and were not run.

### 5.1 The driver

`ablation_probe.py` and `ablation_summarize.py` implement section 5 of the preparation note, with the arm definitions of `arms.json` and the 34 positions of `x1-positions.tsv`. Each search is one fresh JVM (`ucinewgame`, `position startpos moves <history>`, `go depth N`), Hash 64, Threads 1, EvalType Classical. The handshake sends `uci` and refuses the arm unless the `info string search switches off:` echo equals the arm's keys exactly (and no echo for the default and the placebo arms) and the required options are offered. Every record carries the jar SHA-256, the arm, its keys, JVM and program arguments, position id, depth, node count, evaluated total, best move, score, `hashfull` and the iterations, and goes to `fixed-depth/<first 12 hex digits of the jar hash>/records.jsonl`. The evaluated total is not printed by a UCI search, so it is null in a search record and is carried by the depth 13 `--bench` record of the arm (the quantity of the third condition of tier C). The status of a search is one of:

- `complete`: the search ended by itself at the requested depth within both caps.
- `capped`: a cap was hit (`cap_reason` is `nodes` or `wall`), the search was stopped and the last iteration line dropped (the engine prints an aborted iteration like a finished one). It is never counted as complete, never enters a ratio, and is summarized separately.
- `not_run`: not started (`not_run_reason` is `default_incomplete`, `arm_budget` or `total_budget`).
- `error`: failed handshake or a dead engine.

Caps and budgets of the run: a node cap of 25 times the default arm's UCI node count of the same position at depth 16 (checked on every `info` line, including the bound lines), a wall cap of 120 s per search, 25 minutes of wall time per arm (a search that starts before the budget is spent can end after it), and 4 hours of measurement time for the run (search and bench time; lock waits and the 120 s pause that the probe takes outside the lock after each arm are not counted). The two positions whose default search hits the cap have no node count to scale, so every other arm records them as `not_run` (`default_incomplete`), as the preparation note proposed. Positions run in ascending order of their depth 16 time in X1. Arms run in this order: default; `nmp`, `rfp`, `lmr`, `grp_rfp_nmp`; `tempo16`, `tempo18`; `razoring`, `futility`, `lmp`, `grp_razoring_futility`, `grp_futility_lmp`; the remaining single arms. The shared host lock is held per arm, behind a Linux host gate (available memory at least 4,096 MiB, mean CPU at most 15 percent over 10 s).

### 5.2 Default equivalence (check 4 of the preparation note)

Depth 12, all 34 positions, default arm, two jars: a build of develop `72bfd58` (no switches, SHA-256 `40745e6c88f5...`, folder `fixed-depth/40745e6c88f5`) and the integrated build of `73a648f` (the stack of #434, #438, #436, #435, #437, #439, #441, #442 and #443 on develop, SHA-256 `5160fc2012c1...`). Both jars were built for this check from detached worktrees at those commits. Result: 34 of 34 positions and 408 of 408 iterations equal in node count, score kind, score and first move, with equal best moves and equal iteration counts; none unchecked, none different (`equivalence-depth12-vs-40745e6c88f5.json`). After the merge of #443 the tree of develop (`4b922f5`) is identical to that of `73a648f` (`git diff` is empty), so the measurement below is a measurement of develop's code. The jar bytes differ with every build, the sources do not.

### 5.3 The depth 16 measurement

Jar SHA-256 `5160fc2012c1086c457f12f0ac7b0eb7a97ba277a093d270d2d26e3e36406088` (the integrated build). WSL2, one JVM at a time, the lock held per arm. Search wall time 10,692 s over 20 arms (default 453 s, `lmr` 1,595 s, `grp_rfp_nmp` 1,510 s, every other arm 77 to 737 s) and 494 s of depth 13 bench, about 3.1 hours of the 4 hours. The total budget was not reached. The arm budget of 25 minutes was reached by `lmr` (6 positions not run) and `grp_rfp_nmp` (4 not run). The default arm completed 32 of 34 positions (`sf4_attack-m22` and `c22k_g3-m37` hit the 120 s cap). Per arm: complete, capped, not run, then the ratios of the included positions (both the default and the arm completed), all arm over default at depth 16.

| Arm | Complete | Capped | Not run | Node ratio geomean (min, max) | Above 1 | Evaluated ratio (bench 13) | Leader changes | Toward / away / lateral | Tier C |
|---|---|---|---|---|---|---|---|---|---|
| `nmp` | 29 | 3 | 2 | 3.224 (1.08, 10.74) | 29 of 29 | 2.303 | 8 | 2 / 2 / 4 | yes |
| `rfp` | 30 | 2 | 2 | 3.752 (1.40, 12.99) | 30 of 30 | 1.689 | 6 | 2 / 0 / 4 | yes |
| `lmr` | 7 | 19 (12 nodes, 7 wall) | 8 | 10.835 (4.54, 18.72) | 7 of 7 | 19.436 | 2 | 1 / 0 / 1 | yes, partial |
| `grp_rfp_nmp` | 4 | 24 (18 nodes, 6 wall) | 6 | 20.152 (12.48, 24.65) | 4 of 4 | 6.886 | 0 | 0 / 0 / 0 | yes, partial |
| `tempo16` (placebo) | 31 | 1 | 2 | 0.886 (0.42, 1.79) | 13 of 31 | - | 9 | 3 / 1 / 5 | n/a |
| `tempo18` (placebo) | 32 | 0 | 2 | 1.097 (0.40, 9.67) | 19 of 32 | - | 9 | 5 / 1 / 3 | n/a |
| `razoring` | 31 | 1 | 2 | 1.395 (0.73, 3.59) | 24 of 31 | 1.093 | 7 | 1 / 1 / 5 | no |
| `futility` | 32 | 0 | 2 | 1.189 (0.41, 2.99) | 20 of 32 | 0.997 | 11 | 5 / 3 / 3 | no |
| `lmp` | 32 | 0 | 2 | 1.032 (0.51, 5.05) | 17 of 32 | 1.519 | 8 | 4 / 2 / 2 | no |
| `grp_razoring_futility` | 31 | 1 | 2 | 1.698 (0.80, 10.24) | 27 of 31 | 1.105 | 5 | 2 / 1 / 2 | yes |
| `grp_futility_lmp` | 30 | 2 | 2 | 1.132 (0.18, 5.95) | 19 of 30 | 1.808 | 11 | 6 / 2 / 3 | no |
| `see_prune` | 31 | 1 | 2 | 1.148 (0.31, 8.73) | 16 of 31 | 1.051 | 8 | 3 / 1 / 4 | no |
| `singular` | 32 | 0 | 2 | 0.753 (0.08, 2.48) | 6 of 32 | 0.828 | 12 | 5 / 3 / 4 | no |
| `check_ext` | 32 | 0 | 2 | 0.424 (0.06, 1.69) | 5 of 32 | 0.658 | 8 | 1 / 1 / 6 | no |
| `aspiration` | 29 | 3 | 2 | 1.118 (0.46, 3.57) | 17 of 29 | 0.979 | 7 | 3 / 0 / 4 | no |
| `corr_hist` | 31 | 1 | 2 | 1.306 (0.50, 12.58) | 23 of 31 | 0.988 | 11 | 6 / 2 / 3 | no |
| `quiet_hist` | 31 | 1 | 2 | 1.362 (0.49, 5.03) | 22 of 31 | 1.125 | 8 | 3 / 2 / 3 | no |
| `q_delta` | 31 | 1 | 2 | 1.094 (0.35, 4.70) | 18 of 31 | 1.004 | 8 | 4 / 2 / 2 | no |
| `q_see` | 30 | 2 | 2 | 1.108 (0.23, 5.00) | 14 of 30 | 0.975 | 8 | 3 / 2 / 3 | no |

Every capped search of the table is a search that did not finish within 25 times the default node count or 120 s, and carries no ratio. The columns "Not run" are the 2 positions without a default result for every arm and, for `lmr` and `grp_rfp_nmp`, the positions left by the arm budget. No arm is dead (no arm equals the default in node counts on all its included positions at depth 12 or more). The evaluated ratio is the depth 13 `--bench` record of the same jar, and equals the figures of section 2 for the jar of that section (the search is deterministic and the switch branch code is unchanged).

**Tier outcome, rules of the preparation note applied to the completed data only.**

- *Placebo gate.* The leader changed against the default on 9 of 31 positions with `tempo16` and on 9 of 32 with `tempo18` (P = 9, the threshold is 8). Leaders are too fragile to read, so no decision tier (tier D, active) is assigned to any arm. The toward, away and lateral columns are reported as counts and carry no tier. The base rate is high: a one centipawn change of `TEMPO` moves the leader on about 28 to 29 percent of these positions at depth 16.
- *Tier C (cost relevant)* is assigned to `nmp`, `rfp`, `lmr`, `grp_rfp_nmp` and `grp_razoring_futility`. The third condition (evaluated total ratio of at least 1.10) is what keeps `razoring` (1.395, 24 of 31, evaluated 1.093) out by 0.007, `quiet_hist` (1.362, 22 of 31 is 71 percent, below 75 percent) and `corr_hist` (1.306, 23 of 31 is 74 percent, evaluated 0.988) out. These near misses are of one deterministic run each and carry no interval.
- *`lmr` and `grp_rfp_nmp` are partial and their ratios are lower bounds.* Only 7 and 4 positions completed, the cheap ones. The 19 and 24 capped positions, 12 and 18 of them by the node cap, are positions where the tree is more than 25 times the default (or took more than 120 s), so the ratio of the completed positions understates the cost. The geometric mean is not a statement about the whole set for these two arms.
- *Cost ranking by geometric mean node ratio* (completed positions): `grp_rfp_nmp` 20.2, `lmr` 10.8, `rfp` 3.75, `nmp` 3.22, `grp_razoring_futility` 1.70, `razoring` 1.40, `quiet_hist` 1.36, `corr_hist` 1.31, `futility` 1.19, `see_prune` 1.15, `aspiration` 1.12, `q_see` 1.11, `q_delta` 1.09, `lmp` 1.03. Arms that make the tree smaller when off: `singular` 0.75 and `check_ext` 0.42 (their evaluated ratios are 0.83 and 0.66, so this is real work removed, and says nothing about the quality of the lines that are no longer searched).
- *Against depth 13 (section 2).* The same ordering at the top, and larger multipliers at depth 16: `nmp` 3.2 against 1.7, `rfp` 3.75 against 2.6. `lmr` and the group of RFP and null move cannot be compared, because they mostly did not complete. The group of razoring and futility (1.70) is above the product of the two single arms (1.395 and 1.189 give 1.66) by a small amount only, so no large interaction is read.
- *Exact zero scores* (exact zero iterations at depth 10 or more on the included positions, arm against default on the same positions): `nmp` 8 (default 8), `rfp` 2 (8), `singular` 7 (12), `tempo16` 7 (9), `tempo18` 14 (12). The placebos move the count in both directions, so a change of it is not read as an effect of a feature. The per arm counts are in `summary.json`. This is descriptive and feeds #287.
- *Table pressure.* The default arm reached `hashfull` 928 at most (one position at or above 900). Among the 19 other arms, 11 reached 995 or more on at least one included position, the placebo `tempo18` (999) among them, so the 64 MB table is full on the positions with the largest trees whichever arm runs. The node ratios of those positions therefore include replacement effects that the fixed-depth ratio does not separate from the feature.

The measurement does not support a statement about strength, and the tiers are screening rules: thirty two positions give no interval. The manifest of hashes of every file of the folder and of the inputs is `fixed-depth/5160fc2012c1/MANIFEST.md`.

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

1. **Scope of #412.** The issue's acceptance criterion 5 reads "No production code or default changes. No match." The strength screens of section 3 are matches. They are prepared and not launched. They are split into #445, which keeps #412 free of matches, and need the owner's approval there before any game is played. The fixed-depth measurement itself, which is what #412 asks for, did not need that decision and is in section 5.
2. **Route of the switches.** Settled: #436 is merged into develop, so every arm is the jar of develop with one property. (Earlier text: the preparation note proposed an unmerged measurement patch and #436 left the choice open.)
3. **Approval of a compute window and host.** One match at a time, Cute Chess closed, the host gates of CLAUDE.md section 6 (for the qualified WSL2 path: headroom check, recorded identities and checksums, resource monitoring; `sprt_linux.py` records the provenance but does not run the headroom gate). The settings of section 3 (10+0.1, bounds -10 and 0, seed, game cap) are proposals and are not approved.
4. **The `sprt.ps1` option** was run natively with `-PrepareOnly` (section 4) and puts the property on NEW only, so this no longer blocks. The launchers still do not read the `uci` echo, and the echo check before each screen stays a manual launch precondition (#445).
5. **The fixed-depth driver** exists (section 5.1) and the 34 position protocol, including the placebo arms, has run (section 5.3). The `rfp` and `lmp` arms of stage 0 on the v0.7.0 jar, depth 20 and the optional lolli-m7 replay were not run.
6. **Jar identity.** The results of section 2 belong to one jar (SHA-256 above). Any change on the switch branch, and bringing it up to date with develop when develop moves, gives a different jar and needs section 2 repeated: `arm_offline_checks.py run` writes to a folder named by the jar's hash, so nothing is mixed. Both sides of every match must use byte-identical jars.
7. **Different table sizes.** The fixed-depth protocol uses a 64 MB table and the screens use Hash=16, as the qualified match runs did. Arms with a larger tree fill the table sooner, which belongs to what a match measures and not to what the fixed-depth ratios measure.

Not blockers: the king safety replay, #410 harness qualification and the spin options of #409.
