# Did the tenfold study miss methods from other fields? (2026-12-17)

This is an addendum to `2026-12-15-tenfold-efficiency-research.md`, whose analysis and figures are unchanged. It covers one bounded pass over outside literature. Nothing was built, trained, benchmarked or played.

**Status (2026-12-17).** Accepted by the owner. Challenge A and Challenge B are both closed, and the tenfold research track is permanently closed as active work. This is a decision to stop on the evidence. It is no proof that a tenfold improvement is impossible.

## Conclusion

**Close the tenfold research track permanently.** No mechanism was found that could make Vex ten times more efficient and that this track could still test to good purpose.

The pass did find two gaps in the earlier study:

1. **A wrong reason.** Best-first search guided by the value of each computation was dropped before the inventory was written, on the ground that published attempts had lost to alpha-beta. The report never mentioned it. Published attempts have also won. In one of them alpha-beta needed about 5 to 14 times more time to draw level. The idea still does not fit Vex, for the reasons given below.
2. **A missing candidate.** A policy network that picks a move without any search was never assessed. On paper it could meet Challenge B on one core. It would replace Vex's search, and it depends on a large trained network.

Both are less plausible as a way to ten for Vex. Neither is falsified. Three further directions remain undetermined and are listed below.

## How the evidence was gathered

An automated research workflow read 22 sources and extracted 92 claims. It put 25 of them to a three-vote check, which confirmed 17 and rejected 8. Its conclusion was also closure, but none of its confirmed claims covered metareasoning, mathematical bounding, hardware co-design, self-adjusting computation or learned search control. Those directions were then followed by direct reading.

| Mark | Meaning |
|---|---|
| [V] | Confirmed by the three-vote check |
| [R] | Read once in the paper itself, with no second check |
| [A] | Known only from an abstract or a search result |

External results are given in their own units. Win rates and ratings from other games or other lists are not converted to Vex.

## Candidate 1: best-first search by value of computation

The evaluation returns a distribution. The search keeps its tree in memory and expands the leaves most likely to change the move.

| Comparison | Result |
|---|---|
| BPIP against its authors' alpha-beta, Othello, 1995 [R] | BPIP won 118, lost 19 and drew 5 at an equal 200 s per side. To reach parity, alpha-beta needed about 5 times BPIP's time when BPIP had 50 s, and about 14 times when it had 100 s. The larger factors in the paper, 28 and 95, are extrapolations |
| BPIP against the same program with ProbCut pruning [R] | At 200 s per side, BPIP won 106 to 114 of 142 games, depending on the ProbCut setting |
| BPIP against Logistello, a strong engineered alpha-beta program [R] | BPIP won 25, lost 109 and drew 8 at equal time. With four times Logistello's time it still lost, 55 to 79 with 8 draws |
| BPIP in Slagle Kalah, where alpha-beta is fast and cuts often [R] | BPIP won 711, lost 1,009 and drew 202 at equal time |
| Unbounded best-first minimax, 22 games, neural evaluations, 2025 [R] | Best on average at 1 s and 10 s per move |
| The same study, chess only, one position evaluated at a time [R] | Best-first ahead at 1 s (-62 against -83). Alpha-beta ahead at 10 s (-19 against -33). Scores are percentages against a common opponent |
| MGSS*, Othello, 1989 [R] | About a quarter of the nodes at depth 4 and 1.3 times less time. The opponent used no move ordering, according to the BPIP authors |

The factors 5 and 14 are extra time given to alpha-beta, and both were measured on one thread. Both programs used the same evaluation function, and the alpha-beta side ordered its moves. This is the strongest outside evidence for Challenge B in either study.

**Why it does not carry over to Vex**

- **The opponent was weak in the way that matters.** It had no transposition table. Outside the ProbCut test it had no forward pruning, and one more ply cost it about four times the time. Vex pays 1.8 to 1.9 times per ply, so it already has much of the selectivity that BPIP added. Against an engineered opponent BPIP lost.
- **The evaluation was slow.** BPIP needed 306 microseconds more per leaf than alpha-beta, on a 150 MHz processor. Beside a slow evaluation that was affordable. The authors state that the share of this overhead falls as the evaluation gets slower. Vex makes a move every 0.48 microseconds. The cost of such bookkeeping in Vex is unknown. If it were 1 microsecond per leaf, with one leaf per made move and all other costs unchanged, a made move would cost 1.48 in place of 0.48 microseconds. The tree would then have to be about 31 times smaller for a tenfold gain (estimate). At 0.3 microseconds the same arithmetic gives about 16 times.
- **More evaluations favour alpha-beta.** In the 2025 chess results alpha-beta overtakes between 1 s and 10 s. Those searches evaluated every position with a neural network, so they probably saw far fewer positions than Vex does. The paper does not mention quiescence search or null-move pruning for its alpha-beta programs.
- **Chess evidence is thin.** The BPIP authors report that conspiracy-number search in chess did well in tactical middlegames and was not competitive overall. They did not try BPIP in chess. The B* work on Hitech could be read only as an abstract, which compares it with other selective searchers [A].

