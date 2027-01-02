# Changelog

All notable changes to **Vex Chess Engine** are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

### Changed

- **Empyrean I is the default evaluator,** in a plain `java -jar` and with the vector module. `EvalType` is `NNUE` unless it is set, and Classical is one option away. The search and both evaluators are those of v0.10.0, and at depth 13 both visit the same nodes as there. The evidence is in `docs/engineering/investigations/2027-01-01-empyrean-default-matches-results/README.md`.
- **Every `engine-uci` jar contains Empyrean I.** Packaging fails when the network is missing or is another file. `-Dvex.networkDir` is no longer needed, and the release workflow has no choice of a network any more.
- An engine whose network is missing or changed ends with status 2, as before, and now says how to go on. It never plays Classical in its place.
- `--bench` measures Classical unless `--eval-type` names NNUE, so older figures stay comparable. `bench` inside a session measures the evaluator of the session, which is now NNUE.

### Updating

- Some GUIs save all options of an engine and keep sending `EvalType` = `Classical`. Set it to `NNUE`, or add the engine again.
- `EvalFile` is read without `EvalType` now. A path that was left there is used, and the engine ends with a message when it does not exist. Clear the option to use the network in the jar.
- Peak memory against Classical at one thread is 9 MiB higher in a plain start and 73 MiB higher with the vector module, measured on v0.10.0.
- Evaluation parameters in a `--param-overrides` file belong to Classical. The engine warns about them, and the match launchers ask for `EvalType=Classical`.

---

## [0.10.0] - 2027-01-01

Search is the subject of this release: quiet moves are ordered with the moves before them and skipped when they promise nothing, and several wrong answers are corrected. Classical stays the default and Empyrean I the optional network, with unchanged weights. The figures below come from different kinds of evidence, kept apart: three fixed-count matches of the release candidate against the published v0.9.0, tests and screens of single changes on the way, and timings. All matches are internal self-play between versions of Vex, on one thread and one host. Their figures are not externally calibrated Elo ratings. All three matches of the candidate passed.

### Highlights

- **Classical against v0.9.0 at 5+0.05:** +48.6 Elo (one-sided 95 percent bounds +38.4 and +58.8) in 2,000 games, 794 wins, 690 draws, 516 losses.
- **Classical against v0.9.0 at 20+0.2:** +79.5 Elo (+66.1 and +93.0) in 1,000 games, 392 wins, 441 draws, 167 losses. The question fixed in advance was whether a loss of 20 Elo can be excluded.
- **Empyrean I in both versions at 5+0.05:** +67.2 Elo (+57.9 and +76.5) in 2,000 games, 759 wins, 864 draws, 377 losses. The question fixed in advance was whether a loss of 15 Elo can be excluded.
- **Local Syzygy tables at the root.** `SyzygyPath` works now. It is off by default.
- **More memory with Empyrean I.** The peak rose by 15.1 MiB against v0.9.0, which missed the registered limit of 10. The owner accepted that by an explicit exception, and the check stays recorded as failed.

### The release candidate against v0.9.0

| Match | Games | Wins, draws, losses | Elo | Bounds, one-sided 95 percent | Registered question | Outcome |
|---|---:|---|---:|---|---|---|
| A. Classical, 5+0.05 | 2,000 | 794, 690, 516 | +48.6 | +38.4 to +58.8 | stronger than v0.9.0 | pass |
| B. Classical, 20+0.2 | 1,000 | 392, 441, 167 | +79.5 | +66.1 to +93.0 | a loss of 20 Elo is excluded | pass |
| C. Empyrean I in both, 5+0.05 | 2,000 | 759, 864, 377 | +67.2 | +57.9 to +76.5 | a loss of 15 Elo is excluded | pass |

- **Protocol.** Native Windows, one thread, Hash 16, concurrency 6, 3-move openings, each played with both colours. Both sides had the same options and no tables. Games were adjudicated as a win at 4 pawns agreed by both sides for 5 moves, and as a draw from move 40 within 0.1 pawns for 8 moves.
- **What the figures do not say.** They hold for these time controls, one thread and this host. They are no measure against other engines, at longer controls or with more threads, and no single change is credited with them. A was registered to show a gain. B and C were registered to exclude a loss, so their figures are estimates of one match each. That B is larger than A is no finding about time controls.
- **Every game was replayed** from the records and the statistics were computed a second time by a separate script, with the same results.
- **Played on the registered jar.** Commit `c09f9463`, SHA-256 `c32c299e5e2a81b961022a9ca1dc199af8418af56a642f1973c9a765f6dd932c`.
- **It was the second candidate.** The first one lost more won endgames than allowed, and with Empyrean I also a drawn one by its first move at 20,000,000 nodes. It was not released. The corrections are #641 and #643.

### Search changes and their tests

Each row is a comparison with the develop of its time at 5+0.05. Intervals are two-sided 95 percent intervals. The figures do not add up. A test that stops at its bound overstates the size on average. A screen that passes shows no large regression and no gain.

