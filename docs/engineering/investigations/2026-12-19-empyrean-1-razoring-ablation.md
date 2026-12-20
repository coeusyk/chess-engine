# Empyrean I: razoring ablation on the qualification mates

Date: 2026-12-18 (UTC). Slice T of revision 2 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Issue #533 (tactical and mate reliability), under #405.

## Question

The qualification found that Empyrean I misses 22 more of the 1,050 known mates than Classical at 1,000,000 nodes (2.10 percent, sign test p = 0.0244), and that four mates in 3 stay missed at 10,000,000 nodes. The short-mates investigation (`2026-12-18-empyrean-1-short-mates-and-pruning.md`) traced the mating lines of three of those four to razoring: 45 of 49 pruned nodes on them had a network static score at least 300 below alpha, where Classical's stayed within 235. That was a hypothesis about cause. This ablation tests it the cheapest way the engine allows: the same searches with razoring switched off through the existing `-Dvex.off=razoring` switch, on the registered positions and on a disjoint set the investigation never looked at.

Nothing in the engine was changed. The switch already exists for ablations.

## Setup

- Jar: develop at bfc08c9b (SHA-256 `42a1291a...`), the jar of the registered baseline. Network: `empyrean-1.nnue` (SHA-256 `490f8216...`).
- Harness: `step1.py` of the qualification data, imported unchanged. `ablation.py` only supplies the position lists, the arm and the JVM option, and splits each arm over six processes. Every search is one thread, Hash 64, a fresh `ucinewgame` per position, `go nodes 1000000` with the 20-second guard, and StrictNnue for the network. The 10,000,000-node re-search uses the registered settings (`go nodes 10000000 movetime 120000`).
- Registered set: the 1,070 registered positions (WAC 20, `mate_2_3_50` 50, rows 0 to 999 of `mates.tsv`). Only the new arm, the network without razoring, was searched. Classical and the production network are the registered records.
- Disjoint set: rows 1,000 to 1,499 of the same `mates.tsv` (SHA-256 `4074329b...`, the registered file), 500 mates in 2 to 6. `pick9.py` takes one position per pawn structure, so none of them repeats a registered pawn structure. All three arms were searched: Classical, the network, the network without razoring.
- The rows, arms, statistics and decision rule were written to `PREREGISTRATION.txt` before the first search. An amendment fixing how two conditions are computed was added afterwards; see "Order of events" below.

## Checks before the results were read

- The driver reproduces the registered records. A rerun of 24 registered positions with the production network gave the same best move, score, depth, node count, static score and principal variation as the registered records in every field.
- The statistics code reproduces the registered result from the registered records: 730 against 708 mates, net gap 22 (2.10 percent), p = 0.0244, 68 re-searched, 9 still missed, the same four mates in 3.
- The switch was on in every process of the treatment and in no other. The engine prints its switch echo only in answer to `uci`, which the harness does not send. So the evidence is the JVM's own line, `Picked up JDK_JAVA_OPTIONS: -Dvex.off=razoring`. It appears in all six processes of each of the three no-razoring stages and in none of the other four stages. A direct check on mates-443 with `uci` sent shows the engine's echo `info string search switches off: razoring` and a different best move (`a7a8q` against `h8g7` without the switch).
- No search reached the 20-second guard. No record has an error, and no claimed mate has a wrong principal variation.
- No 10,000,000-node search can have been cut short by its 120-second guard: each of the three re-search stages finished all its positions in 9 seconds or less of wall time.

## Results

Known mates found at 1,000,000 nodes. Net gap is Classical's mates minus the network arm's, over the known mates of the set.

| Set | Arm | Found | Only Classical | Only this arm | Net gap | Sign test p |
|---|---|---:|---:|---:|---:|---:|
| Registered (1,050) | Classical | 730 | | | | |
| Registered (1,050) | Network | 708 | 68 | 46 | +22 (2.10%) | 0.0244 |
| Registered (1,050) | Network, razoring off | 773 | 31 | 74 | -43 (-4.10%) | 1.0 |
| Disjoint (500) | Classical | 343 | | | | |
| Disjoint (500) | Network | 334 | 34 | 25 | +9 (1.80%) | 0.149 |
| Disjoint (500) | Network, razoring off | 375 | 22 | 54 | -32 (-6.40%) | 0.9999 |

