# Performance regression gate

Phase 22, validation infrastructure. Written 2026-12-04. It replaces the absolute NPS floor of CLAUDE.md section 4 (301,116 NPS) with a paired native time to depth comparison, and keeps NPS as a diagnostic.

## Why the floor stops being a gate

The floor measures nodes per second against a baseline from before reverse futility pruning, persistent history and late move pruning. Pruning removes the cheap nodes, so nodes per second falls while time to depth improves, and a number that moves for that reason cannot say whether a change made the engine slower. It was also never comparable across a change of search shape. What is known:

- Reverse futility pruning off (`-Dvex.rfp=off`) on the RFP branch reproduced the 22,431,869 nodes of pre-RFP develop (f74a264) exactly, at 356,191 NPS native against 358,159 for f74a264. That configuration was comparable.
- Persistent quiet history changed the search for good. Integrated develop (7b6cb75) with `-Dvex.rfp=off` visits 21,691,387 nodes at depth 13 (measured 2026-12-04 on WSL2, where a node count is valid and the NPS printed with it is not), 3.3 percent fewer than f74a264. Its update rule is always on. Persistence does nothing in `--bench` or in `NpsBenchmarkTest` since every `Searcher` builds its own table, but the update rule changes move ordering.
- Reconstructing the old search shape with more production switches is not done: a switch that exists only to make an old number comparable is code in the engine for a measurement.
- Whether develop with RFP off reaches 301,116 on native Windows was never measured, and with the shape different it would not be a like for like answer anyway.

So the floor is retired as a gate rather than lowered, rescaled or re-derived. The 301,116 and 316,964 figures stay in the history as what they were.

## The gate

The production jar, `--bench`, 31 positions, depth 13, against a reference build from integrated develop, in alternating order on native Windows. The enforced metric is the median over the rounds of candidate time divided by reference time. Above 1.03 is a warning and above 1.05 is a failure. These are initial defaults, set from the variability below and open to adjustment once more runs exist.

```
pwsh tools/native-bench-pairs.ps1 -Variants variants.json -OutDir out -Pairs 7 -MinFreeMiB 4096
python tools/bench_gate.py out/runs.json --reference develop-<sha> --candidate <name>
```

`variants.json` lists the reference jar and the candidate jar (`{"name", "jar", "jvmArgs", "appArgs"}` per entry, jar paths relative to the file, and `appArgs` `--eval-type NNUE` measures Empyrean I, with `--eval-file <network>` for a jar without it).

**The evaluator is always named.** Empyrean I became the default evaluator on 2027-01-02, and the recorded series stays Classical's: `native-bench-pairs.ps1` passes `--eval-type Classical` unless a variant names NNUE, and writes the evaluator that the engine reports into `runs.json` and `summary.json`. `bench_gate.py` says INVALID when the reference and the candidate measured different evaluators. On the command line `--bench` without `--eval-type` is Classical in every version, so older commands keep their meaning. Node counts and times of the two evaluators are separate series.

**A release measures both evaluators** (decided by the owner on 2027-01-02). Most users run Empyrean I, so the performance part of a release qualification covers it, and Classical stays in. Each evaluator is compared with itself in the last release and never with the other one. Empyrean I is measured with the vector module, which is the default of the gate, and in a plain `java -jar`, which is how most users start it. The series of Empyrean I begins with v0.10.0: 4,010,286 nodes over the 31 positions at depth 13, against 4,119,334 with Classical. A variant with `"plain": true` starts without the module. `runs.json` holds the network that was loaded, and a later network gets a baseline of its own. `bench_gate.py` does not compare networks, so that two of them can be timed on purpose, for example to measure what width costs on an equal tree. The thresholds are unchanged, and so is the rule for which changes need the gate.

`native-bench-pairs.ps1` keeps its own host gate (mean CPU 15 percent or less and enough free memory, the Phase 22 runs used 4,096 MiB), and a run that fails it is deferred, not retried in a loop. `bench_gate.py` needs at least 5 rounds and a node count that does not change inside one variant, and says INVALID otherwise. It also says INVALID for a duplicate (variant, round) record, a time, node count or NPS that is not a positive finite number, and a reference and candidate with the same name.

Where it applies: any change to the search, the evaluator or the table that is meant to leave behavior alone (a behavior-preserving performance change under the testing policy needs it as its speed evidence), and a change to the evaluator, the table or time handling that alters the tree, before its strength test. One case is advisory since 2026-12-23: a search candidate that changes the tree on purpose (`search-development.md`). There the result is measured and reported, avoidable cost is removed, and the equal-time match decides. A correctness correction, in whatever part of the engine, is a second such case since 2026-12-26, under the conditions of "What binds a change" in `strength-testing-policy.md`. A release is a third: the time against the last release is reported, and equal-time strength and the resource limits decide. The gate binds everything else. A change that prunes passes by construction when it reaches the depth sooner. The gate says the engine is not slower to think, nothing about whether the pruning is right. Strength is the testing policy's question.

## Workload tiers

Depth 13 stays the routine gate and the reference signature (`sig-v070.tsv`, 4,466,430 nodes) is unchanged. `native-bench-pairs.ps1 -Depth N` (default 13) runs the same 31 positions, the same fixed 16 MB table and the same paired order at another depth. The depth goes into `preflight.json` and `summary.json`. Tiers, from the qualification of 2026-12-07 (records in `docs/engineering/investigations/2026-12-07-deep-bench-qualification-data/`):

