> **Preserved source, not a Vex decision.** Report B of the review in [2026-12-25-external-research-review.md](../../2026-12-25-external-research-review.md), written by a cloud research run of Sonnet 5.6 (25 December 2026). Baseline `96e180d`. It is kept in the words of its author, including "I" and "you". Only account, usage and environment details were removed. Original SHA-256 `573d5b46574aa682412afeeea625945defa703b716ad5f261f6f33557cf71e74`. Several statements in it were corrected or could not be confirmed: read the review first.

# Vex research report, 25 December 2026

Baseline: `develop` at 96e180d. Research only: the repository is unchanged, no games were played, and
no production network was trained or modified.

Evidence labels: **[Measured]** a run in this investigation (fixed node budgets, one thread, unless
said otherwise). **[Code]** read in the source. **[Records]** your project's documents. **[Prior art]**
a source that was read; "search only" means only a search result was seen. **[First principles]**,
**[Assumed]**, **[Known pattern]** and **[Context-dependent]** mark reasoning, not data.

## Verdict: promising but incomplete

**What's wrong.** I looked for a mechanism that would change what kind of engine Vex is. None survived
testing. Of 43 hypotheses grounded in Vex, none has been shown to gain strength: 11 are flawed, 26
weak, 5 promising but incomplete, and 1 split between two reviewers.

**Why they fail.** Mostly one pattern [Known pattern]: an offline gain (better prediction, fewer nodes,
lower static error) that does not become better moves, or a gain that a much simpler rule also gets.
The concrete case: the best learned pruning gate would have cost one to two weeks of features,
calibration and audit data for two evaluators. A few lines that skip late quiet moves when the static
value is not above alpha save as much.

**Improved direction.** Improve what each node knows (a learned evaluator as the default, on far more
data) and how the tree is built (the standard search techniques Vex still lacks), and treat
game-testing throughput as the limit on both. The cheapest first step is a few lines of conventional
pruning (section 3).

**Open questions** are in section 12.

## 1. The strongest insight: Vex loses per node, not per second

This is a measured diagnosis, not a new mechanism. It matters more than any mechanism in this report.

**On mates, which need no judge** [Measured, 2,537 positions]. Stockfish solves as many as Vex while
searching about 30 to 90 times fewer moves, and the gap widens as nodes grow. Vex's two evaluators
differ by only 1.4 times here, so this is mostly search.

**On move quality** [Measured, 660 positions, Stockfish as judge]. The table gives the Stockfish node
count whose average loss equals Vex's, on two loss measures that disagree by up to three times. One Vex
budget node is about 0.79 moves searched; a Stockfish node is one move.

| Vex | Vex nodes | Stockfish nodes, expected-score loss (95%) | Stockfish nodes, capped centipawn loss (95%) |
|---|---|---|---|
| Classical | 512,000 | 540 (under 300 to 1,736) | 1,097 (327 to 1,833) |
| Empyrean I | 32,000 | 1,808 (749 to 3,518) | 2,081 (1,234 to 3,722) |
| Empyrean I | 512,000 | 2,996 (1,683 to 11,279) | 8,467 (3,230 to 17,846) |

- Vex is not slow per move. [Records] On your machine, Classical makes about 1.4 to 1.5 times as many
  moves a second as Stockfish 19 (partly different position sets, so treat it as rough).
- The evaluator is a large gap of its own. With the same search, Empyrean I at 32,000 nodes chose
  better moves than Classical at 512,000.
- Read the judged ratios as upper-side [Context-dependent]. The judge is Stockfish and Empyrean I
  learned from Stockfish-family labels. Self-play implies Classical needs at most about 7 times
  Empyrean I's nodes; the judge says more than 16.
- [Records] chess22k 1.14, a Java engine with a handcrafted evaluation and a standard search, beat
  v0.8.1 by about 400 Elo (3 wins, 12 draws, 85 losses). With the same openings and seeds, a later
  build whose main change is Empyrean I beat chess22k 48-23-29 (+67, +9 to +128; +0.505 points a game
  over v0.8.1, +0.419 to +0.591). Against this peer the evaluator closed the whole gap, with no search
  programme. That build also has exact KPK knowledge, a UCI fix and routing changes on the network
  path, so the network is not the only difference.

**What follows.** There are two large gaps, in how the tree is built and in what each node knows, and
neither is a speed gap. [First principles] A tree k times smaller at equal quality is worth at most
about 123 times log2(k) Elo, using your time-odds figure. The best pruning results here that keep their
mates make about 1.2 times fewer search calls and save less time than that (section 3), so each is
worth a few tens of Elo at most, against a factor of 30 to 90 on mates. In the one recorded comparison,
a time saving delivered about a quarter of the Elo it predicted. A same-tree speedup of 1.3x in Java or
1.7 to 2.0x native is worth at most about 50 and 125 Elo [Records, Assumed]. A rewrite in C++ is not the
answer.

## 2. The second insight: the learned gains were one missing pruning rule

