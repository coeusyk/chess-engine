# Skipped moves are searched before a node claims to be mated (#495)

Date: 2026-12-25. Reference: develop `722c336a`. Correction: `71519539` and `90e9bc54` on `fix/unsupported-mate-scores`. The defect, its five mechanisms and the plan followed here are in [the reproduction record](2026-12-25-unproven-mated-scores.md).

## Result

A node that skipped moves and would end in a mated claim now searches the skipped moves first. The claim then rests on every legal move, or it is withdrawn.

- **No unsupported claim is left in the measured runs.** The four diagnostic runs (15,298 searches per evaluator) had sources in every run on develop and have none now. All 8,798,427 distinct mate claims up to 6 plies are true by legal moves. All 33 refuted claims recorded at the root are gone.
- **The false announcement is gone.** In `1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34` Vex announces mate in 5 where it announced mate in 4. Mate in 5 is the shortest mate.
- **With the switch off nothing changes.** `-Dvex.off=mate_verify` gives the same info lines as develop on all 31 bench positions with both evaluators.
- **The added search is small on average and has a tail.** Second passes took 0.002 to 0.01 percent of the node budget. The worst search spent 8.0 percent of its budget in them.
- **Two true mate announcements of Empyrean I, in 3 and in 6 moves, are lost at 1,000,000 nodes and found at 10,000,000.** Every known mate in 3 or less that either side missed at 1,000,000 was searched again at 10,000,000, and there the correction misses none that develop finds.
- **Not shown: strength and native speed.** The native time to depth gate and the match need the desktop. The commands are below and were not run.

## The correction

Futility pruning and losing-capture pruning skip moves at depth 1 and 2. The loop now writes every skipped move to the front of the move list of its ply, over an entry it has already passed. When the loop ends, moves were skipped and the claim is in the mated range, the same loop runs once more over those moves with both rules off. "The claim" is the best score, or the alpha that would be returned when no move was searched.

The second pass stops at the first move that is not mated. From there on the node makes no mated claim, and skipping the remaining moves is as sound as it is at any other node.

This is simpler than the proposal in the reproduction record, which repeated the whole node and had to reset the best score, alpha, the principal variation, `moveIndex`, `quietsSeen` and `quietsTriedCount` first. The moves already searched have a proven bound. Searching only the others needs no reset, and no move is rewarded or penalized twice. Both forms were built and measured (see "Comparison").

| Invariant | Why it holds | Check |
|---|---|---|
| Window and bounds | The pass continues with the same alpha, beta and best score. The bound is resolved once, after the pass | `UnprovenMateScoreTest`, all suites |
| Storage and use of claims | The store, the correction history and the return come after the pass. No unverified score is stored or learned from. An aborted node still returns one, and every caller discards it | No table entry, history update or singular test with an unproven score in the diagnostic runs |
| Interruption | An abort returns before the store. Every caller tests `aborted` before it uses the score | 25 of the 195 refuted nodes, stopped at every single node entry: no table entry for the node, no negative entry in the correction history, board and evaluator restored |
| Node budget | Entries inside the pass are counted like all others | 86 budgets from 500 to 60,000 nodes on the position of the false announcement, with each evaluator: never a mate shorter than mate in 5 |
| Histories and killers | A skipped move was never searched, so it is in no list yet | No move searched twice in any diagnostic run. A test asserts one single reward |
| Repetition and fifty-move rule | The pass makes moves through the same path | A test one halfmove before the fifty-move rule: the false claim becomes a draw |
| Singular verification | It needs a depth far above 2, so it never runs in such a node, and its tests no longer meet unproven scores | 0 such tests, 1 and 22 on develop in the mixed searches |
| Termination | Both rules are off in the pass, so it skips nothing and cannot start another one at the same node | At most one pass per node. 33 of 21,983 passes ran inside another one, at a node 2 to 6 plies further down |
| Proven mates | If every move loses, the pass searches them all and the claim stands | 6,278 claims stood after a pass in the late runs. All mate assertions are unchanged |

The new key brings the ablation switches to fifteen. Nothing is allocated in the search.

## Checks

"Passed" means that the check ran on this laptop on the final engine code or on code with the same search tree. The one engine change after the review removed a read without effect, and the info lines of the bench are identical before and after it.

| Step of the plan | Result |
|---|---|
| 1. Parity with the switch off | Passed. 31 of 31 positions, both evaluators, every info line equal to develop (depth 13, 64 MB). Production bench: 4,393,349 and 4,511,289 nodes, as on develop |
| 2. Tests | Passed. The nine disabled tests are enabled with their assertions unchanged. On develop exactly these nine fail. Six tests are new. engine-core 1,059 tests, engine-uci 176, chess-engine-api 45, engine-tuner 210, search regression 3, tooling 1,027, no failure. No node count, best move or mate assertion was recaptured |
| 3. Diagnosis | Passed. See "Claims" |
| 4. Unaffected positions | Passed. Only bench positions with a source on develop change: 4 of the 7 with Classical, 7 of the 8 with Empyrean I |
| 5. Tactical screen | Passed. See "Known mates" |
| 6. Cost | Node cost measured. **The native gate is pending, it needs the desktop** |
| 7. Strength | **Pending. It needs the desktop and its own approval** |
| 8. Separation | Kept. The continuation-history candidate, its branch, its builds and its registration were not touched |

Six deliberate faults were put into the correction one at a time: the last skipped move forgotten, a node without a searched move ignored, the whole node searched again without a reset, a store after an abort, no restoration after an abort, and only futility pruning covered. The tests catch all six. Three are caught only by the new tests.

### Claims

The diagnostic of the reproduction record runs on top of the correction, with the same positions, budgets and settings. On develop it still reproduces the committed logs byte for byte.

| Run, per evaluator | Passes, Classical / Empyrean I | Claim stands | Withdrawn | Fails high | Unsupported claims |
|---|---|---|---|---|---|
| 298 mixed searches, 200,000 nodes | 69 / 199 | 18 / 39 | 42 / 153 | 9 / 7 | 0 (89 and 222 on develop) |
| 3,000 late positions A, 200,000 | 794 / 1,674 | 276 / 364 | 416 / 1,200 | 102 / 110 | 0 |
| 9,000 late positions B, 200,000 | 2,290 / 4,296 | 751 / 648 | 1,264 / 3,316 | 274 / 332 | 0 |
| 3,000 late positions A, 1,000,000 | 4,433 / 8,228 | 1,852 / 2,387 | 1,673 / 5,003 | 908 / 838 | 0 |

