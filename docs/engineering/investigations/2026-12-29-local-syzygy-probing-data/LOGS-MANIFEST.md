# Raw logs of #621

The 9 logs that `.gitignore` (`*.log`) kept out of [#621](https://github.com/coeusyk/chess-engine/pull/621). This branch adds them at their original paths and changes nothing else.

Check them in this folder with `sha256sum -c LOGS.sha256`. Times in the logs come from a shared cloud machine and mean nothing.

"Source" is the engine code that was measured. "Sanitized" compares with the output of the program: the only change is the removal of the line in which the Java launcher repeats its options, which held proxy settings. No measurement was changed.

- (C) The logs were written between 22:25 and 23:04 UTC on 2026-12-28, while the decoder was not committed yet. `43006224` (23:08 UTC) is the first commit that holds it. That the measured tree equals this commit was not recorded.
- The commits are `43006224dd34d6f0ac3095c4a7aca7e1f64a2eee` and `8de32fb637ac643e4a057b2e58a2abc65b96224e`.
- `diff_python.log`, `diff_official3.log` and `diff_wide_java.log` are three runs with equal content, because all of them compare the same positions without a difference.
- `SHA256SUMS` in this folder already lists the nine hashes.

| Log | Experiment | Source | Sanitized | SHA-256 |
|---|---|---|---|---|
| `decoder/diff_fake.log` | Decoder on constructed KRPvKP tables: en passant as the only move | working tree before `43006224` (C) | none | `4b052fcdbe0bd1ddc6a7e9619035377a6b2a7f86ace5074e954c9d2cf62cb22a` |
| `decoder/diff_fathom.log` | Decoder against Fathom, 78 tables | working tree before `43006224` (C) | none | `694df4ce316bd23f9e4c6b8739b69e3389bfaa0913465981a8c3af9c61085b40` |
| `decoder/diff_official3.log` | As `diff_python.log`, with KPvK, KQvK and KRvK from the generator. Same content as that log | working tree before `43006224` (C) | none | `1714fbe77ab819308a8fd0670caf724091236b6054aaf5056f19be5bc530cdce` |
| `decoder/diff_pawn_tables.log` | Decoder against python-chess, 10 tables with pawns on both sides | classes of the branch at `8de32fb6` | none | `da81abf14bd55216e81df8436c7abcc3e40347a7ea3d803728b964529576a444` |
| `decoder/diff_python.log` | Decoder against python-chess, 78 tables | working tree before `43006224` (C) | none | `1714fbe77ab819308a8fd0670caf724091236b6054aaf5056f19be5bc530cdce` |
| `decoder/diff_wide_java.log` | Decoder on tables rewritten with 16 bit distance maps | working tree before `43006224` (C) | none | `1714fbe77ab819308a8fd0670caf724091236b6054aaf5056f19be5bc530cdce` |
| `decoder/diff_wide_python.log` | python-chess on the same rewritten tables | none, no Vex code runs (tables only) | none | `0483b9036b009a01443c51dc0a3d7e0703b0ba11d71ac2f739630d1187614b68` |
| `decoder/dtz_flags.log` | Flags of the distance tables used, `dtz_flags.py` | none, no Vex code runs (tables only) | none | `b6994acc33b58276ead68ec12527831dc56713c7242e7bf89c28bb496f00caf1` |
| `decoder/widen.log` | Rewriting of the tables, `widen.py` | none, no Vex code runs (tables only) | none | `5842b6425c6c2d88f33f9d0b1a3c86401763770c57ad25a1c804f29c02ced930` |
