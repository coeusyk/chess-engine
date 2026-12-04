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

`variants.json` lists the reference jar and the candidate jar (`{"name", "jar", "jvmArgs"}` per entry, jar paths relative to the file). `native-bench-pairs.ps1` keeps its own host gate (mean CPU 15 percent or less and enough free memory, the Phase 22 runs used 4,096 MiB), and a run that fails it is deferred, not retried in a loop. `bench_gate.py` needs at least 5 rounds and a node count that does not change inside one variant, and says INVALID otherwise. It also says INVALID for a duplicate (variant, round) record, a time, node count or NPS that is not a positive finite number, and a reference and candidate with the same name.

Where it applies: any change to the search, the evaluator or the table that is meant to leave behavior alone (a behavior-preserving performance change under the testing policy needs it as its speed evidence), and any change to the search tree before its strength test. A change that prunes passes by construction when it reaches the depth sooner. The gate says the engine is not slower to think, nothing about whether the pruning is right. Strength is the testing policy's question.

## Variability behind the thresholds

From the 7 round native run of 2026-12-03 (develop 7b6cb75, the stability jar and the LMP jar with `-Dvex.lmp=off`, all 5,001,063 nodes):

| comparison, identical search | per-round time ratio sd | worst round |
|---|---|---|
| LMP jar with `-Dvex.lmp=off` against develop | 1.9 percent | 2.4 percent |
| stability jar against develop | 1.5 percent | 2.7 percent |

A single run of one build has a coefficient of variation of 0.8 to 1.4 percent. The 3 percent warning and 5 percent failure thresholds are empirical initial defaults chosen to sit above that observed spread. They are not a statistically established detection power: no sensitivity or false failure rate is claimed, and they are to be revisited as more paired runs accumulate. The spread widens on a busy host, which is what the preflight keeps out.

## NPS is diagnostic

`bench_gate.py` prints `nps_ratio` and `same_nodes` and never enforces them. A statement about throughput, meaning the cost of a node, is only made when both builds searched the same node count (`same_nodes` true); with different trees nodes per second mixes the cost of a node with which nodes were skipped. Relative NPS comparisons of two builds in one session on one host stay allowed on qualified WSL2 as before, and are not a gate.

`NpsBenchmarkTest` in CI (6 positions, depth 10, runner-calibrated baseline 160,000, 5 percent, RFP off) is a separate coarse guard on the Linux runner and is not changed here.

## First use

The first fresh paired run was PR #368 (the transposition table probe without an Entry allocation), 2026-12-04, native Windows, develop 7b6cb75 against the change, 7 rounds, host CPU 11.8 percent and 10,153 MiB free at the preflight. Both builds searched 5,001,063 nodes. Median time 27,132 ms against 26,870 ms, median ratio 1.008 (rounds 0.964 to 1.043), `nps_ratio` 1.010, `same_nodes` true: PASS. The round to round spread was a little wider than on 2026-12-03 (about 2 percent), which is inside what the thresholds allow for. It says that change stayed under the warning threshold and does not show that it sped anything up.