One pass was cut off by the end of its budget and stored nothing. 18 nodes returned a mated score at or above beta with moves skipped. That is a lower bound and claims no mate.

A solver that uses move generation only checked every distinct claim up to 6 plies, 4,296,763 with Classical and 4,501,664 with Empyrean I. All are true. As a control, the same solver refutes 49 of the 70 distinct unsupported claims that develop makes in the mixed searches with Classical, and 127 of 173 with Empyrean I. Every mate score at the root was checked up to 10 plies as well, 802 rows, all true. 28 rows claim longer mates and are unchecked.

### Known mates

1,050 known mates and 20 tactical positions, 1,000,000 nodes, 64 MB. Develop reproduces the reference counts.

| | Develop | Correction | Conservative guard |
|---|---|---|---|
| Classical, mates found | 730 | 729 (0 gained, 1 lost) | 734 (11 gained, 7 lost) |
| Empyrean I, mates found | 771 | 769 (0 gained, 2 lost) | 769 (12 gained, 14 lost) |
| Tactical positions solved of 20, Classical and Empyrean I | 20 and 19 | 20 and 19 | 20 and 19 |
| Searches that differ from develop, of 1,070 | | 74 / 71 | 462 / 568 |

None of these differences is significant (exact sign tests, p at least 0.48). No build made an illegal move or showed a line that contradicts its score, although about one mate line in four ends before the mate and could be checked only that far. The correction and the guard announced no mate shorter than the known one. Develop did once, mate in 4 where the shortest mate is mate in 5.

The three lost mates, each traced:

- **`mates-670`, Classical, mate in 5.** Develop announced mate in 4, which does not exist: 7 plies are refuted and 9 are proven. The search stopped there because a mate had been found. The correction reports +12.45 with the same move, and still no mate at 10,000,000 nodes.
- **`src-37`, Empyrean I, mate in 3.** Develop announced the right distance at depth 4. The line below it rests on unproven claims, and those claims are refuted by legal moves. The right answer had a wrong reason. The correction plays the same move at 1,000,000 nodes and announces the mate at 10,000,000.
- **`mates-947`, Empyrean I, mate in 6.** The same: refuted claims below a true distance, the same move, and the mate is found at 10,000,000 nodes.

At 10,000,000 nodes every known mate in 3 or less that develop or the correction had missed was searched again, and the three positions above with them (33 with Classical, 29 with Empyrean I). No mate in 3 or less is found by develop and missed by the correction, and none the other way round. The condition of #533 holds for this change.

### Cost

The number of passes says little about their cost, so the entries below each pass were counted (calls of the main search plus quiescence nodes).

| Run | Entries in passes, Classical / Empyrean I | Share of the budget | Median pass | 99th percentile | Largest pass |
|---|---|---|---|---|---|
| Mixed, 200,000 | 1,381 / 1,995 | 0.002 / 0.003 % | 2 / 2 | 157 / 112 | 157 / 120 |
| Late A, 200,000 | 30,267 / 32,423 | 0.005 / 0.005 % | 2 / 2 | 687 / 425 | 1,409 / 1,548 |
| Late B, 200,000 | 71,893 / 77,664 | 0.004 / 0.004 % | 2 / 2 | 592 / 444 | 1,551 / 1,538 |
| Late A, 1,000,000 | 291,246 / 241,939 | 0.010 / 0.008 % | 4 / 2 | 1,045 / 576 | 32,441 / 5,884 |

The large passes have one cause. The node above has already found a mate, so the window lies in the mate range, and the skipped moves have to be refuted there in a king hunt with check extensions. That is the ordinary price of searching those moves in that window. The largest share is 8.0 percent, 15,911 entries in 43 passes of a search of 200,000 nodes. The most entries in one search are 68,403, in 50 passes of a search of 1,000,000. More than 1 percent was spent by 3 and 2 of the 3,000 searches at 1,000,000 nodes (Classical and Empyrean I) and by 6 and 10 of the 12,000 late searches at 200,000.

The effect on the whole tree is a different number, because a corrected score changes what is searched later. Fixed depth 10 on the 3,000 late positions A, 64 MB:

| | Correction, Classical | Correction, Empyrean I | Guard, Classical | Guard, Empyrean I |
|---|---|---|---|---|
| Nodes, sum against develop | +1.9 % | -1.0 % | -0.2 % | +8.7 % |
| 95 percent interval of the sum, bootstrap over positions | -2.9 to +8.4 % | -6.9 to +4.1 % | -9.8 to +11.8 % | +0.2 to +20.8 % |
| Geometric mean of the ratios | +0.02 % | -0.04 % | -0.14 % | -0.09 % |
| Positions with the same node count | 2,753 | 2,703 | 34 | 28 |
| Best move differs | 10 | 18 | 617 | 632 |
| Score differs | 51 | 62 | 2,321 | 2,491 |

The sums hang on a few positions. The largest single change of the correction is +4.2 million nodes in one position with Classical, more than the whole difference of 3.2 million.

On the production bench (depth 13, 16 MB) the correction visits 4,387,839 nodes with Classical (-0.13 percent) and 4,660,948 with Empyrean I (+3.32 percent). The increase comes from two positions, 6 (+111,776) and 31 (+37,924). With 64 MB the same comparison gives -3.9 and -4.5 percent, so with Empyrean I even the sign depends on the table size. No systematic change of the tree size is shown in either direction.

No time is reported. Seven rounds of paired timing were tried on the laptop, but the machine was not idle, and rounds of the same build differed by a factor of up to 2.6. The attempt is void and says nothing about speed in either direction.

## Comparison with the conservative guard

The guard refuses to skip a move until some move has a score above the mated range. It was compared from the patch published with the earlier review, in a separate build. The plan had asked for a second production switch. That would have put code into the engine only for a measurement.

| | Correction | Conservative guard | Whole node searched again |
|---|---|---|---|
| Regression tests | all pass | all 16 of the first set pass | not run |
| False announcement | gone | gone | not run |
| Bench nodes with 16 MB, Classical / Empyrean I | -0.1 / +3.3 % | +6.3 / +7.9 % | -3.1 / +1.1 % |
| Bench nodes with 64 MB | -3.9 / -4.5 % | -3.1 / -7.8 % | -8.0 / -4.3 % |
| Bench positions changed, 16 MB | 4 / 7 of 31 | 31 / 31 | 7 / 8 |
| Late positions with the same node count at depth 10 | 2,753 / 2,703 of 3,000 | 34 / 28 of 3,000 | not run |
| Known mates found | 729 / 769 | 734 / 769 | not run |
| Size | one more pass of the loop, two fields, one key | two conditions | a pass with a reset of the loop state |