Several investigators independently proposed learning, from the engine's own verification searches,
which moves to skip. The best version survived an adversarial review. I then ran it against
progressively simpler rules, each with its pass mark written down first. [Measured] Classical
evaluator, the same 500 positions for every rule:

| Step | Rule for skipping a late quiet move | Search calls to the same depth, against current (100k / 300k) | Mates of 600 (current: 368) | Judged move quality against current (100k / 300k) |
|---|---|---|---|---|
| 1 | Learned model, 8 trees | 0.834 / 0.807 | 369 | +0.0018 / +0.0026 |
| 2 | Hand rule on the child's evaluation | 0.865 / 0.829 | 368 | -0.0007 / +0.0004 |
| 3 | Parent's static value, plus 40 cp per reduced ply | 0.842 / 0.826 | 368 | +0.0004 / +0.0020 |
| 3b | As 3, plus a 40 cp base margin | 0.884 / 0.893 | 369 | -0.0014 / +0.0021 |
| control | Tighter reverse futility margin: 70 / 60 / 40 | 0.956/0.935, 0.885/0.878, 0.723/0.707 | 364 / 358 / 353 | not run |

No judged-quality figure differs from zero. A search call is any entry into the main search or
quiescence, which is what a node limit counts. It includes nodes that return at once, and section 3
shows why that matters.

Step 1 to 2: the learned part did not clear the mark set in advance (a ratio of 0.95 or lower). The
ratios were 0.983, and 0.959 [0.928, 0.991] at 300k, a real but small saving of 4%. Step 2 to 3:
evaluating the child added nothing (1.02 and 1.01).

**What does the work is simpler still** [Measured by the report's reviewer]. The saving is the same with
0, 40 or 400 cp per reduced ply, or with skips allowed only when the reduced depth is zero
(`lmrDepth` 0 in section 3; 0.84 to 0.85 on 250 positions), because about 80% of skips are of that kind,
where the per-ply term is zero. So
the saving is "do not search a late, heavily reduced quiet move when the static value is not above
alpha". That is late move pruning gated on the static value. In practice it mostly predicts, without
making the move, the reverse futility cut the child would have made (section 3). Stockfish's count-based
late move pruning, extended to depth 8 or 12, saves only about 8% (0.918).

[Code] Vex's futility pruning stops at depth 2 and its late move pruning at depth 3. [Prior art, read
in the source] Stockfish prunes quiet moves on the parent's static value up to a reduced depth of 11.

Error rates on 14,678 audited skip candidates (Empyrean I): rule 3 skips 26% of the late quiet moves
that an audit search at full depth finds raising alpha, rule 2 skips 32% and rule 3b 13%. Of rule 3's
skips, 0.63% are
such moves (1.04% at depth 3 to 4, 0.01% at depth 5 and up). Moves raising alpha by a pawn or more are
rarer, but twice as common under rule 3 as under rule 2 (0.04% against 0.02%). On the reviewer's
counterexample, a quiet bishop move that binds the position, rule 3 searches the move at that depth-9
node and would skip it at a shallow one; rules 1 and 2 skip it.

