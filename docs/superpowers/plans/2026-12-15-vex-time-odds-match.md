# Vex against itself on a tenth of the clock: match protocol (2026-12-15)

Status: closed. The match was approved and played on 2026-12-17, and the owner accepted it as valid and complete. The result, two departures from a quiet host and a correction to the analysis script are in `docs/engineering/investigations/2026-12-15-vex-time-odds.md`. The text below is the protocol as written before the first game. The design comes from the first experiment in `docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md`, and this protocol replaces that table where they differ.

## Question

How much strength does the published Vex 0.8.1 lose when its clock goes from 60+0.6 to 6+0.06?

The result is a property of Vex. It does not depend on the learned-evaluation hypothesis and has no continuation or funding threshold. Later investment depends on the result, its uncertainty, implementation cost and competing work.

This is one comparison of one engine with itself. A scaling study over several clocks is out of scope, and so is any engine change.

## Match

| Item | Value |
|---|---|
| NEW | `engine-uci-0.8.1.jar` at **6+0.06** |
| OLD | the same file at **60+0.6** |
| Jar SHA-256 | `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843`, the published asset |
| Options, both sides | Threads 1, Hash 64, Classical evaluation, OwnBook off, SyzygyOnline off, otherwise defaults. Pondering is not requested |
| JVM, both sides | Zulu 21, `--add-modules jdk.incubator.vector`, `-Xms256m -Xmx512m -XX:-UsePerfData`, `-Dvex.time.diagnostics=true` |
| Size | 400 games, 200 openings, each played twice with colours reversed. Fixed count, no early stop on the score |
| Openings | `noob_3moves.epd` (SHA-256 `2011193b...`, 150,932 distinct positions), random order without repetition, seed 386587536, unused in the repository before this plan |
| Adjudication | none. Every game ends by the rules or on time |
| Processes | Cute Chess 1.5.1 default: engines stay alive between games and get `ucinewgame`. `-recover` is on, and any disconnect still invalidates the run |
| Time margin | 0 ms, the Cute Chess default |
| Concurrency | 6 |
| Host | native Windows, no other match or benchmark |

Elo is NEW minus OLD, so a loss from the smaller clock is negative.

### Choices that differ from the usual SPRT setup

- **No adjudication.** The usual resign rule trusts the losing side's own score. Here one side searches much less, so its shallow scores would decide when games end. Playing on adds about 10 minutes (estimate).
- **Hash 64 instead of 16.** This is the engine default and the setting of the chess22k match. At 16 MB the table holds about a million entries, which the long side could turn over within a few moves. Pricing a speed change tested at Hash 16 from this result is therefore an approximation.
- **`noob_3moves.epd` instead of `8moves_v3.epd`.** It is the book of the chess22k match and of the v0.8.1 release SPRT, so book, hash and adjudication all follow the chess22k setup. The earlier 60+0.6 match used the other book, and its variance is therefore only a guide.

## Invocation

The launchers pass one clock to both engines. Cute Chess accepts `tc=` per engine, but it applies `-each` after the engine groups, so `-each tc=` would silently replace both clocks (read in the 1.5.1 source). A small driver in the run folder therefore edits the argument array that `fixed_count_match.py` builds. It removes `-each`, `-resign` and `-draw`, then adds `tc=` and `stderr=` to each engine. No repository tool is changed.

The generated array, with `{JAVA}` and `{RUN}` in place of local folders:

```text
cutechess-cli
  -engine name=NEW cmd={JAVA}\bin\java arg=--add-modules arg=jdk.incubator.vector arg=-Dvex.time.diagnostics=true
          arg=-jar arg={RUN}\assets\engine-uci-0.8.1.jar proto=uci option.Threads=1 option.Hash=64
          option.EvalType=Classical option.OwnBook=false option.SyzygyOnline=false
          tc=6+0.06 stderr={RUN}\out\match\new.stderr.txt
  -engine name=OLD cmd={JAVA}\bin\java arg=--add-modules arg=jdk.incubator.vector arg=-Dvex.time.diagnostics=true
          arg=-jar arg={RUN}\assets\engine-uci-0.8.1.jar proto=uci option.Threads=1 option.Hash=64
          option.EvalType=Classical option.OwnBook=false option.SyzygyOnline=false
          tc=60+0.6 stderr={RUN}\out\match\old.stderr.txt
  -games 400 -repeat -recover -concurrency 6 -ratinginterval 10 -pgnout {RUN}\out\match\match.pgn
  -openings file={RUN}\assets\noob_3moves.epd format=epd order=random plies=4 -srand 386587536
```

Argument array SHA-256: `5a692d8ef402f02d9d01f216c075e7abef63050754f2264b801fa4c075b1cbb5`. The run refuses to start if the array, a pinned file, the launcher or the Cute Chess build differs from the prepared record.

The run is started from WSL in the run folder, with `VEX_PYTHON_WIN`, `JAVA` and `CUTECHESS` set to the Windows paths already used for native matches:

```sh
bash launch.sh smoke     # one pair, seed 190453628, not counted, about 2 to 5 minutes
bash launch.sh match     # 400 games, refuses to start unless the smoke pair was valid
```

**Why a smoke pair.** Source reading shows that Cute Chess should apply both clocks and write them to the PGN. It has not been seen doing so here. The pair must pass the validity rules below and leave readable time records for both sides. Its ratio of time per move must also lie between 8 and 15, where about 11 is expected. Its score is not evidence and is not reported as such.

## Concurrency 6

It is kept. The evidence is recorded, and the match checks it again:

