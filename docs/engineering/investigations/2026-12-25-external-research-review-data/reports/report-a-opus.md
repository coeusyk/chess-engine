> **Preserved source, not a Vex decision.** Report A of the review in [2026-12-25-external-research-review.md](../../2026-12-25-external-research-review.md), written by a cloud research run led by Opus 5.6 (24 December 2026). Baseline `96e180d`. It is kept in the words of its author, including "I" and "you". Only account, usage and environment details were removed. Original SHA-256 `4804e6f9be81ef49e24571b95bb94e0147d09953327edc83750cf09180b02947`. Several statements in it were corrected or could not be confirmed: read the review first.

# Vex: what could change its trajectory

Research report, 24 December 2026. Baseline `develop` 96e180d, read only.

Terms. **Loss**: win probability given away by the chosen move, in thousandths, graded by a stronger engine (the *grader*). **Visit**: one entry of Vex's search (what `go nodes` counts). **Evaluation**: one run of a policy/value network. Brackets are 95% intervals. *Exploratory* means I had not fixed the criterion before looking. Where a statement is not a measurement I say so: *first principles*, *known pattern* or *known failure*, *context-dependent*.

## In brief

**Verdict on the present direction: promising but incomplete.** Vex is a sound engine and an unusually good laboratory. More search around its own evaluator will not reach Stockfish or Leela.

**What is wrong.** Every part of Vex asks the same judge, and that judge can hardly tell one quiet move from another.

**Why it fails.** Converted from move quality at equal nodes, Vex is about 580 to 660 Elo behind Stockfish 19. Ratings from timed games say about 825. Both engines run at about the same speed on your machine, so speed is not the reason. Priced at your own 123 Elo per doubling, a Java search 1.3 times faster is worth 47, a native port 94 to 123 and spending the unused clock 17 (first principles).

**Improved direction**, by how sure I am. All of it is offline evidence. No game has been played.
1. **Hire a second judge of another kind.** Two tests had their criteria fixed in advance and used two graders each. One look at a small public network improves alpha-beta's choice at the root without a single extra node. And 400 evaluations of the same network, searched its own way, choose better moves than Vex with a million visits. At that point alpha-beta adds nothing measurable. The catch is time: a million visits take about 0.7 seconds on your machine, 400 evaluations took 1.3 to 3 seconds on my cloud core. So this road needs your graphics card. The arithmetic says it should fit (section 4.2), but I could not measure it.
2. **Prove, do not search, what your release rules demand.** Both checks that stopped your strongest network are exact problems: two short mates, and three won endings that all have four men. Small exact modules could answer both, and strength you have already measured would get a second chance to ship. So far the prover has run on mate positions only, and the tables not at all.
3. **Teach a network where Vex is wrong, not what is good.** The largest upside and the weakest case: the one cheap test I could run failed (section 4.4).

**First experiment** (section 8): a match at fixed work that needs no code, lc0 with 400 nodes per move against Vex with a million. It tests the largest claim here and my offline measure at once.

**Open questions.** Does a lower offline loss mean more points in games? My yardstick is not validated against your match record (section 2), so nothing new here carries an Elo claim. And which goal do you have: the best processor engine that is still Vex, or the strongest player your computer can host? The answer decides who should lead.

## 1. Strongest insight

**A deeper search asks the same judge again. Alpha-beta can hear a different judge for free, and there is a point where that judge should take over.**

*The same judge.* Among root moves within 5 points of win probability of the best, 71% of Vex's error at 10,000 visits per move is already there at 2,000. The deep search contains its own shallow self: the test ratio is 1.01 [.87, 1.14], and 1 means that blending the two gains nothing. Two networks of Empyrean's shape, trained by different people on unrelated data, make much the same errors (correlation .83). More search still helps (about 11% less loss per doubling of visits). It just never brings a second opinion.

*For free.* Alpha-beta never asks how good a move is, only whether it beats the best so far. So a second judge's opinion about the root moves can go straight into that comparison. Give every root move m a price c(m) that grows as the second judge likes it less, and search m against a window shifted by c(m). One ordinary search then picks the best value(m) - c(m), exactly so if nothing were pruned. No node is added, and no deep value is replaced by a shallow one.

As second judge I used one evaluation of a small public Leela network (15 blocks, 192 filters), move probabilities only.

| Test at 64,000 visits, 1,931 fresh positions, 623 moves changed | Grader Stockfish 19 | Grader Stockfish 12 |
|---|---|---|
| **Price against no price (primary)** | **3.6 less loss [1.6, 5.6]** | **5.0 [2.8, 7.3]** |
| The same network used only to order the moves | 0.3 [-1.4, 2.1] | 0.3 [-1.7, 2.2] |
| Price at 256,000 visits (962 positions) | 5.0 [2.5, 7.6] | 5.8 [3.1, 8.7] |
| For comparison: a million visits instead of 256,000, no price (the same 962) | 3.9 [1.5, 6.4] | 3.2 [0.7, 5.9] |