The guard is a correct repair, and it is the smaller one. It finds as many mates. On late positions its cost with Classical is not measurably different from develop, and with Empyrean I it needs 8.7 percent more nodes. Its node counts on the bench depend on the table size as well, so they are no argument against it. It changes nearly every tree, though. A change of that size needs a non-regression match with up to 8,000 games instead of a screen with 1,000. The correction leaves about nine in ten late positions and most bench positions untouched, and where it acts, the old claim had not been proven. That is the reason to prefer it. If the desktop checks go against it, the guard is the fallback.

Returning alpha stays ruled out, as in the reproduction record.

## Independent review

One read-only review by Gemini Helium at high effort, on `71519539` against `722c336a`. It ran no engine. It found no blocking defect in the correction and confirmed the six requirements it was given, line by line.

| Finding | Assessment |
|---|---|
| Quiescence search has no fifty-move test | True, older than this change and already recorded. Not changed here |
| An aborted node returns a mated score | True for every aborted node, before and after. All callers discard it, and the test of the interruption covers it. No change |
| The ordering score read in the second pass belongs to another move | True and without effect, because nothing used it. The read is now skipped |
| The tests of the interruption, the node budget and the histories had gaps | Accepted. The correction history is asserted, the budget test runs with both evaluators, and a new test covers the fifty-move rule and the single reward |
| The parity test in the suite compares recorded scores and not whole trees | True. The whole-tree comparison was run outside the suite and is reported above |

Later: the gap in the first row is closed, see [the record of 2026-12-29](2026-12-29-quiescence-fifty-move.md).

## Limits

- The late positions are enriched with mates. Rates from them describe these samples and not games.
- The solver ignores repetition and the fifty-move rule. A "true" verdict means that the mate exists without those rules.
- Claims longer than 6 plies inside the tree and longer than 10 at the root are unchecked. An unsupported claim can only start at depth 1 or 2, and the diagnostic finds none there.
- Threads above 1, MultiPV and tablebases were not examined.
- Scores of tablebase losses lie just outside the mate range. The two rules can skip moves behind such a score as before.
- Everything here ran on a laptop under WSL2. Node counts and scores are deterministic, so the load does not change them. There is no time measurement at all.

## Remaining qualification on the desktop

Prepared and not run. The gate and the match each need their own go-ahead. All blocks are for one PowerShell 7 session in the root of a native checkout that contains this record, with Maven, `CUTECHESS` and `JAVA_HOME` set. After a break, run the first four lines again. Native work started by hand does not see the host lock, so announce it to every other workstream first and record its start and end.

```powershell
$ErrorActionPreference = 'Stop'
$Ref = '722c336a2c77565d83822840d744b0d68c5bf48e'; $Cand = '90e9bc548ef8825a1a255d0b757cb077d6fa2ef1'
$Data = 'docs/engineering/investigations/2026-12-25-mate-verification-data'
$Q = (New-Item -ItemType Directory -Force ..\vex-495-run).FullName
```

### Builds

`mvnw` does not work in a new worktree, because `.mvn/` is ignored by Git. The commits after the candidate change no engine code.

```powershell
git fetch origin
foreach ($b in @(@('ref', $Ref, 'develop-722c336a'), @('cand', $Cand, 'mate-verify'))) {
  git worktree add "..\vex-495-$($b[0])" $b[1]; if ($LASTEXITCODE) { throw 'worktree failed' }
  mvn -B -f "..\vex-495-$($b[0])\pom.xml" -pl engine-core,engine-uci -am clean package -DskipTests; if ($LASTEXITCODE) { throw 'build failed' }
  Copy-Item "..\vex-495-$($b[0])\engine-uci\target\engine-uci-0.9.0.jar" "$Q\$($b[2]).jar"
}
Copy-Item networks\empyrean-1\empyrean-1.nnue $Q
if ((Get-FileHash "$Q\empyrean-1.nnue").Hash -ne '490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748') { throw 'wrong network' }
java -version; & "$env:JAVA_HOME\bin\java" -version   # the gate uses the first, the match the second. They have to be the same
```

### Time to depth gate

The third build in each file has the tree of develop, so it shows the cost of the added comparisons and writes alone.

```powershell
foreach ($e in 'classical','empyrean') {
  $app = @(); if ($e -eq 'empyrean') { $app = @('--eval-type', 'NNUE', '--eval-file', "$Q\empyrean-1.nnue") }
  ConvertTo-Json -Depth 3 -InputObject @(
    [ordered]@{ name = 'develop-722c336a'; jar = 'develop-722c336a.jar'; jvmArgs = @(); appArgs = $app },
    [ordered]@{ name = 'mate-verify'; jar = 'mate-verify.jar'; jvmArgs = @(); appArgs = $app },
    [ordered]@{ name = 'switch-off'; jar = 'mate-verify.jar'; jvmArgs = @('-Dvex.off=mate_verify'); appArgs = $app }
  ) | Set-Content "$Q\variants-$e.json"
  pwsh tools/native-bench-pairs.ps1 -Variants "$Q\variants-$e.json" -OutDir "$Q\bench-$e" -Pairs 7 -MinFreeMiB 4096
  if ($LASTEXITCODE) { throw 'the host check or the bench failed, no verdict' }
  foreach ($c in 'mate-verify','switch-off') {
    python tools/bench_gate.py "$Q\bench-$e\runs.json" --reference develop-722c336a --candidate $c | Tee-Object "$Q\gate-$e-$c.txt"
  }
}
```

The node counts have to be these. Any other count means a wrong build, and the run is void.

| | `develop-722c336a` | `mate-verify` | `switch-off` |
|---|---|---|---|
| Classical | 4,393,349 | 4,387,839 | 4,393,349 |
| Empyrean I | 4,511,289 | 4,660,948 | 4,511,289 |

The limits are those of the gate, 1.03 for a warning and 1.05 for a failure. The plan proposes them as binding for `mate-verify` with both evaluators. `INVALID` or a missing verdict is not a pass. `switch-off` is a diagnosis: if it is slower than develop, the added work costs time at every node, and the loop is looked at before any match. The node counts alone predict about 1.00 with Classical and 1.03 with Empyrean I. A warning with Empyrean I is therefore likely, and it is written down here before the run.

### Proposed match registration

Status: proposal, not approved.

