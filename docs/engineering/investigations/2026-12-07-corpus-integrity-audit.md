# Integrity audit of the Classical self-play corpus build (2026-12-07)

Refs #354 (part of #404, Signal). Code: `tools/corpus_audit.py`, tests in `tools/tests/test_corpus_audit.py`. The full report of the run described here is `2026-12-07-corpus-integrity-audit-data/audit-report.json`. The corpus is the 2026-12-02 build described in `2026-12-02-selfplay-corpus-inventory.md`: 303,332 train, 37,678 validation and 38,995 test positions, and 112,136 confirmation positions. Nothing was rebuilt, no game was played and no tuning run was started.

## What the audit is

The build was checked once by its own counters. The audit re-derives the same properties from the files it wrote, with its own code, so a defect in the builder does not also hide itself. It reads the EPD and provenance files of the three training splits, only the position keys of the confirmation EPD (labels and provenance of the confirmation archive are never parsed, so the archive stays unread for the evaluation), and, where the source PGN is on the host, the PGN and its Cute Chess log. It exits 1 when a check fails and 2 when an input is missing or malformed. The report names files relative to the corpus folder and records the sha256 of every input.

The tool does not depend on `tools/classical_corpus.py`, which is kept on its research branch and not on develop. The opening split rule is re-implemented from the inventory note (sha256 of `seed:opening`, first 8 hex digits modulo 100), so a match with the recorded splits is a real cross check.

Each check was tested on clean fixture data and on a corpus with one planted defect (56 tests, 0.1 s): a row count mismatch, mismatching keys, counts that do not add up, a wrong EPD label, a repeated position, a position shared by two splits, a mirror image in another split, a game in two splits, a reserved archive cited by a training row, a confirmation position in training exactly and as a mirror, unrecovered engine identity, a wrong game result, a wrong termination class, a wrong opening split, a log that disagrees with its PGN, a PlyCount tag that disagrees with the moves, adjudicated and natural games that the rule would treat differently, and a PGN that is not the archive the manifest recorded. Missing files, bad JSON and malformed rows are input errors.

## Result on the real build

Run on the build folder, the `mate-tt-337` and `phase21-stage6` PGNs (both are on the host and their sha256 equal the ones recorded in the manifest) and the settings of the runs (`-resign movecount=5 score=400`, `-draw movenumber=40 movecount=8 score=10`). Verdict PASS, with two findings.

| Check | Result |
|---|---|
| F1 rows | EPD and provenance rows align in all three splits (380,005 rows) |
| F2 labels | counts add up, the EPD label is what the counts imply (the 205 conflicting-outcome rows carry their mean), one observation per distinct game id |
| F3 duplicates | no position occurs twice inside a split |
| L1, L2 leakage | no position shared between train, validation and test, exactly or as a colour mirrored image. 19 mirror pairs sit inside train |
| L3 games | every game contributes to one split (29,129, 3,626 and 3,740 games) and every row's split field matches its file |
| L4 confirmation | 0 of 112,136 confirmation keys occur in training, exactly or mirrored (position keys only) |
| L5 archives | training rows cite only the six training archives, none of the reserved ones, and the reservation file matches the manifest |
| G0 archives | the two PGNs equal the archives the build read |
| G1 | each PGN and its log list the same games in the same order, and the termination class agrees (mate-tt 12,112 games: 8,115 adjudication, 3,991 natural, 6 unterminated; phase21-stage6 13,123: 7,723, 5,395, 5) |
| G2, G3 | 260,180 rows (68.5% of all rows, 126,556 from mate-tt and 133,624 from phase21-stage6) agree with the game record on wins, draws and losses, on natural and adjudicated counts and on the opening split, recomputed from the game's FEN tag. No row names a position later than the end of its game |
| G4 adjudication | replaying the Cute Chess rule over every game of the two PGNs (25,224 games) gives 0 deviations: each adjudicated game ends on the ply where the rule fires, with the recorded result, and the rule does not fire earlier in any game, and does not fire in any game that ended on the board |
| G5 duplicates | 5 groups of identical games in mate-tt and 1 in phase21-stage6 (same opening, moves and result, whatever the Round tag). No row cites a later copy |

The replay follows `GameAdjudicator::addEval` and `ChessGame::onMoveMade` of Cute Chess v1.5.1 (the two files are byte identical at the 1.5.1 tag and on the main branch when read): the score and depth of the move just made, forced moves reset the counters of their side, a pawn move or capture resets the draw counter first, a draw needs 8 moves times two consecutive plies within 10 cp from move 40, a resignation needs 5 consecutive own moves at or below -400 cp. A reading that was wrong anywhere would have shown up as a deviation among 25,224 games. This is also direct evidence for the premise of #413: an adjudicated label is a deterministic function of the two engines' own scores.

