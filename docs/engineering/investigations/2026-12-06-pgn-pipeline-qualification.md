# PGN post-processing pipeline (#181): coverage, qualification and integration

Written 2026-12-06 for Phase 23. The pipeline already existed (`tools/sprt_pgn_pipeline.py` and `tools/pgn_pipeline/`). This note records what it had processed, whether it can be trusted on games between different engines, what I changed so every future match gets its output automatically, what the independent review found, and a proposal for a local championship. No match, Stockfish analysis, profiling or training was run for any of it. The replays used the published v0.7.0 jar.

## 1. Archive coverage

I started from the question of which archives have real pipeline output, as opposed to a match validation or a release analyzer result. A validated match is not a processed one, so nothing was assumed.

Before today, pipeline outputs existed for the 2026-11-28 acceptance runs under `tools/output/pgn-pipeline-acceptance-2026-11-28/`. The classical corpus build of 2026-12-02 had also run the pipeline's validation on eight older sources, but only as a gate (`source_validation` in its manifest). None of those eight had statistics or diagnostics written for them, and I did not find any report for the runs made after 2026-11-28 (the RFP, history, LMP, stability, formula, qsearch, shelter and passer screens, the release comparison, the v0.7.0 against v0.6.0 run and the NNUE screens).

I ran the light pass (validation, statistics, diagnostics) over every finished archive that has a PGN on this host, one at a time at low priority, into `tools/output/pgn-pipeline-2026-12-06/archives/<name>/`. Those outputs are local and gitignored, like the other run outputs. Each manifest records the source hash, and I recomputed every hash from the file now on disk. All 23 archives of the first group matched.

| Archive | Games | Validation state | Quarantined | Games, NEW W / D / L |
|---|---|---|---|---|
| classical-screen B, 400 games | 400 | COMPLETE_CAP | 0 | 131 / 134 / 135 |
| classical-screen C, 400 games | 400 | COMPLETE_CAP | 0 | 128 / 136 / 136 |
| classical-screen D, 400 games | 400 | COMPLETE_CAP | 0 | 147 / 116 / 137 |
| classical-screen D, 2000 games | 2000 | COMPLETE_CAP | 0 | 706 / 608 / 686 |
| formula-377 screen | 1000 | COMPLETE_CAP | 0 | 269 / 388 / 343 |
| history SPRT | 2395 | COMPLETE_BOUNDARY | 0 | 826 / 884 / 680 (5 unfinished) |
| LMP SPRT | 1572 | COMPLETE_BOUNDARY | 0 | 554 / 597 / 416 (5 unfinished) |
| RFP SPRT | 984 | COMPLETE_BOUNDARY | 0 | 402 / 319 / 258 (5 unfinished) |
| partial-root screen | 2000 | COMPLETE_CAP | 0 | 598 / 818 / 584 |
| stability screen | 2000 | COMPLETE_CAP | 0 | 692 / 716 / 592 |
| qsearch-promo-378 screen | 1000 | COMPLETE_CAP | 0 | 296 / 392 / 312 |
| shelter-278 screen | 1000 | COMPLETE_CAP | 0 | 309 / 422 / 269 |
| passer-278 screen | 1000 | COMPLETE_CAP | 0 | 287 / 418 / 295 |
| passer on shelter screen | 1000 | COMPLETE_CAP | 0 | 262 / 406 / 332 |
| release comparison v0.6.0 | 2000 | COMPLETE_CAP | 0 | 922 / 692 / 386 |
| v0.7.0 against v0.6.0 | 2000 | COMPLETE_CAP | 0 | 1231 / 584 / 185 |
| nnue353 F1 | 60 | COMPLETE_CAP | 0 | 6 / 1 / 53 |
| nnue353 control | 60 | COMPLETE_CAP | 0 | 3 / 5 / 52 |
| mate-tt SPRT | 0 | INTERRUPTED | 1 | quarantined |
| pr315 SPRT | 0 | INVALID_EVIDENCE | 1 | quarantined |
| qsearch-267 | 0 | INVALID_EVIDENCE | 1 | quarantined |
| stop-test | 0 | INTERRUPTED | 1 | quarantined |
| stop-smoke | 0 | INTERRUPTED | 1 | quarantined |

A second group came from the NNUE research folders: 17 more archives (16 finished ones, all COMPLETE_CAP with nothing quarantined, and one invalid copy). Their manifest hashes also match the files on disk.

| Archive group | Archives | Games each | Result of the NNUE side (NEW) |
|---|---|---|---|
| nnue-stage1-screening (arms 01 to 11) | 11 | 60 | 0 to 3 wins per arm, 56 to 60 losses |
| nnue-ladder-stage1, four arms | 4 | 60 | 1 to 3 wins, 55 to 59 losses |
| nnue-ladder-stage1, control-e3-repaired | 1 | 300 | 28 wins, 19 draws, 253 losses |
| qsearch-267 (the copy under `tools/output`) | 1 | 0 | INVALID_EVIDENCE, quarantined |

