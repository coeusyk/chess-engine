# Segmented SPRT Supervisor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (recommended here) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run an SPRT as a fixed sequence of short matches, so that it can be paused between them and continued later with every opening pair counted exactly once.

**Architecture:** One script, `tools/segmented_sprt.py`, plays segment after segment through the unchanged `tools/fixed_count_match.py`, validates each one, and commits its counts to an append-only ledger. The cumulative LLR is the existing Cute Chess port evaluated on the summed counts. The ledger is the only state.

**Tech Stack:** Python standard library, `unittest`, Cute Chess 1.5.1.

**Spec:** `docs/engineering/investigations/2026-12-15-resumable-sprt-feasibility.md`, with its correction of 2026-12-15. Where the two differ, this plan applies (see "Changes from the assessment").

- **Approved revision and approval reference:** none yet. The plan and its test seams await owner approval.
- **Implementer:** Sonnet 5.5 at high effort, branch `infra/segmented-sprt` from `develop` once the pull request that adds this plan (#511) is merged, in its own worktree.
- **Slice progress and verification evidence:** nothing started.
- **Integrated verification and final review status:** pending.

## Global Constraints

- No change to `sprt_linux.py`, `fixed_count_match.py`, `match_validation.py`, `spsa_tune.py`, `release-sprt-analyze.py` or any engine code. If one of them seems to need a change, stop and report.
- Reuse: `RunLog`, `lock`, `ConfigError` and `scrub` from `spsa_tune.py`; `classify_files` from `match_validation.py`; `cutechess_llr`, `position_key` and `read_pgn` from `release-sprt-analyze.py` (load it with `importlib`, the file name has hyphens); `file_sha256`, `redact_option` and `write_json` from `sprt_linux.py`.
- Defaults: 32 pairs (64 games) per segment, cap 10,000 games, elo0 0, elo1 5, alpha = beta = 0.05 (bounds +/-2.9444), 5+0.05, concurrency 6, Hash 16, Threads 1. All are fixed at `prepare` and cannot be changed afterwards.
- The last segment is shorter when the cap is not a multiple of the segment size. A 10,000-game cap is 156 segments of 64 games and one of 16, so the registered cap stays exactly 10,000.
- No absolute path in the manifest, the ledger or the summary. Use file names, run-folder-relative names and hashes.
- The script never stops a process it did not start.
- Tests play no chess. The interruption drill plays games and needs its own owner approval.
- Comments, commits and documents follow `CLAUDE.md` sections 8 and 10.

## What may be claimed

State these limits in the module docstring and in the guide. Do not write "statistically equivalent" without them.

| Situation | What holds |
|---|---|
| Same counts | The LLR is the function Cute Chess 1.5.1 evaluates (trinomial, Jeffreys +0.5, estimated draw Elo). It matches the printed value to its two decimals on the archived runs |
| Checking every 64 games and not every game | Simulated only: true Elo 0 and +5, bounds [0, 5], cap 10,000, independent pairs drawn from the #475 distribution, 2,000 trials per cell. Wrong decisions were about 0.02 in both cases, against a nominal 0.05. Other bounds, caps or draw rates are not covered |
| Pause at a segment boundary | Adds no selection, because the segment in flight is finished and counted. Holds while segments are independent and the run is later continued |
| Abrupt interruption, discard, replay | Not exactly unbiased. The expected committed total shifts by -Cov(score, duration) / E[duration] per interruption, estimated at 0.004 score points and 0.0002 LLR on the #475 data (`length_bias.py`) |
| Paused and never continued | Not a result. It is reported as `INTERRUPTED` with its counts and LLR |
| Host conditions | Not modelled. Sessions on different days can differ in load and memory. Counts are reported per session so that a difference is visible |
| Test conditions | Not identical to one long match. Engine JVMs restart with every segment, so more games start on a cold JIT. This affects both sides, but its effect on a given candidate is not measured. A segmented run is never pooled with an ordinary one |

Expect a lower game rate. #480 took 2.57 s per game in its 64-game tuning matches and 2.30 s per game in its 10,000-game SPRT. The first ran on WSL2 and the second on native Windows, so the 12 percent gap mixes the platform with the cost of segments. The drill measures the cost on one platform.

## Changes from the assessment

1. **No `start=` option.** Each segment gets its own opening file, a slice of the frozen schedule, played with the launcher's existing `--opening-order sequential`. The launcher and its argument hashes stay untouched, and the PGN is checked against the slice after every segment, so the behaviour of Cute Chess is verified on each run and not assumed.
2. **A complete segment found on resume is committed, not replayed.** If the supervisor died after the match finished and before the ledger line was written, the archive validates and its results are final. Replaying would discard finished games for no reason. The rule is automatic, so nobody chooses.
3. **Time losses and illegal moves are counted, then the run halts.** Cute Chess counts them as results, and so does every earlier SPRT. Discarding the segment would be a selection on results. The segment is committed and the run stops for review until someone acknowledges it in the ledger.
4. **The archived-run check is reworded.** The assessment asked that replaying an archived SPRT in segments reaches the same decision. It cannot: Cute Chess stops at the crossing, so the archive ends before the next 64-game boundary. The test instead requires no decision at any complete boundary of the archive and a crossing on its full counts.

## Files

- Create `tools/segmented_sprt.py`: schedule, manifest, ledger state, run loop, command line.
- Create `tools/tests/test_segmented_sprt.py`: all unit tests.
- Modify `tools/tests/sim_cutechess.py`: use the lines of the `-openings` file, in order, when `order=sequential`. Its current behaviour stays the default, because the SPSA tests depend on it.
- Create `docs/engineering/segmented-sprt.md`: how to prepare, run, pause, resume and report, plus the table above.

Run folder: `manifest.json`, `schedule.epd`, `ledger.jsonl`, `PAUSE` (only while a pause is requested), `segments/0001-attempt-1/` (`openings.epd`, `match.log`, `match.pgn`, `provenance.json`, `arguments.json`, `launcher.out`), and at the end `match.pgn` and `summary.json`.

## Ledger events

`RunLog` already writes one fsynced line per record and checks the sequence numbers.

| Event | Fields | Meaning |
|---|---|---|
| `run_start` | `manifest_sha256`, `schedule_sha256` | first record |
| `session_start` | `session` | one per `run` command |
| `segment_start` | `k`, `attempt`, `session` | about to play |
| `segment_end` | `k`, `attempt`, `session`, `wins`, `losses`, `draws`, `time_losses`, `illegal_moves`, `recovered`, `files` (name to SHA-256), `llr` | counted, exactly once per `k` |
| `segment_discarded` | `k`, `attempt`, `reason` | never counted |
| `halted` | `k`, `attempt`, `reason` | review needed before anything else is played |
| `acknowledged` | `text` | a person cleared the halt |
| `paused` | `next_k` | stopped at a boundary |
| `run_end` | `state` (`H1`, `H0`, `CAP` or `ABANDONED`), `wins`, `losses`, `draws`, `llr`, `reason` | nothing may follow |

## Review Focus

- A power loss leaves a partial or NUL-filled last ledger line: the partial tail is set aside and every complete line still counts.
- WSL or the supervisor dies while `cutechess-cli` keeps playing: the resume refuses while any `cutechess-cli` is alive, and stops nothing itself.
- A jar, the book, a tool or an option changes between sessions: the resume refuses and names what changed.
- `PAUSE` is requested during the segment that reaches a bound: the decision wins, and the run ends and does not pause.
- The host shuts down and kills the engines before Cute Chess, so the archive shows disconnects that look like an engine crash (#296): the run halts and needs a written external cause before the segment is replayed.

---

### Task 1: Frozen schedule and manifest

**Files:** create `tools/segmented_sprt.py`, `tools/tests/test_segmented_sprt.py`

**Interfaces, produces:**
- `segment_games(cap_games: int, segment_pairs: int) -> List[int]`
- `build_schedule(book: bytes, seed: int, pairs: int) -> List[str]`
- `slice_for(schedule: Sequence[str], games: Sequence[int], k: int) -> List[str]` (`k` starts at 1)
- `prepare(args: argparse.Namespace, run_dir: Path) -> Dict[str, Any]` (writes and returns the manifest)
- `check_identity(manifest: Mapping[str, Any], run_dir: Path, args: argparse.Namespace) -> None` (raises `ConfigError`)

- [ ] **Step 1: Write the failing tests**

```python
def test_segment_games_keep_the_registered_cap(self):
    sizes = seg.segment_games(10000, 32)
    self.assertEqual((len(sizes), sizes[0], sizes[-1], sum(sizes)), (157, 64, 16, 10000))
    self.assertEqual(seg.segment_games(128, 32), [64, 64])
    for cap, pairs in ((0, 32), (101, 32), (100, 0)):
        with self.assertRaises(seg.ConfigError):
            seg.segment_games(cap, pairs)

def test_slices_partition_the_schedule(self):
    schedule = seg.build_schedule(BOOK_200, seed=5, pairs=100)
    sizes = seg.segment_games(200, 32)
    played = [line for k in range(1, len(sizes) + 1) for line in seg.slice_for(schedule, sizes, k)]
    self.assertEqual(played, schedule)
    self.assertEqual(len({seg.position_key(line) for line in played}), 100)

def test_schedule_depends_on_the_seed_only(self):
    self.assertEqual(seg.build_schedule(BOOK_200, 5, 100), seg.build_schedule(reversed_lines(BOOK_200), 5, 100))
    self.assertNotEqual(seg.build_schedule(BOOK_200, 5, 100), seg.build_schedule(BOOK_200, 6, 100))

def test_schedule_refuses_a_short_or_repeating_book(self):
    for book, pairs in ((BOOK_200, 201), (BOOK_200 + SAME_POSITION_OTHER_COUNTERS, 10)):
        with self.assertRaises(seg.ConfigError):
            seg.build_schedule(book, 5, pairs)
```

Also `test_identity_names_what_changed`: after `prepare`, change one byte in turn of the new jar, the old jar, the book, `schedule.epd` and `manifest.json`'s recorded tool hash, and change `tc`. Each must raise `ConfigError` with the name of the changed item in the message. And `test_prepare_never_overwrites`: a second `prepare` in the same folder raises `ConfigError`.

- [ ] **Step 2:** Run `python3 -m unittest discover -s tools/tests -p test_segmented_sprt.py -v`. Expected: FAIL, the module does not exist.
- [ ] **Step 3: Implement.** Order the book by `sha256(b"vex-segmented-sprt-v1\n" + str(seed).encode() + b"\n" + line)`, as `release-sprt-openings.py` does, so the order does not depend on a Python version or on the file order. Two lines with the same `position_key` are refused. The manifest holds the schema `segmented-sprt/1`, all settings, the segment sizes, and SHA-256 hashes of both jars, the optional override files, the book, the schedule, the Cute Chess executable, the Java version line, and each tool listed under Global Constraints plus this script.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tools): freeze the opening schedule of a segmented SPRT`.

### Task 2: Ledger state and the decision

**Files:** modify both files of Task 1

**Interfaces, produces:**
- `repair_tail(path: Path) -> Optional[Path]` (returns the file holding the set-aside bytes)
- `State` dataclass: `committed: List[Dict]`, `dangling: Optional[Dict]`, `halted: Optional[Dict]`, `ended: Optional[Dict]`, `discards: Dict[int, int]`, `sessions: int`, and the properties `wins`, `losses`, `draws`, `games`, `next_k`
- `read_state(records: Sequence[Dict[str, Any]]) -> State`
- `decide(wins: int, losses: int, draws: int, manifest: Mapping[str, Any]) -> Tuple[float, Optional[str]]` (LLR and `"H1"`, `"H0"`, `"CAP"` or `None`)

- [ ] **Step 1: Write the failing tests**

```python
def test_decision_on_archived_counts(self):
    for counts, llr, state in (((1051, 902, 1224), 2.958, "H1"), ((366, 235, 378), 2.946, "H1"),
                               ((1836, 1909, 2712), -2.965, "H0"), ((2983, 2895, 4122), 0.393, "CAP")):
        value, decision = seg.decide(*counts, MANIFEST_0_5_CAP_10000)
        self.assertAlmostEqual(value, llr, places=3)
        self.assertEqual(decision, state)

def test_a_bound_beats_the_cap(self):
    self.assertEqual(seg.decide(1051, 902, 1224, {**MANIFEST_0_5_CAP_10000, "cap_games": 3177})[1], "H1")

def test_archived_sprts_are_undecided_at_every_complete_boundary(self):
    for archive in ("sprt-475-20261213", "release-081/sprt"):   # under the 2026-12-15 release qualification data folder
        for w, l, d in boundary_counts(archive, 64):
            self.assertIsNone(seg.decide(w, l, d, MANIFEST_0_5_CAP_10000)[1])

def test_torn_tail_is_set_aside(self):
    for tail in (b'{"seq": 4, "ev', b"\x00" * 40):
        path = ledger_with(3, tail)
        self.assertEqual(seg.repair_tail(path).read_bytes(), tail)
        self.assertEqual(len(seg.RunLog(path).records()), 3)
        self.assertIsNone(seg.repair_tail(path))
```

Also `test_state_refuses_an_impossible_history`, one case each: a second `segment_end` for the same `k`; a `segment_end` without its `segment_start`; `k` out of order; any record after `run_end`; a `segment_start` while halted. Each raises `ConfigError`. A damaged line that is not the last one must still raise through `RunLog.records`.

- [ ] **Step 2:** Run the test command. Expected: FAIL on the missing names.
- [ ] **Step 3: Implement.** Bounds are `log((1 - beta) / alpha)` and `log(beta / (1 - alpha))`, inclusive. `repair_tail` copies everything after the last newline to `ledger.jsonl.torn-N`, fsyncs it, then truncates. This is the only place that shortens the ledger, and only an uncommitted line can be affected.
- [ ] **Step 4:** Run the test command. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tools): replay the ledger of a segmented SPRT and decide on cumulative counts`.

### Task 3: Run loop and the pause at a boundary

**Files:** modify both files of Task 1 and `tools/tests/sim_cutechess.py`

**Interfaces, produces:**
- `play_segment(manifest, run_dir: Path, args, k: int, attempt: int) -> SegmentResult` (`wins`, `losses`, `draws`, `time_losses`, `illegal_moves`, `files`), raising `SegmentInvalid(reason, stopped: bool)`
- `validate_segment(manifest, folder: Path, k: int) -> SegmentResult`
- `run(args, run_dir: Path) -> int` with the exit statuses 0 decided, 2 paused, 3 halted, 1 refused

Rules:
- Before each segment, in this order: end if `decide` gives a state, pause if `PAUSE` exists (append `paused`, remove the file, exit 2), then append `segment_start` and play.
- `validate_segment` requires `COMPLETE_CAP` with the exact game count, no orphan opening, a provenance whose jar, book-slice, Cute Chess and launcher hashes match, an argument array equal to the manifest's once the two per-segment paths are replaced by placeholders, and a PGN in which every slice position occurs exactly twice with NEW as White once.
- Commit order: validate, fsync the log, PGN and provenance, then append `segment_end`.
- A segment with a time loss or an illegal move is committed first, then `halted` is appended (exit 3). If the committed counts already decide the run, `run_end` is written after `halted` is acknowledged.
- A stop delivered to the launcher during a segment (launcher status 2) appends `segment_discarded` and exits 2. Any other invalid segment appends `halted` and exits 3.

- [ ] **Step 1: Write the failing tests**, all against `sim_cutechess.py`:
  - `test_uninterrupted_run_counts_each_opening_twice`: a 256-game cap ends in `CAP`, with 4 `segment_end` records, 256 games, and each of the 128 schedule positions twice in the PGNs.
  - `test_pause_finishes_the_segment_then_stops`: `PAUSE` created during segment 2 gives exit 2, 2 committed segments, 0 discards and a removed `PAUSE` file. `run --resume` then ends with the same counts as an uninterrupted run with the same seed.
  - `test_decision_wins_over_a_pending_pause`: the segment that crosses a bound ends the run with exit 0.
  - `test_time_loss_is_counted_and_halts` (`SIM_BREAK` mode `forfeit`): the segment is committed with `time_losses` 1, exit 3, and nothing further is played.
  - `test_disconnect_halts_without_counting` (mode `abandon`): exit 3 and no `segment_end`.
  - `test_wrong_opening_is_refused`: the simulator plays one opening that is not in the slice, and the run halts.
- [ ] **Step 2:** Run the test command. Expected: FAIL.
- [ ] **Step 3: Implement.** Call the launcher with `sys.executable -I`, `--opening-order sequential`, `--seed` (the run seed), `--no-postprocess` and `--argument-manifest-path`, like `spsa_tune.match_command`. Send the launcher's output to `launcher.out` in the attempt folder and not to a pipe: the launcher prints every Cute Chess line, so a broken pipe after the supervisor's death would raise in `stream_cutechess`, which then kills the match. `validate_segment` must not depend on the `completion` block of the provenance, which the launcher writes last. Hold `spsa_tune.lock` for the life of the process. The simulator selects its break mode by `-srand`, which is now the same for every segment, so give it a segment selector of its own without changing the SPSA tests.
- [ ] **Step 4:** Run `python3 -m unittest discover -s tools/tests -p 'test_s*.py' -v`. Expected: PASS, including `test_spsa_tune.py`.
- [ ] **Step 5:** Commit `feat(tools): play an SPRT in segments and pause between them`.

### Task 4: Resume after an abrupt interruption

**Files:** modify both files of Task 1

**Interfaces, produces:**
- `live_matches() -> List[str]` (`pgrep -x cutechess-cli` on Linux, `tasklist` on Windows, both under WSL; a command that cannot run counts as "unknown" and refuses)
- `recover(manifest, run_dir: Path, state: State, log: RunLog, external_cause: Optional[str]) -> None`

A resume does the following, in this order, and refuses at the first failure: take the lock, `check_identity`, refuse if `live_matches()` is not empty, `repair_tail`, check the recorded hashes of every committed file, then resolve the dangling segment:

| Archive of the dangling attempt | Action |
|---|---|
| validates completely | append `segment_end` with `recovered: true` |
| cut short, with no abandoned or disconnected game | append `segment_discarded`, replay the same slice as the next attempt |
| has an abandoned or disconnected game | append `halted`; continue only with `--external-cause "text"`, which is recorded in the `segment_discarded` reason |
| the same segment would be discarded a second time | append `halted`, with the same requirement |

- [ ] **Step 1: Write the failing tests**

```python
def test_kill_at_every_point_counts_each_segment_once(self):
    reference = counts_of(uninterrupted_run(seed=11))
    for point in ("after segment_start", "mid match", "after match", "after fsync", "after segment_end"):
        with self.subTest(point=point):
            run_dir = run_killed_at(point, segment=2, seed=11)
            self.assertEqual(resume(run_dir), 0)
            state = seg.read_state(seg.RunLog(run_dir / "ledger.jsonl").records())
            self.assertEqual([r["k"] for r in state.committed], [1, 2, 3, 4])
            self.assertEqual(counts_of(run_dir), reference)
```

  The simulator draws games from the seed and the pair, so a replay gives the same counts and the comparison is exact. Add one test per row of the table, plus `test_resume_refuses_while_a_match_is_alive` (nothing is launched and no process is signalled), `test_resume_refuses_a_changed_committed_pgn`, `test_second_supervisor_is_refused` and `test_external_cause_is_rejected_without_a_halt`.
- [ ] **Step 2:** Run the test command. Expected: FAIL.
- [ ] **Step 3: Implement** `recover`, `live_matches` and the order above.
- [ ] **Step 4:** Run the test command. Expected: PASS.
- [ ] **Step 5:** Commit `feat(tools): resume a segmented SPRT after an interruption`.

### Task 5: Commands, report and guide

**Files:** modify both files of Task 1; create `docs/engineering/segmented-sprt.md`

**Interfaces, produces:** the commands `prepare`, `run [--resume] [--external-cause TEXT] [--acknowledge TEXT]`, `pause`, `abandon --reason TEXT` and `summary`, each with `--run-dir`.

- `summary` prints and writes the state, counts, LLR, bounds, games per session, and every discard, halt, acknowledgement and recovered segment. A run without `H1`, `H0` or `CAP` is reported as `INTERRUPTED`, whatever its LLR.
- At `run_end` the committed PGNs are joined in segment order into `match.pgn`, for the existing reporting scripts. `match_validation.py` cannot classify the joined file, because there is no single log. The per-segment verdicts are the evidence.
- Guide: each session goes through `run_with_monitor.py` with its own `--out-dir` (a reused one overwrites `preflight.json`) and the match floor of 8,192 MiB. The hard stop of `launch.sh` calls `pause`. A native run keeps today's layout: `launch.sh` and `run_with_monitor.py` run under WSL, and the command they wrap is the Windows Python running `segmented_sprt.py run` on a Windows path, so the ledger is written by Windows on its own file system. Under WSL, the commands that write the ledger (`prepare`, `run`, `abandon`) refuse a run folder below `/mnt`, because locking and fsync there are not verified. `pause` and `summary` accept it, since the hard stop of `launch.sh` calls `pause` from WSL: `pause` only creates the `PAUSE` file, and `summary` then prints without writing.

- [ ] **Step 1: Write the failing tests:** `test_summary_of_a_paused_run_is_interrupted`, `test_abandoned_run_cannot_resume`, `test_summary_and_ledger_contain_no_absolute_path`, `test_joined_pgn_has_every_committed_game_once`, `test_wsl_refuses_to_write_a_ledger_on_a_windows_drive` (and `pause` and `summary` still work there).
- [ ] **Step 2:** Run the test command. Expected: FAIL.
- [ ] **Step 3: Implement**, and write the guide.
- [ ] **Step 4:** Run `python3 -m unittest discover -s tools/tests -v`. Expected: PASS, apart from `test_release_workflow`, which needs PyYAML and fails the same way on `develop`.
- [ ] **Step 5:** Commit `feat(tools): report a segmented SPRT and document its use`.

### Task 6: Interruption drill on native Windows (needs separate owner approval)

This plays games, so it stops here until a window is approved. Estimated host time is 30 to 40 minutes. It is a check of the tool and gives no strength evidence: both sides are the published v0.8.1 jar.

- [ ] **Step 1:** Prepare a null match, cap 384 games (6 segments), `8moves_v3.epd`, an unused seed.
- [ ] **Step 2:** `pause` during segment 2, then resume. Expected: exit 2 at the boundary, 0 discards.
- [ ] **Step 3:** During segment 4, end the supervisor process only, by its own PID. Confirm that a resume is refused while `cutechess-cli` is alive, and let that match finish. Resume. Expected: segment 4 is committed with `recovered: true`.
- [ ] **Step 4:** During segment 5, stop the match with `match_stop.py` on that segment's log, then resume. Expected: one discard, then a commit on attempt 2.
- [ ] **Step 5:** Check that the ledger holds segments 1 to 6 once each and that the 192 openings occur twice each in `match.pgn`. Record the seconds per game, next to the 2.30 s of an ordinary SPRT.
- [ ] **Step 6:** Commit the records and the result under `docs/engineering/investigations/`.

A real power loss is not part of the drill. Its handling rests on fsync and the torn-tail tests, and the guide says so.

## Completion

1. The full tools suite passes as in Task 5, and `git diff --stat origin/develop` shows only the files listed above.
2. One independent read-only review of the integrated diff, with this plan and the test output.
3. A pull request against `develop`, not merged without owner approval.
4. Use for a deciding SPRT needs a passed drill and an owner decision that adds the supervisor to `CLAUDE.md` section 6. A preregistration then names the supervisor, the schedule hash and the segment size before the first game. A running ordinary SPRT is never converted.

Rough size: 350 to 450 lines of script and about as many lines of tests.