## Candidate 2: a policy network in place of search

One pass through a network chooses the move. The work is dense arithmetic, which can keep the vector units of one core busy. Vex's code is mostly scalar and makes little use of them.

This is a different architecture from NNUE. An NNUE is a small evaluation that is updated from move to move and called at the leaves of an alpha-beta search, so the search stays. A searchless policy network runs once per move and takes the place of the search. The two cannot be swapped for each other. What they share is the need for a trained network.

| Player, on the rating scale of one paper | Rating | Arithmetic per move |
|---|---:|---:|
| Small Chessformer, policy only [R] | 2105 | 0.214 billion operations |
| Large Chessformer, policy only [R] | 2347 | 12.8 billion |
| Leela, policy only [R] | 2292 | not given |
| Leela, 400 simulations [R] | 2858 | not given |
| Stockfish 16, 1.5 s per move [R] | 2935 | not given |

At an assumed 50 to 160 billion operations per second on one core, the large network takes 80 to 256 ms per pass. The short side of the match averaged 143 ms of thinking per searched move. That is a measured average and no deadline for a single move, because the clock of 6+0.06 limits the game as a whole. A network whose passes average about that much would stay within the same budget, so the large one could just fit in native code. Speed in Java is unknown.

**Why it is no opportunity for this track**

- **It replaces Vex.** Evaluation and search would both go, and a network would play instead. A successful test would show that another program beats Vex on a tenth of the time. Stockfish 19 probably does that already (estimate, from its rating lead of about 900).
- **It needs a network Vex does not have.** The large network has 243 million parameters and was trained on 500 million self-play games with eight A100 cards. Training is not authorized. The deferred epic #405 is about NNUE and does not cover this architecture.
- **It is unclear whether it would be strong enough.** These ratings cannot be compared with any figure for Vex. Sixty times more arithmetic separates the two Chessformer models and bought 242 points, so a larger network is an expensive way to gain strength.

## Evaluation of both candidates

| Question | Best-first by value of computation | Policy network |
|---|---|---|
| Considered before? | Named and dropped on an incomplete reading. It overlaps H14 and H16 | The ratings were collected, without the cost. No hypothesis was formed. H18 covers a learned evaluation inside the present search, which is a different design |
| Computation it replaces | Most of the tree. The cost per node rises | The whole tree and the evaluation |
| Ceiling | No theoretical limit found. In the best measurement alpha-beta needed 14 times more time, in Othello and without pruning. Against a strong alpha-beta program the method lost | Set by the network. Passes have to average about 0.14 s or less to match the short side's use of its clock |
| Main assumptions | Control cost far below 1 microsecond per leaf, and irrelevant work left in Vex's tree | A network of sufficient strength, and fast inference on one thread |
| Correctness and strength risks | Errors in the distributions steer the search. Repetition and deep tactics are untested | Tactical blunders without search. Long endgames |
| Implementation risks | A tree held in memory, with about 286,000 made moves per short-clock move (estimate). A new evaluation type | A second inference path. Network size and licence |
| Smallest falsifying test | Offline, with Vex's unchanged evaluation: best-first with a tenth of the leaf evaluations against Vex with all of them, on fixed positions with deep reference scores, control time ignored. Worse moves falsify it | Time many passes of a public network on one thread. An average clearly above 0.14 s rules that network out on cost. If it fits, a match of that network at 6+0.06 against Vex at 60+0.6 decides |

The tests are stated because a candidate without one could not be judged. They are not proposed as work.

## Other mechanisms

| Mechanism | Finding | Outcome for Vex |
|---|---|---|
| Self-adjusting computation [R] | Tracked programs ran 4 to 10 times slower from scratch, and change propagation cost up to 6 times more | Related to H05. In the match logs, earlier iterations hold 43 percent of the reported nodes at both clocks. If a node costs the same on average in every iteration, reusing them completely would save at most 1.75 times. The logged times give the same share, so the assumption held in these games. The earlier iterations also supply the move ordering |
| Symbolic search with decision diagrams [R] | The test for a finished game in Connect Four provably needs a diagram of exponential size. A full solution took 47 hours and 89.6 GB | New to this study. It solves games exactly and has no route to a numeric chess evaluation |
| Relevance zones and learning in quantified logic [V] | 2 to 30 times fewer nodes on seven Go life-and-death problems | Same mechanism as H12. It needs proofs that read few squares |
| SSS*, MTD(f) and proof-number search [V] | The first two are forms of alpha-beta with memory. The third was shown to lead only in solving endgames | No new route. Vex's growth per ply is already far below the 5.5 of a perfectly ordered full-width search with 30 legal moves |
| Randomized tree evaluation [V] | Proven lower bound on the worst case | Limits the general idea. Says little about well-ordered chess trees |
| Value of information in Monte Carlo search [R] | Better win rates in 9x9 Go at equal samples, applied at the root only | No tenfold claim. Same family as candidate 1 |
| Early stopping in additive models [R] | 2 to 4 times faster, with a small tolerated error | Same mechanism as H08. Evaluation is 21.1 percent of the time, so at most 1.27 times |
| Machine-found instruction sequences [R] | Up to 70 percent on sorts of five elements and 1.7 percent on long ones | New to this study. The largest single method takes 11 percent of the time, so at most 1.12 times there |
| Incremental neural evaluation in Gomoku [V] | Fast against a convolutional network | Same mechanism as NNUE, part of H18 |