### Findings

**Engine identity (E1).** Commit and jar were recovered for `phase21-stage6` (133,645 rows), `mate-tt-337` (126,593) and `fixed-260` (12,647 rows). `see-262` (59,526) and `tt-266` (37,275) have the jar hash only. `aa-1000` (10,369 rows) has neither: its run folder is under the native results root and was not recoverable when the corpus was built. It is listed here as unrecovered, which the acceptance criterion allows. Every source has one identity class across its rows. The build manifest shows empty `engine_jars` for `mate-tt-337` and `aa-1000`, although `mate-tt-337` is recovered from `provenance.json` and every one of its rows carries that identity, so the manifest understates it.

**Uncapturable en passant squares (K1).** 17,197 of the 380,005 rows (4.5%) carry an en passant square that no pawn of the side to move can capture on (13,716 train, 1,681 validation and 1,800 test). The position is the same as the one reached without the double push, but its key differs, so exact key checks do not see the pair. Dropping the square merges 64 rows with another row of their own split (50, 8 and 6), and it creates no overlap between train, validation and test. It creates 2 overlaps between the confirmation positions and training (2 of 112,136). Under the key the builder defines, the confirmation set has zero overlap with training, which L4 asserts. Under the stricter reading of "the same position" the overlap is 2 positions. The reading ignores pins, so it can only count too few uncapturable squares. The fix belongs in the builder's key: normalise the square before the canonical key. It needs a rebuild, which replays every source through the Java pipeline, and some of the sources are on the native root, so it was not done. The effect on a tuning run is negligible (64 rows in 380,005 for dedup, 2 positions for the leak), and the finding is recorded so that the next build removes it.

### All six training archives

A second run of the same command added the four archives that were not on this host at first (`see-262`, `tt-266`, `fixed-260` and `aa-1000`, read from the native results root), with the same `--resign 5:400 --draw 40:8:10`. Its report is `audit-report-all-archives.json`; `audit-report.json` is the first run. Verdict PASS, with the same two findings E1 and K1.

| Archive | G0 | G1 games (adjudication, natural, other or unterminated) | G2, G3 rows verified | G4 deviations | G5 duplicate groups |
|---|---|---|---|---|---|
| mate-tt | pass | 12,112 (8,115, 3,991, 6) | 126,556 | 0 | 5 |
| phase21-stage6 | pass | 13,123 (7,723, 5,395, 5) | 133,624 | 0 | 1 |
| see-262 | pass | 5,718 (3,872, 1,841, 5) | 59,497 | 0 | 1 |
| tt-266 | pass | 3,557 (2,385, 1,166, 6) | 37,266 | 0 | 0 |
| fixed-260 | pass | 1,217 (781, 436, 0) | 12,646 | 0 | 0 |
| aa-1000 | pass | 1,000 (656, 344, 0) | 10,368 | 0 | 0 |

379,957 of the 380,005 rows (99.99%) agree with their game record, and the Cute Chess rule replayed over all 36,705 terminated games gives 0 deviations. A zero deviation count also confirms that the resign and draw settings passed on the command line are the ones these four runs used. The 48 remaining rows are not broken down in the report.

## What this does and does not establish

Established: on the 2026-12-02 build the leakage controls hold as defined, both for the split files (zero overlap by exact key and by mirror, one split per game, the opening split reproduced from the games) and for the confirmation set (zero overlap by position key, no reserved archive cited by a training row). Row labels agree with the game record for 68.5% of rows in the first run and for 99.99% once all six archives were read, and the adjudication class of those games is the one the Cute Chess rule produces.

Not established, and what each would need:

- Which game record the 48 rows left unverified by the all-archive run belong to.
- That a position occurs at the ply its row claims. That needs a board replay through the Java pipeline. The ply is only checked against the game length.
- Engine identity of `aa-1000`, and of the commit of `see-262` and `tt-266`.
- #354 acceptance criterion 4 (the parameter triage on the reserved archives) is untouched: the confirmation archive was not read for labels and no evaluation was run. The Signal initiative's rule that adjudicated labels are used only after the #413 audit still holds, so nothing is tuned on this corpus.

## Command

```
python tools/corpus_audit.py --corpus <corpus_dir> --out audit-report.json \
  --runs tools/corpus/classical-2026-12-02/runs.json --reservation tools/corpus/classical-2026-12-02/reservation.json \
  --pgn mate-tt-sprt-2026-11-28/match.pgn=<match.pgn> \
  --pgn phase21-stage6/20261011T061318503Z-b5a507c6/match.pgn=<match.pgn> --resign 5:400 --draw 40:8:10
```
