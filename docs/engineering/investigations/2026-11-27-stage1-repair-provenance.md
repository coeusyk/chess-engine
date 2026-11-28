# What the historical Stage 1 labels are, before anything is repaired

2026-11-27. Issue #263 and the plan in #329. `repair_stage1_perspective.py` negates `cp` and `mate` for every Black-to-move row, which is only right if the shard really holds White-perspective labels. The tool asks the caller to assert that with `--confirm-white-perspective`. This note records the evidence behind that assertion for the two local Stage 1 datasets. Nothing was repaired and nothing was written to the datasets. The repair itself waits until the host is free.

A commit date and a missing manifest marker are not evidence of what the labels are, so three independent kinds of evidence are used. All three have to agree.

## 1. The acquisition code

Both manifests record a `trainer_commit`. For the 20,000-row dataset it is `15e021a1` (2026-07-14), and `trainer/scripts/acquire_stage1_lichess.py` does not exist at that commit. The script was first committed in `44dce25` (2026-07-15 08:57 UTC), and the manifest's `created_at_epoch_seconds` is 2026-07-15 08:28:57 UTC, 28 minutes earlier. So the dataset was acquired with a version of the script that was not yet committed, and the recorded commit says nothing about what code ran. That is why the commit alone cannot authorize anything.

What can be said: `44dce25` is the only version of the script in history before the #263 fix (`ff70846`, merged as `e2dd7bf` in #281, both 2026-11-21), `_to_record` in it copies `pv.get("cp")` and `pv.get("mate")` unchanged with no side-to-move handling, and nothing in it imports the perspective helper. The 100,000-row dataset (2026-07-20 11:21 UTC) records `6cbb4915`, which contains that same single version. For the 20k dataset the match between the uncommitted run and the committed script is an inference, which the data check below tests.

## 2. The source's convention

The Lichess evaluation dump stores `cp` and `mate` from White's perspective (the claim in #263, with the Lichess protocol reference it cites). I did not re-fetch that source for this note, so it rests on the issue.

## 3. The data itself

`trainer/scripts/probe_stage1_label_semantics.py` (new, read-only, tested on synthetic files of each kind) correlates `eval_cp` with White's material minus Black's, and with the mover's material balance, separately for each side to move. White-perspective labels follow the first quantity for both sides. Mover-relative labels follow the second, so for Black to move their correlation with the first is negative. Measured on the real files:

| Dataset | Manifest SHA-256 (first 12) | White to move: rows with cp, r with White-minus-Black | Black to move: rows with cp, r with White-minus-Black | Verdict |
|---|---|---|---|---|
| `stage1-lichess` (20,000 rows) | `213c3d2b7aba` | 8,216, +0.260 | 7,844, +0.201 | white-perspective |
| `stage1-lichess-100k` (100,000 rows) | `98251637b15f` | 41,652, +0.236 | 39,586, +0.199 | white-perspective |

The 20k manifest hash equals the one recorded in the P5 provenance (`213c3d2b...`), and its `stage1.csv` (`a9d338b2...`) equals the manifest's `output_sha256`, so this is the dataset P5 used. The threshold in the probe (0.10) is a sign test, not a fit, and material is a crude proxy for the score. The margin is about a factor of two on the Black-to-move side, and the probe only establishes the majority convention of a file. A minority of rows that were already corrected, interleaved at random, is not visible to it: in a synthetic check a tenth of the Black rows flipped back still reads as white-perspective, and the verdict is withdrawn well before half. It also refuses a file in which a contiguous tenth of either side has a correlation of the wrong sign, which catches a re-acquired or separately repaired block, and nothing finer. On the real files the lowest tenth has a correlation of +0.06 to +0.18, so none is of the wrong sign. That every row was written by one adapter version is therefore a claim for section 1, and the probe supports it only in the aggregate, which is why the two have to be read together.

All three agree for both datasets, so the evidence supports `--confirm-white-perspective` for them. Whether to run the repair is the operator's decision. The 20k conclusion leans on the data check more than the 100k one does, for the reason in section 1.

The datasets are gitignored, so these figures cannot be re-derived from the repository alone. They come from `python -m scripts.probe_stage1_label_semantics <directory>` run on the two local directories, and the same command reproduces them on any copy.

## What the repair will and will not change

Row count, order, FENs, White-to-move rows and extra columns stay identical, and only Black-to-move `cp` and `mate` are negated. `scripts/verify_stage1_repair.py` (new, read-only, tested against deliberately broken copies: a changed White row, a wrong Black row, a dropped middle or tail row, swapped rows, a row moved between shards, a changed extra column or FEN, a CRLF to LF conversion, a missing marker, a missing or stale provenance or manifest hash, and an original altered after the repair) checks exactly that against the original, compares rows shard by shard, re-hashes the original shards against the repaired manifest's `repaired_from` block and the repaired shards against the repaired manifest, and confirms the production guard accepts the repaired directory and still refuses the original.

Repair invariance (the repair moved no position between the training and held-out sets) is a different claim from reproducing the historical P5 held-out set, and they are reported separately. The first follows from the split depending only on the order and length of the combined position list. The split computed here is the historical path (`drop_duplicates=False`) that the frozen checkpoints and the P5 hash used. `train_candidate_net.main` trains with `drop_duplicates=True`, so `--drop-duplicates` reports the split a new run would get, and the two are not interchangeable. The second also depends on Stage 2 and on code history. For Stage 2, the `-v1` shard of the non-WDL directory has a recorded field-by-field migration from the legacy shard (20,000 records, zero mismatches), in the `migration_provenance` block of its local, gitignored manifest. The WDL pairing used by P5 (`stage2-quiet-sf-wdl`, shard `4955f2e5...`) had a `-wdl-v1` copy with no manifest. The execution record below captures the later field-by-field comparison.

