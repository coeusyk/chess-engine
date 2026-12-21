# Empyrean candidate qualification record (`s512_base` accepted against Empyrean I, #562)

Date: 2026-12-21. Plan: [2026-12-21-empyrean-candidate-qualification.md](../../superpowers/plans/2026-12-21-empyrean-candidate-qualification.md) (revision 2, merged in #565 at `0785271dee62af4ff3369b929c11da0f8342f84f`). Tracking: #562 (under #405).

**Status:** Complete under #562. Both `s512_base` and `s0a` passed every registered disqualifier gate in Tasks 3 and 4. The `dir=` preflight gap was resolved in PR #571 (`42b3a18536f5cf08a30029375838fdf32cf4fe91`). The authorized `s512_base` vs Empyrean I SPRT match finished cleanly in **288 games** (`137-53-98`, draw rate `0.3403`) with verdict **`accepted`** (`llr_recorded = llr_corrected = 3.691`, all `201/201` adjudicated games confirmed, `evaluator_check.py` `PASS`). The owner accepted the result on 2026-12-21: **`s512_base` is the accepted competitive research incumbent**, not a released or production-qualified network (not named Empyrean II). Per stopping condition 9, **`s0a` was not played** (not rejected).

**Important scope note:** Tasks 3 and 4 alone are disqualifier gates, not strength evidence. The playing-strength verdict below rests solely on the completed Task 6 SPRT at `5+0.05`, one thread, `Hash=16`. Per plan section 4, `pair_variance_ratio = 1.0854` (above `1.0`), so nominal error rates from the independent-game simulation can be exceeded. Do not read this verdict as establishing an exact Elo gain, longer-time-control or multi-thread behavior, or release readiness.

## Task 1: Two-network match tooling

- PR: #568 (`tools(sprt): verify and adjudicate matches between two networks`), commit `ff874e76`, merged into `origin/develop` at `2425f42d2347b603d1a54944302057459c195ae2`.
- Changes:
  - `tools/evaluator_check.py`: repeatable `--network-sha256 SIDE=HEX`, mapping support in `preflight()`, `opponent` contrast arm replaying the other side's `EvalFile`, refusal of single bare hex when two NNUE sides load different files, refusal of equal pins/EvalFiles and `--network` in two-NNUE mode, and `contrast_unavailable` restricted to Classical sides.
  - `tools/sprt.ps1`: opt-in `[switch]$ResignTwoSided`, appending `twosided=true` after `score=400` in `-resign`.
  - `tools/tests/test_evaluator_check.py`, `tools/tests/test_sprt_linux.py`, and `tools/README.md`.
- Verification:
  - Local WSL: `python3 -B -m unittest tools.tests.test_evaluator_check tools.tests.test_sprt_linux` passed (155 tests, 9 skipped because `pwsh` is absent in WSL).
  - Earlier full tools suite in local WSL: 979 tests, 57 skipped, 1 unrelated import error (`test_release_workflow` needs `pyyaml`).
  - Independent read-only review: no blocking findings; all three low-severity findings fixed before push.
  - CI (`Backend CI/build-and-test`, 11m7s): passed, including `REQUIRE_PWSH=1` differential test `test_resign_twosided_matches_sprt_ps1`.

## Task 2: Frozen identities

Verified on both WSL (`../vex-nnue-work/qualification/SHA256SUMS`) and native Windows (`Get-FileHash` under `$env:VEX_QUAL_DIR`):

| Artifact | SHA-256 | Native `StrictNnue=true` handshake |
|---|---|---|
| `engine-960071cb.jar` | `2ce46f239f22c4f420608eec27e51644e5b1f6542379ec175a75c94cde89ac90` | |
| `empyrean-1.nnue` | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` | `vex-own-1`, exact match |
| `s512_base.nnue` | `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` | `s512_base`, exact match |
| `s0a.nnue` | `ec83606e04d6211a093f32a7f912dadd53005f1967cf6d91299b61a07eef2241` | `s0a`, exact match |
| `pad512.nnue` | `88476d6410c2c3fa782cfdb58115d4fca38a55ad476110585af2c1db00f0a4be` | `padded-512`, exact match |
| `noob_3moves.epd` | `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` | |

Runtime and judges:
- Native Java: `openjdk version "21.0.10" 2026-01-20 LTS` (`Zulu21.48+17-CA`, 64-Bit Server VM).
- Cute Chess: `cutechess-cli 1.5.1` (Qt 6.8.3, Windows 11 Version 26H2/x86_64).
- CPU: `AMD Ryzen 7 7700X 8-Core Processor`.
- WSL Stockfish 18: SHA-256 `65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5`.
- Syzygy 3 to 5 men (`syzygy-345`): 290 of 290 files verified against `3-4-5-6.md5`.

## Task 3: Correctness, tactical, and endgame gates (WSL, shared lock)

Fresh position sets cut with `cut_qual_sets.py` and committed at `c33195593cab5b506cecb5993ffdfe83e5808aad` before the first search:
- `sets/qual-mates.jsonl` (1,000 exact M2 to M5 attacker mates, 250 each, game buckets 6 to 9: 255/228/256/261): `1aee2b32266b00d5e1e87ba5fd03b1d4bd99ee19d11bdb751204e4f62af2bc17`
- `sets/qual-endgame.jsonl` (9,100 positions, 14 classes x 650, seed `2026122103`, Syzygy 3 to 5 men): `1075fdbca6f8f1e2c2a5233433df2242e8e9e5e361030a0eb94dbcbe6a5a843d`
- Excluded against 761,642,404 u64 canonical keys plus 15,420 direct V3 canonical keys (`2,692` endgame skips, `205` mate/1-ply skips, `0` wrong exact ply).

### Correctness

| Check | `s512_base` (H=512, scale 448) | `s0a` (H=256, scale 443) |
|---|---|---|
| Integer parity (200 positions, >= 8 men) | 200/200 exact, max diff 0 | 200/200 exact, max diff 0 |
| `NnueDebug` accumulators (100 searches, depth 11) | 100/100, 5,752,604 nodes, 0 desyncs | 100/100, 6,227,863 nodes, 0 desyncs |
| Depth 13 bench twice (identical nodes) | 4,931,216 and 4,931,216 | 4,200,515 and 4,200,515 |

### Tactical and endgame gates (baseline: Empyrean I)

Baseline Empyrean I: `995/1,000` mates solved (`984` proven at exact length, `0` false mates); `6,260/6,279` endgame results kept (`KPK` `431/431`). Of 6,605 endgame rows with `wdl >= 0`, `outcome_moves.py` skipped 326 `KBBK` same-color-bishop insufficient-material draws (`is_game_over() == True`).

| Gate | `s512_base` | `s0a` |
|---|---|---|
| Reported mates | 0 false mates (**PASS**) | 0 false mates (**PASS**; `qm-M5-187-A` printed mate 6, longer than exact 5, solution move `e8g8` played) |
| Mates solved (1M nodes, Hash 64, 0 real shorter mates removed) | 995/1,000 (delta 0, `b=1`, `c=1`, p = `0.75`, **PASS**) | 995/1,000 (delta 0, `b=1`, `c=1`, p = `0.75`, **PASS**) |
| Short mates (M2/M3 missed by candidate, solved by `e1`, 10M re-search) | 0 rechecked, 0 unsolved (**PASS**) | 0 rechecked, 0 unsolved (**PASS**) |
| Endgame results kept (50k nodes, Hash 16, shipped) | 6,262/6,279 (delta +2, `b=8`, `c=10`, won 6/4, draw 2/6, p = `0.760`, **PASS**) | 6,256/6,279 (delta -4, `b=15`, `c=11`, won 9/4, draw 6/7, p = `0.279`, **PASS**) |
| KPK results kept | 431/431 (**PASS**) | 431/431 (**PASS**) |

Unproven alternative moves listed by Stockfish 18 (20M nodes):
- `s512_base`: 5 (`qm-M3-023-A`, `qm-M5-017-A`, `qm-M5-030-A`, `qm-M5-056-A`, `qm-M5-233-A`)
- `s0a`: 5 (`qm-M3-023-A`, `qm-M5-017-A`, `qm-M5-056-A`, `qm-M5-233-A`, `qm-M5-238-A`)

## Task 4: Native Windows timing and memory

Exclusive reservation (session 1 of 2): `2026-12-21T17:46:27Z` to `2026-12-21T17:52:20Z` (requested `2026-12-21T17:41:05Z`, 5 min 53 s held). Announced on #562 before start and after end.

Identical-tree width cost (`tools/bench_gate.py --reference e1 --candidate pad512`):
- Both searched **4,511,289** nodes in all 7 pairs (`same_nodes = true`).
- Per-pair time ratios: `[1.096, 1.117, 1.1, 1.124, 1.083, 1.085, 1.116]`.
- **`median_time_ratio = 1.0999`** (range `1.083` to `1.124`, `nps_ratio = 0.9119`).
- Stopping condition 4 (`1.25`) did **not** fire. (`bench_gate.py` prints `FAIL` against the 1.03/1.05 limits for code changes, which do not apply to a wider network.)

| Variant | Nodes (7 pairs) | Time median ms (range) | NPS median (range) | Peak WS MiB median (range) | Private MiB median (range) | Peak private MiB median |
|---|---:|---:|---:|---:|---:|---:|
| `e1` | 4,511,289 | 10,015 (9,837 to 10,116) | 450,453 (445,955 to 458,604) | 252.09 (244.73 to 252.43) | 653.45 (651.93 to 653.99) | 668.0 |
| `pad512` | 4,511,289 | 10,983 (10,758 to 11,265) | 410,751 (400,469 to 419,342) | 246.95 (240.02 to 250.09) | 657.78 (653.23 to 660.79) | 668.95 |
| `s512_base` | 4,931,216 | 12,259 (12,134 to 12,433) | 402,252 (396,623 to 406,396) | 249.4 (243.81 to 250.59) | 653.58 (652.39 to 665.65) | 669.56 |
| `s0a` | 4,200,515 | 8,996 (8,717 to 9,355) | 466,931 (449,012 to 481,876) | 251.37 (249.04 to 260.92) | 658.16 (652.62 to 659.20) | 667.61 |

31-position node ratios against `e1` (informational only; bench position 23 kept):
- `s512_base`: total ratio `1.0931`, median `1.0000`, geometric mean `1.0816`, min `0.3016`, max `6.8062`.
- `s0a`: total ratio `0.9311`, median `1.0000`, geometric mean `1.0440`, min `0.4765`, max `3.4015`.

## Task 5: Pre-launch tooling fix and `s512_base` preparation

- `adjudication_check.py --self-test`: `self-test ok`. SHA-256: `b45bbc589706be93a786917e53e88877c36f3b01f930f9f01450b9a0f44a82d4`.
- **Preflight blocker resolved (PR #571, merged at `42b3a18536f5cf08a30029375838fdf32cf4fe91`):** Added backward-compatible, opt-in `-NewEngineDir` / `-OldEngineDir` to `tools/sprt.ps1` and `--new-engine-dir` / `--old-engine-dir` to `tools/sprt_linux.py`, emitting `dir=<abs>` before `proto=uci`. Verified by local tests (160 passed, 10 skipped without `pwsh`), PowerShell AST parse, independent read-only review (trailing-separator parity fixed), and CI (`Backend CI/build-and-test`, 9m49s, `REQUIRE_PWSH=1`).
- Regenerated `s512\arguments.json`: exact diff against the previous manifest is only the two `dir=` tokens. Every frozen identity, seed, bound, cap, option, and adjudication setting remained unchanged.
- `nnue_preflight` passed for both sides, all four native SHA-256 checks matched, and `tools/evaluator_check.py --preflight-only` exited `0` (both network pins loaded and contrasted).
- Launch note: [`task5-s512/launch-note.md`](2026-12-21-empyrean-candidate-qualification-data/task5-s512/launch-note.md). Redacted manifest and provenance are in `task5-s512/`.

## Task 6: `s512_base` vs Empyrean I match and verification

Exclusive reservation (match 1 of 2): `2026-12-21T18:13:28Z` to `2026-12-21T18:25:52Z` (12 min 24 s wall, exit code `0`). Announced on #562 before start.

Host gate and monitor (`tools/run_with_monitor.py --min-free-mib 8192 --process-top 15`):
- Preflight: `passed = true`, `host_cpu_mean_pct = 12.042` (max `15.97`), `host_ram_free_min_mib = 16,171.0`.
- During run (23 samples): `host_cpu_mean_pct = 53.049` (max `67.033`), `host_ram_free_min_mib = 10,727.0`, `vm_mem_available_min_mib = 10,787.5`, `pswpout_delta = 0`.
- Post-run identity recheck: `nnue_inputs_unchanged_after_run = true`.

Artifact SHA-256 (PGN and log remain outside the repository):
- `match.pgn`: `7bd5a11b0c8f4aeab201b40d8bd0ee14a929719978d7bc4b791f58ad09feab25`
- `match.log`: `c4da8007d85fdf042eb85c3735e380f542958fd414b4fa45105e2a073331e026`
- `arguments.json`: `f04ad916b3e5d9f324356670cf9b0c0d5889b58cea693ea1d9c75a007a93ff41`
- `match.log.provenance.json`: `c14fe2efeb5264e06f5d5e1cf918475ae58304bf02217c4c03903142e0745a44`

### Validity checks

| Check | Result |
|---|---|
| `match_validation.py --expected-games 10000 --sprt` | `COMPLETE_BOUNDARY: games=288 complete_pairs=144 abandoned=0 unterminated=5 orphan_openings=0 unexplained_orphans=0` |
| Crashes / illegal moves / disconnects / time losses | 0 / 0 / 0 / 0 |
| Paired-game integrity | 144 complete reversed-color pairs, `0` orphan games, `0` FENs played more than twice |
| `evaluator_check.py --limit 400` (`2026-12-21T18:26:36Z` to `18:27:51Z`) | **PASS**: `NEW` (`s512_base`) `145/147` own (`98.6%`), `2/147` opponent (`1.4%`), `0` unverifiable; `OLD` (`empyrean-1`) `144/146` own (`98.6%`), `4/146` opponent (`2.7%`), `0` unverifiable |

### Adjudication audit (`adjudication_check.py`, `2026-12-21T18:26:07Z` to `18:26:25Z`)

- `games`: `288`, `adjudicated`: `201`.
- Counts by winner, judge, and class: `NEW Stockfish confirmed: 123`, `NEW tablebase confirmed: 9`, `OLD Stockfish confirmed: 49`, `OLD tablebase confirmed: 4`, `draw Stockfish confirmed: 11`, `draw tablebase confirmed: 5`. **0 wrong, 0 uncertain.**
- `wld_recorded = wld_corrected = [137, 53, 98]` (exact match with Cute Chess log).
- `llr_recorded = llr_corrected = 3.691` (Cute Chess log printed `3.69`), above both `+3.664` (`alpha = 0.025`) and `+2.944` (`2 * alpha = 0.05`).

### Verdict

| Field | Value |
|---|---|
| Verdict | **Accepted** (`s512_base` is stronger than Empyrean I at `5+0.05`, 1 thread, `Hash=16`) |
| Score (`NEW` vs `OLD`) | `137 - 53 - 98` (`0.6458`), 288 finished games (`NEW` White `68-26-50`, `NEW` Black `69-27-48`, White vs Black `95-95-98`) |
| Draw rate | `0.3403` |
| Pair variance ratio | **`1.0854`** (above `1.0`: nominal error rates from the independent-game simulation can be exceeded) |
| Descriptive Elo (all 288 games) | `+104.4`, pair-based 95% CI `[+70.5, +140.2]` (score CI `[0.6001, 0.6915]`, 144 complete pairs, 0 unpaired finished games) |
| Comparison with section 1 prediction | Section 1 expected `-10` to `+20` Elo. The observed result is well above that range; because sequential stopping biases point estimates away from 0, a longer confirmation match or separate measurement is needed to estimate the true Elo size. |
| Stopping condition 9 | Triggered: `s0a` is **not** matched. |

## Resource consumption and reservations

- **WSL searches (budget: 3 hours):**
  - Cutting position sets (`cut_qual_sets.py`): 38 s
  - Correctness checks (parity, bench x2, `NnueDebug` accumulators x2): about 4 min active work (13 min 14 s wall including `flock -s` wait)
  - `empyrean-1` mates (6 workers): 7 s active work (483 s lock wait)
  - `s512_base` and `s0a` mates (6 workers): 14 s active work (510 s lock wait)
  - Stockfish 18 mate checks + all three 50k endgame runs (6 workers): 111 s active work (0 s lock wait)
  - `adjudication_check.py` (6 workers): 18 s active work
  - Total active WSL search/check time: under 7 minutes of the 3-hour budget.
- **Native timing sessions (budget: 2):** 1 of 2 used (`2026-12-21T17:46:27Z` to `2026-12-21T17:52:20Z`).
- **Competitive matches (budget: 2, <= 10,000 games and 8 hours each):** 1 of 2 used (`2026-12-21T18:13:28Z` to `2026-12-21T18:25:52Z`, 288 games, 12 min 24 s).

## Deviations

1. Local WSL full `tools/tests` run had 1 unrelated `ModuleNotFoundError: yaml` in `test_release_workflow`; GitHub Actions CI passed completely.
2. First `empyrean-1` mate run and post-search `check-endgame` step hit `ModuleNotFoundError: chess` under system `python3`; ran via `uv run --offline --with chess python` (searches not repeated for `check-endgame`).
3. Initial `evaluator_check.py --preflight-only` returned exit code `2` (missing `dir=`); fixed cleanly in PR #571 before launching.
4. `pair_variance_ratio = 1.0854` exceeded `1.0` and is reported next to the verdict per plan section 4.
5. `dev-entries/phase-25.md` and `docs/architecture/empyrean/roadmap.json` updated in the closing commit of PR #570.