**Undetermined.** Three directions gave no usable primary result:

- vectorized search on one core
- learned control of alpha-beta
- interval or dual bounds

The first two had one targeted search each, and the third was only touched through early stopping. This pass found no evidence for them and none against them. Closing the track does not change that status.

## What this changes

- The earlier reason for leaving out best-first search is corrected. The conclusion holds on different evidence.
- The verdicts on both challenges stand, and no figure in the reassessment changes.
- No issue was created or edited, and no follow-up work is planned.

The conditions for looking again in the earlier report already cover both candidates.

## Limits

- Items marked [R] rest on a single reading.
- The BPIP experiments were read in the authors' draft of September 1995. The journal article of 1997 was available only as an abstract, which also says that the search won while alpha-beta was given sizeable time odds.
- Estimates of control cost and network speed use assumed rates. Neither was measured.
- The workflow's agents share one model family, so their votes are weaker than independent review.
- A search cannot show that nothing else exists.

## Sources

- Smith, Baum, Garrett and Tudor, [Best Play for Imperfect Players and Game Tree Search, part II](https://rangevoting.org/WarrenSmithPages/homepage/bpip2.ps) (draft, 1995), and Baum and Smith, [part I](https://rangevoting.org/WarrenSmithPages/homepage/bpip1.ps). Journal version: [A Bayesian approach to relevance in game playing](https://www.sciencedirect.com/science/article/pii/S0004370297000593) (1997)
- Cohen-Solal, [Study and improvement of search algorithms in two-players perfect information games](https://arxiv.org/abs/2505.09639) (2025), tables 3 to 6
- Russell and Wefald, [On Optimal Game-Tree Search using Rational Meta-Reasoning](https://www.ijcai.org/Proceedings/89-1/Papers/053.pdf) (1989)
- Hay, Russell, Tolpin and Shimony, [Selecting Computations](https://arxiv.org/abs/1207.5879) (2012)
- Berliner and McConnell, [B* probability based search](https://core.ac.uk/display/82334206) (1996), abstract only
- Monroe and Chalmers, [Mastering Chess with a Transformer Model](https://arxiv.org/abs/2409.12272) (2024), table II
- Ruoss and others, [Amortized Planning with Large-Scale Transformers](https://arxiv.org/abs/2402.04494) (2024), table 1 of version 2
- Acar, [Self-Adjusting Computation](https://www.csd.cmu.edu/sites/default/files/phd-thesis/CMU-CS-05-129.pdf) (2005)
- Edelkamp and Kissmann, [On the Complexity of BDDs for State Space Search](https://ojs.aaai.org/index.php/AAAI/article/view/7821) (2011), and [Strongly Solving 7x6 Connect-Four](https://arxiv.org/abs/2507.05267) (2025)
- Relevance zones in Go: [2021](https://arxiv.org/abs/2112.02563) and [2025](https://arxiv.org/abs/2512.21365). Learning in quantified logic: [Giunchiglia and others](https://arxiv.org/abs/1111.0860) (2006)
- Plaat, [Research Re: search and Re-search](https://arxiv.org/abs/2403.13705) (1996), and Plaat and others, [Best-First Fixed-Depth Minimax Algorithms](https://arxiv.org/abs/1505.01603) (1996)
- Van den Herik and Winands, [Proof-Number Search and its Variants](https://dke.maastrichtuniversity.nl/m.winands/documents/pnchapter.pdf)
- Khan and Neininger, [Probabilistic Analysis for Randomized Game Tree Evaluation](https://arxiv.org/abs/math/0405322) (2004), restating Saks and Wigderson (1986)
- Wang, Gupta and You, [Quit When You Can](https://arxiv.org/abs/1806.11202) (2018)
- Mankowitz and others, [Faster sorting algorithms discovered using deep reinforcement learning](https://doi.org/10.1038/s41586-023-06004-9) (2023)
- [Rapfi](https://arxiv.org/abs/2503.13178) (2025), Gomoku
- Vex figures: `2026-12-15-tenfold-efficiency-research.md`, `2026-12-15-vex-time-odds.md`, and the engine time records in `2026-12-15-vex-time-odds-data/records.zip`
