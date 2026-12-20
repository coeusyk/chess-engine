# Empyrean successor: Slice 0 freeze and Slice 1 corpus, dropped-position and validation-set audit

Date: 2026-12-20. Initiative: Synapse (#405), tracked in #546. Plan: `docs/superpowers/plans/2026-12-20-empyrean-successor.md` (revision 2, merged in #549, commit `1bce639f`). Worktree branch: `research/empyrean-successor-s1`, branched from `origin/develop` (`af6c507f`, which carries no engine-code change relative to the v0.9.0 back-merge `7b2815cd`).

All supporting scripts, aggregate tables, hashes, and reserved validation sets live in `docs/engineering/investigations/2026-12-20-empyrean-successor-data/`. The raw recovered endgame collection (Chess.com-derived positions transcribed in ChatGPT) is stored strictly outside git under `../vex-nnue-work/successor/slice1/recovered-endgame-collection/` and is never committed or sent to any external service.

## 1. Slice 0 freeze and verification

Every check required by plan section 6 (Slice 0) passed on 2026-12-20:

- Base commit and frozen jar: `af6c507f0e18ab17f3b2a54d9e3654674a84d886`, built with `mvn -B -pl engine-core,engine-uci -am clean package -DskipTests -Dvex.networkDir="$WT/networks/empyrean-1"` under shared `VEX_LOCK`. Copy frozen at `../vex-nnue-work/successor/slice0/frozen-eval.jar`, SHA-256 `400df79efaaf431d0966a2042389b841b55d70d3d1a00e904789bed313876725`.
- UCI load check: `EvalType=NNUE` with `EvalFile` set to `networks/empyrean-1/empyrean-1.nnue` prints `NNUE network loaded: vex-own-1`, `NNUE network sha256 490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, and `readyok`.
- Recovery folder (`/mnt/c/Tools/vex-networks/empyrean-1`): all 20 entries in `SHA256SUMS` passed `sha256sum -c`; `SHA256SUMS` digest `3ce87bd9185e254c9a21c7ce01844f6f577e298a64041e6ac18210f4b3c7205f`; `empyrean-1.nnue` digest `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`; 21 files totalling 11,227,453 bytes; `recipe/bullet-d8a6bee2.bundle` verified complete at `d8a6bee2654fa47c2ac826a5562d72287d703016`.
- Empyrean I final checkpoint with optimizer state (`momentum.bin`, `velocity.bin`, `weights.bin`) is present both in the recovery folder and in `../vex-nnue-work/runs/candidate/vex1-40/`.
- Trainer and prepared files: `../vex-nnue-work/bullet` is clean at `d8a6bee2654fa47c2ac826a5562d72287d703016`; `train.bf` (`05458d8a1db8725358e76bea82c110f6fbe6075f3d747ca1e67fb43bab8fbba3`) and `holdout.bf` (`10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a`) passed `sha256sum -c`; all 20 parquet files in `../vex-nnue-work/mirror/` matched their pinned LFS sizes and SHA-256 digests in `tree.json` (20/20 verified in 31 s).
- Unit tests: `mvn -B -pl engine-core -am test -Dtest='Nnue*'` passed (154 run, 0 failures, 0 errors, 5 skipped).
- Pilot dry run: 1 superbatch, 16 batches on `pilot2/train.bf` and `pilot2/holdout.bf` ran under exclusive `VEX_LOCK` (`2026-12-20T12:25:23Z` to `2026-12-20T12:25:27Z`, exit 0) on the RTX 4060 (`sm_89`), saving `dryrun-1/` with `optimiser_state`, `quantised.bin`, and `raw.bin`.

## 2. Local dropped-position and `train.bf` audit

Executed before any external data download using `docs/engineering/investigations/2026-12-20-empyrean-successor-data/auditor/` (`successor_auditor`), a read-only Rust crate that reuses `vexnet` directly via path dependency without modifying `docs/engineering/investigations/2026-12-17-first-own-network-data/vexnet/`. Held exclusive `VEX_LOCK` from `2026-12-20T12:27:48Z` to `2026-12-20T12:42:37Z` (exit 0; logged in `host-reservations.jsonl`).

### 2.1 Reconciliation with `prep.rs` (`full-audit.txt`)

Every single counter matched `data/full-audit.txt` with zero difference:

| Counter | Audited | Recorded (`full-audit.txt`) | Difference |
|---|---:|---:|---:|
| rows | 1,003,347,246 | 1,003,347,246 | 0 |
| positions | 416,442,401 | 416,442,401 | 0 |
| positions crossing a file boundary | 0 | 0 | 0 |
| invalid position | 211,880 | 211,880 | 0 |
| mate | 51,466,824 | 51,466,824 | 0 |
| no cp | 0 | 0 | 0 |
| score beyond 10,000 cp | 306,230 | 306,230 | 0 |
| in check | 25,097,699 | 25,097,699 | 0 |
| missing or illegal best move | 1 | 1 | 0 |
| best move captures | 81,778,973 | 81,778,973 | 0 |
| best move promotes | 685,631 | 685,631 | 0 |
| yardstick position | 266 | 266 | 0 |
| kept before deduplication | 256,894,897 | 256,894,897 | 0 |

### 2.2 Independent filter overlaps (non-short-circuited bitmask)

Of 416,230,521 valid positions, the major independent filter combinations are (complete table in `parquet-audit-summary.txt`):

| Combination | Positions | Share of valid |
|---|---:|---:|
| Kept (none) | 256,894,897 | 61.719% |
| Capture only | 81,778,968 | 19.648% |
| Mate only (`MATE+NO_CP`) | 32,530,327 | 7.815% |
| In check only | 18,627,509 | 4.475% |
| Mate + in check | 8,487,739 | 2.039% |
| Mate + capture | 7,343,788 | 1.764% |
| In check + capture | 6,464,879 | 1.553% |
| Mate + in check + capture | 1,756,957 | 0.422% |
| Mate + promotion | 1,338,635 | 0.322% |
| Promotion only | 685,627 | 0.165% |
| `|cp| > 10,000` only | 243,452 | 0.058% |
| All other combinations | 72,743 | 0.017% |

In particular, 36.8% of the 51.5M mate-labelled positions overlap with check, capture, or promotion. Separating `mate_only` (32,530,327) from `mate_any` (51,466,824) cleanly isolates mating patterns from checks, captures, and promotions.

### 2.3 Label quality, multi-depth stability, and filter rationale

The original preparation plan gave no written rationale for the filters. Measuring multi-depth stability (comparing the deepest `(depth, knodes)` evaluation against the second-deepest evaluation for positions with at least two runs) and collisions with `train.bf`/`holdout.bf` shows that the filters do not all behave alike:

| Class | Count | Mean depth | `train.bf` canon coll. | `cp` stab. `n` | Mean abs diff (cp) | >100 cp | >300 cp | Sign flip |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `kept` | 256,894,897 | 25.50 | 99.552% | 23,625,924 | 40.6 | 2.598% | 0.822% | 0.723% |
| `capture_seq` | 81,778,973 | 24.54 | 0.125% | 7,118,089 | 30.1 | 2.481% | 0.627% | 0.717% |
| `in_check_cp` | 25,097,699 | 26.73 | 0.000% | 1,494,672 | 86.4 | 6.006% | 2.133% | 0.314% |
| `promo_seq` | 685,631 | 30.44 | 0.953% | 52,828 | 200.6 | 10.120% | 5.353% | 0.036% |
| `score_limit_cp` (`|cp|>10k`) | 306,230 | 31.18 | 7.841% | 24,166 | 13,680.3 | 85.500% | 85.496% | 0.004% |

- `mate_any` (51,466,824): mean depth 81.14; 0.443% canonical collision with `train.bf` (227,741 canon, 74,733 exact, arising from colour/mirror or castling/en-passant twins whose alternate FEN had a cp label); multi-PV first-listed mate is shortest/best in 17,381,952 of 17,403,134 evaluations (99.88%); across 2,333,633 multi-depth mate-to-mate pairs, exact distance matches 74.739%, within 1 ply 85.801%, and sign flips are **0.000%** (316,573 of 2,650,206 pairs, 11.95%, switched between `mate` and `cp`).
- Interpretation: dropping `|cp| > 10,000` is clearly justified (13,680 cp mean instability). `in_check_cp` is 2.1x noisier across depths than `kept`, and `promo_seq` is 4.9x noisier, matching the standard static-evaluator concern. By contrast, `capture_seq` is actually **more** stable across depths than `kept` (30.1 vs 40.6 cp mean abs diff), likely because many best-move captures are forced recaptures. The filter rule cannot be assumed wholly wrong or wholly right; HU tests restoring these classes experimentally.
- Mate distance and lopsidedness: `mate_any` holds 13.96M mover-winning mate-in-1 to 5 positions, 9.31M mover-losing mate-in-1 to 5 positions, and **9.69M lopsided (`men >= 8`, `|imbalance| >= 4`) mate-in-1 to 5 positions** (5.56M winning, 4.12M losing). 62.478% of `mate_any` positions have `|imbalance| >= 4` (32.842% at 9+ pawns), versus 5.973% (0.496% at 9+) in `train.bf`.

### 2.4 Coverage in `train.bf` against dropped classes and play references

Comparing `train.bf` (253,793,559) with `mate_any`, `capture_seq`, `in_check_any`, `data/wdl-selfplay.epd` (100,000 positions; legacy trailing-empty-rank omissions padded in the read-only parser only), and the 41,045-position yardstick (`labels.tsv`):

| Metric / Class | `train.bf` count | `train.bf` | `mate_any` | `capture_seq` | `in_check_any` | `wdl-selfplay` | `yardstick` |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3 men | 71,206 | 0.028% | 1.142% | 0.024% | 0.246% | 0.254% | 0.049% |
| 2 to 5 men | 5,238,716 | 2.064% | 19.722% | 0.593% | 7.165% | 2.595% | 0.697% |
| 2 to 7 men | 12,899,605 | 5.083% | 34.999% | 1.852% | 14.144% | 7.614% | 2.414% |
| `KPK` | 61,827 | 0.0244% | 0.2304% | 0.0122% | 0.0072% | 0.2080% | 0.0487% |
| `KPPK` | 26,174 | 0.0103% | 0.3954% | 0.0105% | 0.0216% | 0.0960% | 0.0073% |
| `KPvKP` | 211,335 | 0.0833% | 0.3229% | 0.0271% | 0.0202% | 0.1340% | 0.0317% |
| `KRK` | 9,182 | 0.0036% | 0.3887% | 0.0121% | 0.0726% | 0.0410% | 0.0000% |
| `KQK` | 197 | 0.0001% | 0.5231% | 0.0000% | 0.1667% | 0.0050% | 0.0000% |
| `KBBK` | 29,465 | 0.0116% | 0.4715% | 0.0025% | 0.0769% | 0.0000% | 0.0000% |
| `KBNK` | 370,399 | 0.1459% | 0.4423% | 0.0094% | 0.1447% | 0.0000% | 0.0000% |
| `KBK`, `KNK`, `KK` | 0 | 0.0000% | 0.0000% | 0.0000% | 0.0000% | 0.0000% | 0.0000% |
| `KNNK` | 75,154 | 0.0296% | 0.0004% | 0.0017% | 0.0194% | 0.0000% | 0.0000% |
| `KRKB` | 113,149 | 0.0446% | 0.0458% | 0.0060% | 0.0564% | 0.0910% | 0.0049% |
| `KRKN` | 89,095 | 0.0351% | 0.0737% | 0.0043% | 0.0668% | 0.0000% | 0.0122% |
| `KRPKR` | 1,129,990 | 0.4452% | 0.6137% | 0.0853% | 0.9258% | 0.3250% | 0.1608% |
| `KRKP` | 168,314 | 0.0663% | 0.3476% | 0.0167% | 0.1295% | 0.0270% | 0.0000% |
| `KQKR` | 211,044 | 0.0832% | 0.3128% | 0.0108% | 0.4403% | 0.0020% | 0.0000% |
| `minor_only_le8` | 4,205,706 | 1.6571% | 4.8883% | 0.6840% | 1.5159% | 3.8750% | 0.8113% |
| `bare_king_pawnless` total | 494,101 | 0.1947% | 8.4236% | 0.0293% | 2.1463% | 0.0480% | 0.0000% |
| `phase == 0` | 4,377,599 | 1.725% | 6.522% | 0.910% | 0.710% | 1.849% | 1.581% |
| `phase 01 to 04` | 34,445,033 | 13.572% | 28.570% | 6.625% | 15.990% | 20.456% | 14.923% |

Notes:
- `train.bf` holds only **197 `KQK`**, **9,182 `KRK`**, **29,465 `KBBK`**, **61,827 `KPK`** (8.5x below `wdl-selfplay`), and **26,174 `KPPK`** (9.3x below `wdl-selfplay`). By contrast, `mate_any` holds roughly 269k `KQK`, 200k `KRK`, 243k `KBBK`, 228k `KBNK`, and 119k `KPK` positions.
- Note that `frame.tsv` (76,673 rows) is not in the repository, so the yardstick reference used `labels.tsv` (41,045 rows from the same 7,255 games; 86 mate-labelled by Stockfish 19 depth 16).
- Provenance: all dropped classes come from the exact same pinned CC0 dataset (`Lichess/chess-position-evaluations`, revision `8c5285259fdbf3218bf2582de9775dd1378f520b`, 20/20 LFS hashes verified).
- Trainer compatibility: `capture_seq`, `in_check_cp`, and `promo_seq` carry `cp` scores and fit `bulletformat::ChessBoard` unchanged; `mate_any` requires a bounded cp/target mapping because `ChessBoard.score` is `i16` under `sigmoid(cp/400)`.
- Hypothesis basis verdict: **all three hypotheses (HM, HU, HE) have empirical basis in the local corpus.** No external training dataset (`chess.endgames`, `avewright/*`) is needed or acquired.

## 3. Overlap audit of existing spent and diagnostic sets against `train.bf` and `holdout.bf`

Checked by `successor_auditor check-keys` using `vexnet::keys` (exact mover-relative key and canonical color-flip plus file-mirror key, castling and en passant ignored):

| Set | Rows checked | `train.bf` canon | `train.bf` exact | `holdout.bf` canon | `holdout.bf` exact |
|---|---:|---:|---:|---:|---:|
| `tools_endgame_20` | 20 | **9** | 7 | 0 | 0 |
| `recovered_114` (local) | 114 | **72** | 65 | 0 | 0 |
| `parity_2000` | 2,000 | **1,217** | 1,205 | **4** | 4 |
| `mates_registered_1070` | 1,070 | 0 | 0 | 0 | 0 |
| `mates_1001_1500` | 500 | 0 | 0 | 0 | 0 |
| `mates_1501_3000` | 1,500 | 1 | 1 | 0 | 0 |
| `mates_new_clean_1499` | 1,499 | 2 | 2 | 0 | 0 |
| `simple_mates_20261218` | 100 | 2 | 0 | 0 | 0 |
| `simple_mates_20261219` | 100 | 0 | 0 | 0 | 0 |
| `mate_2_3_50` | 50 | 0 | 0 | 0 | 0 |
| `wac_20` | 20 | 0 | 0 | 0 | 0 |
| `bench_endgame_63` | 63 | 1 | 0 | 0 | 0 |
| `draw_failures_3` | 3 | 1 | 0 | 0 | 0 |

The 9 `tools/endgame-positions.csv` hits in `train.bf` are `mate-kbbk` (canon only), `pawn-breakthrough` (canon only), `pawn-reti`, `pawn-opposition`, `rook-lucena`, `rook-philidor`, `rook-side-defence`, `imbalance-saavedra`, and `imbalance-knight-pawn`.

## 4. Recovered 114-position endgame collection audit

- **Provenance and redistribution restriction**: supplied inline by the owner on 2026-12-20 (original collection: 125 entries, 124 unique; recovered: 114 unique; missing: `KPE-016` through `KPE-025`; one duplicate between Basic and Advanced imbalances removed prior to supply). Originates from manually supplied FENs and Chess.com endgame training screenshots transcribed in ChatGPT without the original screenshots. Per `docs/engineering/2026-12-15-endgame-proficiency-plan.md`, Chess.com's terms restrict dataset creation, engine development, and redistribution. The structured dataset (`positions.jsonl`, SHA-256 `4ce174ce22ee86c9f8b0253d7ab1fd0ff9445c71e99d585f786503f78d02e009`) and full verification output (`verified-outcomes-local.json`, SHA-256 `45d4df7cf35063d393e544fb32396d1b3d018dfe6ee8d05b78e213e763670805`) stay strictly outside git and were never sent to any external service. Only redacted IDs, counts, and hashes are committed (`recovered-114-audit-redacted.json`, `recovered-114-verified-redacted.json`).
- **Structural and legality audit**: 114/114 valid FEN syntax, legal, reachable material, White to move, and unique (`fen4`, exact key, and canonical key; zero internal duplicates). 49 positions have 5 or fewer men, 17 have 6 to 7 men, and 48 have more than 7 men (up to 22 men). `REC-089` retains fullmove counter 133. Nine intended `Win` entries have negative White material imbalance (`REC-048` to `REC-050` KPPvKR at -3; `REC-075`, `REC-080`, `REC-085`, `REC-087`, `REC-088`, `KPE-030` at -1 to -4).
- **Overlap audit**: **72 of 114 (63.2%) match `train.bf` by canonical key** (65 exact, 7 mirror/flip), 0 match `holdout.bf`, 3 match `tools/endgame-positions.csv` (`REC-004`/`mate-kbbk`, `REC-013`/`queen-rook`, `REC-037`/`rook-lucena`), and 1 matches `par.fens` (`REC-002`/`par:910`). Zero overlap with all other 12 reference/spent sets and zero overlap with the new reserved validation sets. These positions and their canonical equivalents are added to the local exclusion key list (`exclusion-keys.tsv`) for all Slice 2 training data. They must be treated strictly as curated diagnostics, never as independent holdout evidence.
- **Independently verified outcomes (strictly local, zero network calls)**:
  - **49 Syzygy 3 to 5 man proven outcomes** (50-move WDL; DTZ recorded separately and never used as DTM): 39 Win, 9 Draw, 1 Loss. Intended `Win` (30): 30/30 proven Win (including `REC-048` to `REC-050` KPPvKR). Intended `Draw` (7): 6 proven Draw, **1 conflict: `KPE-027`** (5 men, intended `Draw`, Syzygy `Loss`, `wdl=-2`, `dtz=-2`, all 5/5 legal moves lose). Intended `Unverified` (12): 9 proven Win, 3 proven Draw.
  - **65 Stockfish 19 heuristic reference assessments** (local binary SHA-256 `45bc8e49...`, 1 thread, Hash 64, no tablebases, 200k and 2M nodes; NOT proven theoretical outcomes): Intended `Win` (53): 47 `ref_winning`, 6 `ref_unclear` (`REC-055`, `REC-065`, `REC-087`, `REC-089`, `KPE-030`, `KPE-031`). Intended `Draw` (8): 7 `ref_level`, 1 `ref_unclear` (`KPE-034`: -130 cp at 200k, -86 cp at 2M). Intended `Unknown` (1, `KPE-026`): `ref_level` (-3 / 0 cp). Intended `Unverified` (3): 3 `ref_winning`.
- All original intended outcomes and discrepancies are preserved separately without silent edits.

## 5. External validation downloads and reserved validation sets

Because `database.lichess.org` and `tablebase.lichess.ovh` transferred at ~37 to 55 KB/s during the initial attempt, both files were fetched from pinned Hugging Face revisions (with official Lichess verification):

- **Lichess puzzle database**: `Lichess/chess-puzzles`, revision `461725966ea46898ec6481372a6326de3281bfbd` (CC0-1.0, 2026-10-07, 6,157,341 rows, 3 parquets, ~844 MiB), all 3 LFS SHA-256 digests verified (`SHA256SUMS` digest `7c302333ebf9985bf6e5aade16559d2e858004f7fb8618eaa3857a427eba2638`).
- **Syzygy 3 to 5 man**: `jshriver/syzygy`, revision `9b16e57a4ae2fa57a4e924bd24b1ab4bb34410c7` (145 `.rtbw` + 145 `.rtbz` = 290 files, 983,957,920 bytes / 938.4 MiB), all 290 verified against LFS SHA-256 and `3-4-5-6.md5` (`SHA256SUMS` digest `606cf99a8ecbe993f916ef5364c256bdedff26b558f1f605e951dc25c5eb2f55`). Cross-check against `andygun111/syzygy-3-4-5-piece-tablebases` matched on 284/290 files; on all 6 differences (`KPvK`, `KQvK`, `KRvK` `.rtbw`/`.rtbz`), `jshriver/syzygy` matched `tablebase.lichess.ovh` byte-for-byte. **Licence reminder (section 10)**: no explicit data licence statement was found for Syzygy table files; escalate before proposing any candidate trained on Syzygy labels for release.
- **`pick9.py` / `stage1.csv`**: unavailable on disk; `V-mates` uses the CC0 Lichess puzzle DB alone.

### 5.1 Reserved sets cut and verified (`reserved-sets/`)

Generated deterministically with seed `20261220` by `cut_reserved_sets.py` under shared `VEX_LOCK` (after waiting for #545's exclusive `run-d16-nnue.ps1` benchmark to finish).

- **Power sizing**: for a two-sided $\alpha = 0.05$, 80% power, $\Delta = 0.05$ (5 percentage points) paired McNemar test at discordant rate $p_d = 0.20$, $n = 626$ per class. Chosen size: **650 per class** across 14 classes in `V-endgame` (9,100 total; conservative unpaired worst-case at $p = 0.50$ needs 1,565 per stratum, vastly exceeded by the aggregate).
- **GameId split (puzzles)**: `vexnet::mix(FNV-1a(base_game_id)) % 20` (with `/white`, `/black`, and `#ply` stripped before hashing). Bucket 0 (5%) is permanently reserved for `V-mates`, bucket 1 (5%) for `V-defence`, and buckets 2 to 19 are untouched. 1,600 reserved base game IDs are recorded locally (`reserved-game-ids.txt`, SHA-256 `01b4ef2f27936926c8068b59c50a7718c3bb4f81ba5f9964078ffb4666572149`).
- **Exclusion sets checked (canonical key)**: `train.bf`, `holdout.bf`, `yardstick_41045`, `tools_endgame_20`, `recovered_114`, `draw_failures_3`, `wac_20`, `mate_2_3_50`, `bench_endgame_63`, `mates_registered_1070`, `mates_1001_1500`, `mates_1501_3000`, `mates_new_clean_1499`, `simple_mates_20261218`, `simple_mates_20261219`, `parity_2000`, plus cross-set uniqueness across all three reserved sets.

| Set | Count | SHA-256 | Notes |
|---|---:|---|---|
| `V-general` (`holdout.bf`) | 1,000,000 | `10574bb8...58a` | Existing holdout, unchanged |
| `v-endgame.jsonl` | 9,100 | `3d8b74abe540416062e9dd5ac0b729754b09a75b2f0faf80dc487d042a8d9521` | 14 stratified 3 to 5 man classes x 650, balanced stronger/weaker to move, natural WDL incl. same-colour `KBBK` draws (161W/139L/350D) |
| `v-mates.jsonl` | 2,000 | `6daa0bc9b1140a075ae60867195a5f1030db5f9078bf7d1d35c66d9fc2b34d8f` | 250 each `mateIn2` to `mateIn5` attacker (`FEN + Moves[0]`) + 1,000 defender mirrors (`FEN + Moves[0] + Moves[1]`); 475 carry `endgame` theme; 19 named mate motifs; 12 removed by 1-ply near-duplicate filter (`ply0`: 11, `ply3`: 1) |
| `v-defence.jsonl` | 1,320 | `29587f19d332e34a2baa5a833f97a704064265d651f91289337baa6242085d7b` | 720 Syzygy-proven lopsided draws (120 each `KRKB`, `KRKN`, `KNNK`, `KBBK_same_draw`, `KBPK_wrong_draw`, `KQKP_draw`) + 600 non-mate tactical refutations after capture/check blunders (30 removed by 1-ply near-duplicate filter: `ply0`: 14, `ply1`: 15, `ply2`: 1) |

Post-cut verification confirmed: `sha256sum -c SHA256SUMS` passes; 0 canonical collisions with `train.bf`, `holdout.bf`, `recovered_114`, or across sets; all 120 `KBBK_same_draw` entries have same-coloured bishops, `wdl == 0`, and `is_insufficient_material() == True`. (Bug caught and fixed during Slice 1: the first run used `is_game_over()`, which filtered out all insufficient-material `KBBK_same_draw` positions, giving 0/120; replaced with `is_checkmate() or is_stalemate()`.)

Diagnostic `1ply_child_hits` on `v-endgame.jsonl` (because generated positions have no PV line, child hits are reported rather than dropped to avoid distorting the class WDL distribution): `KPK` 278/650, `KRK` 199/650, `KQKR` 109/650, `KPvKP` 95/650, `KBNK` 88/650, `KRKP` 75/650, `KRKB` 62/650, `KRKN` 61/650, `KPPK` 31/650, `KBBK` 23/650, `KRPKR` 23/650, `KQK` 19/650, `KPPKP` 9/650, `KBPKB` 1/650.

Disk usage: **5.6 GB** new disk under `../vex-nnue-work/successor/` (budget: 150 GB).

## 6. Proposed Slice 2 mixture fractions and target mappings (awaiting Slice 1 review)

No training run has started. Before launching C1/C1b and the isolated arms, these audit-derived rules are proposed for owner review:

- **Global exclusions for all enrichment sets**: exclude every canonical key in `holdout.bf`, `yardstick_41045`, `tools_endgame_20`, `recovered_114` (local `exclusion-keys.tsv`), `v-endgame.jsonl`, `v-mates.jsonl`, `v-defence.jsonl`, and the spent sets listed in section 3.
- **HM (`TM`, mating-pattern knowledge)**: restore `mate_only` (32,530,327 positions, excluding check/capture/promotion overlaps so HM stays orthogonal to HU) at its exact source share of `kept + mate_only`: **`fM = 32,530,327 / (256,894,897 + 32,530,327) = 11.24%`**. Target mapping (mover-relative mate distance `m` in moves, bounded in `i16` for `sigmoid(cp/400)`): `cp(m) = sign(m) * max(3200, 4000 - 40 * min(|m| - 1, 20))` (M1 maps to +4000, M5 to +3840, M21+ to +3200; symmetric negative for getting mated).
- **HU (`TU`, tactically unstable positions)**: restore `capture_seq` (81.78M) + `in_check_cp` (25.10M) + `promo_seq` (0.69M) = 107,562,303 positions in natural source proportions (76.03% capture, 23.33% in-check cp, 0.64% promotion) at exact source share of `kept + HU`: **`fU = 107,562,303 / 364,457,200 = 29.51%`**. Target mapping: raw mover-relative `cp` unchanged.
- **HE (`TE`, endgame knowledge)**: raise `<= 7`-man share from `train.bf`'s 5.083% toward `wdl-selfplay.epd`'s 7.614% and fill near-zero/zero bare-king classes (`KQK` 197, `KRK` 9,182, `KBBK` 29,465, `KBK` 0, `KNK` 0, plus `KPK` 8.5x deficit and `KPPK` 9.3x deficit). Proposed **`fE = 5.0%`**, composed of existing `train.bf` `<= 7`-man deficit classes plus generated Syzygy-WDL positions (disjoint from `v-endgame.jsonl` and `v-defence.jsonl`) for zero/near-zero bare-king classes (`KQK`, `KRK`, `KBBK`, `KBNK`, `KBK`, `KNK`, `KNNK`). Syzygy WDL target mapping (50-move rule; DTZ never used as DTM): `+2 -> +1600 cp`, `+1 / 0 / -1 -> 0 cp` (cursed win and blessed loss treated as draws), `-2 -> -1600 cp`. Note the section 10 Syzygy data-licence escalation applies before proposing any Syzygy-trained candidate for release.
- **Fine-tune schedule (`N`, LR)**: run C1 first from Empyrean I's final checkpoint (`vex1-40` with optimizer state) on `train.bf` only and fix `N` and the fine-tune LR schedule from C1's holdout loss curve before running C1b, TM, TU, or TE. All fine-tune arms share the exact same `N`, LR schedule, calibration (`calibrate.py`, K fixed to Classical's on the same 200,000 holdout rows), and quantization.
