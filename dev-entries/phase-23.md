# Phase 23. External Strength Calibration

Opened 2026-12-06 by the owner, after Phase 22 closed with the publication of v0.7.0 (closing decision in `dev-entries/phase-22.md`).

Every strength number Vex has is against an earlier Vex. This phase measures Vex against engines it was not derived from, so the project has an external anchor, and it builds the setup to repeat that measurement later. It changes no engine behavior.

## Plan

**Objective.** Place the published v0.7.0 on a scale that other engines share, with an interval and with the caveats that go with it, using the fewest games that give a usable answer. Let the owner play and watch the same opponents in Cute Chess.

**Not in scope.** Engine improvements, NNUE training, profiling or performance work, any change to search or evaluation, and any tuning against the opponents. Those need a new roadmap decision. The opponents are never edited, and nothing third-party is committed to this repository.

**Fixed baseline.** The published `engine-uci-0.7.0.jar`, SHA-256 `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e`, commit `94cf0ed`. The match launcher refuses any other jar.

**Opponents.** Carballo 1.8, chess22k 1.14, Stockfish 4, Stockfish 8, Bagatur 5.5c, Stockfish 11 and Stockfish 19, pinned by SHA-256 in `tools/external-engines.json`. Sources, builds and compatibility: `docs/engineering/investigations/2026-12-06-phase-23-external-engines.md`.

**Stages.** Each stage after the first needs the owner's approval of the window, and each starts only after the previous stage's numbers are logged here, because the next opponent is chosen from them.