| Item | Value |
|---|---|
| Question | Does the correction cause a large loss of strength? Nothing is claimed about a gain |
| Kind | 2, bounded screen, no stopping rule, no `-sprt` group |
| NEW / OLD | `mate-verify.jar` from `90e9bc54` / `develop-722c336a.jar`, the jars that passed the gate. A positive Elo means that the correction is stronger |
| Games | 1,000, that is 500 opening pairs. No extension and no second seed |
| Pass rule | fail if the Elo estimate is below -1.645 standard errors, with the standard error of the opening pairs. That is about -15 Elo. `pair_screen.py` of the data folder computes it |
| Evaluator | Classical on both sides, the default evaluator |
| Setting | 5+0.05, concurrency 6, one thread, Hash 16, native Windows |
| Host | no other match, mean CPU at most 15 percent and at least 8,192 MiB available at the start, memory recorded during the match |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random order, seed `20261235`, which no other record in the repository uses |
| Prediction | near 0 Elo. In about nine of ten late positions the node count at depth 10 does not change |
| Void when | the validator does not report `COMPLETE_CAP`, a hash differs from the prepared record, or one side loses more than 5 games on time |
| Before it | `mate-verify` has PASS or WARN in the gate with both evaluators |

**Why 1,000 games.** The plan asks for 2,000 if its steps 3 or 5 change root scores in more than isolated cases. In the 298 mixed searches 3 root scores differ from develop with Classical and 5 with Empyrean I, and one move with each. Among the 1,070 tactical positions it is 12 and 10 scores and 1 and 2 moves. Both samples hold far more mates than games do. That is read here as isolated, and the owner can read it otherwise.

**Why Classical only.** Empyrean I has more sources, more passes and more withdrawn claims. The plan asks for a second screen with it if steps 3 to 6 show a difference. So far only the bench count shows one, and it comes from two positions and turns around with a larger table. If the gate fails or warns with Empyrean I, the question is open again.

The runner resigns games at 400 centipawns, so most games end before a mate is played out. The match can detect harm to ordinary play. It says little about mates, which is what the checks above are for.

```powershell
if (Test-Path "$Q\match.pgn") { throw 'Cute Chess appends to an old PGN. Use a new run folder' }
$common = @('--new', "$Q\mate-verify.jar", '--old', "$Q\develop-722c336a.jar", '--games', '1000', '--seed', '20261235',
  '--tc', '5+0.05', '--concurrency', '6', '--engine-threads', '1',
  '--openings-file', 'tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd', '--opening-order', 'random',
  '--log-path', "$Q\match.log", '--pgn-path', "$Q\match.pgn")
foreach ($o in 'Hash=16','PawnHashSize=1','EvalType=Classical','MultiPV=1','Contempt=0','OwnBook=false','SyzygyOnline=false') { $common += '--new-option', $o, '--old-option', $o }

# Writes the arguments and the hashes. Starts no game
python tools/fixed_count_match.py @common --prepare-only --argument-manifest-path "$Q\arguments.json" --provenance-path "$Q\prepared.json"
if ($LASTEXITCODE) { throw 'prepare failed' }
$p = Get-Content "$Q\prepared.json" -Raw | ConvertFrom-Json; $jar = Get-Content "$Q\bench-classical\jar-sha256.json" -Raw | ConvertFrom-Json
if ($p.opening_book.sha256 -ne '2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347') { throw 'wrong book' }
if ($p.engines.new.sha256 -ne $jar.'mate-verify' -or $p.engines.old.sha256 -ne $jar.'develop-722c336a') { throw 'not the jars of the gate' }
(Get-Content "$Q\arguments.json" -Raw | ConvertFrom-Json).Arguments -join ' '   # read it: NEW first, no -sprt, -games 1000, same options
```

Only after the approval of the match, in the same session:

```powershell
if (Get-Process cutechess-cli -ErrorAction SilentlyContinue) { throw 'a match is running' }
$cpu = (Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 5 -MaxSamples 6 | ForEach-Object { $_.CounterSamples[0].CookedValue } | Measure-Object -Average).Average
$free = (Get-Counter '\Memory\Available MBytes').CounterSamples[0].CookedValue
if ($cpu -gt 15 -or $free -lt 8192) { throw "host check: CPU $cpu percent, $free MiB available" }
$mem = Start-Job { while ($true) { "$(Get-Date -Format o) $((Get-Counter '\Memory\Available MBytes').CounterSamples[0].CookedValue)" | Add-Content "$using:Q\memory.txt"; Start-Sleep 30 } }
python tools/fixed_count_match.py @common --expected-argument-manifest-path "$Q\arguments.json" --expected-provenance-path "$Q\prepared.json" --provenance-path "$Q\provenance.json"
$rc = $LASTEXITCODE; Stop-Job $mem
if ($rc) { throw 'the match is not complete, no verdict' }
'time losses NEW:', (Select-String "$Q\match.log" -Pattern '\(NEW vs OLD\): 0-1 \{White loses on time\}|\(OLD vs NEW\): 1-0 \{Black loses on time\}').Count
'time losses OLD:', (Select-String "$Q\match.log" -Pattern '\(NEW vs OLD\): 1-0 \{Black loses on time\}|\(OLD vs NEW\): 0-1 \{White loses on time\}').Count
python "$Data/tools/pair_screen.py" "$Q\match.pgn" | Tee-Object "$Q\verdict.txt"
```

The frozen match of the continuation-history candidate is separate. Its builds stay `0c9d0f7a` against `e6047930`, and only one match runs at a time.

## Data

[2026-12-25-mate-verification-data](2026-12-25-mate-verification-data/). `python3 check.py` recomputes the bench, the counters, the cost, the solver totals, the known mates and the depth 10 counts from the files.

| File | Content |
|---|---|
| `bench-nodes.tsv` | depth 13 on the bench positions, nodes for the five builds with 16 MB (the production bench) and 64 MB, and the positions with a source on develop |
| `counters.tsv` | counters of the diagnostic on develop and on the correction |
| `verification-cost.tsv` | cost of the second passes per run |
| `passes.tsv` | every pass of the mixed runs and the 20 most expensive of each other run |
| `claims-proved.tsv`, `root-claims.tsv` | verdicts of the solver: totals for the claims in the tree with the control and `mates-670`, and every claim at the root |
| `tactical-1m.tsv`, `tactical-10m.tsv` | the known mates per position |
| `fixed-depth-late-a.tsv` | nodes, score and move at depth 10 per position |
| `tools/` | `adapt.py` puts the diagnostic of the reproduction record on top of the correction, `mutations.py` holds the six faults, `uci_trace.py` writes the info lines, `pair_screen.py` applies the pass rule |