- It is the repository's qualified setting at 5+0.05, a shorter clock than the short side gets here.
- The two v0.8.1 qualification SPRTs at 5+0.05 (4,166 recorded games) and the 400 games at 60+0.6 had no time loss.
- In those matches the game duration equals the sum of the move times to within half a second, so no launcher overhead is visible.
- One side thinks at a time, so about six search threads run on 8 physical cores. Mean host CPU was 47.6 percent in the 60+0.6 match.

Both sides share the same load, so slower cores do not favour one of them. Fixed delays can still cost the short side more, since it has about 0.14 s per move (estimate). This is measured: Cute Chess times each move until `bestmove` and the engine times its own search, so the difference per move is the cost of pipes, scheduling and the JVM. If it exceeds 10 percent of the short side's time per move, the report names it as a caveat.

JIT compilation should matter mainly in each slot's first game. It is examined by repeating the analysis without the first 12 games.

## What is recorded

| Quantity | Source |
|---|---|
| Results, openings, clocks, terminations | PGN and Cute Chess log, judged by `match_validation.py` |
| Thinking time and depth per move | PGN move comments |
| Nodes and search time per search | `TIMEDIAG` lines already in v0.8.1, one file per side. They are printed after each search and do not change it. They leave out quiescence and carry no game id, so they give totals per side only |
| Host CPU and free memory every 30 s, largest processes every 5 min | `run_with_monitor.py` |
| Identities, arguments, start and end | provenance record and `SHA256SUMS` |

## Validity, fixed before the first game

Preflight: mean CPU at most 15 percent over 30 s and at least 8,192 MiB free. A failed preflight starts nothing. It may be retried when the host is quiet, and each attempt is kept.

The match is invalid, and no strength result is reported from it, if any of these holds:

1. The validator does not return `COMPLETE_CAP`, or any opening was not played exactly twice with colours reversed.
2. A clock tag does not match its engine in any game.
3. There is an illegal move, a disconnect or an adjudicated game.
4. More than 4 games (1 percent) are lost on time.
5. Free host memory falls below 2,048 MiB.
6. The hard stop, 3.5 hours after the first game, was reached.

Up to 4 time losses count as played, and the score is also given without those pairs. High host CPU or free memory between 2,048 and 8,192 MiB is reported as a caveat. So is a ratio of time per move outside 8 to 15, because that ratio is part of what the match measures. An invalid match is not repeated without a new approval.

## Analysis

The primary result is the mean of the 200 pair scores. Its 95 percent interval uses the variance between pairs and a normal approximation, converted to Elo. The script reproduces the recorded +21.7 (-0.7 to +44.3) of the earlier 60+0.6 match. If an interval end reaches a score of 0 or 1, that end is reported as unbounded.

**Expected precision** (estimate, assuming independent games in a pair):

| True loss | 95 percent interval | Uncertainty of the average per doubling |
|---|---|---|
| 120 Elo | about 92 to 149 | +/- 8 |
| 241 Elo | about 208 to 279 | +/- 10 |
| 400 Elo | about 355 to 458 | +/- 15 |

This is enough for the question, so 400 games are kept. No methodological problem was found that would justify another size.

**Average loss per doubling.** The total loss is divided by the number of doublings, in three versions: the nominal clock (3.32), the measured time per move and the measured nodes per search. The measured versions matter because Vex reserves a fixed 30 ms per move, which weighs more on the short clock. From recorded clock use, the long side should think about 11 times as long, or 3.5 doublings.

## What the result will and will not say

- It gives the **average** loss per doubling between these two clocks, on this host and in self-play.
- It does **not** give a local slope. The gain from one doubling usually shrinks as time grows, so the loss near 6+0.06 is probably above the average and the loss near 60+0.6 below it. One match cannot separate them, and using the average to price a small speedup assumes a straight line.
- Self-play usually gives larger differences than play against other engines.
- It cannot separate thinking time from table pressure or JVM effects, which are part of the engine as it is used.

## Cost and artifacts

About 2.0 hours for the match (estimate, from recorded clock use and the game lengths of the two unadjudicated matches), plus about 5 minutes for the smoke pair. Planning window: 2.5 hours. Hard stop: 3.5 hours.

Everything is written to the run folder `time-odds-20261215`, beside the earlier native runs in `vex-bench`. `out/match/` receives the PGN, log, provenance, time records, monitor files and `result.json`. After a valid run, a portable copy without local paths or process names goes to `docs/engineering/investigations/2026-12-15-vex-time-odds-data/`, with a short report beside it. Committing them needs its own approval.

## Acceptance

The experiment is complete when the match is valid under the rules above and the report states:

1. W/D/L, score and Elo with the paired interval
2. the average loss per doubling in all three versions, labelled as averages
3. time per move, depth and nodes of both sides
4. time losses and both sensitivity results
5. the lowest free memory, CPU load and any caveat

Any size of loss is an acceptable outcome, including one near zero. The report also says whether the loss is clearly above 10 Elo, because a later non-inferiority match would need that. It is not a completion criterion.

## Preparation record

| Check | Result |
|---|---|
| Both manifests generated natively | done, the engine handshake passed on both sides with the diagnostics property |
| Jar, book and Cute Chess hashes | match the published asset and the earlier runs |
| Analysis script | self-test passed, recorded 60+0.6 result reproduced |
| Match without a valid smoke pair | refused, exit 2 |
| Uneven clocks in real play | **not checked**, left to the smoke pair |

The smoke pair and the match have since been played. No further run is planned under this protocol.