The control row is weak evidence that this is not the reverse futility margin in another form.
Tightening that margin loses mates at a similar saving in calls (it cuts whole subtrees, so equal calls
are not equal time), but the mate screen can punish reverse futility
and cannot punish a rule that never skips a checking move. You tuned that margin in games as part of a
four-constant set (#480); the set showed no demonstrated gain and the margin stayed at 80.

**Why this matters beyond one rule.** "A model trained on search outcomes saves 20% of the search"
looked like a result through two review stages. It was a missing textbook technique, and the per-ply
margin I first wrote into it does not matter for the saving either. Compare any learned component with
the simplest rule that sees the same information, then ablate that rule too.

## 3. The first experiment

**Skip late quiet moves when the static value is not above alpha.** At a non-PV node with
|alpha| < 20000, before making a move that late move reductions would apply to (depth 3 or more, move
index 4 or more, quiet, not a killer or table move, not in check):

```
lmrDepth = max(0, depth - 1 - reduction)          // reduction: table value, +1 if not improving.
                                                  // Not Vex's reducedDepth, which floors
                                                  // at 1 and would add 40 cp to most skips
if side to move has a non-pawn piece              // guard, as in Stockfish
   and bestScore is not a mated score             // guard, as in Stockfish
   and staticEval + M0 + 40 * lmrDepth <= alpha   // screened with M0 = 0
   and not givesCheck(move):
    skip the move
```

**Cost:** about a dozen lines, no memory, no training. It uses the check test that the neighbouring
prunes already use.

The knobs that matter are the base margin M0 and the reduced-depth condition, not the 40 per ply. Keep
the per-ply term anyway: on the audit records it cuts wrong skips at depth 8 and up from 0.20% of skips
to 0.01%.

**Which version first: M0 = 0.** It saves the most, so a match has the best chance of telling the
mechanism from noise. If it fails, try M0 = 40 once. That keeps about two thirds of the saving and
halves the missed moves in the audit records.

**Still to decide:** `improving` compares against a never-written zero at ply 2 (`Searcher.java:1534`).
The rule as screened also skips pawn pushes to the seventh rank that Vex would extend. Stockfish raises
the node's best score to the futility value when it prunes this way; this rule does not, so stored upper
bounds can be too low.

**What it saves** [Measured]:
- Search calls to the same depth: 16 to 17% fewer with Classical and 15 to 17% with Empyrean I on 500
  positions, and 15% and 14% fewer on the 31-position bench at depth 13.
- Most of that is child nodes that reverse futility pruning would have cut at once. On the bench, those
  cuts fall from 6.8 million to 2.8 million with Classical (7.5 to 3.0 million with Empyrean I). At
  least 78% of skips are moves Vex would have searched at depth 1. So the rule mostly saves making
  the move and evaluating the child, not searching below it.
- Nodes as Vex reports them do not fall, because those cuts return before the node is counted. On the
  bench, main plus quiescence nodes come out 2.5% higher with Classical and 3.3% higher with Empyrean I.
- Time: depth 13 on the bench took a median 10% less with Classical (six alternating pairs, 0.83 to 1.01
  of current) and 14% less with Empyrean I (0.83 to 0.90). This was a shared cloud VM, so read it as
  direction and rough size. Your native gate settles it.

**What it costs** [Measured]:
- Your protocol's tactical screen (1,070 positions at 1M nodes) passes on totals. Of 1,050 known mates,
  Classical finds 730 without the rule and 729 with it (10 lost, 9 gained); Empyrean I finds 771 both
  ways (11 lost, 11 gained). No illegal move and no wrong mate line. A node limit counts the cheap cuts
  too, so both versions got about the same time (going by the bench, the rule at most about 6% more).
- Classical misses two mates in 3 that current Vex finds at 1M. Both are endgames already won by a wide
  margin (queen, bishop and two pawns against a bare king, and two queens and a pawn against a bare
  king), and the rule still scores them above +28 pawns. At 10M it finds both, one of them shorter than
  current Vex does.
- Five short mates from your network investigations: Classical finds all five both ways. With Empyrean I
  the rule finds every one that current Vex finds within 10M nodes, but the zugzwang one (`mates-60`)
  takes 55% more nodes. With M0 = 40, another (`mates-704`) is not found within 10M. Single positions
  flip under any change to the tree.
- Judged moves show no harm on 500 positions, and the reviewer found none on 137 quiet only-move
  positions or 137 under-evaluated ones.

The 500-position counts, the five mates and the judged moves come from a first build without the two
guards. The screen, the bench and the timing come from the build in the pseudocode.

**Not shown:** strength; longer time controls; several threads.

**Expect little.** At 123 Elo per doubling, 10 to 14% less time would be worth about 19 to 26 Elo if it
converted one for one [First principles]. The one such comparison in your records (zero-window search,
at other time controls) delivered about a quarter. Your gain test passes a true 5 Elo about one time in
three and 8 Elo two times in three [Records], so a miss would not show that the rule is worthless. The
selectivity reviewer rated the odds of passing an SPRT low to moderate for the gated form of this skip.

**Acceptance:** your search protocol (`search-development.md`). A branch behind a `-Dvex.off` key, the
tactical screen again on that branch, then SPRT [0, 10] with Empyrean I for up to 8,000 games, then the
[-10, 0] check with Classical. It needs your approval to run matches and your call on where it sits in
your order of directions. If it passes, tune M0 and the reduced-depth condition. If it does not, record
no demonstrated gain and fold the gate into the history pruning step of your first direction instead of
retesting it alone.

**How strength could improve:** the time it saves buys depth.

**Most likely failure:** the gain test shows nothing, because what the rule saves is mostly nodes that
were already cut at once.

**Cheapest falsification** (my suggestion, before any match): your native paired bench. If time to
depth 13 with Empyrean I is not below 0.95 of current, stop, because there is nothing for a match to
measure.

**Strongest competing approach:** the same gate with history terms, as Stockfish has it, once
continuation history exists.

**How an opponent exposes it:** quiet moves that bind or restrain, where the static value says nothing
is happening.

**Prior art:** established. This is Stockfish's parent-node futility pruning combined with late move
pruning. Nothing here is new.

### Whole-engine risks of this rule

| Concern | Status |
|---|---|
| Forced mates | Screen passes on totals with both evaluators; two Classical mates in 3 need 10M nodes. The suites test this rule weakly: their solutions run mostly through checks, which it never skips |
| Tactics that are not mates | Judged positions; best move found on the same number of WAC positions |
| Quiet positional decisions | No harm on 500 judged positions (opening -0.0027 at 100k, not significant; +0.0016 at 300k) |
| Quiet sacrifices, quiet defences, quiet moves into a repetition or fortress | Blind spot by construction when the static value is below alpha |
| Zugzwang | The non-pawn guard covers only pawn endings. A zugzwang with pieces on the board took 55% more nodes with Empyrean I |
| Endgame conversion, fifty-move rule | Endgame moves judged unchanged. A pawn move that resets the clock can be skipped; not screened |
| Opening, middlegame, endgame | Call saving in all three, smallest in endgames (ratio 0.86 to 0.89) |
| Time controls, time pressure, threads | Not tested |
| Continuation history (your next search item) | Move order decides which moves are late. Screen again after it |
| A new network | Margins are on the evaluator's scale [Context-dependent]. Refit them with any evaluator change |

## 4. The other survivors

### 4.1 Audit-fitted gates for reverse futility (promising but incomplete, low probability)

- **Insight:** every prune is a bet that the engine can check later by searching the node, so its error
  risk can be fitted as a function of the position instead of one margin per depth.
- **Limitation:** [Code] one margin, 80 cp per ply, for every position; the evaluator hands the search
  one number.
- **Mechanism and data flow:** sample eligible nodes in normal searches, label each by searching it,
  fit r(position, depth, eval - beta) = P(the node does not fail high), prune when r is under a
  per-depth threshold, keep every existing guard.
- **Pseudocode:** `if eval >= beta and r(x, d, eval - beta) <= tau[d]: return eval - margin(d)`
- **Cost:** labels come from ordinary searches on CPU, no GPU; per node a small model plus board
  features, not measured and possibly equal to the saving.
- **Why it might survive:** [Measured, Empyrean I] 11 to 13% fewer search calls, mates passed.
- **Strongest competitor:** a hand margin with threat terms, which already takes 7%. The learned gate
  beats it by 5% of calls, nothing in endgames.
- **Failure mode:** false cuts move deeper, where one error costs a subtree. A classifier version that
  saved 20% missed a mate in two.
- **Contrary evidence:** a second reviewer tested audit-fitted gates weighted by predicted subtree
  cost, including depth-weighted ones, and a linear gate with threat terms (Empyrean I). All failed the
  mate gate, losing 7 to 11 of the 37 mates the current engine solves on a 100-mate suite. They put
  false cuts of 0.35 to 3.4% at depth 4 and up to 7% at depth 6, where the current margin has 0.06% and
  none, and they did not improve judged moves. A plain margin of 60 did as well or better. The quantile
  gate passed its own mate screen, but it moves errors the same way.
- **Opponent:** quiet threats and zugzwang that the features do not see, where the gate is confident.
- **Cheapest falsification:** distil to under 20 trees; offline coverage at depth 3 and up must stay at
  least 5 points above the hand rule; then time it natively.
- **Invest if:** time to depth improves by at least 5% with mates unchanged on both evaluators.
- **Prior art:** ProbCut and Multi-ProbCut, Björnsson and Marsland's learned extension parameters,
  realization probability search. The method is established; this use is an underexplored combination.

### 4.2 Reduce less when the child looks good (promising but incomplete)

Found by an investigator who read only the code.

- **Insight:** the few reductions that go wrong concentrate in a small set of moves, and three cheap
  terms find most of them: the child's static value and the two sides' best captures.
- **Limitation:** [Code] the reduction depends only on depth, move index and whether the static value
  is improving. It ignores what the move does.
- **Mechanism:**

```
after makeMove, for a late quiet move about to be reduced:
  risk = (childEval - alpha) + 0.3 * T - 0.3 * H     // T: best capture the mover now threatens (SEE)
                                                     // H: best capture the opponent has (SEE)
  if risk >= -21:  reduction -= 2                    // thresholds: percentiles of audit data
  elif risk >= -121: reduction -= 1
```

- **Cost:** no training and no allocation; 7 to 8 times more exchange evaluations per node, not timed.
- **Result:** [Measured] +0.0016 [+0.0001, +0.0032] in judged win probability on 1,200 new positions.
  It fails a stricter interval and a sign test (p = 0.14), comes only from tactical positions, is not
  clearly better than ported Stockfish terms, and was run with Empyrean I only. It also failed the mate
  gate set in advance by one position, so under that rule it is not eligible for a match.
- **How strength could improve:** more depth on the moves that change what is threatened.
- **Strongest competitor:** Stockfish's eval-relative and hindsight depth terms, which are tuned in
  games.
- **Failure mode:** depth moves to threatening moves and away from quiet ones. It misses a composed
  mate in three at 20 million nodes that the current engine finds at 150,000.
- **Opponent:** slow restraining play that creates no capture threats gets no extra depth.
- **Cheapest falsification:** if at all, try only the two arms that reduce less (they carry the whole
  effect): write them without allocation, measure relative speed and rerun the mate suites. Stop if
  speed drops by more than 10% or any suite loses more than one position.
- **Invest if:** it passes that, then an SPRT.
- **Prior art:** reductions by static value are standard; ProbCut regresses deep results on shallow
  ones. Using audited random reductions as the fitting signal is the part not found. Underexplored
  combination.

### 4.3 Engineering defects and fixes found on the way (not research, probably worth more)

- **False mated scores.** [Code, checked by me] Futility and losing-capture pruning lack the "best
  score is not already mated" guard that late move pruning has. A reviewer found 49 of 70 checked mated
  scores returned after such a skip were false. Returning the fail-low bound instead of a mated score
  stopped them at no node cost. Not match-tested.
- **Correction history is saturated.** [Measured] It reads its 32 cp cap on 66% of lookups (55% with
  Empyrean I) and lowers the search's bound errors by only 4.5 to 11%. Your recorded order already has
  an on/off test and a repair (#267) second. It feeds the static value that the section 3 rule compares
  with alpha, so screen that rule again after any change to it.
- **Fifty-move guard.** [Measured] Near the limit the table stores nothing, and reverse futility is off
  too. At clock 75, fixed depth 11, queen against rook took 16 to 18 times the nodes it takes at clock
  0, and bishop and knight mate 4 to 5 times (two runs on different positions). A clock bucket or a
  move-only store fixes the table part; a more elaborate proof-carrying version lost to the bucket.
- **Lazy accumulator updates.** Same tree, so judged by speed alone. First count how many updates are
  never read; build it if at least a quarter.
- **A replay screen for stop rules.** Exact from a fresh state. Use it only to reject rules, never to
  accept them.
- **A data gate.** Train also on quiet continuations of rows the filter drops (capture-best, in-check).
  One shard, CPU only, before any training.

## 5. Highest upside, lowest odds: reusing refutations

This is the direction with the largest theoretical upside I found, and it currently fails by a wide
margin.

- **Insight:** a refutation depends on a few squares. A SAT solver stores why a branch failed and
  applies it wherever the reason still holds. A chess search could store "reply r refutes while these
  squares stay as they are" and skip the re-search in sibling positions.
- **Limitation:** [Code] Vex reuses what it proved only for the exact position, or through coarse history
  and correction features.
- **Why the upside is large:** [First principles] in a minimal tree, if only a fraction φ of sibling
  subtrees needed a real search, the leading term b^(d/2) becomes (φb)^(d/2): for φ = 0.5 at depth 20,
  about a thousandfold. That needs lemmas reliable deep in the tree.
- **Algorithm and data:**

```
on a fail-low of move m (the reply line r refutes it):
    F = squares the refutation depends on
    store lemma (r, F, pieces on F, value margin, depth), indexed by the reply
before searching a sibling move m2:
    if some lemma's pieces on F are unchanged and its reply is legal:
        all-nodes: skip m2 and search a sample of skips anyway
        cut nodes: try the lemma's reply first
    if a sampled skip raises alpha: widen F by the squares that differ, or retire the lemma
```

- **Cost:** a few 64-bit operations per candidate and a store much smaller than the hash table. Not
  benchmarked.
- **What was measured:** the signal is real. With the footprint condition, moves predicted to fail
  raise alpha 9 to 29 times less often than comparable moves, against 1.1 to 1.4 times without it. The
  ratios rest on only 8 to 39 raising moves, so read them as rough. Lemmas from other nodes are still
  0.7 to 0.85% wrong while covering about 3% of moves, where the proposer's own bar is 0.05% at 20%.
- **Why it fails:** [Known pattern] clause learning is sound because a learned clause is implied. A
  depth-limited value is an estimate, so reusing it prunes on an estimate, and one wrong lemma is reused
  at every node whose squares match. With an evaluator that reads the whole board, no small set of
  squares fixes a leaf value [First principles].
- **Strongest competitor:** killer and countermove ordering, continuation history and the hash table,
  which generalise statistically at almost no cost.
- **Opponent:** a long-range motive outside every stored square.
- **Cheapest falsification:** two rounds of counterexample refinement in observe mode, CPU only. Accept
  only if the raise rate falls below 0.05% at 20% coverage on positions not used for refining.
- **Invest if:** it passes that, then shows a fixed-node gain beyond its interval.
- **Prior art:** this is old. Adelson-Velsky, Arlazarov and Donskoy's method of analogies (1975; paper
  not accessible) and Berliner's CAPS stored refutations with their environments and widened them on
  failure; Berliner later called CAPS's causality facility "a dead end". Lazy explanation-based learning
  (Tadepalli, 1989) repaired over-general chess plans from counterexamples. Sound versions exist where
  search proves its values: relevance-zone tables in Go (about 4.6 times fewer nodes on life-and-death
  sets) and proof simulation in tsume-shogi (Kawano). In chess that covers only mate and tablebase
  lines. What differs here is only the detail: measured footprint conditions on depth-limited values,
  which matters only if they can be made reliable. Speculative.

Worth a few days of observe-mode work, not more.

## 6. Other unconventional ideas, currently failing

### A teacher on the idle GPU

A GPU cannot answer an alpha-beta search node by node, but it could label a few hundred to a thousand
positions from the current tree and fit a correction to the small network's output layer, used
afterwards at no cost per node.

```
search thread:   eval(x) = (w0 + dw) . phi(x)      // phi: the accumulator, already computed
                 pushes sampled positions to a ring buffer
teacher thread:  batches to a large network on the GPU; y = calibrate(T(x)) - w0 . phi(x)
                 ridge update A += phi phi', b += y phi; dw = solve(A, b), clipped
                 swap dw between iterations, bump the eval generation
```

The first estimate, 17 to 18% of the gap between Empyrean I and a stronger teacher predictable from
earlier leaves of the same tree, came from a nearest-neighbour model, not from this design. The reviewer
ran the design's linear fit [Measured, proxy teacher]. A per-search fit was only 3% better than one
offline refit on other trees, which alone removed 36% of the gap. Stacking the two added 14% over the
offline refit (an upper estimate), and moves did not improve. So the GPU is better spent training
offline. No engine was found that updates NNUE weights from a stronger network during play (search
only); the pieces come from online distillation for video (JITNet) and online fine-tuning in a Go solver
(Wu and others, NeurIPS 2023).

### A fortress prover beside the search

"The defender can hold forever" is a greatest fixed point, which a depth-limited minimax with a
heuristic cannot establish and a small safety-game solver can, with a certificate that a second pass can
check. [Measured] The exact form proved classic blockades in under a second (2,686 to 33,696 states), a
new capability. The faster abstracted form is unsound (a counterexample was found), the pattern-matching
form ignores en passant, and on 234 fresh blocked positions from games nothing was certified. At most an
offline analysis tool.

## 7. Can these combine into a new engine?

**The ambitious architecture I could construct** treats every search shortcut as a bet to be priced,
audited and backed: audit-fitted gates price the bets, spare cores audit them, a GPU teacher improves
the evaluation they rest on, a proof channel covers mates and fortresses, and a root controller spends
nodes where the decision is uncertain.

Do not build it. Its parts were tested separately: the gates reduce to ordinary pruning or small
savings; auditor threads gave no gain (the one positive vanished on 600 new positions, and idle helper
time must be charged); the teacher picked no better moves; the provers changed no result; the
value-of-information root controller was worse than plain Vex. Combining parts that do not work alone
adds interactions, not strength. These should stay independent experiments.

**The strongest architecture I can defend** is not new:

1. **Evaluator track.** Make the network path the development line. Width and buckets are already tried:
   your `s512_base` beats Empyrean I by about 100 Elo in self-play, `h512_s8_a` beats `s512_base` by
   19, and `h512_s8_a` fails your production screening (two short mates and played endgames). So the
   nearest step is getting a 512-wide network through screening, then far more data (at least a billion
   positions), then a larger net. Leorik's network, the same size as Empyrean I, gained +446 over
   Classical inside Vex against Empyrean I's +312. Those were separate matches that do not compare the two
   directly, and Leorik's net has slightly higher error against Stockfish labels, so data and training
   choices may matter as much as size, and that error may not rank networks trained on different data.
   The data source (Lc0-derived under ODbL, or your own search labels) is your decision. Compare offline
   gains against material rescaling alone, which by itself removes about 3% of Empyrean I's error.
2. **Search track**, one tested change at a time: the rule in section 3, then continuation and capture
   history, history terms in pruning and reductions, internal iterative reductions, ProbCut, and a table
   in quiescence. [Code] None of continuation history, capture history, internal iterative reductions,
   ProbCut or a quiescence table exists in Vex today.
3. **Correctness track:** the mated-score guard and the fifty-move store.
4. **Runtime track:** lazy accumulator updates; repair and measure Lazy SMP before any multi-thread
   claim.
5. **Instrument track:** segmented SPRT; node counts and mate screens only to reject; more testing
   hardware if you can get it.

Interactions to plan for:

- A network default changes the static value's scale, so every margin built on it (reverse futility,
  futility, the new rule) must be refitted. Constants tuned on Classical are partly repeated.