| Change | Empyrean I | Classical |
|---|---|---|
| Quiet moves that would be reduced are skipped when the static value is not above alpha (#588) | SPRT [0, 10] accepted, 4,082 games, +9.8 (+1.9 to +17.7) | SPRT [-10, 0] accepted, 1,650 games, +8.4 (-4.7 to +21.6) |
| Continuation history in the order of quiet moves (#602) | SPRT [0, 10] accepted, 1,149 games, +21.8 (+7.1 to +36.6) | SPRT [-10, 0] accepted, 411 games, +50.2 (+23.5 to +77.6), a check against a loss. The qualification stays failed under one condition, `mates-801`, and the owner accepted the change by exception |
| A move that failed high is played when the clock cuts the iteration (#609) | screen passed, 2,000 games, +16.2, standard error 5.8 | not screened |
| A search that is cut before any result answers with the first move of its own ordering (#608) | screen passed, 2,000 games, +4.3, standard error 5.6 | not screened |
| Skipped moves are searched before a node claims to be mated (#584) | screen passed, 2,000 games, +5.7, standard error 5.6 | screen passed, 1,000 games, -11.1, standard error 8.3 |
| Draw rules in quiescence (#625) | not screened | screen passed, 1,000 games, -6.6, standard error 8.8 |

### Endgames

- **Mates against a bare king.** With the table kept between moves, scores of earlier searches led Vex around in circles. They are set aside and replaced when the root is such an ending (#641). Mates with two bishops or a rook became shorter than in the first release candidate. Against v0.9.0 there is a single game, `mate-kbbk` in 35 plies instead of 45, which shows no general gain.
- **Rook and bishop against rook with Empyrean I.** Classical scores this ending when the search starts in it, and the table is emptied when a game enters or leaves it (#643). In 40 drawn starts against Stockfish 19 Vex held 37 instead of 20. The preregistered diagnostic on single moves had failed (+3.3 points, 95 percent interval -0.1 to 6.8), and the owner included the change on exploratory evidence from the games. The ending comes up in about one game of 200.

### Syzygy tables

- **`SyzygyPath` reads local tables** and keeps every root move that preserves the result under the fifty-move rule. The search chooses among them. Works with `searchmoves`, `go mate`, repetitions and castling rights (#626). Limits: no probe inside the search, no table score in the output, files of 2 GiB or more are skipped, the checksum of a file is not read, and tables of 6 and 7 men were not tested. No match was played with tables. The decoder is a translation of Fathom (MIT, see `NOTICE`).
- **Online answers at the root** (`SyzygyOnline`, off by default) no longer play an unsearched move when the server has no result, and they respect the halfmove clock (#619).

### Speed

- The accumulator update of Empyrean I is one pass instead of two: 0.953 of the time for the same tree at depth 13 (#558).
- Every move starts sooner, because a continued game is no longer replayed and a table is computed once (#631).
- Time to depth 13 against v0.9.0, native Windows, 7 pairs: 0.94 with Classical and 0.80 with Empyrean I. The two versions search different trees, so this is no strength figure.

### Correctness and protocol

- `go movetime` uses its whole time instead of stopping after as little as 75 percent of it (#590), and `movetime 0` is answered instead of ending the process (#592).
- A malformed or illegal FEN is refused with a message and no longer ends the process (#595).
- Games of 768 plies and more no longer end the process (#597).
- Clocks without an increment: late moves need less time, and no game was lost in 48 registered games at 10+0 without lag (#631, #601).
- `go searchmoves` no longer answers from the opening book with another move, and `time` and `nps` run on across `ponderhit` (#624).
- The engine reads a second version of the network format, for research networks (#572).
- The REST module, which is not part of the release, uses Tomcat 10.1.62 (#604).

### Costs and known defects

- **Memory with Empyrean I.** At depth 13 with one thread and Hash 64 the median peak is 248.5 MiB against 233.4 in v0.9.0. In five-minute searches it holds about 11 MiB more, of which about 1 MiB is live data, and it does not grow. That suggests memory that Java keeps, but the cause is not established. With four threads the peak was 19.2 MiB higher. Classical needs 7.5 MiB more, within the limit.
- **Clocks without an increment and with lag.** With 10 to 20 ms of lag for each move, 4 to 14 of the 18 or 24 games in each tested setting were lost on time. Use an increment.
- **Mates.** Bishop and knight against a king was not mated within the fifty-move rule in any of 40 tested starts. Some known mates in 4 to 6 are reported two to three depths later than before #588. `mates-801` is an accepted regression with Classical (#602), and Empyrean I still misses `mates-60` and plays a longer mate in `src-3` (#533).
- **Speed exception.** The correction #584 missed the time limit of 1.05 with Empyrean I (1.061) against the version before it and was accepted by exception.
- **Rook and bishop against rook** reads about -4 pawns for the defender also where it is drawn.
- **Limits of a search.** `go depth N` ignores N when a clock is given as well.
- **Stalemate and dead positions.** Quiescence does not see a stalemate with 9 or more pieces or every dead position, and null move and razoring can value a stalemate wrongly.
- Open: #287, #477, #495 (partly corrected), #519, #533.

### Not included

- Probing local tables inside the search (#621), still in work.
- Internal iterative reduction (#587), rejected. It delays or loses known mates.
- The research network `h512_s8_a`, which has not been qualified for a release.

## [0.9.0] - 2026-12-20

Empyrean I, Vex's first own NNUE network, ships as an optional evaluator. Classical stays the default. The figures below come from two kinds of evidence, kept apart: matches of the frozen release candidate (self-play against Classical, and two external engines compared with v0.8.1's Classical), and offline gates and step-4 measurements. None of them is an absolute rating.

### Highlights

- **Optional evaluator, Classical default.** The release jar carries Empyrean I (`nnue/empyrean-1.nnue`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`). It is used only after `setoption name EvalType value NNUE`. An explicit NNUE request that cannot load its network ends the engine with status 2 and never falls back to Classical.
- **Self-play against Classical:** 164 wins, 14 draws, 22 losses in 200 games at 20+0.2 on the same jar, +308 Elo (95 percent interval +251 to +383). Accepted through a documented protocol deviation: the frozen verification failed because its script replayed searches at Hash 16 while the match ran at Hash 64. The original void verdict stays recorded.
- **Against two external engines at 10+0.1, one thread:** chess22k 1.14 48, 23, 29 and Carballo 1.8 83, 8, 9, against v0.8.1 Classical's 3, 12, 85 and 42, 22, 36 on the same openings and seeds. Paired over the 100 opening pairs: +0.4225 points per game (95 percent interval +0.350 to +0.495).
- **Costs:** about 53.3 MiB more peak memory per engine process (Hash 64, one thread), 0.863 of Classical's nodes per second, and known misses of short forced mates. The registered tactical and peak-memory gates failed and are not claimed to pass.

### Empyrean I

| Measurement | Games or positions | Result |
|---|---|---|
| Self-play against Classical, same jar | 200 games (100 colour-reversed pairs), 20+0.2, concurrency 6, native Windows, no adjudication | 164, 14, 22: +308 Elo (+251 to +383) |
| chess22k 1.14, candidate and v0.8.1 Classical baseline | 100 games each (50 pairs), 10+0.1, concurrency 6, no adjudication | 48, 23, 29 (+67, +9 to +128) against 3, 12, 85 (-402, -517 to -328) |
| Carballo 1.8, candidate and v0.8.1 Classical baseline | 100 games each (50 pairs), same conditions | 83, 8, 9 (+330, +247 to +462) against 42, 22, 36 (+21, -37 to +80) |
| Registered paired rule over both opponents | 100 opening pairs | +0.4225 points per game (+0.350 to +0.495), met |

How to read these:
- The self-play figure is relative to Vex's own Classical evaluator. It is not strength against other engines.
- The external comparison measures the candidate build as a whole against the published v0.8.1 jar. The candidate also carries changes merged since v0.8.1 (Classical's exact KPK knowledge and a UCI fix for discarded iterations), so the gain is not attributed to the network alone. A difference of Elo point estimates between the two matches is not reported as an improvement; the paired difference is the registered measure.
- All matches used one thread and short time controls (10+0.1 and 20+0.2). No measurement exists with more threads or longer controls.
- The matches played the frozen candidate jar `aa49aa65...` (commit `e5db07c7`). The release is built from develop. Its engine sources differ from `e5db07c7` by one three-line UCI change (`9b354335`, an empty `EvalFile` value selects the bundled network), and the build adds licence files, so the release jar's bytes differ from the match jar.

### Known weaknesses of Empyrean I

- **Short forced mates.** In `mates-60` the network's move gives up a forced mate in 3: Stockfish 19 scores the position after it 0.00 at depth 55. In `src-3` Classical finds a mate in 2 and the network's move keeps only a mate in 5. The registered tactical gate fails. Prefer Classical for mate finding and puzzle analysis.
- **Memory.** The registered peak-memory rule (at most 30.52 MiB more than Classical) fails at +53.3 MiB. The cost is paid by every process that runs the network.
- **Speed.** 0.863 of Classical's nodes per second on the same jar. The time-to-depth gate for Classical on the same jar passed (median ratio 0.9955, same nodes).

These are accepted for optional use only. Classical stays the default until a separate decision (#537).

### Licence and source

- Empyrean I is Copyright (c) 2026 Yash Karecha (coeusyk) and distributed under the GNU General Public License, version 3, like Vex.
- `networks/empyrean-1/` holds the network and `raw.bin`, the float weights of the final checkpoint it was quantised from, with their checksums. The training programs and their pinned inputs are in `docs/engineering/investigations/2026-12-17-first-own-network-data/`.
- Every UCI jar carries `META-INF/LICENSE`, `META-INF/NOTICE` and SLF4J's MIT text. Logback's copy is distributed under GPL-3.0 through section 3 of its LGPL 2.1.
- Each release now carries `engine-uci-<version>-third-party-sources.zip`, the sources jars of every third-party library shaded into the jar (SLF4J 2.0.16, Logback 1.4.14).

### Build and release

- Jars are repeatable on one host with the same JDK and line endings: a fixed archive time stamp and pinned jar, resources and shade plugins (#544).
- The release workflow can bundle Empyrean I from the tagged source (`network: empyrean-1`), checks its SHA-256, and smoke-tests Classical as the default and NNUE loading exactly that network. CI now builds and checks the bundled jar too.
- The match tooling checks the network identity of NNUE sides and allows Classical-only matches on jars without a network (#543).

### Correctness

- Endgames on the network path: Classical scores exact KPK and bare-king pawnless endings, and razoring is limited to nodes Classical owns. The simple mates, KPK and endgame assessment rules pass with their positions and thresholds unchanged (#534, #541).
- A bare `setoption name EvalFile value` clears a named network and returns to the bundled one (#541).

## [0.8.1] - 2026-12-15

A small release: one evaluation change with its own acceptance tests, one root ordering fix and two speed changes. Evidence kinds are kept apart below. The comparison against the published 0.8.0 stopped early at its SPRT boundary, so its Elo figure is an observation, not a measured size of the gain.

### Highlights

- **Strength:** against the published 0.8.0, a native SPRT (5+0.05, bounds [0, 5]) accepted H1 after 979 games: 366 wins, 235 losses, 378 draws, 56.7 percent. Cute Chess reported +46.8 +/- 17.1 Elo. The test stopped early at its upper bound, so the estimate overstates the effect. It is not a precise or guaranteed gain, and it does not split the gain among the changes below. See the strength test protocol for the host conditions during the match.
- **Time to depth:** the release candidate reaches depth 13 in 0.953 of 0.8.0's time (median of 7 paired native rounds, 0.941 to 0.976). The trees differ (4,360,731 nodes against 4,439,253), so this is not a same-tree speed figure.
- Classical evaluation stays the default. NNUE is optional and is not claimed to be stronger.

### Evaluation

- A passed pawn blocked by an enemy piece gets half its rank bonus (#475). It was tested against a frozen build of 0.8.0 plus #489:
  - A [0, 5] SPRT at 5+0.05 accepted H1 after 3,177 games. The pair-based estimate was +16.2 Elo (95 percent interval +6.9 to +25.5).
  - 400 games at 60+0.6 scored 53.1 percent (212.5 of 400, rule at least 50 percent).
  - Host load from outside the match was recorded late in both runs. Both validated without errors.

### Search

- The best move of the last finished iteration is ordered ahead of a stale transposition-table entry at the root (#489). Bench at depth 13: 4,363,463 nodes against 4,439,253. Native time to depth ratio 0.984. A 2,000-game regression screen against its parent gave +13.2 Elo (1.8 to 24.7). That screen tests for regressions and does not confirm a gain.

### Speed (node counts unchanged)

Native time to depth 13 against the develop build before them, with 4,439,253 nodes in every build:

- Incremental pawn Zobrist key and a single-array pawn cache (#471): 0.974.
- Node accounting compiled out of the default build (#473): 0.992.
- Both together: 0.968.

### Diagnostics and tuning support (no change to default play)

- `--bench-node-accounting` prints a node accounting summary after the bench (#473). The default bench output is unchanged.
- Three tuning-tool defects were fixed (#467). The evaluator's pawn-attack term now uses the same signed form the tuner applies, with the same node counts.

### Screened and not included

- Queen weight in king-zone attacks (#472) and queens in the pawn-threat term (#470): both passed a 2,000-game regression screen, with -5.0 and -7.1 Elo and no sign of a gain. Not merged.
- Adaptive null-move reduction (#493): rejected, because it delayed mate discovery on the tactical suites.
- Quiet queen promotion ordering (#490): deferred. Combined with #489 it breaks a warm-table mate-distance test.
- Production SPSA of four search constants (#480): inconclusive at its 10,000-game acceptance cap (+3.1 +/- 5.2 Elo). Production values are unchanged.
- Texel tuning of the Classical evaluation (#481): rejected offline before any game.
- A bucketed transposition table: no bucket width was selected, and the direct-mapped table is kept.

### Strength test protocol

- **Conditions:** native Windows, `tools/sprt_linux.py`, 5+0.05, one thread per engine, Hash 16, Classical evaluation, concurrency 6.
- **Openings:** `noob_3moves.epd` in random order with seed 20261233, each opening played with both colors. SPRT elo0 0, elo1 5, alpha = beta = 0.05.
- **Adjudication:** resign after 5 moves at 400 cp. Draw after move 40 when scores stay within 10 cp for 8 moves.
- **Outcome:** no time losses, illegal moves or disconnects. 5 games in progress at the boundary carry no result. The run validated as `COMPLETE_BOUNDARY`.
- **Host:** the first launch failed the CPU preflight (15.15 percent against a 15 percent limit) before any game was played, and a second launch passed (14.46 percent). One unrelated background process used about one CPU core throughout. Free memory was below the 8,192 MiB match floor in 8 of 75 samples. Host contention may explain part of the observed difference.
- **Jar identity:** the tested jar (`fd9e0884`, built from `bfc4afe`) has the same 805 class files as the released jar. Only the version metadata differs, plus the build timestamp.
- **Records:** #504 and `docs/engineering/investigations/2026-12-15-release-081-qualification-data/`.

### Known limitations

- A draw by repetition against the game history can be carried through the transposition table into another path (#287, open).
- Late move pruning and exchange pruning at depth-1 non-PV nodes can together drop every move that saves an attacked piece (#477, open). It was reproduced with test-only search settings and has not been demonstrated under the shipped settings.
- The strength results are single measurements on one host. The comparison with 0.8.0 ran at 5+0.05 only. Only #475 was also tested at 60+0.6.

### Runtime

- Requires Java 21 or newer: `java -jar engine-uci-0.8.1.jar`. A UCI client sends `uci` and `isready`. The engine answers `uciok` and `readyok`.
- Classical evaluation is the default. NNUE users select `EvalType=NNUE` and set `EvalFile` to a compatible network. `--add-modules jdk.incubator.vector` lets its accumulator use the Java vector API.

## [0.8.0] - 2026-12-10

Evidence kinds are kept apart below: one strength test against the published 0.7.0 that stopped at its SPRT boundary, speed measurements on identical search trees, and one search change with its own non-regression test.

### Highlights

- **Time to depth:** the release jar reaches depth 13 in 0.650 of 0.7.0's time (median 10,010 ms against 15,518 ms, 1.54x faster). Paired native `--bench`, 31 positions, one thread, Hash 16, 7 alternating rounds. The trees differ slightly because of #453 (4,439,253 against 4,466,430 nodes); this is not a strength result.
- **Speed on identical trees:** before #453, a development build reached depth 13 in 0.639 and depth 16 in 0.626 of 0.7.0's time (1.565x and 1.597x faster), with the same nodes.
- **Strength:** against the published 0.7.0, a native SPRT (5+0.05, bounds [0, 5]) accepted H1 after 439 games: 200 wins, 76 losses, 163 draws, 64.1 percent, +100.9 +/- 26.2 Elo. It stopped early at its upper bound, so the estimate overstates the effect, and it attributes nothing to any single change.
- Classical evaluation stays the default. NNUE is optional and is not claimed to be stronger.

### Search speed (behavior-preserving, node counts unchanged)

Each ratio is the native time to depth 13 against the develop build before the change.

- Legal moves are filtered directly instead of by making and unmaking every pseudo-legal move (#425): 0.854.
- Static exchange evaluation works from bitboards (#431): 0.885.
- Pieces are looked up by square from an index (#434): 0.897, and 0.899 at depth 16.
- Pruning decisions are made before the move is played (#420): 0.944.
- The clock is read once per 1,024 stop polls (#421): 0.981.

### Search change

- A PV node no longer takes an exact transposition-table cutoff inside its window (#453). The only change that alters the fixed-depth search: 4,439,253 nodes against 4,466,430 on the 31-position bench at depth 13. Native time to depth ratio 0.991 against the develop before it. A non-regression SPRT (bounds [-10, 0], qualified WSL2) accepted H1 after 1,280 games: 403 wins, 360 losses, 517 draws, +11.7 +/- 14.7 Elo.

### Time management and UCI

- The soft time limit no longer stops the first iteration (#427). The engine warms up at `isready` and enforces the hard limit inside depth 1 (#438).
- A bare `go` searches until `stop` (#448), and `go mate N` is supported (#451). Both were known limitations of 0.7.0 (#268).

### Correctness

- A sole legal capture is no longer pruned on a stale score (#419).

### Tuning and test support (no change to default play)

- `--param-overrides` fails closed on an unknown, malformed or out-of-range key (#417). It accepts 21 named search constants (#452) and the isolated and doubled pawn terms (#460), whose production values are unchanged.
- Search features can be switched off for experiments by a fail-closed system property (#436). The default search is unchanged.

### Screened and not included

- Lazy move selection (#440): time ratio 1.060, rejected.
- Cheap-first attacker tests in the square-attack check: time ratio 1.004, rejected.
- Tested on this release's engine after the release was frozen: the ply-2 improving fix (#468), inconclusive at its 10,000-game cap (+0.6 +/- 5.2 Elo); drawish endgame scaling (#469), H0 accepted after 6,457 games (-3.9 +/- 6.4 Elo), which measured exact dead-position scoring and heuristic drawish scaling only together.

### Strength test protocol

Native Windows, `tools/sprt_linux.py`, 5+0.05, one thread per engine, Hash 16, Classical evaluation, concurrency 6, `noob_3moves.epd` in random order with seed 20261209, each opening played with both colors. SPRT elo0 0, elo1 5, alpha = beta = 0.05. Adjudication: resign after 5 moves at 400 cp, draw after move 40 when scores stay within 10 cp for 8 moves. 270 of the 276 decided games and 23 of the 163 draws ended by adjudication. No time losses, illegal moves or disconnects. 5 games in progress at the boundary carry no result. The tested jar (`fd708479`, develop `c2ea26d`) has the same 804 class files as the released jar. The run validated as `COMPLETE_BOUNDARY`; its records and hashes are in `docs/engineering/investigations/2026-12-09-cumulative-release-sprt-v070-data/`.

### Known limitations

- A draw by repetition against the game history can be carried through the transposition table into another path (#287, open).
- Late move pruning and exchange pruning at depth-1 non-PV nodes can together drop every move that saves an attacked piece (#477, open). Reproduced with test-only search settings; not demonstrated under the shipped settings.
- Reverse futility pruning gives up some mate-finding at equal time (measured for 0.7.0, unchanged).
- The strength result and the speed ratios are single measurements on one host and one time control.

### Runtime

- Requires Java 21 or newer: `java -jar engine-uci-0.8.0.jar`. A UCI client sends `uci` and `isready`; the engine answers `uciok` and `readyok`.
- Classical evaluation is the default. NNUE users select `EvalType=NNUE` and set `EvalFile` to a compatible network; `--add-modules jdk.incubator.vector` lets its accumulator use the Java vector API.

## [0.7.0] - 2026-12-06

The kinds of evidence below are kept apart on purpose: accepted SPRT strength results, bounded non-regression screens, behavior-preserving performance measurements, and the cumulative comparison against 0.6.0. Elo figures from a test that stopped at an SPRT boundary are biased upward and mean "above the lower bound", not a size.

### Highlights

- Cumulative strength against 0.6.0: a 2,000 game fixed count match (5+0.05, paired openings) scored 76.15 percent, an estimated +201.7 Elo with a paired 95 percent interval of +188.0 to +215.9. It is one match, it depends on its adjudication settings, and it does not attribute any gain to a single change (details in "Cumulative comparison against 0.6.0").
- Fixed-depth speed: the median time to depth 13 on the 31-position bench fell from 62,585 ms to 15,329 ms (about 4.08 times sooner, median ratio 0.243), with 4,466,430 nodes against 21,713,284. The searches differ by design, so this is not a strength result.
- Classical evaluation stays the default. NNUE is optional and is not claimed to be stronger.
- Two candidates were screened and left out (#377 and #386, see "Candidates screened and not included").

### Search strength (accepted SPRT results)

- Reverse futility pruning for non-PV nodes (#351). H1 accepted at 979 games under bounds [0, 5] (W402 L258 D319, +51.5 +/- 18.0 Elo, LLR 2.96). Cost: in an equal-time test on positions with known mates it found fewer of them (14 down to 7 of 43 on the first sample, 9 down to 7 of 41 on a disjoint holdout). A depth cap did not hold up on the holdout and a threat-aware guard was not built.
- Persistent shared-row quiet history with bounded updates and a malus (#352). H1 accepted at 2,390 games under bounds [0, 5] (+21.3 +/- 11.1 Elo, LLR 2.95), measured against the branch that already had reverse futility pruning.
- Late move pruning of quiet moves at depth 3 and below (#372). H1 accepted at 1,567 games under bounds [0, 5] (W554 L416 D597, +30.7 Elo with a 95 percent interval of +17.2 to +44.3, LLR 2.96), against the develop that already had the two changes above. The archive validates as a complete boundary with no time losses, illegal moves or disconnects.
- All SPRTs ran on native Windows at 5+0.05 with six concurrent games, one thread per engine and paired openings.

### Time management and search correctness (bounded screens, no gain claimed)

- The best move stability scale of the time manager compared moves by object identity, so it never saw a stable move. It compares squares and reaction now (#380). A 2,000 game screen against the develop before it passed its predeclared rule: +17.4 Elo observed with a standard error of 6.2, threshold -10.2.
- When the hard time limit cuts an iteration, the search returns the best move of that cut pass if its score is exact, meaning strictly inside the window the pass used and not a mate or tablebase score. Otherwise it falls back to the last completed depth, as before (#383). A 2,000 game screen passed: +2.4 Elo with a standard error of 6.0, threshold -9.8.
- Quiescence big-delta pruning no longer prunes nodes that can promote (#378, issue #267). A 1,000 game screen passed: -5.6 Elo with a standard error of 8.6, threshold -14.1. The depth 13 bench searches 4,344,521 nodes against 4,269,228 before it, because it prunes less.
- King safety no longer softens an open file penalty when the kings stand on opposite flanks (#387, issue #278). The 75 percent discount was applied to the sum of the pawn shield bonus and the open file term, and the open file term is a penalty, so an attacked king with open files next to it could score up to 34 cp better. Only the shield bonus is discounted now, in the engine and in the tuner's copy, with no weight changed. A 1,000 game screen passed: +13.9 Elo with a standard error of 8.4, threshold -13.7. The depth 13 bench searches 4,466,430 nodes against 4,344,521 before it, and the paired native time to depth gate passed with a small margin (median ratio 1.0273 against the 1.03 warn line, slower in six of seven rounds).
- A screen can only detect a large regression. A pass here means no large regression was detected. It is not a measured gain and does not show the change is neutral, and the figures above are observations of one run each.

### Candidates screened and not included

- The two evaluation corrections of #278 were first screened as one candidate (#377). It failed its 1,000 game screen against the develop before it: W269 L343 D388, -25.8 Elo with a standard error of 8.6, threshold -14.2. It was closed without merging.
- The two halves were then screened one at a time with the weights unchanged. The opposite-flank shelter correction passed and is included (#387, above). The rook-behind-passer correction passed alone on the develop before the shelter correction (-2.8 Elo, standard error 8.4, threshold -13.8), but its final screen on top of the shelter correction failed: W262 L332 D406, -24.4 Elo with a standard error of 8.5, threshold -13.9 (#386). It is not included, was not retuned and was not tested further. The screens do not show why it lost: an interaction between the two corrections is one possible reading and a bad draw in one of the screens is another.

### Performance (behavior-preserving, node counts unchanged)

- The transposition table probe reads a packed word and no longer allocates an entry (#368): allocation per node dropped from 32.15 to 13.63 bytes on WSL2, same nodes, moves and scores. On native Windows the paired time to depth was level (median ratio 1.008), so this is an allocation result and not a speedup.
- The stalemate check of reverse futility pruning answers from the first legal move found and no longer generates every move (#371): median native time to depth ratio 0.766 on the same nodes.
- Terminal nodes are scored from the check state without a move generator (#323), and the Classical evaluator got quick-win optimizations (#349, paired native benchmark evidence under `tools/measure-277/`). The NNUE clipped-ReLU output dot product is vectorized (#313): about 65 percent faster to depth 13 on the same net and node counts in the two clean rounds (WSL2, relative).
- Late move pruning also cut native time to depth by 28.3 percent against the develop before it (median ratio 0.717, 4,269,228 nodes against 5,001,063). That is a consequence of the pruning, which changes the search, and the strength evidence is the SPRT above.
- Releases are gated on the paired native time to depth of the production bench against integrated develop (`docs/engineering/performance-regression-gates.md`). NPS is a diagnostic only.

### Correctness and protocol fixes since 0.6.0

- Search: checkmate scores above the fifty-move draw and terminal roots stay complete (#282); static exchange evaluation is pin-aware (#283); fifty-move and evaluator-specific scores stay out of the shared transposition table (#286); table entry age is an unsigned distance (#288); mate-range table score cutoffs are rejected (#337, from issue #287, which stays open); `alphaBeta` cannot index past MAX_PLY (#295); search history and game age are preserved across moves (#258).
- UCI: exactly one `bestmove` per `go`, `go infinite` and ponder are held until `stop` or `ponderhit`, and the ponderhit race is fixed (#268); ponderhit keeps the original move budget, and pre-search time is charged to the first move's budget; `go nodes N` runs a fixed-work search.
- Evaluation, books and tools: the king-safety table index is clamped (#311); Polyglot castling moves load correctly; the API returns HTTP 400 for malformed FEN. The Texel tuner now matches the production evaluator and is pinned to it by a parity test. Match tooling gained a Linux launcher, a fixed-count launcher with prepared records and provenance, completion validation and a graceful stop with a valid interrupted-run archive.
- NNUE (optional, Classical stays the default): int16 accumulator overflow and QA and bias bounds are validated (#264), float32-versus-quantized parity validation and bit-exact Python quantized inference were added (#265), and `StrictNnue` is an opt-in mode for NNUE experiments (#331). NNUE stays optional and is not the default.

### Cumulative comparison against 0.6.0

The release candidate (`engine-uci-0.7.0.jar`, built from develop `493ef8d`, SHA-256 `fab27bfb79c63fa01792b38288f97117eee35b7521f730c5bd9300d964586225`) was played against the published `engine-uci-0.6.0.jar` (SHA-256 `e16163b8fe6f8278161db0d9220883c5d49a4814df0d81f7a6cad901c07cf4e7`) in a fixed count match of 2,000 games. It has no SPRT and no stopping rule. Native Windows, 5+0.05, concurrency 6, one thread per engine, Hash 16, Classical evaluation, seed 711, paired openings (1,000 opening pairs, each played with both colors), 4 plies from `noob_3moves.epd`. The archive validated as COMPLETE_CAP with no abandoned, unterminated or orphaned games.

- Result: 1,231 wins, 185 losses, 584 draws, a score of 76.15 percent, an estimated +201.7 Elo for 0.7.0. The paired 95 percent interval is +188.0 to +215.9 (standard error 7.1 Elo), and the per-game interval is +188.1 to +215.8.
- 1,416 of the 2,000 games were decided and 1,360 of those by adjudication, so the figure depends on the adjudication settings of the match as well as on play to the end (cutechess `-resign movecount=5 score=400` and `-draw movenumber=40 movecount=8 score=10`). There were no time losses, illegal moves or disconnects.
- This estimates the cumulative difference between these two builds in this one match. It does not attribute any of it to a single change, and Elo between two versions of one engine at this time control does not carry over to other time controls, hardware or opponents.
- Time to depth, paired native `--bench` (31 positions, depth 13, one thread, Hash 16), 7 alternating rounds against the published 0.6.0 jar: median time 15,329 ms against 62,585 ms, a median ratio of 0.243. The searches are different, so the node counts differ by design (4,466,430 against 21,713,284) and nodes per second is lower for 0.7.0 (0.84 times). The time result says the engine reaches depth 13 sooner, and it is not a strength result.

### Known limitations

- `go mate N` and the semantics of a bare `go` are not fully handled (#268 stays open for them).
- Reverse futility pruning gives up some mate-finding at equal time, as measured above.
- The cumulative Elo and the time to depth reported in this section are single measurements on one host and one time control, not guarantees for other conditions.

### Runtime and use

- Requires Java 21 or newer. Download engine-uci-0.7.0.jar from the GitHub release assets and launch it with java -jar engine-uci-0.7.0.jar. A UCI client can send uci and isready; the engine answers with uciok and readyok.
- Classical evaluation is the default. NNUE users can select EvalType=NNUE and set EvalFile to a compatible network.

## [0.6.0] — 2026-10-11

### Search correctness and performance

- Phase 21 derives PV-node identity from the active alpha-beta window and applies zero-window probes with full-depth verification and PV-owned re-searches. Regression coverage includes root fail-high, singular-search bounds, LMR verification, and legal PVs.
- Other search fixes address a lock-free transposition-table read race, per-ply move-order metadata, singular-search result semantics, root fail-high termination, and quiescing SMP helpers before table mutations.
- Native fixed-depth Stage 5 passed its throughput gate with a 12.6234% median elapsed-time improvement.

### Evaluation and engine tooling

- Added optional NNUE evaluation through the EvalType and EvalFile UCI options. Classical evaluation remains the default.
- Expanded the reproducible self-play and VSPR training-data pipeline, with corpus and run-manifest validation.
- Hardened shared transposition-table and helper-thread behavior for SMP searches, with additional regression and qualification coverage.

### Strength qualification

- Stage 6 accepted H1 under SPRT bounds [0,10] with alpha = beta = 0.05 after 13,118 scored games: 4,080 wins, 3,829 losses, and 5,209 draws. LLR was 2.97; estimated Elo was +6.6 +/- 4.6. H1 acceptance does not prove a minimum +10 Elo gain.
- The first attempt's setup fault and missing records leave its exact failure and any unrecorded outcomes unreconstructable. The maintainer's retrospective statement and accepted limitation are documented in the [Phase 21 closure](docs/architecture/research/phase21-closure.md).

### Runtime and use

- Requires Java 21 or newer. Download engine-uci-0.6.0.jar from the GitHub release assets and launch it with java -jar engine-uci-0.6.0.jar. A UCI client can send uci and isready; the engine answers with uciok and readyok.
- NNUE users can select EvalType=NNUE and set EvalFile to a compatible network. The standard UCI workflow and Classical default remain available.

## [0.5.7] — Phase 14: Eval Optimization — 2026-07-03

### Search — SPRT-Validated Strength Gains

- **A-4 Aspiration window delta** (#173): `ASPIRATION_INITIAL_DELTA_CP` changed from 50 → 25.
  SPRT H1 at +156.2 Elo (TC 60+0.6, 185 games, LOS 100%). Bracket-verified: 25cp beats 40cp
  beats 75cp, confirming the global optimum in the tested range. Largest single-change Elo
  gain of the phase.

### Search — No-Change Validated

- **A-5 Contempt** (#174): Asymmetric draw-contempt implemented — avoids repetition/50-move
  draws when the side to move holds a >150cp advantage, accepts them when losing by the same
  margin — exposed via `EvalParams.CONTEMPT_THRESHOLD`/`CONTEMPT_VALUE`. Isolated SPRT
  (`phase14-a5-contempt`, 871 games) returned H0 at −16.8 ±16.8 Elo, LOS 2.5% — a clean,
  decisive regression at TC 60+0.6. `UciApplication`'s `Contempt` UCI option default reverted
  50 → 0; the constants and `Searcher.contemptScore()` logic remain available via
  `setoption Contempt <cp>` for opponent-specific or CLOP tuning.

### Evaluation — Correctness Fixes

- **Eval asymmetry fix** (#183): Corrected a White/Black scoring asymmetry traced to
  `PIECE_ATTACKED_BY_PAWN_MG` applying from the wrong perspective and opposite-flank
  king-shield over-suppression. SPRT confirmed neutral (H0, +0.1 ±4.1 Elo, 14,218 games) — a
  correctness fix shipped regardless of Elo, not a strength change.
- **`backwardPawnCount` fix**: corrected double-counting caused by an incorrect pawn-support
  mask; now excludes isolated pawns and uses the correct support-square mask.
- **`PIECE_ATTACKED_BY_PAWN_MG` taper**: full weight in the opening/middlegame, tapers to zero
  below 20% phase; made colour-relative (symmetric) as part of the eval-asymmetry fix.
- **Opposite-flank king-shield scale**: `OPPOSITE_FLANK_SHIELD_SCALE` changed 50 → 75
  (defender side only) — corrects over-suppression of attacking urgency when kings castle to
  opposite flanks.
- **`SAFETY_TABLE` extension** (18 → 32 entries, cap 50cp → 160cp): fixes a zero-gradient
  saturation region (attacker weight `w ≥ 17`) that made `ATK_WEIGHT_ROOK`/`ATK_WEIGHT_KNIGHT`
  values above the old cap indistinguishable to the Texel tuner. Pure eval-table extension —
  indices 0–17 are byte-identical, no behavior change at existing attacker-weight levels.
- **`KING_SAFETY_SCALE` gradient wiring** (#180): fixed a tuner-only bug where parameter [830]
  received zero gradient every iteration (missing term in
  `PositionFeatures.accumulateGradient()`). No engine behavior change — tuner-only fix.
- **Passed-pawn rank bonuses** wired into `EvalParams` (tunable at runtime; defaults unchanged).

### Evaluation — Texel Tuning (All Deferred, No Elo Gain)

Three parameter-group retuning attempts on the 703k-position `quiet-labeled.epd` corpus, all
showing the same pattern: trains fine, validation MSE regresses, and (where SPRT-tested) real
Elo is negative.

- **A-1 King safety** (#170): 4 attempts across the phase (1 SPRT'd, 3 diagnostic-only).
  Final attempt (post-`SAFETY_TABLE` fix): val MSE +5.6% vs. baseline;
  `ATK_WEIGHT_BISHOP`/`ATK_WEIGHT_QUEEN` gradient-dead due to corpus coverage gaps for
  bishop/queen king-zone attack positions. Deferred to Phase 15 pending corpus seed
  augmentation.
- **A-2 Mobility** (#171): val MSE +3.5% vs. baseline despite clean Fisher coverage on all 8
  mobility parameters. LR-overshoot hypothesis tested (4× LR reduction) and falsified —
  converges to the same point regardless of learning rate. Deferred as inconclusive; hand-tuned
  values likely near a local optimum for this corpus.
- **A-3 Pawn structure** (#172): val MSE +4.29% vs. baseline with clean Fisher coverage,
  ruling out corpus starvation. Third and cleanest confirmation of the pattern.
- **Task 14.7 (WDL self-play pilot)**: investigated as a direct test of the
  corpus/gameplay-distribution-mismatch hypothesis; deferred indefinitely without generating
  fresh self-play data. Uncovered two prior undocumented self-play-WDL failures in this
  project's history (Phase 12/13): a −465 Elo material-collapse regression from an
  under-sized/biased corpus, and a silently-broken WDL loader that produced a fake "tuned"
  result. Superseded by planned NNUE work (Phase 17).

### Tuner Infrastructure / Diagnostics

- **`Evaluator.explainEval()` + UCI `eval` command**: per-term evaluation breakdown for manual
  diagnosis.
- **NPS baseline re-established** on native Windows: **328,623 NPS** (was 316,964 NPS,
  now superseded). Node count on the 31-position/depth-13 bench suite shifted ~24%
  (101,771,086 → 77,265,370 nodes) as a direct consequence of the eval changes above shifting
  move ordering and pruning cutoffs — not a measurement artifact (deterministic and identical
  across both WSL2 and native-Windows runs). New regression gate floor: **312,192 NPS**
  aggregate (native Windows only — WSL2 is never a valid NPS gate).

---

## [0.5.6] — Phase 13: Tuner Overhaul — 2026-04-19

### Search — SPRT-Validated Strength Gains

- **C-2 LMR divisor** (#148): `LMR_LOG_DIVISOR` changed from 2.0 → 1.7.
  SPRT H1 at +41.6 Elo (TC 10+0.1, 236 games). Largest single-change Elo gain
  in Phase 13.
- **C-4 Singular extension margin** (#153): `SINGULAR_EXTENSION_MARGIN` changed
  from 0 → −10. SPRT H1 (TC 10+0.1).
- **C-5 Null-move depth threshold** (#147): `NULL_MOVE_DEPTH_THRESHOLD` changed
  from 3 → 4. SPRT H1 (TC 10+0.1).
- **C-6 Correction history resize** (#165): Correction history grown to 4096
  entries with `key >>> 52` addressing and `min(GRAIN, depth * 16)` weight
  formula. SPRT H1 (TC 10+0.1).

### Search — No-Change Validated

- **C-1 Aspiration window** (#153): Delta values 25, 40, 75 all failed H1 vs.
  current delta=50. No change applied.
- **C-3 Futility margin** (#136): `FUTILITY_MARGIN_DEPTH_1` values 125 and 175
  both H0 vs. current 150. No change applied.

### Evaluation — CLOP Tuning

- **CLOP king-safety params** (#142): Two-phase CLOP tuning (queen-only, then
  K/B/R/H) at TC 1+0.01. Final baked values: `ATK_WEIGHT_QUEEN=0`,
  `ATK_WEIGHT_KING=6`, `ATK_WEIGHT_BISHOP=2`, `ATK_WEIGHT_ROOK=12`,
  `HANGING_PENALTY=40`.
- **Engine-tuner formula mismatch fixed** (#166): Engine used `w²/4` (unbounded
  quadratic) for king-safety penalty; tuner used `SAFETY_TABLE` (piecewise-linear,
  capped 50 cp) × `KING_SAFETY_SCALE/100`. Fix aligns engine to use
  `SAFETY_TABLE` + `KING_SAFETY_SCALE`. SPRT H1 accepted at 84 games (TC=100+1):
  +75.6 ±56.9 Elo, LOS 99.5%. The `w²/4` formula was actively miscalibrated
  (over-penalising high attacker counts), suppressing engine strength.

### Evaluation — B-Track Texel Tuning

All three B-track group tuning experiments returned H0 and are deferred to
Phase 14 for re-evaluation with the corrected formula:

- **B-1 King safety scalars** (#166 → #170): H0 at −9.0 Elo (540 games).
- **B-2 Pawn structure scalars** (#168 → #172): H0 at −12.9 Elo.
- **B-3 Mobility scalars** (#167 → #171): H0 at −15.8 Elo.

### Performance

- **Merged eval loop** (#145): Combined mobility and king-safety attack BB
  computation into a single pass, eliminating ~50% redundant sliding-piece
  attack generation.
- **Branchless hangingPenalty** (#147): Removed per-piece loop and dead code
  in D-2/D-3 hanging penalty computation.
- **NPS baseline**: 340,144 NPS aggregate (Ryzen 7 7700X, BenchMain depth 10).

### Tuner Infrastructure

- **Quiet-labeled EPD corpus** (#140): Replaced self-play corpus with
  `quiet-labeled.epd` as primary Texel tuning base.
- **Stockfish eval regression mode** (#141): WDL labels replaced with static
  eval scores via `sigmoid(sf_cp / 340.0)` conversion.
- **Logarithmic barrier method** (#134): Fixed PST absorption of scalar eval
  weights using log-barrier constraints.
- **Block coordinate descent** (#133): Two-phase diagnostic freeze-PSTs mode
  to isolate scalar from PST parameter interactions.
- **D-optimal corpus augmentation** (#135): Coverage audit + targeted FEN
  generation for under-represented features.
- **SPRT statistical corrections** (#136): Bonferroni adjustment and batched
  H1 scaling for multiple hypothesis testing.
- **L-BFGS optimizer** (#137): Full re-tune with L-BFGS optimizer transition.
- **Post-run validator** (#143): Three-gate validator (convergence audit,
  param sanity, 100-game smoke test) before params go to SPRT.
- **Coverage audit CSV** (#150): A-1 coverage audit writes per-parameter
  activation counts.
- **Coverage threshold recalibration** (#163): A-2 STARVED threshold
  recalibrated for quiet-labeled corpus.

### Bug Fixes

- **Q-search check-giving quiet moves** (#138): Fixed horizon blindness on
  mating combinations — mating-threat leaf extension at depth 0.
- **D-2 king-ring pre-filter** (#152): Pre-filter incorrectly suppressed
  hanging penalty for distant sliding pieces. Removed.
- **Corpus script fix** (#146): Script stored pre-computed sigmoid WDL instead
  of raw SF centipawn values.
- **Search regression suite** (#144): Replaced Stockfish-agreement checks with
  self-consistency and EPD suite validation.
- **Pre-existing test failures** (#164): Resolved stale EvalParamsTest and
  GradientDescentTest expectations after CLOP partial revert.

### Tooling

- SPRT harness (`sprt.ps1`): Added `-Tag`, `-TC`, `-Concurrency`,
  `-EngineThreads`, `-MinGames` parameters. Tees stdout to `.log` file.
- Per-group SPRT scripts: `run_c1_sprt.ps1` through `run_c6_sprt.ps1`.
- Opening book: All SPRTs now use `tools/noob_3moves.epd` (EPD, random order).
- `apply-tuned-params.ps1`: Updated for safety-table formula.

---

## [0.5.5] — Phase 12: Data Pipeline

_See previous release for details._