Production network against the network without razoring, on the same positions at 1,000,000 nodes:

| Set | Mates lost when razoring is off | Mates gained | Lost, by mate length | Gained, by mate length |
|---|---:|---:|---|---|
| Registered | 14 | 79 | 2:1, 3:1, 4:2, 5:8, 6:2 | 2:1, 3:19, 4:28, 5:22, 6:9 |
| Disjoint | 5 | 46 | 5:3, 6:2 | 3:8, 4:15, 5:13, 6:10 |

The gain sits mostly in mates in 3 to 5. Found counts by length on the disjoint set: Classical 138/95/63/36/11 for mates in 2 to 6, the network 140/94/68/23/9, the network without razoring 140/102/83/33/17.

Mates in 3 or less that only Classical found, searched again at 10,000,000 nodes:

| Position | Mate | Classical, 1M | Network, 1M / 10M | Network without razoring, 1M / 10M |
|---|---:|---|---|---|
| mates-438-row551320 | 3 | mate 3 | +23.37 / +23.37 | +24.19 / +24.19 |
| mates-443-row56660 | 3 | mate 3 | +37.38 / +37.38 | mate 3 / not needed |
| mates-60-row1144629 | 3 | mate 3 | +0.57 / +0.58 | +0.67 / mate 3 |
| mates-704-row374842 | 3 | mate 3 | +31.14 / +31.84 | +30.94 / mate 3 |
| src-3 (ChestUCI L7) | 2 | mate 2 | +5.79 / mate 2 | +3.97 / +5.79 |

"At 10,000,000 nodes" means by the registered re-search procedure, not after 10,000,000 nodes were spent. A timing check of src-3 alone shows the search can stop far short of its budget: without razoring it returned after 2.1 seconds with a last completed line at depth 7 (+5.79, 37,897 nodes); the production network returned after 1.7 seconds with mate in 2 at depth 8 after 578,706 nodes. Neither came near 10,000,000 nodes or the 120-second guard. Why the search stops there was not traced here. It affects the registered re-search of the production network in the same way (mates-438 reports the same 2,957-node depth 7 line at both node limits), so the comparison is like for like, but the attribution of the src-3 miss to razoring is weaker than the table suggests.

On the registered set the network without razoring still misses two mates in 3 or less at 10,000,000 nodes: mates-438, which the production network also misses, and src-3, a mate in 2 from `mate_2_3_50.epd` that the production network finds at 10,000,000 nodes and the network without razoring does not. On the disjoint set neither network arm misses any mate in 3 or less at 10,000,000 nodes (7 longer mates stay missed for the network, 5 for the network without razoring).

mates-60 was not expected to move: the short-mates investigation traced it to reverse futility pruning and a null-move zugzwang, not razoring. Without razoring it is found at 10,000,000 nodes. The cause of that change was not traced here.

## Decision rule

The rule was fixed in the plan before any run. Its three conditions, as computed under the amendment:

1. On the registered set, the net missed-mate gap falls to 2 percent or less, or the sign test reaches p of 0.05 or more. The gap is -4.10 percent with p = 1.0. **Holds.**
2. No mate that the network found before is lost, net, on either set. Registered: 14 lost against 79 gained. Disjoint: 5 lost against 46 gained. **Holds.**
3. On the disjoint set, the network without razoring closes at least half of the network's net gap to Classical. The production network's disjoint gap is +9, so the bar is a gap of 4.5 or less. The network without razoring has -32. **Holds.**

All three conditions hold. Under the plan, razoring off on the network path becomes a production proposal. It is only a proposal; nothing was implemented.

The rule does not settle the tactical qualification gate. That gate also fails on its own when any mate in 3 or less that Classical found stays missed at 10,000,000 nodes. With razoring off two such mates remain (mates-438 and src-3), against four before, and src-3 is a new miss at that node count.

## What the result does not show