- Continuation history changes move order, and with it which moves count as late.
- Any online change to the evaluator shifts the inputs of rules fitted on static values.
- Rules that decide after making a move pay for the accumulator update; lazy updates win part back.
- Any parallel design must be charged for idle threads. Without that charge, one design led on mates 22
  to 3; with it, the same design lost 2 to 18.

## 8. Cheap ways to reject ideas, and what none of them can do

- Perft and identity checks for correctness.
- Node counts to a fixed depth and mate suites: reject bad pruning. They cannot accept anything.
- Know what a count counts. The same change showed 16% fewer search calls, no fewer reported nodes and
  about 10% less time.
- Ablate the simplest version of a rule before believing its parameters. The 40 cp per ply looked like
  the mechanism and was inert for tree size.
- Fixed-node move-quality tests: too coarse to see a benefit, useful only to catch gross harm. Tripling
  the nodes reads as only +0.0019 expected score per move.
- No games-free screen for search changes held up: a proposed panel read your +51.5 Elo reverse
  futility change as the worst of 15. The bench node count gets 7 of 9 signs right.
- **Games remain the only judge of strength.**

## 9. Rejected and surviving hypotheses

| ID | Idea | Verdict | Decisive reason |
|---|---|---|---|
| AL-H1 | Calibrate selectivity on verification searches | Promising | Reduces to a static-value gate on late moves (sections 2, 3) |
| DT-H2 | Price-of-error selectivity from audits | Promising | Trees shrink, quality not shown; per-node cost unmeasured |
| AB-H1 | Learned risk quantile for reverse futility | Promising | 5% over the best hand margin (4.1) |
| SO1-2 | Reduce by measured risk | Promising | Small, tactical only (4.2) |
| RV-H3 | Stop rules by exact replay | Promising | Rejection screen only |
| HW-H3 | Trace replay as a screen | Split | Ranks tree sizes; gives no sign for strength |
| ML-H3 | Learned, audited reverse futility | Weak | In-search audits too rare; misses a quiet mate |
| OF-H2 | Error-budgeted pruning with live audits | Weak | About 5 events per search |
| CO-H2 | Prune on predicted outcomes | Weak | Threat terms give 6 to 7% of the tree |
| AL-H3 | Price errors by consequence | Weak | Nothing predictable beyond depth |
| DT-H3 | From-to head on the accumulator | Weak | Accumulator probes added nothing three times |
| S1 | Censored quantile heads (mine) | Flawed | 2.4% of records where decisions are made; miscalibrated at 5 of 6 depths |
| ML-H1 | Tree-adaptive network head | Flawed | Gain measured on its own target; 16% worse against an independent search |
| CO-H3 | Correction memory keyed on the network | Weak | Published technique, low value |
| ML-H2 | Distil a teacher while playing | Weak | No better moves (section 6) |
| HW-H1 | GPU rewrites output weights live | Weak | Same test |
| OF-H1 | Transient teacher specialisation | Weak | Same test |
| CO-H1 | Small network as cache of a large one | Weak | Same test |
| DT-H1 | Skeptic threads | Weak | Positive vanished on 600 new positions |
| AL-H2 | Auditor threads | Weak | No gain over Lazy SMP; the auditor cleared 12% of its queue |
| OF-H3 | Optimistic pruning, verified later | Flawed | The veto fired 0 times in 24.4 million prunes |
| RV-H1 | Placebo-calibrated screening | Flawed | Cannot measure a false discovery rate at its size |
| RV-H2 | Size tests by value of information | Weak | Safe form trades recall for games |
| RV-H4 | Large cached-label move panel | Flawed | +51.5 Elo change read as worst of 15 |
| HW-H2 | Proof channel on spare capacity | Weak | 8 to 12 extra mates solved, none changing a result |
| SF-H1 | Fortress certificates | Flawed | Unsound abstraction; 0 of 234 certified |
| SF-H2 | Certificate patterns | Flawed | Ignores en passant and castling |
| SF-H4 | Search irreversible moves, solve the rest | Weak | Heuristic exits destroy exactness |
| FR-H1 | Refutation footprint features | Weak | Passed offline, failed the search test |
| SO2-2 | Footprint independence | Weak | A third of FR-H1's signal |
| FR-H2 | Conflict-driven alpha-beta | Weak | Section 5 |
| FR-H3 | Proof-carrying fifty-move bounds | Weak | Loses to a clock bucket |
| AB-H3 | Reach certificates | Weak | Same |
| AB-H2 | Value-of-information root controller | Flawed | Worse than plain Vex at 100k nodes |
| SF-H3 | Second evaluator as time signal | Weak | Free signals do as well |
| SO1-3 | GPU policy as root effort prior | Weak | An 8x-node oracle prior did not clearly beat plain Vex |
| GE-1 | Train on positions along each analysis line | Weak | 3.77 positions are worth about 1.24 |
| GE-2 | Exchange-neutral labels | Weak | Threats persist after the exchange |
| GE-3 | Piece-square cuts before the network | Flawed | Mates fell from 1,024 to 1,011 |
| GO-1 | Root-conditioned output layer | Weak | The gain is material rescaling |
| SO2-1 | Self-refitting output head | Weak | No teacher in play; no better moves |
| SO1-1 | Ranked audit re-search pass | Flawed | Decisions unchanged on 1,200 new positions |
| SO2-3 | Pruning priced by subtree cost | Flawed | Loses mates |

