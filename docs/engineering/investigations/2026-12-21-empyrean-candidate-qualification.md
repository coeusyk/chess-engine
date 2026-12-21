# Empyrean candidate qualification record (Tasks 1 to 4 and Task 5 preparation)

Date: 2026-12-21. Plan: [2026-12-21-empyrean-candidate-qualification.md](../../superpowers/plans/2026-12-21-empyrean-candidate-qualification.md) (revision 2, merged in #565 at `0785271dee62af4ff3369b929c11da0f8342f84f`). Tracking: #562 (under #405).

**Status:** Tasks 1 to 4 complete. Both `s512_base` and `s0a` passed every registered disqualifier gate in Tasks 3 and 4. Task 5 preparation hit one tooling gap before launch: `tools/evaluator_check.py --preflight-only` returned exit code `2` because `tools/sprt.ps1` does not emit `dir=` in its `-engine` blocks. No competitive match has been started or authorized.

**Important scope note:** Passing the gates in Tasks 3 and 4 means that no registered disqualifier fired. It is **not** evidence of increased playing strength.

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

## Task 5 preparation for `s512_base`

- `adjudication_check.py --self-test`: `self-test ok`. SHA-256: `b45bbc589706be93a786917e53e88877c36f3b01f930f9f01450b9a0f44a82d4`.
- `s512\launch.ps1 -Prepare`: passed (`nnue_preflight` passed for both `new` and `old` sides). Every registered argument verified in `arguments.json`: `elo0=0`, `elo1=10`, `alpha=0.025`, `beta=0.025`, `-games 10000`, `twosided=true`, `-srand 2026122101`, `tc=5+0.05`, `-concurrency 6`, `-repeat`, `order=random`, option lists differing only in `EvalFile`. Redacted copies are in `task5-s512/`.
- **Blocker:** `tools/evaluator_check.py --preflight-only` returned exit code `2`:
  - `NEW: the manifest names no working directory (dir=), so the replay would start in the caller's directory`
  - `OLD: the manifest names no working directory (dir=), so the replay would start in the caller's directory`
  - Cause: `tools/sprt.ps1` (and `tools/sprt_linux.py`) do not emit `dir=` in `-engine` blocks; only `tools/external_match.py` emits `dir=`.
  - Options for owner decision:
    1. Add an opt-in `-EngineDir` (or `dir=<jar dir>`) to `sprt.ps1` and `sprt_linux.py` in a small follow-up PR with tests, then re-run `-Prepare` and `evaluator_check.py --preflight-only`.
    2. Add an opt-in `--engine-dir` flag to `evaluator_check.py` for manifests produced by `sprt.ps1`.
- Launch note: [`task5-s512/launch-note.md`](2026-12-21-empyrean-candidate-qualification-data/task5-s512/launch-note.md).

## Resource consumption and reservations

- **WSL searches (budget: 3 hours):**
  - Cutting position sets (`cut_qual_sets.py`): 38 s
  - Correctness checks (parity, bench x2, `NnueDebug` accumulators x2): about 4 min active work (13 min 14 s wall including `flock -s` wait)
  - `empyrean-1` mates (6 workers): 7 s active work (483 s lock wait)
  - `s512_base` and `s0a` mates (6 workers): 14 s active work (510 s lock wait)
  - Stockfish 18 mate checks + all three 50k endgame runs (6 workers): 111 s active work (0 s lock wait)
  - Total active WSL search/check time: under 7 minutes of the 3-hour budget.
- **Native timing sessions (budget: 2):** 1 of 2 used (`2026-12-21T17:46:27Z` to `2026-12-21T17:52:20Z`).
- **Competitive matches (budget: 2, <= 10,000 games and 8 hours each):** 0 of 2 started.

## Deviations

1. `task-56` (full `tools/tests` discovery in local WSL) hit an unrelated `ModuleNotFoundError: No module named 'yaml'` in `test_release_workflow`; all other tests passed locally, and GitHub Actions CI passed completely.
2. First `empyrean-1` mate run failed fast on `ModuleNotFoundError: chess` (system `python3`); re-ran with `uv run --offline --with chess python`.
3. `task-199` finished all endgame searches cleanly, then failed on the post-search `check-endgame` step with the same `ModuleNotFoundError: chess`; re-ran `check-endgame` via `uv run --offline --with chess python` without repeating searches.
4. `evaluator_check.py --preflight-only` returned exit code `2` due to missing `dir=` in `sprt.ps1`'s generated `arguments.json`; stopped per stopping condition without altering `arguments.json` or relaxing `evaluator_check.py`.
5. `s512` is eligible on Tasks 3 and 4, and **blocked on Task 5 preflight** until the owner chooses how to supply `dir=`. No match was started.
