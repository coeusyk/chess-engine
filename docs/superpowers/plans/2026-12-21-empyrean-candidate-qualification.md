# Empyrean candidate qualification plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to carry out this plan task by task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** revision 2, 2026-12-21. The owner approved Tasks 1 to 4 and the match preparation of Task 5 on that day, on the condition that this revision adds a rule for wrong adjudications and states what the simulation covers (both in section 4). Each match still needs its own explicit authorization. Nothing has been started. Tracking: #562, under #405.

**Goal:** Decide whether the already trained networks `s512_base` or `s0a` play stronger than the released Empyrean I on the same engine, with every setting and rule fixed before the first game.

**Approach:** One engine jar plays itself with two different network files. Cheap checks that can disqualify a network come first (correctness, tactical and endgame moves, native time and memory). Then one sequential test per candidate, `s512_base` first. `s0a` is matched only if `s512_base` is not accepted.

**Tools:** Vex develop `960071cb`, Java 21, Cute Chess 1.5.1 on native Windows, `tools/sprt.ps1`, `tools/evaluator_check.py`, `tools/native-bench-pairs.ps1`, python-chess with 3 to 5 men Syzygy tables.

**Evidence this plan rests on:** `docs/engineering/investigations/2026-12-21-empyrean-direction-study-verification.md` ("the verification") and `docs/engineering/investigations/2026-12-20-empyrean-direction-study.md` ("the study"). Test policy: `docs/engineering/strength-testing-policy.md`.

## 1. What is known before the test

| Network | What it is | Demonstrated | Not demonstrated |
|---|---|---|---|
| Empyrean I | the released network, H=256 | The baseline. Released in v0.9.0 as an optional evaluator | |
| `s512_base` | same data and schedule as `s0a`, H=512. Its training file has 127 rows fewer than Empyrean I's 253,793,559 | Holdout error 6.9 percent lower than `s0a` (raw scale), endgame classification 0.760 against 0.746, no accumulator desync, exact parity on 100 positions. Width costs 1.11 times the time on an identical tree in WSL | Any playing strength. Native cost |
| `s0a` | the Empyrean I recipe, seed 20261222 | Correct file, 910 against 900 mates proven at 200,000 nodes (p = 0.087) | Any difference in moves played: 975 against 976 mates, 6,307 against 6,302 endgame positions. Any playing strength |

Prediction, to be compared with the outcome:
- `s512_base`: the width costs roughly 9 Elo at a fixed clock, if a doubling of speed is worth about 60 Elo at this time control (an assumption, not a Vex measurement). The better fit has to earn more than that. Anything from -10 to +20 would be unsurprising.
- `s0a`: 0 plus or minus training noise. The size of that noise in Elo has never been measured for Vex.

## 2. Global constraints