Notes: AL algorithms, DT decision theory, AB abandoned ideas, RV research velocity, HW hardware, ML
machine learning, OF other fields, CO contrarian, SF strategic frontier, FR formal reasoning, GE and GO
gap inventors, SO1 and SO2 the two investigators who saw code but no documents, S1 mine.

## 10. Novelty, convergence and sources

- **No mechanism here is verified novel.** The section 3 rule and AL-H1's reduction terms are
  established Stockfish technique. The lemma ideas revive the method of analogies and CAPS. The others
  are underexplored combinations or speculative. Not finding prior work does not show there is none.
- **Agreement between investigators was not independent support.** Agents given no information about
  Vex proposed learned selectivity, teacher distillation, online adaptation and research tooling
  unprompted, so those reflect the model. Fortress, root-control and clock ideas came from your project
  records. All ten main inventors had zero offline training-data ideas, although your records name the
  evaluator as the largest lever: the shared summaries steered them away. Two extra inventors were added
  for that gap.
- **Not reached:** the old Computer Chess Club archive (redirects away), old University of Alberta
  pages, two hosts with certificate errors, a rate-limited paper index, `training.lczero.org`,
  `stockfishchess.org`, Wikipedia and a few rating-list sites. Anything marked "search only" was not
  read.

## 11. How the research was done

