# Classical self-play corpus inventory and build (2026-12-02)

Refs #354 and #278. Code: `tools/classical_corpus.py`, tests in `tools/tests/test_classical_corpus.py`. Inputs and the confirmation reservation are in `tools/corpus/classical-2026-12-02/` (`runs.json`, `reservation.json`) and the actual build report is `tools/corpus/classical-2026-12-02/manifest.json`.

## What this is for

Texel tuning of the Classical evaluator has used `data/quiet-labeled.epd` so far. I wanted to know whether positions from Vex's own archived self-play games would be a better tuning corpus, and I wanted the answer to be testable, so the corpus has to be built with leakage controls and with some games held back before any training data exists. This document records what the archives contain, what I did to them, and the counts I got. No tuning run was launched, and `data/quiet-labeled.epd` and its fingerprint were not read or rewritten.

## What the archives look like

The PGNs carry no game id and no engine revision. `Event` is `?`, the players are `NEW` and `OLD`, the opening is in the `FEN` tag, and per-move comments hold the search score, depth and time. Revisions live next to each run in `provenance.json`, `protocol.md` and `SHA256SUMS`, so the builder reads them from the run folder and records them per source (`source_engine_revisions` in every provenance row).

Two properties matter for the labels. Most terminations are Cute Chess adjudications (23,531 of 36,720 training games, 64%), so a result label is mostly a resign or draw adjudication and each position row records `natural_count` and `adjudicated_count` separately instead of hiding it. And the engines are deterministic, so the same opening played by the same two jars gives the same game. Across the training inputs 7 exact duplicate games were removed by game fingerprint, and 5 more in the confirmation archives.

## Order of operations

1. Choose runs. Training inputs: `phase21-stage6`, `mate-tt-337`, `see-262`, `tt-266`, `fixed-260`, `aa-1000`. Confirmation: `singular-296` and `pr315-sprt`. Left out entirely: `replication-retry`, the three Classical screens (the candidates there have different evaluations), the Phase 14 era runs, and every NNUE gauntlet.
2. Reserve the confirmation archives (`reservation.json` holds their sha256 and game counts) before any training data was constructed, and refuse to build if a training input has the same id or hash as a reserved one.
3. Replay every PGN through the existing #181 pipeline, apply its match-evidence quarantine, remove duplicate games by fingerprint, then extract quiet positions with the existing extractor settings.
4. Split by opening, 80/10/10 (train, validation, test) on a hash of the opening FEN with seed 22, so every game from one opening lands in one split.
5. Drop any position that appears in more than one split, exactly or as its color-flipped mirror image.
6. Remove from the confirmation positions anything that also occurs in training, exactly or mirrored.

## The quarantine decision

The #181 match-evidence check classifies each run's log against its PGN. Four of the eight archives were quarantined by it. My first build left every quarantined archive out. That left the confirmation set empty (both confirmation archives were quarantined) and removed `mate-tt-337` and `fixed-260` from training, which is the wrong failure mode for a build that is supposed to report what it got.

My second attempt admitted everything the check had quarantined. That was too loose, because `INVALID_EVIDENCE` means missing, duplicate, contradictory or unparseable evidence, which is not a reason to trust the games. The final rule is narrow: a quarantined source is used only if its state is exactly `INTERRUPTED` (an owner-terminated run whose finished games are intact), and from such a source only a game with a decided result is used. Abandoned, unterminated and forfeited games are dropped by the extractor as before.

| Source | State | Used |
|---|---|---|
| `phase21-stage6` | COMPLETE_BOUNDARY | train |
| `see-262` | COMPLETE_BOUNDARY | train |
| `tt-266` | COMPLETE_BOUNDARY | train |
| `aa-1000` | COMPLETE_CAP | train |
| `mate-tt-337` | INTERRUPTED | train (admitted) |
| `fixed-260` | INTERRUPTED | train (admitted) |
| `singular-296` | INTERRUPTED | confirmation (admitted) |
| `pr315-sprt` | INVALID_EVIDENCE | excluded |

So the confirmation set is `singular-296` alone. `pr315-sprt` (3,114 games) was reserved but does not qualify, and the confirmation counts below do not include it. The manifest lists the admitted and excluded sources with their states.

## Counts

Training inputs: 36,720 games after de-duplication (7 duplicates removed), 36,495 of which contribute positions (16 are ineligible terminations, the rest produce no quiet positions). Terminations: 23,531 adjudication, 13,167 natural, 21 unterminated, 1 time forfeit. 17,560 distinct openings.

| Split | Positions | Games contributing |
|---|---|---|
| train | 303,332 | 29,129 |
| validation | 37,678 | 3,626 |
| test | 38,995 | 3,740 |

Positions before the split controls: 380,057 unique quiet positions, 3,629 within-game repeats collapsed, 220 positions with conflicting outcomes kept as an empirical mean. Dropped by the leakage controls: 34 positions seen from openings in different splits, and 18 positions whose mirror image sat in a different split.

Per-source games contributing to train: `phase21-stage6` 10,352, `mate-tt-337` 9,596, `see-262` 4,569, `tt-266` 2,822, `fixed-260` 998, `aa-1000` 792.

Confirmation: `singular-296` has 10,768 games, 10,691 of which contribute 112,223 positions. 87 of those also occur in the training positions (exactly or mirrored) and were removed, which leaves 112,136. The manifest's `games_from_quarantined_sources` counters count games in the replayed list from sources flagged quarantined, including the excluded `pr315-sprt`; the contributing counts above are the ones to use.

For comparison the first build, which excluded every quarantined source, produced 192,274 train, 23,817 validation and 24,732 test positions from 11,431 openings, and no confirmation positions at all.

## What this does not establish

The labels are game results, mostly adjudicated, from games between two Vex versions, so a corpus built from them describes how Vex games end and not a ground truth. The confirmation set is held out by game and opening, but it comes from one archive and one engine pair, so a tuned result that does well on it is evidence against overfitting to the training games and not evidence of strength. Whether any of this beats `data/quiet-labeled.epd` is untested. The next step, if I want it, is a Texel run on `train.epd` scored on `validation.epd`, then on `confirmation.epd` once.
