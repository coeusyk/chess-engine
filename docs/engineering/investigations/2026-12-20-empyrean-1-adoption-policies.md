# Empyrean I: a resource contract and a tactical acceptance policy, both prospective

Date: 2026-12-20. Plan: revision 6, slice E6, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Tracking: #535 (memory), #533 (tactics), #537 (the default decision). Both policies are proposals for the owner's approval. Neither changes a recorded result:
- the peak-memory rule of step 4 failed for candidate C (+104.4 MiB) and for V8 (+53.3 MiB) and stays failed;
- the tactical gate of step 1 failed on develop, on candidate C and on V8's search, and stays failed;
- `mates-60` and `src-3` stay recorded as practical short-mate failures, and `mates-438` stays in the suite with its result.

The tactical criteria in part 2 were written and their text hashed (in the plan's execution record) before their effect on any candidate was computed. Part 3 reports that effect.

## Owner decisions of 2026-12-20 (plan revision 7)

The owner's batch "Empyrean I: Optional adoption and distribution readiness" introduced Empyrean I as an optional evaluator with Classical as the default (#541, merged as `ea4ea189`) and decided the following on these proposals. Parts 1 to 3 below are unchanged, and no recorded result changes.

**Memory, for the optional evaluator only.** The owner accepts V8's measured peak cost of +53.3 MiB (Hash 64, one thread) for optional desktop use of Empyrean I. This is a product trade-off and not a retroactive pass: the peak-memory rule of step 4 stays failed for candidate C and for V8. The decision accepts this cost for the opt-in. It does not approve part 1's contract as a general rule, and it does not settle the budget question that a default would raise.

What the accepted cost means in practice:
- It is paid once per engine process that runs the network, and it does not grow over a game (part 1). A machine that runs several engine processes at once pays it once for each: six concurrent games with one network side each add about 320 MiB over Classical, and twelve network processes add about 640 MiB.
- Nothing was measured with more than one thread, at a Hash other than 64, under a `-Xmx` limit or a container memory limit, or without the vector module (part 1, "Data that does not exist yet"). For a constrained host the figure is a measured lower bound for one configuration, not a ceiling. Such a host should keep Classical, or run fewer engine processes at once.
- The match tooling checks free host memory before a run (`min_free_memory_mib` 8,192 in `tools/external-engines.json`). That check is taken once, at the start, so a run with many network processes still needs its own headroom.

**Tactics.** Accepted: the evaluator-neutral distinction between correctness failures (category 1), practical tactical performance (category 2) and extreme-position stress tests (category 3), applied in the same way to every evaluator. Not approved: the replacement acceptance thresholds of category 2 (rules 2a to 2d). The validation that 2d claimed was not independent, because an earlier experiment had used its positions, and that limitation stays recorded (part 3, corrections after the independent review). Every original tactical case and every recorded failure stays, and the registered tactical gate stays failed on V8's search. `mates-60` and `src-3` are known practical tactical weaknesses. They are accepted for the optional evaluator only and not for a change of default. The batch authorized no tactical-margin experiment and no new validation data.

## Part 1: a resource contract in place of the flat +32 MB rule

### What the rule was and why it is replaced

Step 4 required the network's peak working set to be at most 32 MB (30.52 MiB) above Classical's at one thread. No deployment requirement stands behind that number. The qualification plan states it without one, and no file in the repository sets a memory ceiling for any way Vex is run (`Dockerfile`, workflows, scripts and docs were searched). A flat increment also cannot tell a leak from a one-time cost, or a defect from a budget choice. The owner authorized replacing it as a prospective adoption requirement with a justified contract, not with a larger number.

### How Vex is run, and what the network costs there

| Deployment | JVM settings | Uses the network? | Ceiling stated anywhere |
|---|---|---|---|
| UCI jar under a chess GUI (`README.md`) | Set by the GUI; the README gives `java -jar`, and `--add-modules jdk.incubator.vector` as optional | Only when the user selects `EvalType=NNUE` | None. The engine only warns below a 256 MB heap |
| Match and benchmark scripts (`tools/`) | Vector module on, default heap, Hash 64, concurrency 2 to 6 | When configured | Host floor of 8,192 MiB free at launch |
| REST wrapper and its Docker image | Default heap, no container limit | No: Classical only, one search at a time | None |

Measured on the native host with the registered scripts (Zulu 21, default heap policy, Hash 64, one thread, vector path; V8 against Classical on the same bundled jar, same session, `2026-12-19-empyrean-1-v8-full-engine.md`):

| Measure | Classical | Network (V8) | Difference |
|---|---|---|---|
| Peak working set, `go depth 13`, median of 3 | 169.0 MiB | 222.3 MiB | +53.3 MiB |
| Peak working set, `go depth 1`, median of 10 | about 138.5 MiB | about 160.0 MiB | about +21.5 MiB |
| Median working set 10 to 30 s into a 30 s search | 156.5 MiB | 212.1 MiB | +55.6 MiB |
| Private bytes at the end of that search | about 612 MiB | about 617 MiB | about +5 MiB |
| Start-up to the first `bestmove` | 311 ms | 402 ms | +91 ms (limit +300, passed) |

What the measurements establish about the nature of the cost:
- It is a fixed cost reached early, not growth. The working set is flat from 10 to 30 seconds, and the M2 harness measured 0 bytes per call in the output layer once C2 has compiled it.
- It is mostly Java heap pages touched before compilation, which the JVM keeps resident. The private bytes barely differ, because the default initial heap is committed either way. On candidate C, 83 of its 101 MiB were attributed to such pages and 18 MiB to everything else. V8 halved the touched pages. The attribution was not repeated for V8.
- Without the vector module (the README's plain `java -jar`), candidate C's network path cost +14 to +16 MiB at peak and nothing sustained.
- One Hash step above the default (64 to 128) adds 64 MiB, more than the network's whole increment. Hash is capped at 256 MiB of table.
- An extra search thread costs about 4 MiB with the network against about 3.3 MiB with Classical (computed from the allocations, not measured).

So no supported way of running Vex has a stated limit that +53 MiB would break. At the match scripts' highest concurrency, 12 network engines would add about 640 MiB to a host that must have 8,192 MiB free to start. This is a resource-budget question, not an implementation defect.

### The proposed contract

Prospective. It applies to evaluator and search changes from its approval on, and is measured with the registered native scripts (`native-startup-memory.ps1`, `mem-series.ps1`) at one thread and Hash 64.

1. **Defects, release-blocking at any size.**
   - **No growth.** Over a 30 second search, the network path's working set from 10 s to the end may not rise by more than 5 MiB. The observed spread within a series is about 1 MiB.
   - **No steady-state allocation.** After warm-up, the inference kernels allocate nothing per call (M2's counter).
   - Either failure is a leak or a hot-path allocation, which CLAUDE.md already forbids, whatever the total.
2. **Regressions against the accepted build, release-blocking.**
   - Peak and sustained working set of the network path, each the median of three runs, against the same figures of the accepted reference build in the same session. A ratio above 1.10 fails and above 1.05 warns, the same form as the time-to-depth gate.
   - The repeat spread was 3.4 MiB (1.5 percent) for V8's peaks and 7 MiB (3 percent) for its 30-second peaks, so 1.05 is about twice the noise.
   - The same comparison applies to Classical's figures, so a change that grows both paths is caught.
3. **The adopted footprint, documented rather than gated.** Once a network build is accepted, its absolute figures go into the README's engine-options section: peak and sustained working set for both evaluators at Hash 64, one thread, with and without the vector module. Hash's effect is stated there too. A later build that changes them updates the figures.
4. **Start-up and speed keep their rules:** start-up at most 300 ms above Classical and network speed at least 0.80 of Classical's (step 4). V8 passes both.

**The budget question for the owner.** The contract detects defects and regressions. It does not by itself make +53 MiB acceptable. Adopting V8 means accepting a working set about 31 percent above Classical's at the default Hash: one fixed cost per process, with no growth and no deployment ceiling against it. That acceptance is a budget decision and is not presented here as a passed gate.

**Data that does not exist yet:** multi-thread memory, a constrained `-Xmx` or container limit, Hash other than 64, V8's heap or off-heap split, and V8 without the vector module. None is needed to detect a regression under the contract. The first two belong in a release's footprint note if the network becomes the default.

## Part 2: the tactical acceptance policy

### Categories

The owner adopted three categories:
- unequivocal correctness defects;
- representative practical tactical performance;
- extreme-position stress tests.

A position's category depends only on the position and the suite's declared purpose, never on which evaluator is tested:

- **Legality:** a legal position under the rules (python-chess's validity check, and both kings present).
- **Reachability:** the necessary conditions of `2026-12-19-empyrean-1-tactical-policy.md`. No pawn may stand on the first or last rank, and for each side the pawns plus the promotions its material needs may not exceed 8. A position that fails them cannot arise in a game.
- **Material configuration:** promoted material and extreme static scores are recorded but do not move a position out of category 2, because such positions occur in play (promotion endings, won positions).
- **Test purpose:** a suite file may declare positions as stress tests. Being a composition is not such a declaration. A composed position that is legal and passes the reachability conditions stays in category 2.

### Category 1: correctness defects, release-blocking at any count, on every position of every suite

- an illegal move;
- a reported mate whose principal variation does not end in mate when played, or a mate score for the wrong side;
- a static score in the mate range;
- a crash, or no answer within the harness guard;
- an accumulator desync in the debug check;
- a failed evaluator identity check.

Failing to find a mate within a budget is not in this category.

### Category 2: practical tactical performance, release-blocking, at equal budgets

Positions: the legal, reachable positions not declared stress tests, in the registered suite and in an independent set. The registered harness (`ablation.py` over `step1.py`, one fresh process state per position) is used. The reference is the current default evaluator on the same build.

- **2a, aggregate mates (unchanged).** At 1,000,000 nodes, on positions with a known mate, the net number of mates the candidate misses against the reference is within 2 percent of the known mates, or the one-sided exact sign test on the discordant positions gives p of at least 0.05 for "the candidate is worse".
- **2b, short mates, symmetric.** This replaces the rule that allowed no short mate the reference finds and the candidate misses.
  - Every mate in 3 or less that either side misses at 1,000,000 nodes is searched again by that side at 10,000,000 nodes.
  - Afterwards, the number of short mates only the reference finds may not exceed the number only the candidate finds.
  - Both lists are published in full.
- **2c, severity, release-blocking at any count.**
  - For each short mate only the reference finds after 2b, the candidate's chosen move at 10,000,000 nodes is checked by Stockfish 19 at 10,000,000 nodes in the position after that move.
  - If Stockfish 19 no longer reports a forced mate for the attacking side, the candidate has given away a forced win. That is a severe regression.
  - If it still reports one, the candidate played a winning move it could not prove in the budget. That is recorded as a budget miss.
- **2d, independent validation.** 2a and 2b also hold on a disjoint set of positions that played no part in developing or choosing the candidate, searched by both sides with the same harness and budgets.

### Category 3: stress tests, reported and not release-blocking

- The positions that fail legality or the reachability conditions, and positions a suite declares as stress tests.
- They are searched with the same harness, and every miss is listed in the qualification record.
- A miss the previous accepted build did not have is flagged for investigation.
- Category 1 still applies to them in full.

### Why the short-mate rule changes

- **The registered rule could not tell a better candidate from a worse one.** It counted only one direction of disagreement, and it gave only the candidate a second, larger budget. On the 585 reachable short mates of the registered suite, at the same 1,000,000-node budget:
  - candidate C finds 16 that Classical misses and misses 10 that Classical finds;
  - after C's re-search, 2 of the 10 remain;
  - Classical's 32 misses were never searched again.

  Any change of evaluator or search reshuffles which hard positions a finite budget solves. So a rule that blocks on the first loss, whatever the gains, measures the size of the suite more than the reliability of the engine. With 585 short mates it would also block most changes of Classical's own search.
- **2b asks the question that matters at equal effort:** does the change lose more short mates than it gains?
- **2c keeps zero tolerance where a finite budget is no excuse:** a move that turns a forced win into something less.
- **2d guards against a candidate that only looks better on the positions used to develop it.**
- **Search cost and competitive strength stay out of these rules.** The node budget is equal, so a slower evaluator gets the same nodes in more time. Speed is gated separately (network speed at least 0.80 of Classical's), and equal-time strength by the matches. The adoption decision weighs all of these. A tactical rule that traded mates for Elo would hide one behind the other.

### What these rules are not

- They do not make the remaining failures acceptable. `mates-60` and `src-3` remain failures of the registered gate.
- They do not declare any gate passed.
- They do not remove `mates-438` or any other position.
- No threshold was chosen to fit a result. 2a is the registered rule. 2b's comparison is at zero margin. 2c is at zero count, and its budget equals the re-search budget.

## Part 3: the effect of part 2 on V8's search, for information

Computed on 2026-12-19 from 22:20 to 22:21 UTC, after part 2's text was committed (`60afa4f8`, section hash `839788604430958470ca2c333a27e80baf1b56882e7dd33095056339ab3d0a7d` in the plan's execution record). Records and script: `2026-12-20-empyrean-1-adoption-policies-data/`.

### Under part 2 as written, V8's search fails on one position

| Rule | Registered suite: 1,063 of 1,070 positions in category 2 | Further set, already used (see the corrections below): 1,489 of 1,499 positions in category 2 |
|---|---|---|
| Category 1 | none for either side, re-searches included: pass | none: pass |
| 2a | of 1,043 known mates, Classical 723 and the network 765; only Classical 29, only the network 71; net gap -4.03 percent: pass | of 1,489, Classical 1,101 and the network 1,134; only Classical 43, only the network 76; net gap -2.22 percent: pass |
| 2b | 581 short mates. At 1,000,000 nodes 549 and 555. After both re-searches 569 and 569. Only Classical: `mates-60`, `src-3`, `src-35`. Only the network: `mates-263`, `mirror-3-of-ChestUCI_23102018.epd-L7`, `src-37`. 3 against 3: pass at zero margin | 838 short mates. 806 and 813, then 827 and 831. Only Classical: none. Only the network: `new-1025`, `new-155`, `new-602`, `new-986`: pass |
| 2c | `mates-60` severe; `src-3` and `src-35` budget misses: **fail** | nothing to check: pass |
| 2d | | **not established.** 2a and 2b hold on this set, but it is not independent in 2d's sense. First recorded as a pass |

The failure is `mates-60`. Classical finds its mate in 3 at 1,000,000 nodes with 751 printed nodes. The network's search plays `Bd6-b4`, scores it +48 centipawns at 10,000,000 nodes, and Stockfish 19 scores the position after that move 0.00 at depth 55: the forced win is gone. The other two are budget misses. After the network's `Nd8-c6` in `src-3`, Stockfish 19 reports mate in 5 for the attacker, and after `Bh3-g4` in `src-35`, mate in 15. So part 2 confirms `mates-60` as a severe regression and classifies `src-3` as a budget miss. Neither result changes what the registered gate recorded.

### Corrections after the independent review (2026-12-20)

The first version of this part (commit `d8c02e3e`) called the second set independent and recorded 2d as a pass. The independent review of the consolidation batch found two problems with that version, and both are corrected here. Neither changes the result, because part 2 fails through 2c on `mates-60` either way.

- **The further set is not independent in 2d's sense.**
  - The 1,499 positions are rows 1,501 to 3,000 of `mates.tsv`, the validation set of the shallow reverse futility correction (`2026-12-19-empyrean-1-rfp-shallow.md`).
  - That correction was rejected on them. It lost four mates there, `new-986` among them. Its rejection kept candidate C's search, which V8 inherits.
  - So the set played a part in choosing the candidate, and 2d asks for a set that played none. The decision log had already recorded the set as spent, and that a later correction needs a new independent set (`dev-entries/misc.md`, 2026-12-19).
  - The 2a and 2b figures above stand as a comparison on a set used before. 2d is not established. It needs positions that no experiment has used.
- **What "finds" means in 2b.**
  - Part 2's text does not define it. The effect used the registered gate's definition (`found()` in `step1.py` and in `policy_effect.py`): a side finds a mate when it reports a forced mate for the attacker, of any length.
  - A labelled mate in 3 that a side reports as a mate in 4 at 1,000,000 nodes therefore counted as found and was not searched again.
  - A stricter reading would need re-searches that were not run:

  | Results at 1,000,000 nodes with a found mate longer than the label | Classical | Network |
  |---|---|---|
  | Registered suite | 12 | 7 |
  | Further set | 6 | 8 |

  - In each of the four groups, one result is a labelled mate in 2 reported as a mate in 3. The others are labelled mates in 3 reported as mates in 4.
  - A reading that requires a reported mate in 3 or less would leave 11, 6, 5 and 7 of these results without a re-search. A reading that requires the labelled distance would leave all 12, 7, 6 and 8.
  - Under either stricter reading, 2b's counts are unknown. The table's 2b counts hold under the registered definition only, which asks whether the engine finds a forced win, not the shortest one.
  - If part 2 is approved, its text needs the definition stated.
  - The counts come from the saved records, with `strict_recount.py` in the data folder.

Category 3, reported only:
- **Registered suite:** `mates-438` (mate in 3) is missed by the network and found by Classical. Both sides find the other six.
- **Further set:** `new-988` (mate in 6) is missed by the network and found by Classical. `new-193`, `new-215` and `new-302` (mates in 5 and 6) are missed by both.

Under part 2, a category 3 miss that the accepted build (Classical) does not have is flagged for investigation, so `mates-438` and `new-988` are flagged.

**For information, outside part 2's rules: the mirror of 2c.** 2c checks only the candidate's moves. The same check was run on Classical's moves in the 7 short mates only the network finds (`mirror_severity.py`, `mirror-severity.json`).
- In 6 of the 7, Stockfish 19 still reports a forced mate for the attacker after Classical's move.
- In `mirror-3-of-ChestUCI_23102018.epd-L7`, Classical's `Rg5-h5` leaves the attacker 14.5 pawns ahead with no mate found at depth 29. 2c's wording would call that severe too, but the win itself is not in doubt. In `mates-60`, the win itself is gone (0.00).

Under either reading `mates-60` stays a severe regression, so no wording of 2c changes the result above. The rules of part 2 are unchanged by this check.

### How it was computed

- **Searches:**
  - V8 was not searched separately. It changes only the output layer's arithmetic, which is bit-exact to the scalar kernel, and both benches keep their node counts (4,511,289 and 4,393,349). So its searches are candidate C's.
  - The network side reuses C's existing 1,000,000-node records: `candC-ee0b7d7b` on the registered suite and `0a1abb9d` on the further set (the 1,499 positions of `2026-12-19-empyrean-1-rfp-shallow.md`).
  - As a direct check, the frozen V8 jar (`aa49aa65...`) was run on `src-35` at both budgets and reproduced C's record exactly.
  - Classical uses develop's jar (`bfc08c9b`): the registered records on the registered suite, and a new 1,000,000-node run on the further set. Classical's search is the same on develop and on the candidate, because the candidate's changes apply only on the network path and Classical's bench is 4,393,349 on both.
- **Re-searches:** every mate in 3 or less that a side missed at 1,000,000 nodes was searched again by that side at 10,000,000 nodes with the registered harness (`ablation.py`'s re-search, one fresh table per position). That is 32 and 16 positions on the registered suite (C's 30 earlier re-searches reused) and 32 and 27 on the further set.
- **Severity check:** Stockfish 19 (`45bc8e49...`, the pinned build) at 10,000,000 nodes, one thread, Hash 64.
- **Category 1 coverage:**
  - `policy_effect.py` checks illegal moves, reported mates whose principal variation does not end in mate, errors and desyncs, on every record of both sides, re-searches included.
  - The other conditions were checked afterwards on the same records:
    - No record has a mate score for the side being mated.
    - The largest absolute static score is 5,877 for Classical and 3,646 for the network, far below the mate range (100,000 less the ply bound).
  - The evaluator identity check applies to matches, not to these searches.
- **Categories:**
  - Legality and reachability as part 2 defines them. Neither suite declares stress tests.
  - Of the 17 positions in category 3, 12 are there only because their FEN gives castling rights that the placement of kings and rooks does not allow (python-chess `STATUS_BAD_CASTLING_RIGHTS`). The positions themselves are legal.
  - Part 2 is applied as written, but its sensitivity is reported here. Counting those 12 in category 2 changes no verdict. Both sides find the 6 registered ones. On the further set, the only one with a different result is `new-988`, which would make 2a's net gap -2.15 percent instead of -2.22.
  - Part 2's rationale counted 585 short mates by reachability alone. 4 of them have such castling rights, which leaves the 581 of 2b.

### What "nodes" means in these records

`go nodes N` gives the engine a budget that counts every `alphaBeta` and every `quiescence` entry (`SearchNodeBudget`). The `nodes` value printed in an info line counts only `alphaBeta` nodes past their early exits (`nodesVisited`), and the records keep the value from the last line with a principal variation. Two measurements show the gap:
- From the start position, `go nodes 1000000` ends at 229,249 printed nodes for Classical and 228,946 for the network.
- In capture-heavy positions the printed count can be about 5 percent of the budget. In `src-35` the network's 1,000,000 and 10,000,000 budgets ran out at 52,343 and 484,316 printed nodes, and neither finished depth 9.

Every registered tactical result used this same definition for both evaluators, so no result changes. It does mean a re-search at "10,000,000 nodes" is less search than the number suggests. For example, Classical's 10,000,000-node search of `src-13` (a mate in 2) stops inside depth 7 at 501,370 printed nodes, and `go movetime 8000` finds the mate in that iteration after 1,358,626 printed nodes. The difference between the two counters is engine behaviour from before this work and is reported here, not changed.