| tier | depth | when | nodes, develop | native time per run, develop |
|---|---|---|---|---|
| routine | 13 | every change that needs the gate | 4,466,430 | about 15 s |
| extended | 16 | a significant search or runtime change, 5 rounds | 36,863,295 | 112 to 118 s |
| milestone | 20 | a single profiling run at a release milestone, not paired at present | 1,258,005,254 | 65.6 min |

The extended tier uses the same thresholds. A depth 16 run of the develop jar against itself under two names, 5 rounds, gave a median time ratio of 0.999 (0.997 to 1.021), so the spread is no wider than at depth 13. A paired session of two builds takes about 20 minutes. Nodes grow about 2.0 times per ply from 13 to 16 (per position 3.3 to 31 times over the three plies), and no position holds more than 11.6 percent of the depth 16 nodes.

Two limits apply to the deeper tiers:

- At depth 16 the fixed 16 MB table is under pressure. With 64 MB the same jar searches 23 percent fewer nodes and 10 of 31 best moves change, and one position (index 25) grows 8.65 times. The workload is still deterministic, so paired timing is valid. A result that hinges on one table-sensitive position is the instability described under #217 and is reported, not averaged away.
- Paired full-corpus testing at depth 20 is currently impractical: a 5 round session of two builds would take about 11 hours at present speed. This is a statement about current cost, and a faster engine or a smaller corpus could change it. Growth from 16 to 20 is about 2.4 times per ply, and one position (index 11) holds 27.5 percent of all nodes after growing 256 times. That is the kind of domination that got earlier positions replaced (commit 44aea1a, #217). A milestone profile at depth 20 is therefore mostly a profile of a few positions, and its per-position node counts are read with it.

Per-position signatures at depth 16 exist for develop, Direct Legal Move Filtering (#425) and Direct Static Exchange Evaluation (#431): all three are identical (WSL, hash 16).

## Variability behind the thresholds

From the 7 round native run of 2026-12-03 (develop 7b6cb75, the stability jar and the LMP jar with `-Dvex.lmp=off`, all 5,001,063 nodes):

| comparison, identical search | per-round time ratio sd | worst round |
|---|---|---|
| LMP jar with `-Dvex.lmp=off` against develop | 1.9 percent | 2.4 percent |
| stability jar against develop | 1.5 percent | 2.7 percent |

A single run of one build has a coefficient of variation of 0.8 to 1.4 percent. The 3 percent warning and 5 percent failure thresholds are empirical initial defaults chosen to sit above that observed spread. They are not a statistically established detection power: no sensitivity or false failure rate is claimed, and they are to be revisited as more paired runs accumulate. The spread widens on a busy host, which is what the preflight keeps out.

## NPS is diagnostic

`bench_gate.py` prints `nps_ratio` and `same_nodes` and never enforces them. A statement about throughput, meaning the cost of a node, is only made when both builds searched the same node count (`same_nodes` true); with different trees nodes per second mixes the cost of a node with which nodes were skipped. Relative NPS comparisons of two builds in one session on one host stay allowed on qualified WSL2 as before, and are not a gate. Vex's node count is in a different unit from Stockfish's and chess22k's, so NPS is never compared between engines ([node counting](node-counting.md)).

`NpsBenchmarkTest` in CI (6 positions, depth 10, runner-calibrated baseline 160,000, 5 percent, RFP off) is a separate coarse guard on the Linux runner and is not changed here.

## First use

The first fresh paired run was PR #368 (the transposition table probe without an Entry allocation), 2026-12-04, native Windows, develop 7b6cb75 against the change, 7 rounds, host CPU 11.8 percent and 10,153 MiB free at the preflight. Both builds searched 5,001,063 nodes. Median time 27,132 ms against 26,870 ms, median ratio 1.008 (rounds 0.964 to 1.043), `nps_ratio` 1.010, `same_nodes` true: PASS. The round to round spread was a little wider than on 2026-12-03 (about 2 percent), which is inside what the thresholds allow for. It says that change stayed under the warning threshold and does not show that it sped anything up.

## Host memory preflight: reviewed 2026-12-05, recalibration deferred

The free memory floor of the preflight is 8,192 MiB for matches (`run_with_monitor.py`) and the default of `native-bench-pairs.ps1`; the Phase 22 paired benchmarks passed `-MinFreeMiB 4096`. No document derives 8,192 from a measured requirement. I reviewed the host samples taken every 30 seconds during 14 earlier concurrency 6 matches. The counter is Windows Available MBytes, which includes standby cache, so it is not free RAM. From the preflight reading to the in-match minimum it fell by about 3 to 5 GB in the typical runs (for example 8,902 to 5,026 and 8,859 to 5,664 MiB), and seven of the 12 completed runs I read stayed below 8,192 for the whole match, down to 3.5 to 5.7 GB, with larger dips in two runs. The WSL VM kept at least 9.2 GB available and showed no swap activity (at most 196 KB of swap in use, four swapped-out pages in one run). The VM counters do not describe the native Windows side, though, where the matches run, and native paging, per-process memory and cache reclamation were never recorded. The telemetry also holds no game or timing outcomes to compare against memory level.

So 8,192 MiB looks conservative, roughly twice the observed drop, but the evidence does not establish a safe lower value. Decision: the gate stays at 8,192 MiB with concurrency 6 and the other preflight conditions unchanged, and recalibrating it waits until after v0.7.0. A recalibration would first need native Windows paging and process-level memory (working set and commit for the engine JVMs and the match runner) recorded during a match, separately from startup, so that is the data to collect then.