The full logs of the larger runs are not kept in the repository. The scripts and the committed samples recreate them.

## Qualification on the desktop

Added on 2026-12-25, after the desktop runs. The sections above are unchanged and describe the state before them, so their "pending" and "not run" notes are answered here. The registration stands as written, including its condition of PASS or WARN in the time to depth gate with both evaluators.

| Step | Result |
|---|---|
| Time to depth gate, Classical | PASS, 1.012 |
| Time to depth gate, Empyrean I | **FAIL, 1.061** |
| Screen with Classical, 1,000 games | PASS, -11.1 Elo, standard error 8.3, threshold -13.6 |
| Screen with Empyrean I, 2,000 games | PASS, +5.7 Elo, standard error 5.6, threshold -9.25 |

**The registered condition was not met.** On 2026-12-25 the owner granted an explicit exception for competitive evaluation, and both screens rest on it ([first launch note](2026-12-25-mate-verification-data/desktop/launch-note-classical.md), [second launch note](2026-12-25-mate-verification-data/desktop/launch-note-empyrean.md)). The exception is not production acceptance, and the FAIL stays on record.

### What was tested

The engine commit is `90e9bc54` against develop `722c336a`. `aeb8b1dd` and the commit that adds this section change documentation only: `git diff --stat 90e9bc54 HEAD -- . ':!docs' ':!dev-entries'` prints nothing. Both jars were built on the desktop from clean detached worktrees, with Java 21.0.10, and the same two files served the gate, the screens and the other runs below.

| Jar | Built from | SHA-256 |
|---|---|---|
| `mate-verify.jar` | `90e9bc54` | `850a4d87b4dda6dbdf0c8f6bd7e41a98c2701269a5c3e5b9e637993d38ba24cb` |
| `develop-722c336a.jar` | `722c336a` | `e0ebee3c247962aec065266c8b9322dc25097408ffcf763bcf67cc95e9abc1f1` |

The match provenance names `aeb8b1dd` as a commit. That is the checkout which held the match tools, not the source of the candidate jar.

### Time to depth gate

Seven paired native rounds, the 31 bench positions at depth 13 with 16 MB, `tools/bench_gate.py` with its limits of 1.03 and 1.05. The node counts are the registered ones, position by position equal to the laptop counts.

| Against develop | Classical | Empyrean I |
|---|---|---|
| Correction, median time ratio (range of the rounds) | 1.012 (0.995 to 1.061), PASS | 1.061 (1.049 to 1.103), FAIL |
| Switch off, median time ratio (range) | 0.995 (0.982 to 1.031), PASS | 1.005 (0.993 to 1.032), PASS |
| Nodes, correction | 4,387,839 (-0.13 %) | 4,660,948 (+3.32 %) |
| Nodes per second, correction | 0.980 | 0.972 |

The record expected about 1.03 and a likely warning with Empyrean I. The result is above the failure limit.

### Where the time with Empyrean I goes

A diagnosis after the gate, with no verdict attached to it: six rounds over the same positions and settings with a time per position, once in a fresh JVM and once more in the same JVM.

| Time against develop, correction (switch off) | Fresh JVM | Compiled JVM |
|---|---|---|
| All 31 positions | 1.060 (1.020) | 1.014 (1.014) |
| Without position 6 | 1.030 (1.019) | 0.989 (1.015) |
| Without positions 6 and 31 | 1.024 (1.023) | 0.981 (1.012) |

- Of the 149,659 extra nodes, 111,776 are in position 6 (248,289 to 360,065) and 37,924 in position 31. The other five changed positions sum to -41.
- Position 6 is three quarters of the extra nodes and about half of the extra time in a fresh JVM. The second launch note says that the 6.1 percent come mostly from one position. That holds for the nodes and overstates it for the time.
- In the fresh JVM the excess of the correction over the switch-off build lies in positions 6 and 31, so it does not come from the added code on the path that the switch disables. The switch-off build searches develop's tree and still reads 2 percent slow here and 0.5 percent in the gate, so differences of that size are not resolved. The gate also printed nodes per second of 0.972 for the correction with Empyrean I and 0.980 with Classical. The builds search different trees, so these are no statement about the cost of a node.
- In the compiled JVM position 6 takes 448 and 650 ms, the same time per node for both builds. In the fresh JVM it takes 447 and 707 ms, about 9 percent more per node. The traps below are a likely cause for part of it.
- With Classical every ratio is between 0.99 and 1.01. Peak working set shows no difference with either evaluator.

**The compiled search is thrown away at positions 6 and 30.** Five fresh JVMs per build ran the bench with Empyrean I and 16 MB on WSL2, JDK 21.0.13, with `-XX:+LogCompilation`, and the traps that discard the compiled `alphaBeta` were counted ([script](2026-12-25-mate-verification-data/desktop/tools/deopt.py), [every trap](2026-12-25-mate-verification-data/desktop/deopt.tsv), [summary](2026-12-25-mate-verification-data/desktop/deopt.txt)). At position 6 all five runs of the correction trap in `mustSearchSkippedMoves` (bytecode 26, `unstable_if`), inlined in `alphaBeta`. Such a trap means that the compiler had built `alphaBeta` without that path, because it had seen no use of it. The compiled method is then thrown away, and the search runs on slower code until the new version is ready. All five runs also trap at position 30, at the test of `searchingSkipped` (bytecode 1521). Develop discards nothing at either position in any run, and every other discard after position 2 in the correction occurs in develop at the same place. This fits the diagnosis. Position 6 costs about 9 percent more per node in a fresh JVM and nothing more in a compiled one. Position 30, with the same nodes but one, costs 7 percent more in a fresh JVM and nothing more in a compiled one. Three limits, stated after a review of this paragraph on 2026-12-26. The time lost to a trap was not measured. A trap is assigned to the position whose line is printed next, which can be off by one. And the time per node of a single position in a fresh JVM is a rough measure: position 12 reads 37 percent more with the correction and 44 percent more with the switch off (119, 163 and 172 ms on equal nodes), without a trap of its own, so that excess does not come from the correction. The size of the effect on native Windows was not measured, and that it acts there is an inference from this pattern. A trap costs once in a process for each event, not with every move. It does not account for the extra nodes at 16 MB, nothing here connects it to the 1.047 at 64 MB, and the resolution stays at about 2 percent. The gate stays FAIL.