- Playing strength. Razoring is a search-wide pruning rule, and these are node-limited single-thread searches of mate positions. Switching it off for the network path could cost depth and games in ordinary positions. That is untested. Any production change would need the native time-to-depth gate and a strength comparison of the network with and without razoring before it could be judged.
- Classical with razoring off was not searched, so this ablation does not separate a network-specific effect from a general one. The short-mates investigation's static-score margins (network at least 300 below alpha on 45 of 49 pruned nodes, Classical within 235) are the evidence that the effect is network-specific. This ablation does not test that.
- The razoring margins were not varied. The ablation only removes the rule.
- The 1,000,000 and 10,000,000-node searches do not nest. A larger node limit can report a shallower last line: mates-704 without razoring reports depth 6 at 1,000,000 nodes and mate at depth 7 after 103,984 nodes in the 10,000,000-node search. The short-mates investigation explains this as the discarded result of an unfinished deep iteration. It was not studied further here.

## Why the 10,000,000-node re-search stops early (traced afterwards)

The early stop was traced after this run, on the slice E candidate jar (whose search outside the KPK and bare-king endings is develop's). For src-3 with razoring off, `go nodes 10000000` ends depth 8 unfinished at 663,050 reported nodes after 2.1 seconds and answers with depth 7. `go movetime 30000` on the same position completes depth 8 with mate in 2 at 724,049 reported nodes after 2.3 seconds. The node limit is therefore spent long before the reported count reaches it. `SearchNodeBudget` counts every entry into `alphaBeta` and `quiescence`, and is claimed at the top of each, while the `nodes` that `info` reports counts only the `alphaBeta` nodes that pass the early returns (transposition cut-offs, draws) and none of the quiescence nodes. In src-3 the budget ran out at roughly 15 times the reported count. The rule is documented in `SearchNodeBudget` and is the same for both evaluators, so the registered comparison stays like for like, but a search that needs more quiescence work reaches the budget sooner.

mates-438 is a composed position with eight white bishops. With `go movetime 40000` the production network finds the mate in 3 at depth 8 after 4,997,508 reported nodes and 19 seconds, with a static score of +21 to +23 pawns before that. Classical scores it about +38 pawns and finds the mate at depth 4 after 10,554 nodes. The network's miss there is a real search cost on a position far outside its training data, not a budget artefact.

Neither finding changes the registered result: under `go nodes 10000000` both positions stay missed by the network without razoring, and the tactical gate keeps its original rule.

## Order of events

- 21:32Z: `PREREGISTRATION.txt` written with the rows, arms, statistics and decision rule. The rule's reading of condition 2 was included.
- 21:32:54Z to 21:32:56Z: the 24-position reproduction check.
- 21:33:22Z to 21:34:40Z: every search of the ablation, about 78 seconds of wall time on six processes.
- About 21:33:39Z, while checking that the first stage ran real searches: the first registered-set record of the network without razoring (wac.t01) and a count of result kinds over that stage's partial output (779 of kind mate) were printed.
- 21:35Z: an amendment was added to `PREREGISTRATION.txt`. It fixes that every gap in the rule is the 1,000,000-node gap, that condition 3 uses exact division, and that a production-network gap of 0 or less fails condition 3. All searches had finished by then. No disjoint-set record, count or statistic had been read. The amendment as first written said no record of any arm had been read, which overlooked the registered-set output above; a dated correction (21:43Z) in the same file says so. Condition 3 depends only on the disjoint gaps, and the 1,000,000-node basis of condition 1 is the registered rule's own. Under any of the readings considered, the disjoint gaps (+9 and -32) satisfy condition 3.
- 21:40Z to 21:44Z: the 24-position reproduction check was run again for the record (its first records had been deleted before the main run), and the src-3 timing check described above.

## Data

`2026-12-19-empyrean-1-razoring-ablation-data/`:

- `ablation.py`: the driver and the statistics (`stats`, `compare`, `summary`).
- `run-all.sh`: the runs in their order, taking the interpreter, jar, network and `mates.tsv` as arguments.
- `PREREGISTRATION.txt`: the frozen design and its amendment.
- `results.zip`: the position lists, every record of the three new arms and the two re-searches, the per-process JVM echo logs, the run log, the direct switch check (`echo-check.txt`), the reproduction check (`check-nnue.jsonl`, `check-diff.txt`) and the src-3 timing check (`src3-10m-check.txt`).
- `summary.json`: every number in this report, computed by `ablation.py summary` from those records and the registered records in `2026-12-18-empyrean-1-qualification-data/step1-results.zip`.
- `SHA256SUMS`.