1. Setup. Done on 2026-12-06 (entry below).
2. Probe: 100 games each at 10+0.1 against chess22k 1.14 and Carballo 1.8 (200 in total), which also measures real throughput.
3. Adaptive opponent selection: 100 games a step. After each result is logged, the next opponent is the one whose CCRL reference is nearest the level the results suggest, so that the expected score is near 50 percent. Each step needs the owner's go-ahead.
4. Longer-time validation: repeat the closest opponent at a longer control (6 times the probe's, 60+0.6, is the suggestion) to see whether the result depends on time. The control and size are set by the owner after the probe's throughput is known.
5. Refinement is conditional and not planned. A 1,400-game match (plus or minus 15 Elo) is proposed only if the earlier steps show a score between about 35 and 65 percent and the owner wants a tight interval.
6. Report: Vex's score against each opponent with its interval, at which time control, and the CCRL rating of that opponent as the reason it was chosen. CCRL ratings select opponents. They are not added to a measured gap to give Vex a rating, and a comparison with CCRL's scale carries the transfer caveats.

An opponent whose score, interval included, falls outside 20 to 80 percent is skipped unless the owner asks for it.

**Gates, all inherited.** Native Windows (`tools/external_match.py` records whether a run was native). One thread per engine, 64 MB hash where an engine has the option, no books, no tablebases, no pondering, paired openings from `tools/noob_3moves.epd` with a recorded seed, 10+0.1 for the probe, concurrency 6, no score adjudication in the first runs, one match at a time. The host gate before each launch: mean CPU at most 15 percent and free memory at least 8,192 MiB, with other projects possibly active. Strength results are reported as "Vex scored X against engine Y", not as a rating.

**Exit criteria.** Vex has a measured score against at least two opponents that bracket it, each with an interval, or a named reason why not. Throughput for these matches is measured. The result is written up with the CCRL transfer caveats. The owner decides whether the ladder becomes a standing check for later phases.

## Roadmap decisions

### [2026-12-06] Open Phase 23, External Strength Calibration

**Built:** Documentation only, with this file. See the entry closing Phase 22.

**Decisions Made:** The owner opened this phase with a stated objective: let the owner play and watch Vex against unrestricted engines in Cute Chess, then benchmark against them under control. Branch creation does not allocate a phase and none after 23 exists. The plan above is the concise form of the owner's request plus my proposal for the ladder, and the proposal is not approved until the owner says so for a stage.

## Logged work

### [2026-12-06] Baseline reconciled, seven opponents installed and checked, Cute Chess configured, launcher prepared (validation infrastructure; no calibration game)

**Built:** `tools/external-engines.json`, `tools/external_match.py` and `tools/tests/test_external_match.py` (9 tests, nothing launches), the investigation write-up named above, and the external engines folder outside the repository with its manifest. On the owner's machine: the play folder now holds the published release jar as `vex-94cf0ed.jar` and `vex-current.jar` points to it, and Cute Chess has eight engine entries. The Cute Chess configuration was backed up first and the Vex entry is unchanged.

**Decisions Made:** The baseline is the release asset and not the candidate. They are the same bytecode (827 files each, all 801 class files byte-identical by content comparison, only the manifest and two `pom.properties` differ), so no earlier result is invalidated, and the old jar stays in the play folder. For Stockfish 4 and 8 the owner chose to build the official tags locally over using a third-party binary or deferring them, so they are not official distributed binaries and the manifest says so wherever they appear. Bagatur is 5.5c, the newest, with the 40/15 anchor coming from 5.3 and the Blitz list. The launcher reuses `sprt_linux.py` and its validator unchanged. It names engines by id because the validator needs names without spaces. I did not generalize `fixed_count_match.py` to external engines, because its provenance, NNUE preflight and argument builder are all two-jar shaped and a separate small launcher was less change. I did not change the Vex Cute Chess entry, which uses 8 threads and 256 MB, so Vex and the opponents are not equal in that GUI unless the owner changes it.

**Broke / Fixed:** Several things went wrong on the way. The official download URLs for old Stockfish releases now return an HTML page with status 200, so my first three downloads were not zips, and I noticed from the size and the first bytes. Zig's driver rejected `__DATE__` and the Stockfish 8 link failed with LTO, and Stockfish 4's `std::auto_ptr` failed under the default C++ standard, all fixed through build variables without touching source. Carballo and Bagatur answered the first probe with book moves because their books default to on. And Cute Chess warned that Carballo and Stockfish 4 have no `Ponder` option when I sent it, so I removed that setting. The first launcher run was judged INVALID_EVIDENCE by the validator because of the display name with a space, which is the id fix above. A throwaway output folder from that run could not be deleted (the delete was blocked by a safety check) and is listed in the investigation note.

**Measurements:** Bench signatures of the local builds: Stockfish 4 4,132,374 and Stockfish 8 5,926,706, both equal to the official ones in the tag commits. Handshake and `go movetime 300` for all seven opponents plus the Vex release jar: every engine returned `uciok`, `readyok` and a legal move. Native smoke runs at 2+0.02, concurrency 2, one opening pair per engine, seed 1: seven runs, all COMPLETE_CAP with 2 games, 1 complete pair, 0 abandoned, 0 unterminated, 0 orphan openings, no engine process left behind. Their scores (Vex lost 13 of the 14 games and drew one) mean nothing: two games each, at a time control short enough for Java warm-up to matter, and I did not look at them as evidence. Host gate before them: mean CPU 3.73 percent (maximum 8.27), free memory 12,351 MiB. Stockfish 19 reports the `x86-64-avx512icl` build on the 7700X. CCRL 40/15 list of 2026-12-04, single CPU: Stockfish 19 3628, Stockfish 11 3491, Bagatur 5.3 3409, Stockfish 8 3358, Stockfish 4 3155, chess22k 1.14 3115, Carballo 1.7 2739 (Carballo 1.8 and Bagatur 5.5c are not on it).

### [2026-12-06] Qualification round: JAR record corrected, Bagatur tablebases and priority checked, manual Cute Chess entries added, ladder revised (validation infrastructure; no calibration game)

**Built:** Five manual Cute Chess entries (`chess22k 1.14 8T-256MB` and the four Stockfish builds with the same suffix), each 8 threads and 256 MB, next to the existing single-thread 64 MB entries, which stay. The Cute Chess file has 13 entries now and is backed up before this round. Revised ladder, CCRL framing and Bagatur sections in the investigation note, and `10+0.1` as the match default in `tools/external-engines.json`. Worktrees that were no longer in use were removed.

**Decisions Made:** The JAR comparison record is the earlier one: 827 files, 801 byte-identical class files, and only the manifest and two `pom.properties` differ. My first write-up said 937 entries and CRC equality, and the 937 was the zip listing's entry count including 110 directory entries, so I compared extracted contents again and the two records now agree. The probe is 100 games per opponent at 10+0.1 and everything after it is chosen from results: adaptive opponent selection in 100-game steps, a longer-time check, and refinement only if the earlier numbers justify it, so no 1,400-game match is planned. CCRL ratings only decide which opponent to play next, and no CCRL-scale Vex rating is derived from a measured gap. Bagatur's tablebases are on by default and have to be switched off through `SyzygyPath`, and I did not modify the engine, its source or its launcher. Carballo and Bagatur stay single-threaded in Cute Chess because they have no multi-thread option to set. The 8-thread entries are for manual games only. The calibration matches do not read the Cute Chess file.

**Broke / Fixed:** The `SyzygyPath` default I stored for Bagatur in the Cute Chess file was `<empty>`, which is not what the engine advertises (its bundled `data/egtb` folder), so if Cute Chess skips options at their stored default the tables would have stayed on. I stored the advertised default. My first probe of the new 8-thread entries sent `quit` right after `go`, which stops the search at once, so its moves meant nothing, and I redid it waiting for `bestmove`.

**Measurements:** Bagatur on a pawn ending for 600 ms: with no `SyzygyPath` sent, 99,104 table hits in 224,251 nodes. With `<empty>`, an empty string and a missing folder, no table hits are reported in any of the three. The bundled set is 22 tables of 3 to 5 pieces, 12 MB. `SyzygyOnline` defaults to false. Bagatur's start-up code asks for realtime priority through `wmic`, which this Windows build (11, 10.0.26300) does not have, and all eight engines ran at `Normal` priority 0.8 s into a 1.5 s search. The five 8-thread entries each accepted `Threads` 8 and `Hash` 256 and searched to depth 13 (chess22k) or 17 to 21 (Stockfish). Not verified: what Cute Chess sends on the wire for `SyzygyPath <empty>` (needs a game, so it waits for an approved window), and the GUI dialog itself, which I did not open.

**Review:** One read-only review of `tools/external_match.py` (Codex, `gpt-6.1-terra`, medium) found eight defects, and I fixed seven of them in this change: the launch command now has to start the pinned artifact, outputs cannot overwrite a verified input, option names are compared ignoring case and spacing on both sides with `Hash` and `Threads` fixed, a relative engines folder is made absolute, the PGN's players must be Vex and the selected id, the pins are rechecked before and after the run, and a real run refuses to start while Cute Chess is running or free memory is under 8,192 MiB. The recheck narrows the window for a file changed between hashing and launch and does not close it. Left alone and open: if Cute Chess crashes, `tools/sprt_linux.py` does not kill an engine it started (shared with the other launchers), the mean CPU gate is still the operator's check, and the files Bagatur loads next to its jar are not pinned. Table and details in the investigation note. Tests: 20 offline tests, `--prepare-only` for all seven engines.
