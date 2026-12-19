# Empyrean I: a resource contract and a tactical acceptance policy, both prospective

Date: 2026-12-20. Plan: revision 6, slice E6, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. Tracking: #535 (memory), #533 (tactics), #537 (the default decision). Both policies are proposals for the owner's approval. Neither changes a recorded result:
- the peak-memory rule of step 4 failed for candidate C (+104.4 MiB) and for V8 (+53.3 MiB) and stays failed;
- the tactical gate of step 1 failed on develop, on candidate C and on V8's search, and stays failed;
- `mates-60` and `src-3` stay recorded as practical short-mate failures, and `mates-438` stays in the suite with its result.

The tactical criteria in part 2 were written and their text hashed (in the plan's execution record) before their effect on any candidate was computed. Part 3 reports that effect.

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

[Computed after the criteria above were hashed. See the next section.]