- The baseline is always Empyrean I. Both sides use the same jar, Java runtime, JVM arguments, options and time control. The network file is the only difference.
- Classical endgame ownership, the released Empyrean I file, the default evaluator and all search code stay as they are.
- No training, no new network, no weight publication, no release.
- One match at a time on the host, and no other timed work beside it. Host lock `../vex-host.lock` (relative to the repository root): `flock -x` for native timing and for matches (held from WSL for the whole Windows run), `flock -s` for WSL searches with fixed nodes or depth. Never nest the two. Record every exclusive reservation with start and end in UTC. The full contract is `docs/engineering/host-reservation.md`.
- The output head research (#563) runs at the same time, and the two wait for each other only where the lock says so:

| Work | Lock | Beside it |
|---|---|---|
| Code, records, git, CI | none | anything |
| Builds, tests, searches with fixed nodes, offline evaluation, cutting position sets with at most two cores and 4 GB | shared | other shared work of both tracks |
| One training run (#563) | exclusive, released after each run | work without a lock |
| Native timing, a match | exclusive | work without a lock that leaves the processor idle |

- Shared work is started in pieces of at most 15 minutes with at most 6 worker processes, so that both tracks fit and an exclusive request gets its turn. When the other track announces an exclusive block on its issue, no new shared piece is started until the block has begun.
- The three reserved V3 sets of the study are spent. They are not used for any decision here.
- No absolute local path in any committed file. External files live in `../vex-nnue-work/qualification/`.
- A match needs the owner's explicit word for that match, after the launch note is written (Task 5). The owner starts it, as `CLAUDE.md` section 6 says. An agent starts it only when the owner's message names the match and says that the agent is to start it. Approval of this plan is not that message.

## 3. Frozen identities and settings

| Item | Value |
|---|---|
| Engine jar, both sides | `../vex-nnue-work/qualification/engine-960071cb.jar`, SHA-256 `2ce46f239f22c4f420608eec27e51644e5b1f6542379ec175a75c94cde89ac90` (engine sources identical to #558's merge `f8532e99`) |
| Empyrean I | uuid `vex-own-1`, `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| `s512_base` | uuid `s512_base`, `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` |
| `s0a` | uuid `s0a`, `ec83606e04d6211a093f32a7f912dadd53005f1967cf6d91299b61a07eef2241` |
| Width timing aid | `pad512.nnue`, `88476d6410c2c3fa782cfdb58115d4fca38a55ad476110585af2c1db00f0a4be`: Empyrean I with 256 extra neurons of zero weight, same scores, same tree. Never plays a game |
| Options, both sides | `Threads=1`, `Hash=16`, `EvalType=NNUE`, `EvalFile=<the side's file>`, `StrictNnue=true`, everything else at the engine's default |
| JVM, both sides | `--add-modules jdk.incubator.vector`, no other argument |
| Time control | 5+0.05, concurrency 6 |
| Openings | `../vex-nnue-work/qualification/noob_3moves.epd` (git ignores the book, so a fresh worktree has none), `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, each opening played with both colours. Seeds: 2026122101 for `s512_base`, 2026122102 for `s0a` |
| Adjudication | resign: both engines at 400 cp or more for 5 moves (`twosided=true`). Draw: from move 40, 8 moves within 10 cp (Cute Chess requires both sides) |
| Host | native Windows, at least 8,192 MiB free and mean CPU at most 15 percent before the start |

Why the resign rule is two-sided here: the default rule ends a game on the losing engine's score alone. In earlier audits about 3 percent of such decisions were drawn positions. With two different networks the more pessimistic one would give up more of them, which is a bias and not noise. The study measured exactly such a difference: `s512_base` scores drawn endgames closer to zero than Empyrean I. A rule that needs both scores treats the sides alike. #403 added it to the Linux launchers. `sprt.ps1` does not have it yet (Task 1). It reduces wrong adjudications and does not remove them, because both engines can misjudge the same position. In seven finished matches the estimated share of wrong results among adjudicated wins was 0.56 percent where the winner also stood at 400 cp or more, and 1.26 percent where only the loser agreed (`archived_matches.py` in the data folder). Section 4 says what happens to a verdict that rests on them.

## 4. Statistical rule

For each candidate, an SPRT on game results with the candidate as NEW:

- H0: the candidate is not stronger than Empyrean I (0 Elo). H1: it is 10 Elo stronger. The test is designed to find a gain of 10 Elo at this time control, because a smaller one would not pay for a new release and its own qualification. Acceptance shows a gain above 0. It does not show that the gain is 10 Elo: a true +5 is accepted in 28 percent of runs.
- Two candidates may be tested, so alpha = 0.05 / 2 = 0.025. This bounds the chance of any false acceptance at 5 percent, also when the second match depends on the first. beta = 0.025 is a choice of symmetry. The LLR bounds are -3.664 and +3.664.
- Cap 10,000 games per candidate. The test is never extended, restarted with another seed, or pooled with another match.

Approximate behavior of this rule with the cap, simulated with independent games (4,000 runs each, draw rate 33 percent, bounds checked every 10 games, `docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification-data/sprt_sim.py`, output beside it):

| True difference | Accepted | Rejected | Undecided at the cap | Mean games |
|---:|---:|---:|---:|---:|
| -10 | 0.000 | 1.000 | 0.000 | 1,998 |
| 0 | 0.023 | 0.855 | 0.123 | 5,289 |
| +5 | 0.276 | 0.294 | 0.430 | 7,414 |
| +10 | 0.858 | 0.020 | 0.122 | 5,275 |
| +15 | 0.998 | 0.000 | 0.002 | 3,008 |
| +20 | 1.000 | 0.000 | 0.000 | 2,007 |

The policy's usual [0, 5] bounds were considered. With the same cap and alpha they leave 83 percent of runs undecided at a true difference of 0 or 5, and they accept a true 10 Elo less often (0.781).

**What the table covers.** The match does not play independent games. It plays every opening twice with the colours reversed, and Cute Chess computes the LLR from the totals of wins, losses and draws as if the games were independent. The figures above therefore approximate the operating characteristics of the match and are not exact properties of it. How far off they are was estimated in two steps:

- In seven finished matches at 5+0.05 (35,634 games, `archived_matches.py`), the variance of the pair mean was 0.90 to 0.98 of the value for independent games, and the draw rate was 0.37 to 0.43.
- `paired_sim.py` plays colour-reversed pairs with such a ratio, a draw rate of 0.41 and Cute Chess's own LLR formula (10,000 runs each):

| Pair variance ratio | True 0 accepted | True +10 accepted | True +10 rejected | Mean games at 0 and +10 |
|---:|---:|---:|---:|---:|
| 1.00 (independent) | 0.023 | 0.895 | 0.021 | 4,719 and 4,739 |
| 0.95 | 0.018 | 0.876 | 0.023 | 4,775 and 4,970 |
| 0.91 | 0.015 | 0.858 | 0.025 | 4,807 and 5,180 |

Pairing makes a false acceptance a little rarer and costs a few points of power. The seven matches were Classical against Classical, and two networks against each other can behave differently. The report of a match therefore gives its own draw rate and pair variance ratio. A ratio above 1 would mean that the error rates can exceed the nominal ones, and is then stated next to the verdict.

**Wrong adjudications.** This rule is fixed before the first game, and `adjudication_check.py` in the same folder carries it out:

1. Every adjudicated game is judged by its final position, not a sample of them. Up to 5 men the Syzygy tables decide. Above that Stockfish 18 decides, with a screen at 200,000 nodes and 20,000,000 nodes for every position that the screen does not clear.
2. An adjudicated win is wrong when the tables do not show it as won, or when Stockfish gives the winner +50 cp or less. It is confirmed at +300 cp or more. An adjudicated draw is wrong when the tables show a win, or at 300 cp or more for either side, and confirmed within 50 cp. Everything between is uncertain, is listed, and corrects nothing.
3. A wrong win is corrected to a draw, or to a loss when the tables show a loss or the winner stands at -300 cp or less. A wrong draw is corrected to a win of the better side. The LLR is then computed again from the corrected totals.
4. **Wrong adjudications are material when the corrected LLR falls short of the bound for twice the registered alpha: +2.944 for an acceptance and -2.944 for a rejection.** The verdict is then "undecided". A verdict thus needs both the recorded LLR at 3.664 and the corrected LLR at 2.944, the bound the project uses for a single test.
5. A correction never turns one verdict into the other, never creates a verdict, and never leads to more games.

A tablebase result is a proof. A Stockfish score is strong evidence and not a proof, so the two counts are reported separately. The rule treats both as wrong, because its only effect is to withhold a verdict.

Why 2.944 and not 3.664 for the corrected value: a match stops right after it crosses a bound, so a single wrong game in favor of the verdict would already undo it. In the simulation with the same small error on both sides (0.3 percent of all games each), the stricter rule withholds 40 percent of the justified acceptances of a true +10 and this one 0.2 percent. It still catches a one-sided error. When 1 percent of all games are drawn games wrongly given to the candidate, a true 0 is accepted in 15.8 percent of the runs as recorded and in 0.6 percent after the check. When it is 2 percent, the figures are 56 and 0.1 percent.

Reading the result:

| Outcome | What may be said | What may not be said |
|---|---|---|
| LLR reaches +3.664, corrected LLR at least +2.944 | Accepted: the candidate is stronger than Empyrean I at 5+0.05, one thread, Hash 16 | That the gain is 10 Elo, that it holds at longer time controls or with more threads, or that the network is ready for release |
| LLR reaches -3.664, corrected LLR at most -2.944 | Rejected: a gain of 10 Elo is rejected | That it is weaker, or that a gain below 10 Elo is excluded |
| A bound is reached, but the corrected LLR falls short | Undecided: the recorded result is not robust to wrong adjudications. Both LLRs are reported | That the recorded verdict holds, or that the opposite one does |
| 10,000 games, or the time limit of 8 hours, without a bound | Undecided: no demonstrated gain | That the networks are equally strong |
| Invalid (Task 6) | Nothing | Anything about strength |

The Elo estimate and its interval are descriptive in every row. The stopping rule biases the estimate away from 0 when a bound is reached, and the interval has no exact coverage after sequential stopping. Neither changes the verdict.

## 5. Stopping conditions

Stop, record and report without going on when any of these happens:

1. An identity in section 3 does not match.
2. A correctness check fails for a candidate (Task 3). That candidate is out. The other one continues.
3. Tactical or endgame gates fail for a candidate (Task 3). That candidate is out.
4. `pad512` needs more than 1.25 times the time of Empyrean I natively (Task 4). The match for `s512_base` waits for an owner decision, because the cost would then be near 20 Elo.
5. A crash, an illegal move or a disconnect in a match, or more than 10 games lost on time in total. The match is stopped if it is still running, and it is invalid.
6. The host gate fails before a match (free memory below 8,192 MiB or mean CPU above 15 percent). Nothing starts. The gate is not lowered, and the start is tried again later.
7. A match has run for 8 hours. Whoever started it stops it, and it is recorded as undecided with the games it has. Nobody continues it. The limit does not depend on the score, and 10,000 games take about 6.7 hours.
8. The budget is used up: 2 matches, 20,000 games, 16 hours of match time, 2 native timing sessions, 3 hours of WSL searches with the adjudication checks included.
9. `s512_base` is accepted. `s0a` is then not matched, because the question of a stronger network has its answer.

## 6. Tasks

Files created or changed by the whole plan:

| File | Purpose |
|---|---|
| `tools/evaluator_check.py`, `tools/tests/test_evaluator_check.py` | verify a match in which both sides load a network (Task 1) |
| `tools/sprt.ps1`, `tools/tests/test_sprt_linux.py`, `tools/README.md` | opt-in two-sided resign rule (Task 1) |
| `docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification.md` and `-data/` | the record (Tasks 2 to 7). `adjudication_check.py` and the simulations are already there |
| `dev-entries/phase-25.md` | the decision (Task 7) |

The engine modules are not touched.

### Task 1: match tooling for two networks

**Interfaces.** Consumes: `preflight(manifest, network, ..., network_sha256, found)`, `replay_options(options, evaluator, network)`, `passes(results, own)` in `tools/evaluator_check.py`; the argument list in `tools/sprt.ps1`; `sprt_linux.build_arguments(..., resign_twosided=...)`. Produces: `--network-sha256 SIDE=HEX`, repeatable, for example `--network-sha256 NEW=177e... --network-sha256 OLD=490f...`; `preflight` accepts a mapping of side to digest; `sprt.ps1 -ResignTwoSided`.

Today the check takes one pin for all sides, so a match between two networks is refused. Its contrast is Classical against the network, which cannot show that the two sides loaded different networks. When both sides play NNUE, the contrast arm of each side must be the other side's `EvalFile` under the side's own options.

- [ ] **Step 1: failing tests** in `tools/tests/test_evaluator_check.py`, with the file's existing fake `probe`:
  - `test_two_networks_are_pinned_per_side`: NEW and OLD load different files, both pins given, each probe reports its own digest: `preflight` returns `[]` and `found["network_sha256"] == {"NEW": a, "OLD": b}`.
  - `test_swapped_networks_are_refused`: the probes report each other's digest: two errors, each naming the loaded and the pinned digest.
  - `test_two_networks_need_two_pins`: a single bare `HEX` with two NNUE sides whose `EvalFile` differs is refused with a message that names `SIDE=HEX`.
  - `test_same_network_on_both_sides_is_refused`: equal pins for two NNUE sides are refused, because nothing can be contrasted.
  - `test_opponent_network_is_the_contrast`: with two NNUE sides the arms of NEW are its own file and OLD's file, and `passes` needs at least 90 percent on the first and at most 20 percent on the second. A side at 95 and 60 percent fails.
  - `test_opponent_arm_must_start_and_match_its_pin`: with two NNUE sides, an opponent arm that does not start, or that reports another digest than the opponent's pin, is an error. The `contrast_unavailable` exception stays limited to the network arm of a Classical side.
  - The existing tests stay unchanged and green, so one-network matches behave as before.
- [ ] **Step 2:** run `python3 -m unittest tools.tests.test_evaluator_check -v`. The new tests fail and the old ones pass.
- [ ] **Step 3:** implement it. The contrast arm is `replay_options(options, "nnue", network=<other side's EvalFile>)`, reported under the name `opponent`.
- [ ] **Step 4: failing test** in `tools/tests/test_sprt_linux.py`: `test_resign_twosided_matches_sprt_ps1`, the existing differential run of `sprt.ps1 -PrepareOnly` with `-ResignTwoSided`, equal token for token to `build_arguments(..., resign_twosided=True)`. A second assertion: without the switch the arguments are unchanged.
- [ ] **Step 5:** add `[switch]$ResignTwoSided` to `sprt.ps1`. It appends `twosided=true` after `score=400`. Document it in the comment block and in `tools/README.md`.
- [ ] **Step 6:** `python3 -m unittest discover -s tools/tests`, all green, with `REQUIRE_PWSH=1` in CI.
- [ ] **Step 7:** one PR against develop, `tools(sprt): verify and adjudicate matches between two networks`. This changes tools, so it is merged only with green CI.

### Task 2: freeze

- [ ] Verify `../vex-nnue-work/qualification/SHA256SUMS` and compare every digest with section 3.
- [ ] Copy the folder to the native run folder (`$env:VEX_QUAL_DIR`, on a Windows drive) and verify the digests there with `Get-FileHash`. `sprt.ps1` also needs `CUTECHESS` and `JAVA`. When a Windows command is started from WSL, all three variables are passed on through `WSLENV`.
- [ ] Load every network once with `StrictNnue=true` on native Windows and record the line `info string NNUE network sha256`.
- [ ] Record the Java version (`java -version`), the Cute Chess version and the CPU model.
- [ ] Check the judges of Tasks 3 and 6 in WSL: Stockfish 18 with SHA-256 `65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5`, and the 3 to 5 men tables in `../vex-nnue-work/successor/data/syzygy-345` against their recorded checksums.

Acceptance: every digest and identity matches on both systems.

### Task 3: correctness, tactical and endgame reliability (WSL, shared lock, no games)

Correctness, for each candidate. Any failure disqualifies it:

- [ ] Integer parity with the Python reference on 200 positions of 8 or more men: 200 exact (`parity_r3.py` of the study).
- [ ] Incremental accumulators with `NnueDebug`: 100 searches to depth 11, 0 desync reports (`accumulators.sh` of the first network's record).
- [ ] The full bench at depth 13 twice, with identical node counts.

New positions. The tactical and endgame sets are cut before any candidate sees them, with a script in the record's data folder built on `cut_v3_sets.py`:

- [ ] 1,000 attacker mates from the Lichess puzzle database, 250 each with exact length 2, 3, 4 and 5, from game buckets 6 to 9 (`vexnet::mix(FNV-1a(base_game_id)) % 20`; the study used 0 to 5). `extract-puzzles-r3` has the bucket numbers in its code, so the new script selects the buckets itself from the pinned parquet files.
- [ ] 9,100 endgame positions of the 14 classes of 3 to 5 men, generator seed 2026122103, labelled with Syzygy.
- [ ] Both sets free of canonical duplicates with the study's exclusion lists and with the V3 sets. Hash them and commit them before the first search.

Searches, Empyrean I and both candidates, with `mate_budgets.py` and `outcome_moves.py` of the verification:

- [ ] Mates at 1,000,000 nodes, Hash 64. The played move decides: a position counts as solved when the move is the solution's first move, or when Stockfish 18 proves that the move mates within the known length N (`go mate N nodes 20000000 searchmoves <move>` on the position). A move that is not proven within that limit counts as unsolved and is listed. Whether a mate score was printed, and with which length, is recorded separately and does not count as solved.
- [ ] The known length comes from the puzzle line and is not a proof. Before a printed mate that is shorter than N counts against a network, Stockfish 18 searches the position for a mate of the printed length with the same node limit. If the shorter mate is real, the position is removed for all three networks and listed.
- [ ] Every mate of length 2 or 3 that a candidate leaves unsolved and Empyrean I solves, again at 10,000,000 nodes, judged by the same rule.
- [ ] Endgame moves at 50,000 nodes, Hash 16, as shipped (Classical ownership on). Positions that are lost for the side to move are skipped, because every move keeps a loss, so the denominator is the number of won and drawn positions (6,321 of 9,100 in the verification's set). A position passes when the move keeps the tablebase result. The sign and size of the score are recorded and not judged.

Gates for a candidate against Empyrean I, on the same positions:

| Check | The candidate is out when |
|---|---|
| Reported mates | any printed mate that is false: shorter than the shortest mate after the check above, or for the wrong side |
| Mates solved | at least 10 fewer than Empyrean I **and** one-sided exact McNemar p < 0.05 |
| Short mates | any mate of length 2 or 3 that Empyrean I solves is still unsolved at 10,000,000 nodes |
| Endgame results kept | at least 15 fewer than Empyrean I **and** one-sided exact McNemar p < 0.05 |
| KPK | any KPK position whose result is lost. This checks the shipped engine, where Classical scores KPK, and not the network |

The McNemar test uses only the positions where the two networks differ: with `b` solved (or kept) by Empyrean I alone and `c` by the candidate alone, p is the probability of `b` or more out of `b + c` at one half. Both counts are reported.

A pass means that no registered disqualifier fired. It does not mean that the candidate is as reliable as Empyrean I: a deficit that is not significant can pass. These gates serve this comparison only. The registered tactical gate of #533, which Empyrean I failed, stays as it is and would still apply to a release.

Being better in this task is reported and earns nothing. The verification showed that these sets hardly separate the networks. Their job is to catch a broken or clearly worse one.

### Task 4: native time and memory

- [ ] Write `bench/variants.json` in the native run folder: an array of four entries `e1`, `pad512`, `s512_base` and `s0a`, each `{"name": "e1", "jar": "..\\engine-960071cb.jar", "jvmArgs": [], "appArgs": ["--eval-type", "NNUE", "--eval-file", "<absolute path of the network file>"]}`. The jar path is relative to this file. The file holds local paths, so it is not committed.
- [ ] From WSL, in the native checkout (the script does its own preflight):

```bash
flock -x -w 3600 "$VEX_LOCK" "$VEX_PWSH" -NoProfile -Command \
  '.\tools\native-bench-pairs.ps1 -Variants "$env:VEX_QUAL_DIR\bench\variants.json" -OutDir "$env:VEX_QUAL_DIR\bench\out" -Pairs 7 -Depth 13 -MinFreeMiB 4096'
```

- [ ] `python tools/bench_gate.py <out>/runs.json --reference e1 --candidate pad512`. Both must show 4,511,289 nodes and the verdict must not be `INVALID`. The number used is `median_time_ratio`, compared with the 1.25 of stopping condition 4. The words `PASS`, `WARN` and `FAIL` and the exit status follow the project's 1.03 and 1.05 limits for code changes, which do not apply to a wider network.
- [ ] Total time of `s512_base` and `s0a` against `e1`, with the median and geometric mean of the 31 per-position node ratios beside it. It is information only: the trees differ, and one position can carry 17 percent of the nodes. Bench position 23 stays in.
- [ ] Peak working set and private memory at Hash 16 after a depth 13 search, 3 runs per network, with a copy of `native-startup-memory.ps1` that takes the network file as a parameter.

Acceptance: a table with medians and ranges for time, nodes and memory of all four files. No strength claim follows from it.

### Task 5: launch the match for `s512_base`

- [ ] `python adjudication_check.py --self-test` passes. Its file is unchanged since the merge of this plan, and its SHA-256 goes into the launch note.
- [ ] Write the launch note with the six items of the test policy and the adjudication rule of section 4 with both bounds. Expected games: section 4.
- [ ] Check the SHA-256 of the jar, both networks and the book again in the native run folder.
- [ ] Write the following as `s512\launch.ps1` in the native run folder and run it with `-Prepare` from the root of a native checkout at develop after Task 1. The run folder must be on a Windows drive: with a `\\wsl.localhost` path the NNUE preflight does not find the jar.

```powershell
param([switch]$Prepare)
$q = $env:VEX_QUAL_DIR
$common = @('Hash=16', 'EvalType=NNUE', 'StrictNnue=true')
$run = @{
    New = "$q\engine-960071cb.jar"; Old = "$q\engine-960071cb.jar"; Tag = 'empyrean-s512-base'
    Elo0 = 0; Elo1 = 10; BonferroniM = 2; MaxGames = 10000
    TC = '5+0.05'; Concurrency = 6; EngineThreads = 1; ResignTwoSided = $true
    StrictInputs = $true; OpeningsFile = "$q\noob_3moves.epd"; OpeningOrder = 'random'; Seed = 2026122101
    NewOptions = $common + "EvalFile=$q\s512_base.nnue"
    OldOptions = $common + "EvalFile=$q\empyrean-1.nnue"
    NewNnueUuid = 's512_base'; NewNnueSha256 = '177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07'
    OldNnueUuid = 'vex-own-1'; OldNnueSha256 = '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748'
    LogPath = "$q\s512\match.log"; PgnPath = "$q\s512\match.pgn"
}
if ($Prepare) { .\tools\sprt.ps1 @run -PrepareOnly -ArgumentManifestPath "$q\s512\arguments.json" }
else { .\tools\sprt.ps1 @run -ExpectedArgumentManifestPath "$q\s512\arguments.json" }
exit $LASTEXITCODE
```

- [ ] Check in `arguments.json`: `elo0=0 elo1=10 alpha=0.025 beta=0.025`, `-games 10000`, `twosided=true`, `-srand 2026122101`, and option lists that differ only in `EvalFile`.
- [ ] `python tools/evaluator_check.py --manifest "$q\s512\arguments.json" --pgn unused --network-sha256 NEW=177e... --network-sha256 OLD=490f... --preflight-only` passes (full digests as above).
- [ ] **Stop. Give the owner the launch note, the manifest and the launch command, and wait.** The command, from WSL in the native checkout, with `VEX_LOCK` and `VEX_PWSH` as in `docs/engineering/host-reservation.md` and `RUN` as the WSL path of the `s512` folder:

```bash
flock -x -w 3600 "$VEX_LOCK" python3 tools/run_with_monitor.py --out-dir "$RUN/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$RUN/launch.ps1")"
```

  The monitor checks the host first. Exit status 97 means that the gate failed and nothing started.
- [ ] The start follows the rule in section 2: by the owner, or by the agent only if the owner's message for this match says so. Record the start time.
- [ ] While it runs, look only for faults and for the elapsed time. Nobody reads the interim score for a decision. The run ends at a bound, at the cap, or by a stop for a fault or for the 8 hours.
- [ ] A stop, if one is needed: `sprt.ps1` has no stop path, so end the process tree of this match's own `cutechess-cli.exe` with `taskkill /PID <pid> /T /F`. Find the PID through the match's `-pgnout` path in the process command line, and never stop a process by its name alone. Then run `match_validation.py` with `--stop-requested`. Its state is `INTERRUPTED`, which is never a success: a time stop is recorded as undecided and a fault as invalid.

### Task 6: validity, then the verdict

The match counts only when all of these hold:

- [ ] `python tools/match_validation.py --log match.log --pgn match.pgn --expected-games 10000 --sprt` ends with `COMPLETE_BOUNDARY` or `COMPLETE_CAP`. The only other state that can carry a verdict is `INTERRUPTED` after the 8-hour stop, and that verdict is "undecided".
- [ ] No crash, illegal move, disconnect or missing game, apart from the games cut off by a bound or by the time stop. At most 10 games lost on time.
- [ ] `python tools/evaluator_check.py --manifest arguments.json --pgn match.pgn --network-sha256 NEW=<digest> --network-sha256 OLD=<digest> --limit 400`, with the manifest and digests of the preflight: each side has at least 360 verifiable searches, reproduces at least 90 percent of its scores with its own network and at most 20 percent with the other. If the match has fewer than 400 games, all of them are used and at least 90 percent must be verifiable.
- [ ] Every opening of the complete pairs was played once with each colour.

A valid match then goes through the adjudication rule of section 4:

- [ ] `python adjudication_check.py --pgn match.pgn --stockfish <Stockfish 18> --syzygy <tables> --alpha 0.025 --out adjudication.json`, in WSL under the shared lock. Its recorded totals and LLR must equal those in the log of Cute Chess.
- [ ] Report the counts by winner, by judge (tables or Stockfish) and by class (confirmed, uncertain, wrong), the recorded and the corrected totals, and both LLRs.

Then the verdict from the table in section 4, with W/D/L over all finished games, the draw rate, the pair variance ratio, the number of games and the prediction of section 1 beside it. The descriptive Elo estimate comes from all finished games. Its interval is the mean pair score plus or minus 1.96 standard errors over the complete opening pairs, converted to Elo. Games without a finished partner are left out of the interval and counted.

### Task 7: the second candidate and the record

- [ ] `s0a` is matched only when all of these hold:
  - `s0a` passed every gate of Task 3 itself.
  - `s512_base` ended as rejected, as undecided, as disqualified in Task 3, or as held by the owner after stopping condition 4. After an invalid match nothing follows until the cause is known and the owner has decided.
  - Enough budget is left for a full match: 10,000 games and 8 hours.
  - The owner has given a separate word for this match.
- [ ] Then repeat Tasks 5 and 6 with a second launch script in the folder `s0a`. Changed together: `Tag = 'empyrean-s0a'`, `Seed = 2026122102`, the `EvalFile` in `NewOptions`, `NewNnueUuid = 's0a'`, `NewNnueSha256` with the digest of `s0a` from section 3, the paths, and the `NEW` pin of `evaluator_check.py`. Everything else stays the same, alpha and beta included.
- [ ] Write the investigation with all results, including failed gates. Commit scripts, position sets, per-position records, the manifests without local paths, and `SHA256SUMS`. PGN files stay outside the repository with their hashes recorded.
- [ ] Add an entry to `dev-entries/phase-25.md`, comment on #562 and on #405, and update `docs/architecture/empyrean/roadmap.json` with the measured result.
- [ ] One independent read-only review of the record, then a docs-only PR.

## 7. Failure cases the plan must catch

| Failure | Caught by |
|---|---|
| Both sides load the same network, or the networks are swapped | the per-side pins and the opponent contrast (Task 1), the check on 400 games (Task 6) |
| The replay check runs with other settings than the match, as on 2026-12-19 | options are read from the match's manifest, and the preflight runs before the first game (Task 5) |
| A network draws or resigns differently and the adjudication turns that into points | the two-sided rule (Task 1), and the check of every adjudicated game with its rule for the verdict (section 4, Task 6) |
| The match starts on a busy host, or never ends | the monitor's gate at the start, the 8-hour limit with a written stop procedure (Task 5) |
| A correct alternative mate counts as a miss, or a printed mate hides a wrong move | the move decides, and Stockfish checks the alternatives (Task 3) |
| One bench position decides the speed comparison | the identical-tree comparison with `pad512` (Task 4) |
| An undecided match is read as "just as good" | the outcome table in section 4 |

## 8. Settled decisions, and the execution prompt

Settled by the owner's approval of 2026-12-21:

1. H1 = 10 Elo with the 10,000-game cap, two candidates at 0.025 each.
2. `s512_base` first, and `s0a` only if `s512_base` is not accepted.
3. The two-sided resign rule for these matches, and the small tool change it needs.
4. A rule for wrong adjudications that is fixed before the first game (section 4).

Not settled: the start of either match.

A network that is accepted here still needs its own decision about a longer time control, the open tactical policy (#533) and release work. None of that is part of this plan.

Execution prompt, to be sent by the owner:

> Execute Tasks 1 to 4 and the match preparation of Task 5 of `docs/superpowers/plans/2026-12-21-empyrean-candidate-qualification.md`, revision 2, as merged into develop with #565, in the repository `coeusyk/chess-engine`. Tracking: #562. Read the plan completely first, then `docs/engineering/investigations/2026-12-21-empyrean-direction-study-verification.md`, `docs/engineering/strength-testing-policy.md`, `docs/engineering/host-reservation.md`, `tools/README.md` and `CLAUDE.md`.
>
> Objective: find out whether `s512_base` (H=512) or `s0a` (H=256, the Empyrean I recipe with another seed) is fit to be matched against the released Empyrean I, and prepare that match completely. Same jar, runtime, options and time control on both sides. Only the network file differs. The order is fixed: `s512_base` first, `s0a` only under the conditions of Task 7.
>
> Setup: new worktrees from `origin/develop`, one branch for the tool change (Task 1) and one for the record. The frozen jar, networks, `pad512.nnue` and opening book are in `../vex-nnue-work/qualification/` with a `SHA256SUMS` file. Check every digest against section 3 before the first use.
>
> Work in this order. Task 1 needs no exclusive reservation and starts at once. Tasks 2 and 3 use shared reservations. Task 4 is one exclusive block. Then the preparation of Task 5: self-test and digest of `adjudication_check.py`, launch note, launch script, argument manifest, evaluator preflight. If `s512_base` is out after Task 3, or held by stopping condition 4, stop there and report. Do not prepare the `s0a` match in its place without being asked.
>
> Host: `../vex-host.lock`, `flock -x` for native timing, `flock -s` for builds, tests, searches and position sets, never nested. The output head research (#563) runs at the same time. Follow the table in section 2: shared work of both tracks runs side by side, in pieces of at most 15 minutes and with at most 6 worker processes. Read #562 and #563 before an exclusive block, announce the native timing on #562 before it starts and after it ends, and log every exclusive reservation in UTC.
>
> Budgets for the whole plan: 3 hours of WSL searches, 2 native timing sessions, 2 matches with at most 10,000 games and 8 hours each. No budget is raised.
>
> Authorized: Tasks 1 to 4, the preparation in Task 5, commits and pushes on the two branches, PRs assigned to the owner, the merge of the Task 1 PR once CI is green, and the merge of docs-only PRs. Not authorized: starting either match, any training, any change to the engine modules, publishing weights, a release, or a change of the default evaluator or of Classical endgame ownership.
>
> Acceptance: every checkbox is backed by a recorded command and its output. The new position sets are hashed and committed before the first search. The gates are the ones in the tables of Tasks 3 and 4. No gate, seed, bound, cap, threshold of the adjudication rule or position set changes after its first use. The match counts as prepared when `arguments.json` holds every value listed in Task 5, the evaluator preflight passes with both network pins, and the launch note is written.
>
> Stop and report when a stopping condition of section 5 applies, when a digest does not match, when something is needed that the plan does not cover, and always at the "Stop" step of Task 5. Do not start the match there and do not treat silence, an earlier approval or this prompt as the authorization. Never read, commit or print positions from `recovered_114`. No absolute local paths in committed files.
>
> Report: per candidate, the result of every gate with both discordant counts. The native time of the width (`pad512` against Empyrean I) and the memory table. The budget used, the reservations, every deviation, and links to the launch note, the manifest summary and the PRs. Passing the gates means that no disqualifier fired. It is not evidence of strength, and the report says so.

After an authorized match, Tasks 6 and 7 follow under the message that authorizes it.

## 9. Execution record

- **Approved revision and approval reference:** revision 2, by the owner on 2026-12-21, for Tasks 1 to 4 and the preparation in Task 5. No match is authorized.
- **Slice progress and verification evidence:** no task has started. The engine jar, the three networks, `pad512` and the opening book were placed in `../vex-nnue-work/qualification/` with checksums on 2026-12-21. The manifest preparation of Task 5 was tried once on native Windows with `-PrepareOnly`, without the two-sided resign switch that does not exist yet: the arguments were as listed, and no game was played.
- **Plan review:** an independent read-only review on 2026-12-21 raised 11 points about this plan, three of them shared with the output head plan. All were accepted, and each correction was checked against the final text. Revision 2 replaces one of them: the sampled adjudication audit became the check of every adjudicated game. `adjudication_check.py` was tried on a finished match of 3,177 games and gave the totals and the LLR of its Cute Chess log (1051-902-1224, 2.96). There was no second independent review.
- **Outstanding work and next action:** Task 1.
- **Integrated verification and final review status:** not started.