Those NNUE results are as the PGNs record them. I did not interpret them here, and they are not comparable with the classical screens above.

In all, 40 archives have a light-pass output (23 classical and release archives, 17 NNUE ones), each rerun with the fixed pipeline, and none has a source whose scores look White relative.

What this shows, and what I kept apart:

- **Invalid evidence stays out.** The five archives with state INTERRUPTED or INVALID_EVIDENCE are quarantined, so they contribute no games to any statistic and are listed here only so the gap is visible. I did not try to repair them.
- **COMPLETE_BOUNDARY is a valid SPRT end** (the run stopped on a boundary with a few unfinished games), and the unfinished games are counted as unfinished, never as results.
- **Six older sources have no output.** `phase21-stage6`, `see-262`, `tt-266`, `fixed-260`, `aa1000` and `singular-296` were validated only inside the 2026-12-02 corpus build, and their PGNs are not on this host under the run folders I searched. I did not process them. Nothing in the pipeline prevents it, if the files turn up.
- **The five manual external games** (three against chess22k, two against Stockfish 4) are in a separate output folder. The PGNs were copied into the play folder by hand, so their state is `standalone_pgn` with no log to validate against. That is recorded as it is, and nothing about them is called validated.
- **One recorded defect.** The `provenance.json` of `stop-test-2026-12-03` holds the text `fatal: not a git repository` in a commit field. It is in the archive's own record, so I left it, and no figure here depends on it.

## 2. Qualification on games between different engines

The original statistics assumed Vex was one of the two players (`vex_mover_cp`). Manual games and external matches break that, so I checked what actually held.

| Question | How I checked | Result |
|---|---|---|
| Names with spaces and digits, in either colour | The recorded Vex against Stockfish 19 games (`Stockfish 19 8T-256MB`, Vex as White and Black), replayed by the real `PgnReplayer`, plus the five manual games | Attribution follows the PGN names. Results, head to head and colour splits are right for both engines. A test with `NEW` and `OLD` and one with a name containing spaces both pass. |
| Who a score belongs to | Cute Chess prints the mover's own score. The strong-ply sign check (a score of 300 cp or more should agree with the eventual winner) | 240 of 240 agree on the manual games, and at least 0.9 on the recorded fixture. The old keys were left in place and neutral ones (`mover_cp`, `engine_white_cp`) added beside them. |
| Legal replay | The replayer rejects an illegal move | All games replay. The fixture has a start position that is not the standard one, and that works. |
| Termination | Classification from the PGN tags and comments | Checkmate, threefold repetition and adjudication are separated. Both Stockfish 19 losses are natural endings. |
| Full history | Each diagnostic position carries the move list from the start | Present, so a position can be rebuilt without the PGN. The critical positions for the manual games use it. |
| One sided annotations | The manual games have scores on both sides, but a copied PGN may not | A side without scores gets results and times and no evaluation figure. Tested. |
| Quarantine and duplicates | Excluded unless asked for | Tested for both the summary and the diagnostics. |

### 2.1 A limit the review found in how perspective is decided

The pipeline decides whether scores are relative to the mover from the PGN's tags: a `TimeControl` tag means Cute Chess, so the scores are taken to be mover relative. A White relative file that carries that tag would be inferred to be mover relative, and Black's scores would then be read with the wrong sign. The review reproduced this. The pipeline's flag for this is called `verified_mover_at_ply`, a historical name: the perspective is inferred from the tags and, after the check below, cross-checked against the results, but it is never independently verified.

I added a check on the data itself. For each source, over the decisive games, the share of strong plies (300 cp or more) whose sign agrees with the result is computed. Mover relative scores agree almost always, White relative ones about half the time. A source with at least 20 strong plies and an agreement share under 0.65 is listed in `perspective_suspect_sources` and left out of every evaluation figure, while its results still count. A source with fewer than 20 strong plies cannot be judged and keeps the inferred flag. That last point is a real limit: a single short manual game cannot be checked this way, so its perspective rests on the tag alone.

## 3. What the pipeline can say about engine development

I asked which of the requested questions the existing output answers, and whether anything was missing that I could show to matter.

| Question | Where it is answered | Status |
|---|---|---|
| Advantage conversion | `engine_summary.json`: games with a sustained lead of 200 cp or more over three own moves, and how they ended | Existed in the diagnostics. Now per engine, by name. |
| Defensive recovery | Same file, for a sustained deficit | Same |
| Phase specific weaknesses | Where a lead was lost (opening, middlegame, endgame), the phase a deficit began in losses, own evaluation drops by phase | Added to the summary. |
| Time use | Per move mean, median, 95th percentile, share under 10 ms, and mean by phase | Added. |
| Critical positions | `pgn_diagnostics.jsonl`, with the full move history and the FEN | Existed. |
| Under-reported deficit | `deficit_underreport` | Added, because the manual games raised a question the old output could not answer. |