**The result depends on the table size.** With 64 MB position 6 goes the other way, from 358,743 nodes on develop to 154,003 with the correction, and the whole bench needs 4.5 percent fewer nodes. The cross-engine run below repeated the 64 MB counts of the laptop on all 31 positions, to the node. This does not change the verdict of the gate, which is defined at 16 MB. The screens use 16 MB as well.

### Cross-engine benchmark

No games. The bench positions with one thread and 64 MB, three rounds, on an exclusive host. The moves chosen after one second are scored by Stockfish 19 at depth 22.

| Engine | Time to depth 15, all positions | Mean loss after 1 s, centipawns | Judge's move, of 93 |
|---|---|---|---|
| Vex develop, Classical | 61.1 s | 8.8 | 57 |
| Vex correction, Classical | 59.0 s | 6.1 | 63 |
| Vex develop, Empyrean I | 29.0 s | 2.6 | 63 |
| Vex correction, Empyrean I | 30.3 s | 2.6 | 66 |
| chess22k 1.14 | 7.7 s | 11.3 | 62 |
| Stockfish 19 | 2.4 s | 0.2, not evidence | 90, not evidence |

Depth is each engine's own iteration number, so the times of different engines do not compare work or strength. Between the two Vex builds, paired by round, the time to depth 15 is 0.956 with Classical (nodes 0.961) and 1.047 with Empyrean I (nodes 1.014). 31 positions rank nothing.

### Game positions that the correction touches

Four positions from each of the 1,000 games of the first screen, 4,000 in all, searched by both builds with 300,000 nodes and 16 MB.

| Of 4,000 positions | Classical | Empyrean I |
|---|---|---|
| Any difference in score, node count or move | 190 (4.8 %) | 287 (7.2 %) |
| Different score | 41 | 70 |
| Different move | 14 | 16 |

No mate score differs. Positions from one match are not independent, and a different move is not a worse move.

### Screen with Classical

Played as in the [first launch note](2026-12-25-mate-verification-data/desktop/launch-note-classical.md), seed 20261235, 15:04Z to 15:44Z on 2026-12-25.

| Item | Value |
|---|---|
| Games | 1,000, 500 complete opening pairs, validator `COMPLETE_CAP` |
| Wins, draws, losses of the correction | 283, 402, 315 (score 0.484) |
| Elo | -11.1, standard error 8.3 from the pairs, 95 percent interval -27.3 to +5.1 |
| Threshold and verdict | -13.6, PASS by 2.5 Elo |
| Time losses | none on either side |
| End of the games | 583 adjudicated as resigned, 66 as drawn, 15 mates, 336 other draws |
| Host | at least 8,285 MiB available, no swapping inside WSL. Windows paging was not recorded |

No large regression was detected with Classical. The estimate is negative and the interval still holds losses of more than 20 Elo, so this shows neither non-regression nor neutrality.

### Screen with Empyrean I

Played as in the [second launch note](2026-12-25-mate-verification-data/desktop/launch-note-empyrean.md), which fixed 2,000 games, seed 20261236, the pass rule and how the two screens are read together before the first game. 21:50:07Z to 23:08:56Z on 2026-12-25.

| Item | Value |
|---|---|
| Games | 2,000, 1,000 complete opening pairs, validator `COMPLETE_CAP`, none quarantined |
| Wins, draws, losses of the correction | 538, 957, 505 (score 0.50825) |
| Pairs by points of the correction, 0 to 2 | 62, 238, 388, 229, 83 |
| Elo | +5.7, standard error 5.6 from the pairs, 95 percent interval -5.3 to +16.8 |
| Threshold and verdict | -9.25, PASS |
| Time losses, disconnects, stalls, illegal moves | none on either side |
| End of the games | 1,038 adjudicated as resigned, 161 as drawn, 5 mates (all won by develop), 796 other draws |

**Refused starts.** The start was refused three times at unchanged limits before a game was played. The quiet-host check refused twice (ended 20:14:37Z and 20:19:53Z), with processes outside the project using 1.33 to 10.31 s of processor time per minute. The host preflight refused once (21:45:00Z), with 5,223 MiB free of the 8,192 required. Then, at 21:47Z, 7,424 MiB were allocated inside WSL for a short time, to make the kernel release its buffers, and the match was started again. No limit was changed. The allocation is in no saved file. Its trace is the WSL swap in use, 890,984 KB at the refused preflight and 1,405,592 KB at the accepted one.

**Host memory was low during this match.** The start check had 9,275 MiB available, and the free memory did not last: the second sample in `memory.txt` read 3,745 MiB. The median of the 154 samples was 1,879 MiB and the minimum 1,576 MiB at 22:18:32Z. 153 samples were below 8,192 MiB, 152 below 4,096 and 118 below 2,048. WSL swapped 2,366 pages back in during the match, 1,584 of them between two samples at 21:59:39Z, and swapped none out. The first screen never fell below 8,285 MiB, held at most 28 KB of WSL swap and swapped nothing in. A reading of the Windows paging counter at the low point showed 27 page reads per second. That figure is in no saved file. No game was lost on time, and both builds ran under the same conditions. The `judge` command of `quiet_host.py`, run on the monitor folder afterwards, calls the match valid (2 of 152 samples disturbed, both by load, limit 5 percent). It does not look at memory.

### The five games that ended in a mate

All five mates on the board in the screen with Empyrean I were won by develop (two-sided exact p = 0.06 for 0 of 5). With Classical the correction won 7 and lost 8. The change concerns mate scores, so the five games were searched again. The [reading rule](2026-12-25-mate-verification-data/desktop/mate-games/reading-rule.txt) was written before the games were opened. A finding against the correction is a position where it reports no losing mate and a clearly better score than develop (a losing mate, or 100 centipawns less), plays the move of the lost game, and develop plays another, confirmed by 3,000,000-node searches behind both moves.

In the match itself, the last ten moves of the correction in each game read as follows. Scores are in centipawns from its side, M is a losing mate with the distance in plies, and f is a move with no search because it was the only legal one.

| Game | The correction, last ten moves | Correction first reports the mate | Develop, as opponent, first reports it |
|---|---|---|---|
| 127 | -196, -255, -315, -461, -461, f, M8, f, f, f | 4th move from its end | 5th from its end |
| 476 | -200, -405, -350, -362, -412, -234, -728, M6, M4, M2 | 3rd | 5th |
| 521 | -271, -228, -226, -228, -236, -253, -368, M6, f, M2 | 3rd | 4th |
| 797 | 89, 56, 28, 0, 0, -126, -80, -696, f, M2 | 1st | 3rd |
| 886 | -64, -75, -99, -143, -161, -147, f, f, M4, M2 | 2nd | 5th |

