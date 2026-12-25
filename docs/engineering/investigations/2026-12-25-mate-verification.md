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