**Structure.** Seven custom workflows, 47 agent runs, plus one web-page fetch helper.

1. Investigate, then invent: 4 investigators (search and runtime, evaluation and training, project
   history, new probes of the engine), then 10 inventors with different lenses, blind to each other.
2. Convergence test and gaps: 3 agents with no Vex information, 2 with a copy of the code and no
   documents, 2 data-side inventors and 1 blind classifier.
3. Prior art: 5 idea families.
4. Adversarial review: eight reviewers (selectivity, adaptation, parallel, methodology, exact methods,
   root decisions, evaluation, audit), with acceptance criteria written before results.
5. A gap analysis against Stockfish and Lc0.
6. A red team of this report. It found ten problems, among them that the per-ply margin in my first
   experiment did nothing for the saving and that I had left out your +67 result against chess22k. All are
   corrected.
7. A last check of my own, which changed section 3: your tactical screen, the bench and alternating
   timings on scratch builds of the rule. It also showed that the draft named the wrong match test,
   overstated the time the rule saves and misdescribed which work it saves.

**Models and effort** (from the session transcripts). Every research, invention, criticism, synthesis
and orchestration turn ran `claude-sonnet-5-6` at `max` effort (6,892 turns as of 03:50 UTC). The fetch
helper ran `claude-haiku-5-5` at `medium` for 2 turns, only to read a page. I saw no substitutions or
fallbacks.