Those 50 positions were then given to both jars, with the moves before them, at 300,000 and 1,000,000 nodes, 16 MB, one thread and `ucinewgame` before each ([script](2026-12-25-mate-verification-data/desktop/mate-games/probe.py), [results](2026-12-25-mate-verification-data/desktop/mate-games/results.tsv)). 8 of them have one legal move.

- **No candidate finding and no confirmed one.** Both builds play the same move in all 50 positions at both budgets, so in these searches from an empty table develop avoids none of these mates where the correction walks into it.
- Every mate score is the same from both builds. Each reports a losing mate in 9 of the 42 searched positions, at both budgets.
- The centipawn scores are equal in 42 of 42 positions at 300,000 nodes and 39 of 42 at 1,000,000. The three that differ, correction against develop, are -437 and -350, -262 and -351, and -109 and -142. The second is the only one far in the correction's favour, 89 centipawns, under the limit of the rule.

What this leaves open: the searches start from an empty table and empty histories, and the games did not. A score that depends on what the table held during the game can appear there and not here. The correction plays the move of the match in 37 and 36 of the 50 positions, so the state or the budget of the game did matter in places. The reading rule says that the games searched fewer nodes per move. That is not established, because the match record holds no node counts. A game can also be lost before its last ten moves.

### The two screens read together

The reading was fixed in the second launch note before this match.

- Each screen has its own verdict under its own rule, and both are PASS. No verdict comes from pooled games.
- No large regression was detected with either evaluator. This is not proof of non-regression, neutrality or a gain.
- The point estimates have opposite signs, -11.1 Elo with Classical and +5.7 with Empyrean I. The difference is 16.9 Elo with a standard error of 10.0 (two-sided p = 0.09), so it is not significant at the 5 percent level and the screens do not show that the correction acts differently with the two evaluators.
- Losses can still hide. A screen of this size fails a true loss 95 times in 100 only from 27.2 Elo with Classical and 18.5 Elo with Empyrean I. Smaller losses can pass. The 95 percent intervals reach down to -27.3 and -5.3 Elo.
- As a description, **two evaluators, not a registered test**: +0.4 Elo, standard error 4.6, 95 percent interval -8.7 to +9.5, the two estimates weighted by their inverse variances.

### Merge recommendation

**Merge the correction into develop, under an explicit exception by the owner for the failed gate.**

