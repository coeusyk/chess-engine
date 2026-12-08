# Position identity fix and versioned rebuild of the Classical corpus (2026-12-08)

Refs #404 (Signal), #354. Code: `tools/position_identity.py`, `tools/classical_corpus.py`, `tools/corpus_audit.py`, tests in `tools/tests/test_position_identity.py`, `test_classical_corpus.py` and `test_corpus_audit.py`. Inputs and outputs of the new build are in `tools/corpus/classical-2026-12-08/` (`runs.json`, `reservation.json`, `manifest.json`), and the evidence is in `2026-12-08-corpus-identity-rebuild-data/`. The 2026-12-02 build, its manifest and every earlier result were not modified. The new corpus was written next to it as a new version and the raw corpus files stay outside git, as in the 2026-12-02 build.

This note follows `2026-12-07-corpus-integrity-audit.md` (PR #441), which recorded the three open items this work closes: the en passant keys (K1), the engine identity of `aa-1000` (E1) and the 48 rows the all-archive run left unverified.

## Summary

- The canonical position key now drops an en passant square unless a legal capture can use it. The builder and the audit share one implementation. It agrees with the Java move generator and with the engine's own en passant aware hash on all 23,155 distinct positions with an en passant square in the 2026-12-02 build (926 capturable, 22,229 not), with no mismatch.
- The corrected audit run on the 2026-12-02 build reproduces the K1 finding as failures: 64 repeated positions inside the splits (50, 8, 6) and 2 confirmation positions equal to a training position.
- The rebuild is the new version `classical-2026-12-08`. The corrected audit gives PASS on every check with zero overlap under the corrected key, no row with an unusable en passant square, and every one of the 379,999 rows verified against its game record.
- The 48 unverified rows were all rows that cite games of more than one archive. All 48 verify against their game records, none is a defect.
- `aa-1000` stays in the qualified training set, because its engine identity is established from existing records. This is the one decision in this change that the owner may want to reverse (see below).

## The identity rule

A FEN4 names the same position as another when they differ by the colour mirror or by an en passant square no legal move can use. `position_identity.normalise_ep` keeps the square when the side to move has a pawn next to the pushed pawn, the target square is empty, and the capture does not leave the capturing side's king attacked. The check removes both pawns, puts the capturing pawn on the target square and tests the king for attack by every piece type, so a pawn pinned along a rank, a file or a diagonal, and a capture that does not answer a check, are not counted, while a capture along a pin line or one that removes the checking pawn is. `canonical_key` is the smaller of the normalised position and its mirror.

The 2026-12-07 note counted the pseudo-legal reading (a neighbouring pawn exists) and said it could only undercount. With pins the count is 17,198 rows (13,717 train, 1,681 validation, 1,800 test), one more than the 17,197 of that note.

Where the key is applied in the builder: in the extractor (a new optional `position_key_fn`), so that grouping, within-game repeat collapsing, outcome counts and the emitted EPD row all use the corrected key, and in `canonical_key` for the split leakage controls and the confirmation overlap removal. The stored `representative_fen6` is rewritten so that it still extends the normalised FEN4, which the audit's F1 check requires and which keeps a later label run from restoring the unusable square. The opening split rule still hashes the raw FEN4 of the opening, so the splits stay comparable with the 2026-12-02 build. None of the 50,609 game start positions of the eight archives carries an uncapturable square (28 carry a capturable one, 13 distinct), so the rule would not have changed any opening group.

### Differential check against Java

The task was to reuse Java move generation where the builder goes through the Java pipeline. The audit must stay a standard library tool that reads only the corpus files, so the rule is implemented once in Python and checked against Java instead. `EpDiff.java` (in the data folder) loads each of the 23,155 distinct FEN4 strings with an en passant square from the four files of the 2026-12-02 corpus, and compares the Python verdict with two Java verdicts: whether `MovesGenerator.getActiveMoves` contains an `en-passant` move, and whether the Zobrist hash, which is en passant aware only when a legal capture exists, differs from that of the same position without the square.

Result: 23,155 rows, 926 with a legal capture in Java and 926 in Python, 0 move generator mismatches, 0 hash mismatches. Deterministic fixtures in `tools/tests/test_position_identity.py` cover a capturable square (kept), an uncapturable one (dropped), a rank pin and a file pin (dropped), a diagonal pin whose capture stays on the line (kept), a capture that answers a check (kept) and one that does not (dropped), black to move, mirror invariance, and the key of the transposed pair.

## The corrected audit on the 2026-12-02 build

The audit with the corrected key and the same six training PGNs and settings as the all-archive run gives verdict FAIL on two checks, which is the K1 finding stated as failures (`audit-report-2026-12-02-corrected-key.json`).

| Check | Result on 2026-12-02 |
|---|---|
| F3 repeated positions | 50 extra rows in train, 8 in validation, 6 in test (64 rows that merge with another row of their split) |
| L1, L2 | no overlap between train, validation and test, exact or mirrored |
| L4 | 2 of 112,136 confirmation positions equal a training position |
| K1 | 13,717 train, 1,681 validation and 1,800 test rows carry an unusable square |
| G6 | the 48 cross-archive rows, all verified |

## The rebuild

Command (the roots name the folders that hold the replayed PGNs, read only):

```
python tools/classical_corpus.py build --runs tools/corpus/classical-2026-12-08/runs.json \
  --root native-results=<native results root> --root wsl-output=<tools/output of the main checkout> \
  --root native-runs=<native runs root> --reservation tools/corpus/classical-2026-12-08/reservation.json \
  --out-dir tools/output/classical-2026-12-08 --admit-interrupted --engine-jar engine-uci/target/engine-uci-0.7.0.jar
```

The reservation file is a byte copy of the 2026-12-02 one (the same two reserved archives, `singular-296` and `pr315-sprt`, with their hashes). The replay jar was packaged from develop at 72bfd58 (`replayer_jar_sha256` is in the manifest). It ran under the shared lock, requested at 06:34:57Z, started at 06:46:58Z after waiting for the lock, finished at 07:01:24Z: 14.4 minutes of run time and 26.5 minutes wall, against the 3 hour budget. The same eight archives, the same seed (22), the same admission rule for INTERRUPTED sources and the same extractor settings as in 2026-12-02 were used, and the training input hashes in the manifest equal the old ones.

| | 2026-12-02 | 2026-12-08 |
|---|---|---|
| train rows | 303,332 | 303,327 |
| validation rows | 37,678 | 37,678 |
| test rows | 38,995 | 38,994 |
| confirmation rows | 112,136 | 112,130 |
| games after de-duplication (training, confirmation) | 36,720, 13,877 | 36,720, 13,877 |
| unique positions before the split controls | 380,057 | 380,051 |
| within-game repeats collapsed | 3,629 | 3,667 |
| conflicting-outcome positions | 220 | 223 |
| dropped as cross-split (exact, mirror) | 34, 18 | 34, 18 |
| confirmation positions removed as training overlap | 87 | 89 |
| rows with an unusable en passant square | 17,198 | 0 |
| repeated positions inside a split | 64 | 0 |
| confirmation positions equal to a training position | 2 | 0 |

The row changes are small and have one cause. The 64 repeated positions merge into one row each, and a game that took the position twice under the two spellings now counts it once, which frees a slot under the extractor's per game limits so another position of the game is taken. Against the old rows with their square normalised, the new train split lacks 59 of the old distinct positions and holds 104 that were not selected before (validation 16 and 24, test 1 and 6, confirmation 12 and 28). No other input changed: games, openings, terminations, quarantine states and the cross-split drops are equal.

## Audit of the new build

`python tools/corpus_audit.py --corpus <build> --runs tools/corpus/classical-2026-12-08/runs.json --reservation tools/corpus/classical-2026-12-08/reservation.json` with the six training PGNs and `--resign 5:400 --draw 40:8:10`, as in the all-archive run. Verdict PASS, no finding (`audit-report.json`).

- F1 to F3, L1 to L5: pass. No position is shared between train, validation and test under the corrected key, exactly or mirrored, and 0 of 112,130 confirmation positions occur in training. The 20 mirror pairs inside train are the allowed ones.
- Mirror pairs: positions are deduplicated under the exact normalised key, and the mirror-reduced key is used for split grouping and the overlap removal only. A position and its colour mirror that land in the same split are both kept, so such pairs remain inside a split (20 in train, none in validation or test, the same count as before the fix).
- K1: no row carries an unusable en passant square (582 train, 68 test and the validation rows with a square all have a capture).
- E1: every source has one identity class (see below), and no source is unrecovered.
- G0, G1, G4: every PGN equals its manifest hash, each PGN agrees with its log, and the Cute Chess adjudication rule replayed over every game gives 0 deviations.
- G2, G3 and G6: 379,948 rows verify against the one archive that holds their games and the 51 rows that cite games of two or three archives verify against all of them, which is 379,999 of 379,999 rows (100%, against 99.99% before).

## The 48 unverified rows

The all-archive run of 2026-12-07 verified 379,957 of 380,005 rows. The remaining 48 are exactly the rows whose `game_uids` span more than one archive. Each per-archive pass only holds the games of its own archive, so it skipped them, and no pass could verify them. The new check G6 (fail closed: a row that cites an archive with no PGN is a finding, and with fewer than two PGNs G6 is reported as `not run` and not as pass) loads every archive and verifies those rows against all the games they cite (result counts, natural and adjudicated counts, ply bound and opening split). On the 2026-12-02 build the 48 split as follows (archive pairs): `mate-tt-337` with `see-262` 21, `mate-tt-337` with `phase21-stage6` 9, `phase21-stage6` with `see-262` 8, `mate-tt-337` with `tt-266` 5, `mate-tt-337` with `aa-1000` 1 and with `fixed-260` 1, `see-262` with `tt-266` 2, `phase21-stage6` with `tt-266` 2 and `mate-tt-337` with `phase21-stage6` and `tt-266` 2 (listed by row in the old report). All 48 verify, so none is a defect and none is excluded. In the new build there are 51 such rows, all verified.

## Engine identity of aa-1000

The 2026-12-07 note listed `aa-1000` as unrecovered. Three existing records establish it, and no guess is involved:

1. `vex-followup/20261124T1102Z/aa1000/launcher-provenance.json` in the native results root records, at run time, that both engines were `control.jar` with SHA-256 `ec8cea6d2bd7439b2933321c3e81fca03c2cda2f342cccfeaac52028a0f80a1f`.
2. `2026-11-24-wsl2-operational-qualification.md` states that this jar is the native built control jar of source commit `5334636128fb166d5256d37b417db688de073822` (develop at the start of that qualification, merge #294) and gives the same hash.
3. The jar itself is kept in `vex-handoff/20261124T0933Z/` of the native results root, listed in its `SHA256SUMS`, and hashes to the same value.

`runs.json` therefore carries an `engine_identity` entry for `aa-1000` (commit, jar hash, the engine sides `new` and `old`, and the evidence). The builder applies it only when the pipeline recovered no identity from a readable manifest (a recovered one wins, and a disagreement stops the build), and only because the run folder's launcher record names the same jar hash for each listed engine side. A jar that merely sits in the folder does not count. After the review fixes the identity step was re-run alone against the real run folder: the pipeline status is `not_recorded_in_pgn_dir`, both sides record `ec8cea6d...`, and the identity written into the provenance rows is the one the build produced (same commit, jar hash, status and evidence), with the sides added. The recorded jar keys are now `recorded:<side>:<file>`, so a full rebuild with the current code names them that way in `engine_jars`, where the committed manifest still has `recorded:control.jar`. The corpus itself does not change, and the committed manifest was not regenerated, because its hash is recorded in the audit report. The source is an A/A run (the same jar on both sides). The jar hash and commit are the same class of identity as the other recovered sources. The launcher's own `git_commit` field is not used: it names the launcher script. The manifest also lists every jar kept beside a PGN now (for example `mate-tt-337`, whose jars were named outside the old fixed list and whose `engine_jars` were empty in the 2026-12-02 manifest), so the manifest no longer understates that source. `see-262` and `tt-266` still have a jar hash only.

If the owner prefers to exclude `aa-1000` from training anyway, it is one entry in `runs.json` and a rebuild (14 minutes). The 10,385 rows that cite it (10,369 of them cite no other archive) would drop out or lose observations.

## What this does not establish

- That a position occurs at the ply its row claims (a board replay of every row) is still open.
- The commit of `see-262` and `tt-266` is still not recovered.
- The corrected key only covers the en passant field. Castling rights that no rook or king can ever use are not normalised, and neither are halfmove clock effects, because the corpus does not key on them.
- #354 acceptance criterion 4 (the parameter triage on the reserved archives) is untouched: the confirmation archive was not read for labels and no evaluation was run. The reference label audit (#413) is preregistered against the 2026-12-02 corpus and keeps that frame, so it is not rebased onto this build.

## Dependency on #441

`tools/corpus_audit.py`, its test and the audit note exist on develop only after #441 merges. The branch carries them as a first commit that is byte identical to #441's files (and to the builder branch's files for the builder), so merging develop after #441 produces no conflict, and the second commit holds the changes. The addendum to `2026-12-07-corpus-integrity-audit.md` is this note, and the audit note itself is not edited here.