**The one figure I added because of a demonstrated gap.** In the manual external games, Vex repeatedly showed a smaller deficit than its opponent while the opponent's advantage built, and nothing extracted that. The fifth game, a rook endgame loss to Stockfish 4, has a smaller and shorter lived gap (median +1.65 pawns, 59% of pairs at 1.0 or more, against 85% to 96% in the other three losses), which is one reason the figure is kept as an observation. `deficit_underreport` takes each Vex move and the opponent's reply score for the same position one move later, keeps the pairs where the opponent's own score is at least +100 cp, and reports Vex's score plus the opponent's (positive means Vex showed less of a deficit), with both search depths. It is an observation only. The depths matter because an opponent searching to depth 28 against Vex's 17 can see a threat earlier without Vex's evaluation being wrong, so the figure never names a cause.

While rerunning it I found the first version was wrong in one way: chess22k prints a mate as a huge centipawn score (+327.26), which pushed one game's mean gap to 3,847 cp. Pairs with a mate range score on either side are now dropped, a test covers it, and the figures in the parameter assessment were recomputed from the corrected output.

I did not add anything else. Phase specific weaknesses, conversion and recovery needed no new extractor, only a per engine view of what was already collected. Reference based classification (Stockfish labeling) and corpus extraction stay opt-in and are not in the light pass.

## 4. Integration into the shared match workflow

Future valid matches now get the light pass without anyone asking for it.

- **Where it runs.** `tools/sprt_linux.py` after a valid SPRT verdict, `tools/fixed_count_match.py` and `tools/external_match.py` after COMPLETE_CAP (and, for the external launcher, only when the players and artifacts are as expected), and `tools/sprt.ps1` after the validator succeeds. It never runs on a stopped, interrupted or invalid run.
- **Where the output goes.** Beside the evidence, in `<pgn stem>.postprocess/`, with a `postprocess_status.json`. The evidence itself is not touched. If the directory already exists and is not one this pass made, nothing is written into it.
- **Validity is a separate fact.** Whatever happens in post-processing is recorded as a status under `postprocess` in the run's provenance and never raised. The verdict, the exit code and the completion classification are unchanged. The launcher saves the verdict to disk before post-processing starts, so a hang or an interrupt cannot lose it.
- **Opt-in parts.** `--mode quiet-corpus`, `blunder-corpus` and `--stockfish` are explicit. Light mode refuses `--stockfish` instead of starting it.
- **No host paths.** Manifests record the jar's hash, not its path. A status message keeps only the last component of any path. An input outside the base directory is labelled with its last two path components and a digest if two collide.

## 5. Independent review

One read-only review of the new infrastructure, with the contracts above as the yardstick. It found eleven items. I checked each against the code before changing anything.

| # | Finding | Decision |
|---|---|---|
| 1 | The output directory could overlap existing match evidence (a log passed inside `<stem>.postprocess/`) and the report writer would replace it | Fixed: a directory not made by this pass is refused, status file included. |
| 2 | The replay had no timeout and ran before the final record was saved, so a hung JVM could hold the launcher, and Ctrl-C there lost the verdict | Fixed: a 600 s timeout, the record written first in all three launchers, and an interrupt recorded as a status. |
| 3 | Raw exception text put absolute paths into the status and provenance | Fixed: path components are cut to the last one, and the launcher records only the exception type when the tool itself cannot load. The external label keeps the last two path components by design, so a parent folder named after a person would show in it. That is a limit I left. |
| 4 | Perspective inferred from tags could attribute White relative scores to Black | Fixed as described in 2.1, with a limit for small sources. |
| 5 | The PowerShell call did not check the child's exit code and could leave it as the script's | Fixed: it warns and resets the exit code. Checked on native Windows (section 5.1). |
| 6 | Two inputs outside the base with the same last two components got the same label, merging their counts | Fixed with a digest suffix. |
| 7 | Both medians returned the upper middle value for an even count, and a test asserted the wrong value | Fixed, and the test corrected. |
| 8 | A pass that replayed no game reported `ok` | Fixed: it is a failed status. |
| 9 | Manual light mode with `--stockfish` started Stockfish | Fixed: it is refused. |
| 10 | Light mode could use a lot of memory on an archive of 10,000 games with annotations on every ply | Not changed. The review marked it plausible and I did not measure it. The largest archive here has 2,395 games. |
| 11 | An unscored move does not break a sustained run | Not changed. The summary defines a run as consecutive own scored moves, and the docstring says so. |