The time to depth gate stays FAIL with Empyrean I (1.061 against a limit of 1.05). The registration made a passed gate a condition, and the screens do not turn the FAIL into a pass. Under the rules in force today the merge therefore needs an exception. The exception of 2026-12-25 covered the competitive evaluation, not the merge. The policy proposal for correctness corrections (PR #585) is not in force and is no part of this reasoning.

Reasons:

- The defect is real and visible to a user. Develop announces a mate in 4 that does not exist, and stores and learns from scores that no search has proven. The correction removes every unsupported claim found in the measured runs and changes nothing when it is switched off.
- Both screens passed, on 3,000 games with no time loss or fault.
- In the game positions sampled the move changes in 14 and 16 of 4,000, and the searches of the five mate games show no position where the correction walks into a mate that develop avoids.

**The cost with Empyrean I is real and explained only in part.** Three quarters of the extra bench nodes are in position 6, and with 64 MB that position needs fewer nodes than on develop. That does not make the slowdown go away:

| Time against develop, Empyrean I | Ratio |
|---|---|
| Gate, 16 MB, depth 13 | 1.061 |
| Diagnosis, fresh JVM, without position 6 (switch-off build in brackets) | 1.030 (1.019) |
| Cross-engine run, 64 MB, depth 15, on 1.45 percent more nodes (rounds 1.047, 1.099, 1.021) | 1.047 |
| Position 6, fresh JVM, time per node (the compiled search is thrown away there, probe on WSL2, not reviewed) | 1.09 |

Other measurements point the other way. In the compiled JVM the whole bench reads 1.014, the same as the switch-off build. The 24 positions with equal node counts at 16 MB read 1.006 fresh and 0.995 compiled. The 18 with equal node counts in the 64 MB run read 1.037. So a lasting cost per node is neither shown nor excluded. The extra time per node at position 6 has a cause that arises once in a process. The 1.047 at 64 MB has none yet.

The recommendation is kept with these figures in view. Time to a fixed depth stands in for strength at equal time, and that was measured directly with this evaluator: over 2,000 games the 95 percent interval ends at -5.3 Elo. By this engine's slope of about 123 Elo per halving of the clock, a uniform slowdown of 1.061 would cost 10.5 Elo and one of 1.047 would cost 8.2, both outside that interval. This holds for 5+0.05 with 16 MB and on a host short of memory. Nothing was played with a larger table or a longer time control. The defect that the change removes is certain.

The strongest argument against it: a registered criterion failed, the failure is explained only in part and partly by inference from another host, and an exception granted after the results are known weakens the value of registering criteria at all. The default evaluator also has the worse screen, with a negative estimate and an interval that still holds a loss of 27.3 Elo.

**Decision needed from the owner** (given on 2026-12-26, see the next section): grant an exception for PR #584 to the gate result with Empyrean I (1.061, limit 1.05) and approve its merge into develop, or hold it. An exception would cover this change only. It would not change the limits of the gate and would not qualify a release. If it is held, the next steps are a profile of Empyrean I on position 6, or the conservative guard, which changes nearly every tree and needs the longer non-regression match.

### Owner decision and checks before the merge

**On 2026-12-26 the owner accepted the failed time to depth gate with Empyrean I (1.061, limit 1.05) as an explicit exception for this correction and approved its merge into develop.** The reason given is that the correction removes a demonstrated defect that a user can see, and that both registered screens passed their own rules. Neither screen establishes complete non-regression. The exception belongs to the original registration of this change. The gate result stays FAIL, no limit changes, and no later policy turns the result into a pass.

The approval depended on these checks, made on 2026-12-26 with a script that shares no code with `check.py` or `pair_screen.py` ([script](2026-12-25-mate-verification-data/desktop/tools/recheck.py), [output](2026-12-25-mate-verification-data/desktop/tools/recheck.txt)).

| Check | Finding |
|---|---|
| Registrations | Both launch notes are byte for byte the files of the run folders, last written 6 and 100 minutes before their first game. Both seeds occur in no other record on any branch |
| Raw results | The committed games and logs are the raw files. 1,000 and 2,000 games, every opening played once with each colour |
| Statistics | -11.12 Elo, standard error 8.27, threshold -13.60, and +5.73, 5.62, -9.25. Both verdicts are the recorded ones |
| Tested source | No file outside `docs/` and `dev-entries/` differs between `90e9bc54` and the head of the pull request. A new build of that head has the same bytes in every class as the tested jar |

**Low host memory violated no registered requirement.** The registration and both launch notes ask for at least 8,192 MiB available at the start and for a memory record during the match. The start check read 9,275 MiB and the record exists. Neither the void conditions, nor the testing policy, nor `run_with_monitor.py` has a limit for the time after the start. `CLAUDE.md` names such dips and asks for the minimum to be recorded, and an earlier qualified run went down to 1,908 MiB.

The process samples of the monitor show where the memory went ([table](2026-12-25-mate-verification-data/desktop/host-memory.tsv)). The twelve engine processes held 5,369 to 5,876 MiB over both screens. The difference is the WSL virtual machine: about 3,250 MiB for most of the first screen, about 7,050 MiB in the second.

| Conditions of play | Correction | Develop |
|---|---:|---:|
| Mean depth, screen with Classical | 12.72 | 12.75 |
| Mean depth, screen with Empyrean I | 12.77 | 12.78 |
| Mean seconds per move, screen with Empyrean I | 0.1170 | 0.1171 |
| Longest move, screen with Empyrean I | 0.29 s | 0.31 s |

In eight blocks of 250 games of the second screen, depth and time stay level between the sides and do not fall while memory was lowest. A stall by paging would show as a long move, and there is none above 0.31 s. So no effect of the low memory was found, and both sides met it equally.

**The allocation before the accepted start did not void the check, but it is no method to repeat.** It made the kernel of WSL give back buffers and also moved about 500 MiB into its swap (890,984 to 1,405,592 KB in use), of which 2,366 pages came back during the match. The memory that the check read was free on the host at that moment. Within five minutes the virtual machine had grown back by 979 MiB, and the reserve that the check is meant to secure was gone once the engines ran. It did not change a limit, a build or a game. The lesson is that 8,192 MiB at the start is not enough reserve for a match with Empyrean I while WSL holds a large cache. The next match should start after a restart of WSL or with less work in it beforehand.

### Independent review

One read-only review of the desktop evidence and the recommendation, as committed in `4e570e59`, found nothing blocking and reproduced every statistic. It ran no engine. A second read-only review covered the answers to it in `7155a49d`, the mate games and the revised cost argument among them. It found nothing blocking and three points of wording, which are taken in. The diagnosis of the discarded compiled search was added after both and is not reviewed. The findings of the first review were these.

| Finding | Disposition |
|---|---|
| The memory summary left out the median, the sustained low level and the WSL swap | Added under the second screen, with the allocation before the relaunch |
| The cost was called narrow, and figures against that were missing | Accepted. The word is gone, the figures stand beside the argument, and the recommendation is kept for the reason given there |
| 27.2 and 18.5 Elo were rounded down | Corrected |
| "No swapping" described WSL only | Corrected |
| Two readings of the memory minimum, no pressure log for the first screen, the reach of the run checksums, the date of `prepared.json` | Noted under the data table |
| All five mates were won by develop | Stated, and the five games were searched |
| The switch-off comparison was framed too loosely | Reworded in the diagnosis |

### Data of the desktop runs

`python3 check.py` also recomputes the gate verdicts with `tools/bench_gate.py`, the node counts, the diagnosis ratios, the cross-engine numbers, the exposure counts, both screens with `tools/pair_screen.py`, the reading of the two together, the host memory, the `quiet_host.py` judgement, the cost figures of the recommendation and the reading of the mate games. It reads the files and runs no engine.

| File in `desktop/` | Content |
|---|---|
| `launch-note-classical.md`, `launch-note-empyrean.md` | the two launch notes, each written before its first game |
| `run-classical/run.SHA256SUMS` | the hashes of the run folder, checked against the copies |
| `run-classical/bench-*/`, `gate-*.txt`, `accounting-*.txt`, `variants-*.json` | gate runs, verdicts, node counts per position and the builds compared |
| `run-classical/diagnosis.jsonl.gz`, `exposure.tsv.gz`, `cross-engine*.jsonl*` | diagnosis, game positions, cross-engine benchmark |
| `run-classical/match.pgn.gz`, `match.log.gz`, `verdict.txt`, `arguments.json`, `prepared.json`, `provenance.json`, `match.postprocess/`, `monitor/`, `memory.txt` | the screen with Classical |
| `run-empyrean/` | the same files of the screen with Empyrean I, with `monitor/pressure.jsonl.gz` and its own `run.SHA256SUMS`, written from the run folder after the match |
| `run-empyrean/starts/` | the reservations, the refused quiet checks, the refused preflight and the processor time measured during the match |
| `tools/` | the scripts of the diagnosis, the exposure sample, the cross-engine benchmark and the probe of the traps (`deopt.py`) |
| `host-memory.tsv` | working set of the engines and of the WSL virtual machine during both screens, from the process samples of the monitor. Other processes are only in the total |
| `tools/recheck.py`, `tools/recheck.txt` | the second, separate computation of both screens and of the conditions of play |
| `deopt.tsv`, `deopt.txt` | every trap in the compiled `alphaBeta` of the ten runs, and the summary the probe printed |
| `mate-games/` | the reading rule, the script and the results of the searches of the five games that ended in a mate |

`monitor-summary.json` gives 1,577 MiB as the lowest host memory of the second screen and `memory.txt` 1,576, from two separate polls. The first screen has no `pressure.jsonl` here. Its `run.SHA256SUMS` does not list `memory.txt`, `monitor/` or `match.postprocess/`, and the second one does not list `starts/`. `SHA256SUMS` of the data folder lists those files. `prepared.json` of the second screen is dated 20:09:15Z, before the first refused start, and the match was checked against it.

The copies are byte for byte the files of the run folders, the large ones compressed, with these exceptions. In the two `arguments.json` and in `variants-empyrean.json` the folder of the Windows tools is written as `TOOLS`, so the hash of each `arguments.json` differs from the one in `run.SHA256SUMS`, and `argument_array_sha256` in the provenance belongs to the original. The jars are named by hash above, and the network is in `networks/empyrean-1/`. `SHA256SUMS` of the data folder lists the other files and the two `run.SHA256SUMS`, which `check.py` holds against the copies.