## Repair and verification on 2026-11-28

After readiness approval on `a09303d`, I ran the Stage 1 repair and verification sequence against both local datasets (`stage1-lichess` and `stage1-lichess-100k`). Both original datasets remained byte-identical across pre-repair and post-repair hashing (`step0-original-sha256.txt` and `step4-original-sha256.txt`), and a second repair invocation targeting either output directory failed closed with exit code `1`.

### Repaired dataset identities, affected rows, and hashes

| Original Dataset | Original SHA-256 (`manifest.json` / `stage1.csv`) | Repaired Identifier | Repaired SHA-256 (`manifest.json` / `stage1.csv`) | Total Rows | Black-to-Move Rows Negated | White-to-Move Rows Unchanged |
|---|---|---|---|---|---|---|
| `stage1-lichess` (`stage1-lichess-evals-2026-07-15`) | `213c3d2b7aba` / `a9d338b29c8a` | `stage1-lichess-evals-2026-07-15-mover-relative-v2` | `b23c5d682a36` / `3c6d85d98cff` | 20,000 | 9,476 (7,844 `cp`, 1,632 `mate`) | 10,524 |
| `stage1-lichess-100k` (`stage1-lichess-evals-2026-07-20-100k`) | `98251637b15f` / `5be437e03ca8` | `stage1-lichess-evals-2026-07-20-100k-mover-relative-v2` | `c62d833faada` / `51fedc9e1d48` | 100,000 | 47,313 (39,586 `cp`, 7,727 `mate`) | 52,687 |

Full SHA-256 digests recorded on 2026-11-28:

- `stage1-lichess`:
  - Original `manifest.json`: `213c3d2b7abae09d6e0e68e097b591ec424f0b44675b9796049719c8970d4a4b`
  - Original `stage1.csv`: `a9d338b29c8ace2ef3355444faa9d1e4934aadfa346aa1225c9898b0ad68543a`
  - Repaired `manifest.json`: `b23c5d682a36c578df2481aa8154a35f8eaad0d05e2d23eb32ffbe021c3aaf73`
  - Repaired `stage1.csv`: `3c6d85d98cff09c44806ac52010b3acdd5eb060ad3f3197a9376ccd2ce5f47b9`
  - `repair-report.json`: `7b7eb9ed0217deb05e03c695f59f28ec7c0520aacb1114a951f819fbcf3575ee`
  - FEN column SHA-256 (original and repaired): `dba3a6a2573220fca251027d81be2b2d935d53a2c5b80103e8e2fa60aed4da92`
- `stage1-lichess-100k`:
  - Original `manifest.json`: `98251637b15f7a5db4c04f6602293000441be8b6e5aecc6007136d72bdc8402b`
  - Original `stage1.csv`: `5be437e03ca83c6121da7422ac2bf63fb700185e8c0d87db8565e6fd87f07d5a`
  - Repaired `manifest.json`: `c62d833faadab440c72abb7a47a506091dd169299183a239487173d0a42108cc`
  - Repaired `stage1.csv`: `51fedc9e1d4867536c57e3e226e0fb6dc767d5e6247f94b51e931fdd0c585b10`
  - `repair-report.json`: `e88e2cdeb940a479302896b81c66eef304010f7f23ab4ae9a1f4e5755c676f96`
  - FEN column SHA-256 (original and repaired): `e31fcace39cbae4a7ea0e5270d1f8e8dfeae0df6840847668c2640291e1a5275`

### Verified invariants

- `verify_stage1_repair.py` passed every check on both datasets (`all_checks_pass: true`, `rows_equal: true`, `row_order_identical: true`, `white_rows_byte_identical: true`, `black_rows_exactly_negated: true`, `extra_columns_identical: true`, `line_terminators_preserved: true`, `marker_is_mover_relative: true`, `repaired_from_matches_original: true`, `repaired_manifest_hashes_match_files: true`, `original_sha256_unchanged: true`, `original_refused_by_require_mover_relative: true`, `accepted_by_require_mover_relative: true`).
- Paired against `stage2-quiet-sf-wdl-v1` (verified identical to legacy `stage2-quiet-sf-wdl` over all 20,000 records), split invariance held under both modes at `seed=42`:
  - Historical mode (`drop_duplicates=False`): `36,000` train / `4,000` held-out, `split_membership_invariant: true`, `historical_held_out_reproduced: true`, `held_out_order_sha256: 0a183465b4fa890be1a78e329f30b88d688aa93f76a215171be81fcf88a87134`.
  - Retraining mode (`--drop-duplicates`): `35,995` train / `3,999` held-out, `split_membership_invariant: true`, `held_out_order_sha256: e4b9cc3b8049690cc0cebb899c62e71c960c5cf30cff410a702eb67828c2b755`.
- Held-out rescoring (`rescore_held_out.py`) compared all 11 screening shortlist entries across original vs repaired labels over identical ordered records (`829` of `941` `public/black_to_move` labels flipped; `0` flipped in `public/white_to_move` and Stage 2 partitions).
- `stage1-lichess-filtered` remained untouched (`manifest.json` `eff824148b832252c7e07d6df87b2d43bf7edcd5c439c993c24e310f253f3da5`, `stage1.csv` `37112b5d1ed32fe43940409b2c6803689aef9593bb68ac02495353122c8de8d8`).

## Follow-up work

Issue #263 is closed on the ingestion fix and verified, versioned repair of the existing Stage 1 labels. The split-invariance and held-out rescoring results are recorded here for reproducibility. Historical-label training controls, P5 checkpoint export and Stage 0, and future retraining or strength matches are separate work.