Test coverage after the fixes: 40 tests in `tools/tests/test_pgn_postprocess.py`, and the 133 tests in the launcher, external match, sprt and validation modules pass with 10 skipped as before, as do the fixed-count, stream cleanup and integration modules. New tests cover each fixed item except the PowerShell change, which has no test suite and was checked by hand on native Windows instead.

### 5.1 Native Windows check of the PowerShell post-processing block

No strength match was started. I ran PowerShell 7 and the native Windows Python 3.13 against a scratch copy of the tools, the recorded Vex against Stockfish 19 fixture and the published v0.7.0 jar. The harness parsed the whole of `tools/sprt.ps1` with the PowerShell parser (0 errors), cut the post-processing block out of it unchanged, and ran that block under four conditions, each starting with a stale exit code of 99 to stand in for the earlier steps of the real script:

| Case | What happened |
|---|---|
| Real run on the fixture | The pass finished: 2 games, status `ok`, eight output files including the manifest and the engine summary, and `$LASTEXITCODE` was 0 afterwards. |
| The Python child exits 7 without writing anything | A warning that post-processing exited with code 7 and that the verdict is unaffected, and `$LASTEXITCODE` was reset to 0. |
| Python missing | The call's terminating error was caught by the `catch`, a warning was printed, and `$LASTEXITCODE` was 0. |
| The PGN does not exist | The tool wrote a failed status (`FileNotFoundError`, path reduced to the file name), printed that the verdict is unaffected, and exited 0. |

This covers the exit code handling and the failure paths of the block. It does not run `sprt.ps1` end to end, which would need a match, and the block was run from a scratch directory, not from the native checkout.

## 6. Local championship proposal (not implemented)

I looked at what a TCEC or CCC style local event needs that this repository does not already have. Almost everything it needs exists, so the proposal is a procedure on top of existing tools, with no new platform.

**What exists and would be reused**

- `tools/external-engines.json` and `tools/external_match.py`: hash pinned engines, one thread and 64 MB hash, paired openings, no book, no pondering, no adjudication at first, the launcher's resource gates and cleanup.
- The Cute Chess round robin and gauntlet modes, and `-tournament`, `-games 2` with `-repeat` for colour reversed pairs.
- This pipeline: `--post-run` on each finished pairing, `engine_summary.json` for per engine and head to head tables.
- The Cute Chess GUI entries added today, for watching games by hand.

**Proposed procedure**

1. **Entrants and identity.** A fixed list from `external-engines.json`, each by its pinned binary hash, plus one pinned Vex jar. The identities are recorded in the event manifest before the first game and rechecked after the last one. A changed file voids the event.
2. **Format.** Round robin among the entrants, played as a series of pairings run one match at a time, in the order of their expected closeness so an early stop leaves the useful pairings done. A pairing is a fixed number of colour reversed opening pairs, from the same opening file for every pairing.
3. **Time control.** Staged. 10+0.1 for a first round, then a longer control (for example 60+0.6) only for the closest pairings from the first round. One thread per engine and 64 MB hash for the seeding stages. A separate, labelled stage can use the 8 thread and 256 MB entries for a manual showcase, and its results are not mixed with the single thread ones.
4. **Adjudication.** None in the first stages, as for the calibration matches. If a later stage needs it, it is stated in the event manifest and kept identical for every pairing.
5. **Standings.** Points and head to head from `engine_summary.json`, plus a Bradley-Terry fit (a few lines of standard library code) with its interval. CCRL ratings are used to choose and order entrants, never to anchor Vex's rating.
6. **Archive.** One folder per event with the event manifest, each pairing's PGN, log, provenance and `.postprocess` folder, and a standings file. Historical archives are never reused or rewritten.
7. **Gates.** One match at a time, never beside a manual game or a native match. CPU and free memory checked before each pairing and recorded. A pairing that fails validation is rerun in full, never merged.

**What it would take.** A small driver script that reads the event list and calls `external_match.py` once per pairing, and a standings script. I estimate both are small because the launcher already returns a validated result and the pipeline already produces the tables. I have not written either and do not propose to until a calibration probe has been run and the ladder in the Phase 23 plan has shown which opponents are worth pairing. A Cute Chess GUI tournament remains the right tool for watching games, with no pipeline integration beyond saving its PGN.

## 7. Open items

- The six older sources named in section 1 are unprocessed.
- `sprt.ps1` has not been run end to end with the new block, because that needs a match. The block itself was checked on native Windows (section 5.1).
- Memory use on archives far larger than the 2,395 game one is unmeasured.
- Perspective of a single short manual game rests on its tags, as described in 2.1.
- The post-processing pass, its tests, and the documents here are uncommitted. Nothing was committed, pushed or merged.