**Usage.** [Removed for publication: account, usage and environment details.]

**Deviations you should know about:**

- An evaluation agent started labelling 200,000 positions with Stockfish, bulk generation you had not
  authorised. The usage limit stopped it at 567 positions.
- A code-only agent computed 217,009 Stockfish static evaluations, about ten times its 20,000 cap, and
  used 20,000 of them.
- Before your authorisation, two inventors fitted small neural networks on scratch data and some agents
  fitted other small models, against their instructions. Later fits were CPU-only and small, under your
  authorisation. No shipped or production network was touched.
- One agent created an empty stray file (`d8.tsv`) in the repository and removed it. The working tree is
  clean at 96e180d. Nothing was committed, pushed or filed, no match was launched and your trainer was
  not run.
- [Removed for publication: account, usage and environment details.]

**Limits of the setup.** One shared cloud container with four cores, up to eight agents at a time in a
workflow, so results rest on fixed budgets. The timings in section 3 are indicative only. **What needs
your hardware:** native time to depth, any SPRT, and GPU latency.

## 12. Open questions

1. Does the section 3 rule pass your gain test, and does it hold at longer time controls?
2. Does it survive continuation history, which changes which moves come late?
3. How much of the per-node gap is evaluation and how much search? Against chess22k the evaluator closed
   all of it; against Stockfish on mates the search gap is large. Comparing node counts cannot split them.
