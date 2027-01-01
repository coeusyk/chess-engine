# Empyrean direction study: verification and reconciliation with develop

Date: 2026-12-21. Subject: [the direction study](2026-12-20-empyrean-direction-study.md) of 2026-12-20, study commit `1d5f7746`. Data and scripts: `2026-12-21-empyrean-direction-study-verification-data/`. Tracking: #405, #546.

The study trained 13 networks, evaluated 19, and proposed an architecture direction. Its report was written against an engine that predates the fused accumulator update (#558). This document checks the findings a decision would rest on, repeats the engine measurements on current develop, and corrects the readings that did not hold. The study's report and data are on develop unchanged apart from redacted local paths and a status note. No match was played and nothing was trained for this check.

## Summary

- The records are sound. All 117 result checksums and all 4 reserved-set checksums hold, and the 11 exported networks have the recorded hashes.
- The study's arm `e1` **is** Empyrean I: the file differs from the released network in 4 bytes of the name field and in nothing else. The `e1` rows are therefore valid measurements of the released network, which the report does not say.
- `s0a` is the Empyrean I recipe trained again with another seed. Its lead of 910 to 900 proven mates is not significant (19 gained, 9 lost, p = 0.087), and it disappears when the move is judged instead of the printed mate score (975 to 976) or when the budget grows (998 to 998 at 20,000,000 nodes). The prior expectation for its strength is the strength of Empyrean I, give or take training noise.
- `s512_base` remains the strongest general offline candidate. On current develop its evaluation costs about 11 percent more time than H=256 on an identical tree. The 1.44 time ratio in the report came mostly from one position.
- Bench position 23 is not a correctness problem. The jump exists only at the 16 MB hash of the bench, and it disappears at every other hash size and with almost any search feature switched off. The incremental accumulators match a rebuild.
- The study's statement that raw networks cannot draw KPK does not hold. The rule counted a drawn position as failed when the score was more than 100 cp from zero. Judged by the move, the released network keeps the result in 439 of 439 KPK positions even with the Classical ownership switched off, `s512_base` in 439 and `s0a` in 437.
- Classical endgame ownership stays. At the study's small budget the raw networks score drawn KPK positions at 129 to 506 cp for the stronger side and still convert only 1 of 10 KBNK wins.

## What was checked

### Records and network identity

| Check | Result |
|---|---|
| `results/SHA256SUMS`, against the original files | 117 of 117 |
| `v3-reserved-sets/SHA256SUMS` | 4 of 4 |
| Exported networks against `exported-nnue-sha256sums.txt` | 11 of 11 |
| `e1.nnue` against `empyrean-1.nnue` (`490f8216`) | 4 bytes differ, all in the name field; same weights, biases, scale 444 |
| `s0a` recipe | same architecture, schedule and data as Empyrean I, seed 20261222 instead of 20261217, base data of 253,793,432 rows instead of 253,793,559 |

The report compares its scratch arms with `s0a`, and `s0a` is the highest of them on the mate suite. That makes every other network look worse than it is against the network that matters. All comparisons below use Empyrean I.

### Engine cost on current develop

The study ran an engine from before #558. The three networks were run again on that jar and on develop `960071cb` in one session, 5 rotating rounds after a warm-up, depth 13, 31 positions. This is a WSL diagnostic and not the native gate.

| Network | Nodes, both engines | Old engine, ms | Develop, ms | Develop against old |
|---|---:|---:|---:|---:|
| Empyrean I | 4,511,289 | 9,045 | 8,269 | 0.907 |
| `s0a` | 4,200,515 | 7,873 | 7,085 | 0.921 |
| `s512_base` | 4,931,216 | 11,121 | 10,197 | 0.905 |

All 31 node counts of each network are the same on both engines, so #558 changed speed and not the search, for H=512 too.

Total time mixes the cost of the evaluation with the size of the tree, and the tree differs between networks. To separate them, Empyrean I was widened with neurons whose weights are all zero (`pad_network.py`). It returns the same integers and searches the same tree at every width, so the time difference is the width alone:

| Width | Time against H=256, median of 5 | Range |
|---:|---:|---|
| 384 | 1.066 | 1.047 to 1.117 |
| 512 | 1.111 | 1.080 to 1.123 |
| 1,024 | 1.358 | 1.349 to 1.386 |

So H=512 costs about 11 percent in time to depth on equal trees. The report's 1.44 ratio for `s512_base` against `s0a`, and its 18.7 percent NPS cost, measure mostly tree shape. The same applies in the other direction to `s0a`: its bench is 0.89 of Empyrean I's time, but its sibling `s0b`, the same recipe with a third seed, needed 4,639,315 nodes and was slower than Empyrean I in the study's own table. Per position, the node count of `s0a` against Empyrean I has a median ratio of 1.00 and a geometric mean of 1.04. The shorter total comes from a few large positions.

### Mate search

The study counted a mate as found when the engine printed a mate score within 200,000 nodes. The set was run again on develop at three budgets, and the move was compared with the first move of the solution. 1,000 attacker positions, Hash 64, one thread:

| Network | Budget | Mate proven | Solution move played | Proven against Empyrean I | Move against Empyrean I |
|---|---:|---:|---:|---|---|
| Empyrean I | 200,000 | 900 | 976 | | |
| `s0a` | 200,000 | 910 | 975 | +19/-9, p = 0.087 | +7/-8, p = 1.0 |
| `s0b` | 200,000 | 904 | 980 | +16/-12, p = 0.57 | +10/-6, p = 0.45 |
| `s512_base` | 200,000 | 900 | 976 | +13/-13, p = 1.0 | +7/-7, p = 1.0 |
| Empyrean I | 2,000,000 | 992 | 998 | | |
| `s0a` | 2,000,000 | 994 | 996 | +2/-0, p = 0.50 | +0/-2, p = 0.50 |
| `s0b` | 2,000,000 | 992 | 997 | +4/-4, p = 1.0 | +1/-2, p = 1.0 |
| `s512_base` | 2,000,000 | 990 | 995 | +2/-4, p = 0.69 | +0/-3, p = 0.25 |
| Empyrean I | 20,000,000 | 998 | 1,000 | | |
| `s0a` | 20,000,000 | 998 | 1,000 | +0/-0 | +0/-0 |
| `s0b` | 20,000,000 | 997 | 1,000 | +0/-1, p = 1.0 | +0/-0 |
| `s512_base` | 20,000,000 | 998 | 1,000 | +0/-0 | +0/-0 |

- The mate-score reporting is sound on this set. No network printed a mate shorter than the exact one or a mate for the wrong side at any budget. Two positions (`v3m-M5-045-A` and `v3m-M5-090-A`) were given as mate in 6 where 5 is exact, which is a longer mate and not a false one.
- The number "mates found at 200,000 nodes" measures how early a proof fits in roughly 20 ms of search. It does not separate these networks, and it is not a measure of missed mates: in 65 to 76 of the 90 to 100 unproven positions per network the winning move was already chosen.
- The study's significant differences on this set (`s_tm1`, `s_cap5` and `s512_cap5` against `s0a`) are differences to the highest-scoring arm. Against Empyrean I, `s512_cap5` is at +7/-17, p = 0.064.

### Bench position 23

The position is the 23rd of `BenchRunner`: `r3r1k1/6pp/bq2p3/p1pn4/Pn1N4/1B3P2/1PP2QBP/3RR1K1 w - - 0 24`. In the study `s512_base` needed 833,372 nodes against 108,726 for `s0a`. `position23.py` reproduces all three bench counts exactly and then varies the conditions. Nodes to depth 13:

| Condition | Empyrean I | `s0a` | `s512_base` |
|---|---:|---:|---:|
| Bench settings, Hash 16 | 122,443 | 108,726 | 833,372 |
| Hash 8 | 159,932 | 118,008 | 172,737 |
| Hash 32 | 129,097 | 120,208 | 126,666 |
| Hash 64 | 124,460 | 114,445 | 118,080 |
| Hash 256 | 122,072 | 98,306 | 111,543 |
| Aspiration windows off | 189,656 | 99,462 | 93,334 |
| Singular extensions off | 100,730 | 101,032 | 104,649 |
| Late move pruning off | 90,394 | 109,805 | 114,961 |
| Futility pruning off | 131,052 | 117,718 | 135,995 |
| Null move off | 212,875 | 165,273 | 219,124 |
| Accumulator differences reported with `NnueDebug` | 0 | 0 | 0 |
| Largest of the 34 positions one move later, against their median, depth 12 | 3.4 | 2.3 | 2.3 |

Switching razoring off changes no count, because it does not act here. Reverse futility pruning and late move reductions are large savings for all three networks, so switching either off costs 0.5 to 1.7 million nodes for everyone.

What happens is visible in the iterations. Two root moves are close: Nxb5 and Nxe6. Stockfish 18 at depth 26 gives +0.75 for Nxb5 and 0.00 for Nxe6. At Hash 16 the H=512 network prefers Nxb5 at depth 11 (32,845 nodes), changes to Nxe6 during depth 12 and spends about 700,000 nodes there. After that each iteration costs the usual amount again. At Hash 64 and 256 the same network is on Nxe6 from depth 11 to 13 and never pays that price, and Empyrean I moves between the same two moves at Hash 8 and with several features off.

This is a legitimate search-tree difference: an expensive re-search after a change of best move, which depends on what the table happens to hold. It is not an evaluation or accumulator fault. The position stays in the bench. The consequence for a qualification is that 31 fixed-depth searches are too few to compare the speed of two networks with different trees, because a single position can carry 17 percent of all nodes.

### KPK and other endgames

The study's `kpk-raw` check ran 6 positions on a diagnostic jar with the Classical ownership switched off. A won position passed when the score was positive, and a drawn one when the score was within 100 cp of zero. All 17 networks got 3 of 6. `kpk_audit.py` asks the Syzygy tables about the moves those same searches returned: over the 17 networks, 96 of 102 keep the result, and 47 of the 51 draws counted as failures were played correctly.

Six positions are few, so the study's 9,100-position endgame set was searched with 50,000 nodes per position, once on develop as shipped and once on the diagnostic jar with raw network scores. A move passes when a won position stays won and a drawn one stays drawn (`outcome_moves.py`). 2,779 lost positions are left out because every move passes there.

| Mode | Network | Won positions kept (of 3,890) | Drawn positions kept (of 2,431) | Drawn positions with a correct move that the 100 cp rule rejects | Against Empyrean I, all positions |
|---|---|---:|---:|---:|---|
| As shipped | Empyrean I | 3,880 | 2,422 | 775 | |
| As shipped | `s0a` | 3,884 | 2,423 | 582 | won +8/-4, drawn +5/-4 |
| As shipped | `s512_base` | 3,881 | 2,423 | 585 | won +5/-4, drawn +6/-5 |
| Raw network | Empyrean I | 3,882 | 2,421 | 852 | |
| Raw network | `s0a` | 3,879 | 2,426 | 649 | won +5/-8, drawn +7/-2 |
| Raw network | `s512_base` | 3,882 | 2,423 | 668 | won +5/-5, drawn +6/-4 |

- No network differs from Empyrean I on the played moves in either mode. The smallest p value is 0.18.
- The score rule rejects several hundred drawn positions per network in which the engine plays a correct move, and it accepts every won position in which the engine throws the win away. The sign or size of the score does not measure whether the engine handles the ending.
- KPK is 439 of 439 for every network with the shipped ownership. In raw mode it is 439, 437 and 439.
- The remaining misses are mostly in KRKN and KRPKR. They are few (14 to 19 per network as shipped), and about half of a candidate's misses are also misses of Empyrean I.

One limit applies. Keeping the result for one move is necessary and not sufficient. KBNK is 325 of 325 by this test in raw mode, and the study's playouts converted 1 of 10, because a move can keep a win without making progress. The ownership rule is about progress and correct scores inside the search, so nothing here argues for removing it.

## Corrected readings

| Statement in the report | Status after the check |
|---|---|
| `s0a` is the best network on mates (910 of 1,000) | The count is right. It does not show better play than Empyrean I, and `s0a` is a reseed of the same recipe |
| H=512 costs 14.9 to 18.7 percent NPS and 1.44 times the bench time | Mostly tree shape. The cost of the width is about 11 percent on develop in WSL. Native cost is not measured |
| Position 23 is a node blow-up of `s512_base` | Reproduced. It is an ordinary search-tree difference at one hash size |
| Raw NNUE cannot draw KPK (3 of 6 for all networks) | Not supported. The rule judged the score and not the move |
| Raw NNUE cannot convert KBNK (1 of 10) | Stands. It was measured by playouts |
| Static mate scores do not predict mate search (rho -0.59) | Stands as a description. The search metric it is compared with hardly separates the networks, so the correlation has little to explain |
| SCReLU and eight output buckets help offline at H=256 | Stands as an offline result with one seed each. Neither has run in the engine, and the combination has never been trained |
| `mate_only` mixes, soft mate targets, BCE and short fine-tuning do not solve the trade-off | Stands. These negative results are kept and should not be repeated without new evidence |

## What this means for the next step

`s512_base` has a plausible route to a gain: a better general fit at a moderate cost. `s0a` has none beyond seed luck, so a match for it is a test of training variance and should come second. Neither has any playing-strength evidence. The reserved V3 sets have now been used to choose and to check networks, so a qualification needs fresh positions.

## Not included

The study branch also holds two experimental Java edits, `NnueEvaluator.java` and `SearchSwitches.java`, which add the property `vex.diag.rawNnue`. They are not on develop. They stay on the local branch `research/empyrean-direction-study`, and the diagnostic jar (`1505f661`) stays in the external work folder together with all candidate networks and checkpoints. No weights are published.

The committed copies replace absolute local paths with relative ones. `import_evidence.py --check` in the study's data folder compares every committed file with the study commit. `SHA256SUMS.study` holds the original checksums and `SHA256SUMS` those of the copies.

## Records

In `2026-12-21-empyrean-direction-study-verification-data/`:

- `mate_budgets.py`, `outcome_moves.py`, `position23.py`, `kpk_audit.py`, `pad_network.py`, `bench_pairs.py`: the measurements.
- `search-records.zip`: every search result (mates, both endgame runs, positions 22 and 23). Position 22 was measured first by mistake and is kept as a second ordinary position: none of the three networks jumps there.
- `bench-fused.json`, `bench-width.json`: per-round times and node counts.
- `analyse.py` and `analysis.txt`: the tables, computed from the records.
- `SHA256SUMS`.

Engine: develop `960071cb`, jar `2ce46f23`, engine sources identical to `f8532e99`. Pre-#558 engine: `400df79e`. Networks: Empyrean I `490f8216`, `s0a` `ec83606e`, `s512_base` `177ec9ae`, `s0b` `29c77286`. Syzygy tables: 3 to 5 men.

Host reservations: exclusive from 14:40:32Z to 14:46:24Z (engine comparison) and from 14:46:52Z to 14:51:08Z (width). All other searches ran with a fixed node or depth limit under the shared lock, where load does not change the result.