The effect appeared a third time on 5,711 more positions, where every move got its own 2,000-visit search: one look cut the loss from 40.0 to 26.8 (difference 13.2 [11.7, 14.7], grader Stockfish 19 only).

An independent critic, another agent, recomputed the first line with separate code and added a third grader without any network, Stockfish 11, on 200 of the changed positions. Per changed position it sees a gain of 8.6 [-2.6, 19.8], where the first two graders see 10.4 and 10.9. That is about 3 per position. Same sign, not resolved.

*The takeover.* I expected the two judges to stay partners as the second one grew. They do not. At 16 evaluations the two are equally strong and each still improves the other. At 400 alpha-beta has nothing left to add (section 4.2).

*Novelty.* The parts are old. A program played by an ordered list of root moves in 1972, and shifting root windows was proposed in 1997 ([Oracle page](https://www.chessprogramming.org/Oracle)). Adding a network's opinion to an alpha-beta score was proposed in [2019](https://groups.google.com/g/lczero/c/8SNG7WNp1-Y). I found no controlled measurement of a learned policy used this way, and no measured point where the lead should change. That is absence of evidence, not proof. Class: underexplored combination.

## 2. How far to trust these numbers

- **My yardstick is not validated.** It gives no firm difference between Empyrean I and another author's network of the same shape (-1.7 [-4.1, +0.6]). Their old results against Classical are 134 Elo apart, but the two never met, so this decides nothing. A critic planted a defect that your record puts at -127 Elo (100 games). Outside labels did not show it on 420 positions at 50,000 nodes, though the interval still allows it. Your own rule fits: offline error can reject, it cannot promise Elo (#469).
- **The graders are related.** Stockfish's networks are [trained on data from the Leela project](https://github.com/official-stockfish/Stockfish#acknowledgements). That is why every main result needed a second grader, and the large one a third without any network.
- **Two of the nine inventors found no gain from a policy at the root** on 122 and 165 positions. One of them used a handicap much like my price and measured 3.8 more loss [-3.5, 12.6] at 60,000 visits. The samples are small, but they count against the result.
- **The second confirmation used 962 of the same 1,931 positions.** The searches compared there were new, the positions were not.
- **The positions are selected**: within 400 cp of level (600 for positions from games), mostly not in check. Won and lost positions are not covered.
- Everything ran on a busy four-core cloud machine with fixed work, one thread per search. Nothing here is a speed claim.

## 3. What limits Vex

| Question | Finding |
|---|---|
| What closes the gap? | At 64,000 nodes Stockfish's evaluation inside Vex's search closes 53 to 61% of it. Stockfish's search around Empyrean I closes 27 to 37% |
| What does the evaluator lack? | Share of variance explained between quiet moves of one position: Classical 0, Empyrean I .08, Stockfish 19 .35, one evaluation of the small Leela network .57 |
| Where are points lost? | A fifth of the positions holds 84% of the loss. At depth 12, 54% of the worse choices are near ties, within 25 cp by Vex's own scores |
| Can the search know where it is wrong? | Barely. Its own change of mind finds costly moves with an AUC of .65 (.5 is guessing), one look at the policy network .67, 1,600 evaluations .82 |
| What is idle? | The graphics card, and seven cores. Your last match of two threads against one gave -8 ± 16 Elo (1,009 games, April 2026). Eight threads were never tested |
| What can the laboratory decide? | A true +5 Elo needs 13 hours of games, +2 needs 83 |
| Why did strong networks fail to ship? | Pruning hid two short mates, and your analysis found no margin that covers both. Three won endings slipped. Empyrean I also broke the memory limit |

## 4. Four proposals

Each has an upside, a chance and a cost. The chances are my judgement, not measurements.

### 4.1 Price the root moves with one look from another kind of network

**Verdict: promising but incomplete. Confirmed offline, never played.**

- **Limitation it addresses.** Vex's evaluator explains .08 of the difference between quiet moves. The gain sits in quiet choices: 4.2 [1.9, 6.7] and 6.0 [3.4, 8.7] when Vex's own move is quiet, nothing measurable when it is a capture, check or promotion.
- **Algorithm.** One array of at most 256 prices per root, filled by an adviser outside `engine-core`.

```
on "go":   ask the adviser for p[m]; never wait for the answer
before each iteration, if the answer is there:
    price[m] = min(152 cp, 20 cp * ln((p_max + .0005) / (p[m] + .0005)))
root move m with window (a, b), also in the zero-window search and both re-searches:
    if m gives a mate, tablebase or rule-draw score: price = 0
    v = -search(child, -(b + price[m]), -(a + price[m])) - price[m]
to the GUI, the clock and adjudication: report v + price[m]
```

  The exemption and the last line are repairs the critics asked for. The confirmed test ran without them.

- **Cost.** One evaluation per move, 637 million multiply-adds. It took 7.4 ms on a contended cloud core. On an idle core or the card it costs the search nothing. The network file is 18.6 MB. An adviser process needs more memory than that (not measured), so expect it to break your 30.52 MiB limit for the default and to stay optional. Whose engine it then is, is your decision: on 17 December you kept a borrowed network as a measuring instrument and left its use in a release open. Part of the judgement here would be Leela's.
- **Why it can survive the cost.** It adds no node. Its price is one evaluation per move, not one per position.
- **Strongest rivals.** Four times the visits: no better on the same positions, but that comparison is itself wide. A frontier evaluator: with Stockfish 19's evaluation inside Vex, an inventor's version of the gain shrank from 7.7 to 2.8 [0.5, 5.3] at 16,000 visits. So this is worth most now and less later.
- **Most likely failure.** Offline loss does not turn into points. Next: harm to tactics. The critic's mate test failed its written criterion (7 mates lost, 6 gained of 1,928), but shuffled prices, a control added afterwards, failed it too (6 lost, 9 gained). One clear counterexample exists. In the Lasker-Reichhelm pawn ending Vex finds the only winning king move at a million visits. With the price it never plays it, up to 4 million: the search sees 30 cp, the price is 150. So the price should be off in pawn endings, which is untested.
- **How an opponent exploits it.** The network is public. Someone can look for positions where the right move is ugly to it. With an artificially blind prior the critic raised lost mates from 7 to 28. A disliked move also pays twice, because the shifted window makes reverse futility cut it sooner.
- **Smallest falsifier and next step.** Steps 1 and 4 of section 8. More investment only if step 4 passes.
- **Novelty.** Underexplored combination (section 1).
- **Upside** modest and bounded by one look. **Chance** about even that it passes a [0, 10] test. **Cost** about 30 lines at the root plus an adviser process.

### 4.2 Let the second judge search, and hand over the lead when it is good enough

**Verdict: the finding is strong offline. Its natural end point is an established design, Leela's.**

- **Insight.** One look at the network is an adviser. A few hundred looks, spent by the network's own best-first search, are a better player than Vex with a million visits. In between the two are partners. So the question is not "alpha-beta or network", but at which budget the lead changes hands. That point can be measured.
- **Limitation it addresses.** During a game the card is idle, and so are seven cores when one thread is used. Helper threads ask the same judge, and two of them gave -8 ± 16 Elo in your last match on record.
- **Evidence.** 962 of the 1,931 fresh positions. First the comparisons whose criteria I fixed before running them. The reference is alpha-beta with a million visits, about four times a 5+0.05 move.

| Comparison | Grader Stockfish 19 | Grader Stockfish 12 | Outcome by the fixed rule |
|---|---|---|---|
| Network alone, 400 evaluations, against alpha-beta with 1,000,000 visits | 6.8 less loss [4.2, 9.4] | 8.2 [5.0, 11.3] | **passed**. Stockfish 11 agrees: 5.1 [0.7, 9.5] |
| Alpha-beta with 256,000 visits, priced by 100 evaluations, against 1,000,000 visits | 4.0 [1.6, 6.4] | 5.1 [2.2, 7.9] | **passed**. Stockfish 11: 1.8 [-1.7, 5.5] |
| Adding alpha-beta to 400 evaluations | 0.9 [-0.2, 2.1] | 0.3 [-0.9, 1.5] | alpha-beta is **redundant** |

  Then the handover itself. Alpha-beta has 256,000 visits. The rows for 1 and 16 are exploratory. Figures are for the two graders.

| Evaluations | What the network adds to alpha-beta | What alpha-beta adds to the network |
|---|---|---|
| 1 | 5.0 and 5.8 | 17.7 and 17.7 |
| 16 | 5.6 and 7.0 | 5.1 and 5.1 |
| 100 | 7.9 and 8.3 | 1.7 and 1.2, not shown |
| 400 | 11.6 and 11.6 | 0.9 and 0.3, gone |

  Every figure without a remark has an interval above zero under both graders. At 16 evaluations the two play equally well alone (difference 0.5 [-2.8, 3.7] and 1.9 [-1.7, 5.5]), and each improves the other by about 5. **The gain over the better of the two is about 5 at 1 and at 16 evaluations, below 2 at 100, and gone at 400.**

- **Algorithm.** Vex counts how many evaluations it can get per move.

```
N = evaluations expected before the clock stops
N up to about 16:    alpha-beta leads; prices as in 4.1, from
                     p[m] = (visits[m] + prior[m]) / (N + 1)
N from about 100:    the network's search leads; alpha-beta only feeds the referee (4.3):
                     a mate, a table result or a rule draw overrides the network
in between:          the handover, to be measured on the real machine
```

- **Cost and hardware.** One evaluation took 7.4 ms on a contended cloud core, 3.2 ms per position in batches of 64. So one spare core gives roughly 16 evaluations in a 5+0.05 move, and seven cores at best about 120 (first principles). A card has to work in batches, and my confirmed runs did not. So I repeated the search with the real lc0 program and batches of up to 32, on the 400 positions I had used for development (exploratory). 400 evaluations needed about 20 round trips to the network. The loss was 15.5, against 14.8 with one evaluation at a time (difference 0.7 [-1.4, 3.4]) and 20.6 for Vex with a million visits. To fit into a 0.13 s move, your card needs about 3,000 evaluations per second in batches of about 20 (first principles). I found no figure for an RTX 4060. A weaker card, the GTX 1650 Super, was [measured](https://talkchess.com/viewtopic.php?p=877534) at 8,502 per second on a network about twice as heavy, in larger batches. So it is plausible and not shown.
- **Why it can survive the cost.** It uses hardware that is idle now.
- **Strongest rival.** lc0 itself. This is its design, with a referee. On a processor the rival is eight helper threads.
- **Most likely failure.** Averages miss short forced lines (known failure). On 199 mates in 2 or 3 the network's search with 400 evaluations kept a forced mate in 181 and gave the win away in 5. Alpha-beta with 64,000 visits kept 193 and gave away none, which my fixed rule calls undecided. With 256,000 visits it kept 196, a clear difference (p .0007), though not a comparison I had fixed in advance.
- **Exploit.** Sharp lines with a single refutation, where visit shares lag behind.
- **Smallest falsifier.** Steps 1 and 3 of section 8. More investment only if lc0 wins both.
- **Prior art.** The network-led engine is established (known pattern: AlphaZero, Leela). Hybrids have a discouraging history: [Scorpio](https://talkchess.com/viewtopic.php?t=69815) feeds alpha-beta scores into a network search, [LeelaFish](https://talkchess.com/viewtopic.php?t=69958) gained about 40 Elo in one user's uncontrolled test, and a [filter hybrid](https://github.com/benblack769/lc0-stockfish-hybrid) lost to plain lc0 "very consistently". I found no report of how strong each part was alone at its budget, so these results cannot be set against mine. A measured handover point I have not found elsewhere.
- **Upside** the largest of anything measured here. **Chance** high that the network leads on your card, low that a self-written version beats lc0. **Cost** weeks if Vex drives an external network process, months for an own search.

### 4.3 Take proof out of the player

**Verdict: promising but incomplete. Adds no strength by itself; it lets strength you have measured ship.**

- **Insight.** One set of pruning rules has two jobs: choose well on average, and never miss a short proof. The first needs unsound cuts, the second forbids them. Your own analysis found no margin that covers both refused mates. So split the jobs.
- **Limitation.** Phase 25 ended without a new default. `h512_s8_a` finds more recorded mates than Classical (775 against 729 of 1,049) and was refused for `mates-60` and `mirror-4`, which it still misses at 10 million nodes, and for won endings (6 of 9 kept, Classical 8).
- **What is new in the evidence.**
  - A 90-line prover solves both mates in 663 and 3,351 moves made. A critic walked the proof trees with separate code.
  - It solves 88 of 95 short mates that a network had missed, on 5% of a million-node budget, and 54 on 1%. Ordinary search without pruning solves 40 and 23. In bullet 1% is too little: 18 of the 60 mates known from your records.
  - All three wins that `h512_s8_a` let slip have **four men**: `mate-knbk`, `queen-knight-pawn` and `imbalance-saavedra`. Four-man tables answer them exactly. (This is not the four-man rule you closed on 23 December: that one trusted Classical's judgement, this one uses exact results.) Classical itself fails 22 of 150 difficult four-man wins, so it is not a safe reference there.
  - For Empyrean I, the mate blindness does not hide a wider one. On 100 real positions with one quiet winning move that is not mate, Classical solves 89 and Empyrean I 99 at a million nodes.
- **Algorithm.** A proof-number search for mates in 1 to 3, over all moves and all replies, in its own table. (Both refused mates begin with a quiet move, so a search over checks alone would miss them.) It runs on 1% of the budget. A trigger (king exposed, few replies) could raise that to 5%, which is untested. Before the root plays the move, it walks the small proof tree on the real board, with the clock and the game history, and rejects the proof if any node is a draw by rule. Four-man positions are read from tables at the root and at captures. Only exact results may override the player.
- **What went wrong first.** The inventor's version called a mate where the fifty-move rule gave a draw. That is why every proof is walked again on the real board. The trees are tiny: 3 defender positions and 7 mates for `mates-60`.
- **Cost.** 1% of the budget is about 1.8 Elo at your 123 Elo per doubling. Four-man tables: size not verified. The general table format is #524, which you deferred.
- **Rivals.** Relax the pruning margins: your project tried two corrections, and both lost other short mates on new positions. Stockfish keeps a depth limit on one rule only "for mate finding". Mate threads and tablebases are established; the release contract is the only new part.
- **Most likely failure.** It removes these vetoes and not the others. The memory rule stays (Empyrean I needs 53.3 MiB more than Classical, 30.52 are allowed; `h512_s8_a` was never measured). Mates in 4 and longer stay mostly open: the prover found 1 of 45.
- **Exploit.** Quiet mating nets just past the prover's class.
- **Falsifier.** No games: every recorded gate, 10,000 quiet positions, positions at clock 95 and above, repeated histories. One false proof kills it. So does an average cost above 2%.
- **More investment** if all recorded gates pass. Then you decide whether gates apply to the pair. This does not reopen the closed qualification: it would be a new candidate and must pass every cancelled stage.
- **Upside** the strength behind the gate, measured in your own matches (Empyrean I +312 against Classical; `s512_base` and `h512_s8_a` each ahead of the network before it). **Chance** high for the mates and four-man endings, low that nothing else blocks. **Cost** small, days not months.

### 4.4 Highest upside: a network trained on this engine's own mistakes

**Verdict: speculative. The largest upside here, and its first cheap test failed.**

- **Insight.** Every public policy network is trained to say which move is best. At Vex's root the useful question is another one: *where is this search wrong?* Put the engine's own values into the loss as a fixed offset. Then the gradient disappears wherever the engine is already right, and all training goes into its errors.

```
P(m)  proportional to  exp( v(m)/T + g(position, m) )      v = Vex's own shallow values, fixed
train g by cross entropy against a strong label
in play:  price[m] = -T * g(position, m)                   same root machinery as 4.1
second output:  expected loss if the search stopped now    a learned clock
```

- **Limitation it addresses.** A public network knows nothing about Vex. As a judge it repeats what Vex already sees and has no idea what Vex gets wrong.
- **Why the upside is large.** Imagine something that always chose correctly between Vex's move and the second judge's. Exploratory figures on 400 development positions:

| Loss | Vex alone | with the price | a network with 1,600 evaluations chooses between the two | perfect choice |
|---|---|---|---|---|
| 64,000 visits, one look | 28.1 | 23.4 | 21.0 | 14.7 |
| 256,000 visits, 100 evaluations | 25.3 | 15.7 | 13.4 | 10.0 |

  An existing network closes a third or so of what the price leaves open. The rest needs a teacher that knows Vex's errors.
- **Evidence: against it, at small scale.** 5,711 fresh positions, every move valued by Vex at 2,000 visits and by Stockfish 19 at 10,000 nodes. The network stayed frozen. I trained only a small correction on top of it, on about 4,570 positions at a time, and tested on the others. Criteria fixed first, less than zero is better.

| Comparison | Result | Outcome |
|---|---|---|
| Correction trained on Vex's errors, against the same correction trained the ordinary way | -0.5 [-1.1, 0.0] | **failed**, I had required -1.5 |
| Correction trained on Vex's errors, against the plain price of 4.1 | +0.4 [-0.2, 1.0] | **failed** |
| Ordinary training, against the plain price | +0.9 [0.2, 1.6] | slightly harmful |
| Plain price, against no network | -13.2 [-14.7, -11.7] | the one look works again |

  More training positions (1,500, 3,000, 4,570) showed no trend towards a gain, and the 386 development positions showed none either. This does not refute the idea for ten million positions and a network that is free to learn. It does say that the effect is not cheap to see.
- **Cost.** Ten million positions with a Vex value for every move take about 13 hours on 8 threads, at 2,000 visits per move (first principles). Some strong labels are on your disk: of the 416 million positions in the public file, 150.8 million have several scored moves, and your pipeline reads one row each. But those are the best moves. The moves Vex wrongly likes still need strong labels. Fine-tuning a 15x192 body takes hours on the RTX 4060. A cheaper body exists in print: a 2.5 million parameter transformer with [57% policy accuracy](https://arxiv.org/abs/2605.19091) at a tenth of the work per evaluation.
- **Strongest rival.** The same network trained the ordinary way. Next: spend the time on a better evaluator.
- **Most likely failure.** What the test already hints at: Vex's errors may not be predictable from the position. Next: they depend on the build, so every change of evaluator or search moves the target.
- **Exploit.** An opponent with Vex's own file could look for positions where the correction points the wrong way. The price cap limits the damage.
- **Falsifier at real scale.** Same body, positions and steps, two targets: ordinary, and with Vex's values as offset. 8,000 fresh positions, two graders. Dead if the second is not at least 1.5 better.
- **More investment** only after the price of 4.1 has won a match, and if the falsifier passes.
- **Prior art.** Learning from a program's own search: [TreeStrap](https://proceedings.neurips.cc/paper/2009/file/389bc7bb1e1c2a5e7e147703232a88f6-Paper.pdf), correction histories. Learning from disagreements with another engine: Leela's ["value repair"](https://talkchess.com/viewtopic.php?p=872850) of 2020, which halved them, with unknown Elo. Boosting and residual learning are textbook. I found no policy network trained on the residual of a fixed alpha-beta search. Class: speculative invention from known parts.
- **Upside** the largest here. **Chance** low. **Cost** days of work, one or two nights of the card, and training needs your decision.

## 5. The strongest complete architecture I can defend

**Two possible leads, one referee, and a measured number that decides who leads.**

| Part | Runs on | Supplies | Must never |
|---|---|---|---|
| **Alpha-beta** with the best evaluator that ships | processor | a value for each root move | overrule an exact result |
| **Network** with policy and value | card, or one spare core | one look, or its own search | delay a move, or overrule an exact result |
| **Referee**: prover, four-man tables, rule draws, fifty-move clock | 1 to 5% of the budget | exact results, each with the conditions under which it holds | guess |

| Network evaluations per move | Who leads | Evidence |
|---|---|---|
| 0 | Alpha-beta, with the referee | today's engine |
| 1 to about 16 | Alpha-beta, root moves priced by the network | confirmed offline at 1, exploratory at 16 |
| 16 to 100 | the handover | not measured inside this range |
| 100 and more | The network's own search, with the referee | confirmed offline at 400. At 100 it beats alpha-beta with 256,000 visits by 6.2 [3.2, 9.4] and 7.0 [3.7, 10.4] |

The parts meet at the root. Only the four-man tables are also read inside the search, at captures. `engine-core` gets two inputs, an array of prices and a list of exact results, and stays free of network and process code. Any part can be missing and the rest still plays. The handover point is context-dependent. Measure it again whenever the evaluator, the network, the time control or the hardware changes. It moves up as Vex's evaluator improves.

**In the last row this is Leela's design with a referee.** With a card, lc0 is the engine to beat, and a Java rewrite of it would start weaker.

### Interactions

| Combination | What happens |
|---|---|
| Price and "stop when the judge agrees" | They use the same information, so choose one. With the price on, early stopping lost 2.8 [1.0, 4.7] against the full 256,000 visits and spent 97,000 on average |
| Price and a stronger evaluator | The gain shrinks. In an inventor's test at 16,000 visits from 7.7 to 2.8 with Stockfish 19's evaluation |
| Price and exact results | The price could decline a rule draw. In `2b1k3/4pp2/8/8/8/8/4P3/2N1K3 w - - 99 80` a strong price plays a move worth -199 cp. Root moves that end the game by rule must be exempt. Deeper draws are not recognised, which is an open hole |
| Strong prices instead of a handover | At four times the weight, a move with 1% of the network's visits against 90% costs 356 cp. Alpha-beta is then silenced and guards nothing. Hence the handover and a separate referee |
| Network and helper threads | They compete for the same cores. Unmeasured |
| Referee and the hash table | Proofs stay out of the hash table, because they depend on the clock and the game history |

### Whole-engine check

| Situation | What is known | Guard or open risk |
|---|---|---|
| Opening | Largest gain of all phases. Price with more than 24 men: 6.7 [2.5, 10.9] and 8.8 [4.7, 13.2] | Use your normal openings in the match |
| Quiet decisions | This is where the gains are | None needed |
| Tactics, sacrifices | Not measured apart. Over all 1,931 positions one look caused 32 losses above 100 and 52 gains (26 and 64 with the other grader) | Price capped at 152 cp |
| Defensive resources | An ugly only-move pays the full price. Not measured apart | Open |
| Forced mates | Of 199 short mates alpha-beta keeps 193, the network's search 181. Undecided by my rule | Referee |
| Zugzwang | `mates-60` is one, and the prover solves it. In the Lasker-Reichhelm pawn ending the price hides the only winning move | Referee for short mates. Price off in pawn endings (untested) |
| Fortresses | No proposal helps | Open |
| Simplification | Follows whoever leads | Four-man tables at captures |
| Endgame conversion | With 16 men or fewer the price gains 2.8 [-0.3, 6.2] and 3.5 [0.0, 7.4]. The network's lost wins all have four men | Tables. Queen against rook or pawn is weak in every evaluator |
| Repetition, fifty moves | The first versions of the price and of the prover were both wrong here | Exemption, proofs walked again on the real board |
| Time pressure | Late answers unmeasured | Never wait for the network |
| Other time controls | The price holds at 64,000 and 256,000 visits. Longer: exploratory only | Repeat at your long control |
| Several threads | All tests used one thread | Section 8 |

## 6. Experiments to keep separate

These do not belong in the architecture. Each can be won or lost alone.

| Experiment | Why | Smallest test |
|---|---|---|
| Products between the two halves of the first layer | At small scale they explained .053 of quiet-move differences, a plain network of equal size (50,000 weights) .028. Established in strong engines | Two 256-wide runs of about 17 minutes. Drop unless the share between quiet moves rises by .02 |
| A corresponding position's result as a free input to reductions | Look up the position that differs by one earlier move. In Vex this cuts the error of predicting a node's verdict (log loss .382 to .254, placebo .369; an upper view, because the baseline lacked the node's own table entry and the histories). In Stockfish the effect is small, so expect it to fade as Vex's tree tightens | Refit on the current search. Kill if the gain is below 5% or a placebo gets a quarter of it |
| Correction history with decay | Within a search it adds every difference and never decays. 56% of nodes sit at the 32 cp cap, so it acts as a second tempo bonus | Decaying average, normal feature test |
| Scale by the fifty-move clock with few men | With two to four men besides pawns, an advantage of 150 to 400 cp scored .84 after a recent capture or pawn move and .53 after 20 quiet plies. The network has no clock input | One line in the evaluator, then recorded endings |
| Stop early when the second judge agrees, instead of the price | On the fresh positions it stopped 70% of the searches at 64,000 visits and spent 122,000 instead of 256,000 on average. The loss was no higher: 0.3 less [-1.6, 2.2] and 1.3 less [-0.4, 3.1]. Stopping the same share at random was worse by 2.1 [0.6, 3.4] and 2.6 [1.1, 4.1]. Your clock already stops early on stable moves, so games will show less | The rule inside your time management, [0, 10] |
| Helper threads | Two threads against one: -8 ± 16 Elo in 1,009 games (April 2026). Later records show them 1.13 times faster to a fixed depth, four threads 1.45 times. Eight were never tested. They are the honest baseline for every use of the other cores | 8 threads against 1 |

## 7. Rejected ideas

The nine inventors wrote down about 240 raw ideas and developed 27 proposals. These rejections teach the most:

| Idea | Decisive reason |
|---|---|
| Refit the evaluator's last layer to the tree of the current move (five of nine inventors proposed it, a sixth tried it) | It copies a stronger teacher a third better, and the moves hardly improve: 0.9 more loss [-4.8, 6.6] with one pass, 2.1 less [-2.7, 7.2] with two, on 400 positions. Unresolved, and at best smaller than a second judge brings |
| Three pruning constants, read jointly from your tuning campaign | They point the same way (p .006 after correction). But #480 already played almost these values for 10,000 games: +3.1 ± 5.2. Closed by you, and this is no new evidence |
| Two networks of one shape together | In one tree 4.5% less loss, and the interval includes zero. As two joined root searches 7 to 10%, for twice the work and not clear of zero either |
| Skip a search because the corresponding position already failed | Passed its criterion, failed in substance: the checking search costs more than it saves, and half the gain comes from any recent node |
| A pawn hash that stores a small network per structure | Explains .004 of quiet-move differences. Plain products explain .053 |
| Solve a whole pawn structure by sweeps on the card | Wrong values at the exits spread with full confidence. In `8/3p1p2/2k2pp1/7p/2K2P1P/4P3/6P1/8 b` it throws away a won ending. Not better than a million-node search |
| One price for every pruning error | Two versions searched. The better one lost 10.3 more [2.7, 19.5] at 190,000 visits. A corrected version was never run |
| Spend depth where it can change the root move | Failed in the one trial here. Rivest's [1987 version](https://people.csail.mit.edu/rivest/pubs/Riv87c.pdf) also won per node and lost on time |
| Offline positions instead of matches | Did not show a planted defect that your record puts at -127 Elo |
| Scores inside recorded games as a second reading of strength | Wrong sign in 6 of 13 decided matches |
| Threats, plans and tempo as search objects | No information beyond a 10,000 node value on 1,425 moves |
| Fortress detection by invariants | Explains 2% of false wins |
| Reuse a line after a sibling move | Predicts at most .13 of the difference, searching predicts .85 |
| Remember refutations with their reasons | AUC .9410 to .9420 |
| Audit the final proof with a large network | A better evaluator flips 17 to 19% of leaf verdicts, so a node with 25 replies survives in 1% |
| A linear evaluator written for each position | Misses by 100 to 120 cp |
| Shrink a wide network inside a subtree | 28 to 36% of units stay silent, at most 1.5 times faster |
| Alpha-beta on the graphics card | At best 1 to 3 doublings over eight threads (first principles), and speed is not the gap |
| A learned price for this opponent and these pieces | Contempt with a free taper recovers 97% of it |

## 8. The most valuable first experiment

**Question: does less offline loss win games?** Everything new here hangs on it. The largest offline difference gives the cheapest test, and that test needs no code. Every match needs your approval. I started none.

1. **Fixed work, one to two hours.** lc0 with the 15x192 network at 400 nodes per move, against Vex with Empyrean I at 1,000,000 nodes per move. No clock, paired openings, 400 games, several at a time. That resolves about 30 Elo. Offline, lc0 loses 6.8 to 8.2 less per move. My prediction, on record now: lc0 wins clearly.
   - If it does not, my yardstick misleads even on its largest difference. Then neither the price nor the handover deserves a line of code.
   - If it does, the yardstick holds for large differences. For small ones that proves nothing.
2. **Speed, ten minutes.** On your card, time `go nodes 400` from an empty tree with batches of 32, then run `lc0 benchmark`. This says whether 400 evaluations fit into one move.
3. **Real clock.** If step 2 gives 100 evaluations or more per move: lc0 on the card against Vex with 8 threads at 5+0.05, 200 games, one at a time, about an hour. That tells you who should lead on your computer.
4. **The price.** Empyrean I with the one-look price against Empyrean I, 5+0.05, one thread, bounds [0, 10], at most 8,000 games (5.3 hours). Root moves that end the game by rule are exempt. Log every late answer and keep one core free. Your policy wants the production screening before a match of a network candidate, or an approval that names the research exception, so decide first which kind this is.
   - If it passes: Classical at [-10, 0], as your protocol asks.
   - If it fails or reaches the cap: do not promote the price. At these bounds a true gain of 5 Elo passes only one time in three, so this would not refute the idea or the yardstick.

The referee of 4.3 needs no games to be rejected: run it on the recorded gates.

## 9. Honest assessment

**No idea in this report makes the present engine a rival of Stockfish.** The largest measured share of the gap, 53 to 61%, belongs to an evaluator of the strongest class, and the recipe is a known pattern: inputs for relations between pieces, output sets by position type, labels from a large network's value head. By first principles, labels for your 254 million positions take about 36 hours or more on the card, and Stockfish's full training volume more than 100 hours. The return is uncertain: in [Reckless](https://github.com/codedeliveryservice/Reckless/commit/5bc41e8), piece-relation inputs were worth +53.4 Elo at equal nodes and +4.2 to +6.9 at equal time. An evaluator of that class would make Vex much stronger, and it is the right spine for a processor engine. Whether one person can train it is open, and it would still not overtake teams that test around the clock on donated machines.

**The quickest large jump open to you is not in the processor.** A small public network with 400 evaluations already chooses better moves offline than Vex with a million visits. Your card can probably deliver that within one bullet move, which step 2 of section 8 checks in ten minutes. Leela's current networks are far better than the one I used. Following this road means joining Leela's design, and your first opponent is lc0 on the same card.

**That forces a decision only you can make.** The best processor engine that is still Vex: evaluator, one look, referee. The strongest player your computer can host: a network-led engine with the referee, where your own contribution has to be the part lc0 lacks, which is exactness, and perhaps a network taught by its own failures.

**What would materially change the trajectory, in order:**
1. A test of whether offline loss predicts games. With it, ideas cost minutes instead of 13 hours each. Without it, everything new here is a hypothesis.
2. The decision who leads on your hardware. It is worth more than any single search patch on your list.
3. A referee that lets stronger evaluators ship.
4. Labels from a large network for the evaluator.
5. Only after that, a network taught by Vex's own mistakes. The upside is the largest, and its only test so far failed.

**What will not:** more tuning of the present search by single matches, a port to another language, a second network of the same shape, or adding alpha-beta to a network search that is already the better player.

## 10. Execution record

| Stage | Agents | Model, effort | Result | Tokens the harness reports |
|---|---|---|---|---|
| Evidence, 7 independent investigators | 7 | Opus 5.6, max | all finished | 2.03 million |
| Blind invention, 9 perspectives | 9 | Opus 5.6, max | all finished | 2.36 million |
| Attack: 4 critics and 1 auditor | 5 | Sonnet 5.6, max | all stopped at the usage limit, about 11:30 UTC | 1.32 million |
| The same five, continued from their files | 5 | Sonnet 5.6, max | all finished | 1.44 million |
| Rival architect | 1 | Sonnet 5.6, max | finished | 0.32 million |
| Final check of this text: facts, and a skeptical reader | 2 | Sonnet 5.6, max | both finished. 58 points, nearly all accepted | 0.32 million |
| Web reachability check | 1 | Haiku 5.5, medium | finished | not recorded |

Lead: Opus 5.6 at max effort for private ideas, experiments, prior art and synthesis. [Removed for publication: account, usage and environment details.]

**Departures from your first instructions.** The first instructions asked for one model throughout, and Sonnet subagents were asked for later. So evidence and invention ran on Opus, criticism on Sonnet. The usage limit cost about two and a half hours.

**Independence.** The nine inventors did not see each other's work, but all read the same evidence digest, and most tests used the same 600 positions. Five of nine proposed refitting the evaluator during play and a sixth tried it. I traced that to a hint in the digest and a shared stand-in teacher, and it hardly improved the moves when tested. Four reached "a second judge at the root", all with the same public network. So read the convergence as shared evidence, not as confirmation.

**Fits.** Before your authorization of about 09:00 UTC: closed-form blends, logistic and ridge fits, by me and the first agents. After it: the same kinds, about 30 small processor-only networks by one critic, and the fits of 4.4. Nothing was trained on a card, and no shipped network was changed.

**Mistakes worth knowing.** My first price files named castling differently from the engine, so castling moves were never priced in the primary test (the auditor found no effect on it). Three stored hashes no longer match: an analysis script of the first confirmation (the auditor's own code reproduces the primary result), and the plans of the second confirmation and of the learning test, to which I added notes before any of their results existed. One agent stopped its scripts by name early on, without visible harm. My early progress notes gave away one idea, which weakens your blind comparison.

**Changes outside the repository.** [Removed for publication: account, usage and environment details.]

**Not read.** Fishtest (bot check), most Japanese shogi papers (servers not answering), OpenReview PDFs, the Dyna-2 paper, the FinalGen paper, several theses. Where I found nothing, that proves nothing.

**Where the evidence is.** Plans, scripts, results and agent reports are in the archive attached above this report, without engines, networks and the largest raw files. The container and everything else in it will disappear.

**Repository.** Unchanged at the end: clean working tree at 96e180d. No match, no training on a card, no commit, push or issue.