4. Can a 512-wide network pass your production screening, and does a larger one on more data keep within
   about twice today's time to depth?
5. Can refutation reuse be made reliable enough at all (0.05% wrong at 20% coverage)?

## 13. What could materially change Vex's trajectory

Not an invention from this investigation. My honest assessment [Assumed, from your records and public
sources] is that three things would:

1. **A trained network as the default, on far more data.** About 100 Elo of further headroom is already
   shown in self-play by your research networks; getting a 512-wide one through screening is the nearest
   large step.
   Billions of positions instead of 254 million is the next. Deciding the default early matters, because
   every search margin gets tuned around it.
2. **More testing hardware.** At about 1,500 games an hour every idea waits, and your protocol puts a
   3 Elo refinement at about 27,000 games, most of a day. This sets how many search or evaluation ideas
   get decided at all. An open project with contributed test hardware, Reckless, lists within 16 points of
   Stockfish 19 on one rating list (lists of different dates), which suggests contributed testing moves
   the ceiling.
3. **The standard search stack**, one tested step at a time.

Calvin, a Java engine by one author, reports going from about 3011 to 3618 on the CCRL Blitz list
between July 2024 and May 2025 (self-reported). On that evidence I think one developer with continuous
testing can reach about 3,500.

What would not: a native rewrite (bounded near +125), more threads on one machine for play at one
thread, or more work on the handcrafted evaluator.

Reaching Stockfish or Lc0 is not a one-developer goal as things stand. It needs training data in the
hundreds of billions of positions and roughly a thousand times one desktop's testing capacity, while the
target improves every release. Reproducing Lc0's training on an RTX 4060 is impossible. The "about 900
Elo behind Stockfish" figure rests on chains of rating lists; no game against Stockfish is on record,
and on a direct-play scale the distance is probably larger.
