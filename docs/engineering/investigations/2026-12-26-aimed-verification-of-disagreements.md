# Aimed against ordinary computation on moves that Vex and a network dispute

Date: 2026-12-26. Refs #581. Engine: unchanged develop `722c336a` with Empyrean I, one thread. Data folder: [2026-12-26-aimed-verification-of-disagreements-data](2026-12-26-aimed-verification-of-disagreements-data).

## Result

**Stop.** Neither registered resolver met the decision rule, and one of the two readings of the room between the moves fell just under its registered floor. No held-out test follows.

The registered mechanism comparison read positive. A post hoc check shows that about half of that advantage came from how often each verdict switched to Vex's move, and no comparison at equal switch counts is above zero under both graders. The post hoc reading is therefore that an advantage for aiming computation at a disagreement is neither demonstrated nor ruled out.

**The stop covers the tested mechanism and no more.** Two registered rules fired: no resolver gained 0.0015 under both graders, and the room fell under 0.0020 in one direction, which closes the question for a network held at 400 evaluations.

| Part of #581 | Status after this study |
|---|---|
| Vex alone checks the two disputed moves, and the network stays at its saved 400 evaluations | tested, rejected under the registered rule for these positions and budgets |
| The network checks Vex's move, or both sides exchange refutations | not tested |
| The network at 800 or 1,600 evaluations, and hybrids at an equal budget | not tested |
| The hypothesis that disagreement between a neural search and alpha-beta is a useful trigger for more computation | neither supported nor rejected |

That lc0 and its network are missing on this computer limits what could be covered. It is no evidence about the untested comparisons, in either direction.

## Question and limits

Issue #581 asks whether computation that is started by a disagreement between two different searches, and aimed at it, improves decisions enough to pay for itself. The lc0 program and its network are not on the computer that was used. Only their saved outputs are. Vex could obtain new evidence and the network could not, so the network side stayed at its saved 400-evaluation search in every arm. Stages 0 and 1 of the issue were not run as written.

These parts of the issue could not be run:

- the network alone at 800 and at 1,600 evaluations
- extra network evaluations on disputes only
- the existing hybrid at 800 evaluations and 512,000 visits
- resolver 2, exchanged refutations (the saved data names no reply)
- the break-even exchange rate

A second, fully local pair (Vex with Classical against Vex with Empyrean I) was considered and rejected. The recorded self-play puts the two about 308 Elo apart, and they share one search.

## Design

The design was fixed in [registration.md](2026-12-26-aimed-verification-of-disagreements-data/registration.md) before the first run of any arm, SHA-256 `11ed2c5cf948df827ab0e6e2eb74151fb8fc0b4679ef2e91a16bf53a1285ebd7`. In short:

- **Positions:** the 962 development positions of the [earlier review](2026-12-25-external-research-review.md), used several times before.
- **Dispute:** Vex's move at 256,000 visits differs from the network's saved 400-evaluation move. There are 435.
- **Aimed computation:** on each dispute Vex searched the position after each of the two moves with 256,000 visits. `dV` is the value of Vex's move minus the value of the network's move.
- **Ordinary computation:** one root search with 768,000 visits. It contains the base search, so its extra visits equal the aimed ones.
- **Resolver on Vex only:** play Vex's move when `dV > t`.
- **Resolver on Vex and network values:** play Vex's move when `(dV + dN) / 2 > t`, where `dN` is the same difference in the network's saved root values.
- **Thresholds:** fitted on one half of the positions and read on the other, then the other way round.
- **Graders:** Stockfish 19 at depth 16 and Stockfish 11 at 1,000,000 nodes, the latter in place of Stockfish 12, which is not available. The saved Stockfish 12 grades give a third reading where every move has one.
- **Metric:** gain in expected score per position over the network's move, with a paired bootstrap over positions.

A visit is one unit of the `go nodes` budget, which counts ordinary and quiescence entries. The node count on Vex's info lines is a smaller counter and was not used.

## Checks before any result was read

- Every search and grading finished.
- The base search played the saved 256,000-visit move in 962 of 962 positions.
- The new Stockfish 19 grades differ from the saved ones by 0.0053 in expected score on average over 1,478 comparisons (registered limit 0.01). The largest single difference is 0.146. The earlier run kept the engine table between moves of one position and this run cleared it.
- The saved network records name the same move as `roots.tsv` in all positions.

## Results

Every registered number is in [analysis.txt](2026-12-26-aimed-verification-of-disagreements-data/analysis.txt). Intervals are 95 percent.

### Comparison 1: the verdicts with no fitted number

Each side follows its own verdict: the aimed one plays Vex's move when `dV > 0`, the ordinary one plays whatever the deeper search chose.

| Aimed minus ordinary, same extra visits | Stockfish 19 | Stockfish 11 |
|---|---|---|
| Gain per position | +0.0033 (+0.0012 to +0.0053) | +0.0021 (+0.0005 to +0.0039) |
| Smallest effect detectable at 80 percent power | 0.0029 | 0.0025 |

The two primary graders differ by more than 0.02 with the same sign on 138 disputes, and Vex's move is the better one in 29 of them. The ordinary search chose a third move in 28. On the other 110 the aimed verdict was right 70 times and the ordinary one 52 (only aimed right 27, only ordinary right 9, exact paired sign test p = 0.004). The registered reading is "aimed computation resolves better on these positions".

### Why that reading does not carry the conclusion (post hoc)

The aimed verdict switched to Vex's move 255 times and the ordinary verdict 365 times. Vex's move is usually the worse one of a disputed pair: always siding with the network is right in 85 of the same 110 disputes, more often than either verdict. Under those odds a verdict that switches less scores better without knowing more. Thinning the ordinary switches to 255 removes 0.0017 of the 0.0033 under Stockfish 19 and 0.0009 of the 0.0021 under Stockfish 11. The registration did not foresee this.

[posthoc.py](2026-12-26-aimed-verification-of-disagreements-data/posthoc.py) compares the two at equal switch counts. The aimed side takes the disputes with the largest `dV`, as many as the ordinary rule switches, and no threshold is fitted.

| Aimed minus ordinary rule | Switches | Stockfish 19 | Stockfish 11 |
|---|---|---|---|
| Both conditions (confirmed, and the network had moved) | 66 | +0.0021 (+0.0005 to +0.0039) | +0.0001 (-0.0015 to +0.0018) |
| The network's move changed between 100 and 400 evaluations | 78 | +0.0016 (-0.0004 to +0.0037) | +0.0002 (-0.0015 to +0.0020) |
| The deeper search confirms Vex's move | 294 | +0.0012 (-0.0006 to +0.0030) | +0.0003 (-0.0014 to +0.0020) |
| Always the deeper search's move | 365 | -0.0004 (-0.0024 to +0.0016) | -0.0012 (-0.0031 to +0.0007) |
| Comparison 1 with the ordinary switches thinned at random to 255 | 255 | +0.0016 (-0.0003 to +0.0033) | +0.0012 (-0.0003 to +0.0027) |

The rows are not equally fair to the two sides:

- **Third moves help the ordinary arm** in the rows with 78 and 365 switches, and in the thinned row, which is drawn from the 365. The deeper search chose a third move on 71 disputes, an option the aimed side does not have. On those 71 the third moves scored 1.296 below the network's moves in total and Vex's base moves 2.628 below (Stockfish 19; 1.165 and 2.668 under Stockfish 11). That difference is +0.0014 and +0.0016 per position over all 962.
- **The network's change of mind is information that `dV` does not have.** It decides where the ordinary rule may switch in the rows with 66 and 78 switches.
- **Forced switches hold the aimed side back** in the rows with 294 and 365 switches. Only 255 disputes have `dV > 0`, so there the aimed side also switches on 39 and 110 disputes where its own evidence does not favour Vex's move.

The closest like-for-like comparison is the row with 294 switches. Both sides choose only between the two disputed moves and use only Vex's searches. It gives +0.0012 (-0.0006 to +0.0030) and +0.0003 (-0.0014 to +0.0020), and its 39 forced switches count against the aimed side.

The conclusion does not change in strength. No row is above zero under both graders. Several intervals still reach past +0.0015, the smallest effect the issue cares about, so these data cannot say that aiming is no better. The negative estimates in the row with 365 switches are no evidence against aiming either, since third moves and forced switches both work against the aimed side there.

The aimed difference does carry information. It ranks the 138 strongly graded disputes with an area under the curve of 0.788, where 0.5 means none. At `t = 0` it finds Vex's better move in 19 of 25 cases and keeps the network's better move in 51 of 85. The ordinary verdict does so in 22 of 25 and 30 of 85. The mean of the two shares is 0.680 aimed and 0.616 ordinary.

### Comparison 2: the decision rule

A resolver had to gain at least 0.0015 over the network's move under both primary graders and have a positive estimate against every other arm. Two resolvers with either allowed to pass doubles the chances on development data. A pass would only have been a reason for a held-out test.

| Resolver | Switched | Thresholds of the two halves | Stockfish 19 | Stockfish 11 | Stockfish 12 |
|---|---|---|---|---|---|
| Vex only | 27 | 0.075 and 0.15 | +0.0011 (-0.0001 to +0.0024) | +0.0007 (-0.0004 to +0.0021) | +0.0007 (-0.0004 to +0.0020) |
| Vex and network values | 29 | 0.03 and 0.03 | +0.0016 (+0.0006 to +0.0029) | +0.0012 (+0.0002 to +0.0025) | +0.0013 (+0.0002 to +0.0026) |

- **Vex only does not pass.** The gain is below 0.0015 and there is no positive estimate against the saved hybrid or against the ordinary search with network values. The smallest gain over the network detectable at 80 percent power was 0.0017 (Stockfish 19) and 0.0018 (Stockfish 11).
- **Vex and network values does not pass.** It is ahead of every control arm in estimate and short of the size under Stockfish 11. The detectable gain was 0.0017 under both, so this sample cannot separate 0.0012 from 0.0015.
- **Its margin over the matched ordinary arm is small.** Against the ordinary search with the same saved network values it gained +0.0004 (-0.0005 to +0.0015) and +0.0005 (-0.0005 to +0.0015), with 0.0014 detectable.

The registered stop for a resolver that is not ahead of its matched ordinary arm was not triggered: both were ahead in estimate.

### Room between the two moves

One grader chooses between the two moves and the other scores. The registered floor was 0.0020 in either direction.

| Pair | Chooses, scores | Gain per position |
|---|---|---|
| Vex 256,000 or network | Stockfish 19, Stockfish 11 | +0.0028 (+0.0014 to +0.0045) |
| Vex 256,000 or network | Stockfish 11, Stockfish 19 | +0.0020 (+0.0008 to +0.0035) |
| Vex 512,000 or network | Stockfish 19, Stockfish 11 | +0.0031 (+0.0016 to +0.0048) |
| Vex 512,000 or network | Stockfish 11, Stockfish 19 | +0.0019 (+0.0005 to +0.0034) |

The last row is below the floor, narrowly. The network never received the extra 400 evaluations of an equal budget, so the room at equal budgets is likely smaller still (not tested).

### All arms

Gain over the network's own move per position. "Fitted" means a rule or threshold chosen on one half and read on the other.

| Arm | Switched | Stockfish 19 | Stockfish 11 | Stockfish 12 |
|---|---|---|---|---|
| Vex, 256,000 visits | 435 | -0.0104 | -0.0080 | -0.0114 |
| Vex alone, 512,000 visits | 430 | -0.0078 | -0.0044 | n/a |
| Static 1: 512,000 confirms 256,000 | 334 | -0.0063 | -0.0040 | -0.0071 |
| Static 2: the network's move changed | 91 | -0.0019 | -0.0002 | n/a |
| Static 3: both | 75 | -0.0017 | +0.0001 | -0.0018 |
| Saved hybrid (256,000 visits, 400 evaluations) | 101 | +0.0009 | +0.0008 | +0.0003 |
| Static, saved network values only (fitted) | 104 | -0.0002 | -0.0006 | -0.0006 |
| Ordinary, best rule (fitted, chose "never" on both halves) | 0 | 0.0000 | 0.0000 | 0.0000 |
| Ordinary with network values (fitted) | 137 | +0.0012 | +0.0007 | n/a |
| Ordinary, both (unfitted) | 66 | -0.0015 | +0.0002 | -0.0017 |
| Ordinary, confirmed (unfitted) | 294 | -0.0042 | -0.0018 | -0.0053 |
| Ordinary, network moved (unfitted) | 78 | -0.0017 | -0.0002 | n/a |
| Ordinary, always (unfitted) | 365 | -0.0056 | -0.0030 | n/a |
| Aimed, Vex only (fitted) | 27 | +0.0011 | +0.0007 | +0.0007 |
| Aimed, Vex and network values (fitted) | 29 | +0.0016 | +0.0012 | +0.0013 |
| Aimed, Vex only, t = 0 (unfitted) | 255 | -0.0023 | -0.0009 | -0.0033 |
| Other trigger, Vex only (fitted) | 18 | -0.0006 | -0.0006 | n/a |
| Other trigger, Vex and network values (fitted) | 99 | -0.0003 | -0.0001 | n/a |

### Other registered readings

- **Trigger.** Each resolver is ahead of the same rule applied to the positions where Vex's two best moves are closest: +0.0017 and +0.0013 for Vex only, +0.0019 and +0.0013 with network values, all four intervals above zero. Where Vex's first choice already was the network's move, that rival could only offer Vex's second choice.
- **Switching rate.** Both fitted resolvers beat a random choice of as many disputes: +0.0017 and +0.0012 for Vex only, +0.0023 and +0.0017 with network values, all intervals above zero.
- **New search on top of saved values.** The resolver with network values is ahead of the saved network values alone by +0.0018 (+0.0007 to +0.0032) under both primary graders. The ordinary search with the same values also moved ahead of them in estimate. More computation on disputed positions helped a little. That aiming it added to the help is not shown.

## Resources

Every arm used 256,000 Vex visits and 400 network evaluations per position as its base.

| Arm | Extra Vex visits, average per position |
|---|---|
| Aimed | 231,518 |
| Ordinary on disputes | 231,518 |
| Vex alone | 256,000 |
| Other trigger | 487,518, about twice the aimed arm |
| Forced-reply searches (inside the aimed figure) | 4 searches of 256,000, in place of 4 child searches that spent nothing |

No time or speed is reported because the runs shared the host. Fixed visits say nothing about latency or equal time. The two child searches of the aimed arm are independent and could run side by side, which was not measured.

### Limits were equal, consumption was not measured

The figures above are limits. Vex does not report the visits it consumed, so no record holds them. The search loop ends a node-limited search before its limit only on a confirmed mate or a terminal root, neither of which occurred, or at depth 127, while the deepest completed depth was 22. So every search that returned a score should have used its whole limit. That is read from the code and was not measured.

The records do hold the node count of Vex's info lines. It is a smaller counter: it leaves out quiescence entries and, where no line was printed for it, the iteration that the limit cut off.

| Searches | Count | Limit per search | Counter: minimum | median | maximum |
|---|---|---|---|---|---|
| Base | 962 | 256,000 | 2,330 | 52,721 | 95,659 |
| Vex alone | 962 | 512,000 | 6,341 | 104,397 | 230,556 |
| Ordinary on disputes | 435 | 768,000 | 6,341 | 162,697 | 280,884 |
| Aimed, two child searches per dispute | 435 | 2 x 256,000 | 24,828 | 102,613 | 192,941 |
| Other trigger, MultiPV search | 962 | 256,000 | 9,251 | 47,972 | 101,481 |
| Other trigger, two child searches per chosen position | 435 | 2 x 256,000 | 24,828 | 104,158 | 192,941 |

The four forced-reply searches did not record it. Summed over the disputes the counter gives 44.9 million for the two child searches and 46.6 million for what the ordinary search added beyond the base search. That agrees with equal spending and does not prove it.

The two sides also used memory differently. The ordinary search keeps one 16 MB table through all 768,000 visits, so its extra visits build on what the earlier ones stored. The two child searches each start from an empty 16 MB table and share nothing with each other or with the base search. The effect of this difference was not separated from the effect of aiming.

## Another form of aimed computation (not run)

Vex accepts `searchmoves`. A root search restricted to the two disputed moves would aim computation at them while sharing one transposition table and one window between the two. With one line it names a preference and gives no score for the other move, so two scores would need two lines. It was not tried and is not an arm of this study.

## Deviations from the registration

1. **Forced replies.** 4 of 1,224 child searches returned no score because the child had one legal reply and Vex moves without searching. The registered fallback to the Stockfish 19 value was meant for terminal positions and would have handed the resolver a grader's value. Vex searched the position after the forced reply at the same limit instead ([forced.py](2026-12-26-aimed-verification-of-disagreements-data/forced.py), with Stockfish 19 confirming the single legal move). `analyse.py` changed by that block only: registered SHA-256 `53379c8145b35d258e567d7c9ff9fa4935725e225ebee80e3bfd80146ee21cc7`, used SHA-256 `dda6db503ce9d400ab90c0db1a1ce29f2acda2ea13f56649902a0d8ee9ec057d`. The completeness check found this before any arm result was read.
2. **One grading worker failed to start.** Its Stockfish 11 share was graded afterwards. Every grading starts from an empty table, so a value does not depend on which worker produced it.
3. **`posthoc.py` was not registered.** It changes no registered reading.

## What follows

No held-out test and no further resolver on these positions. The registration named a positive result as the reason to ask for lc0 and its network. The decision rule failed, so this study gives no such reason. Verification by the network and exchanged refutations remain untested. The closing rule of #581 was written for stages 0 and 1, which could not be run here, so this study does not close the issue. The owner decided on 2026-12-26 that no further experiment for it starts and nothing is installed for it at present.

The positions are development data, and thresholds were fitted on them by halves. The bootstrap holds the fitted thresholds fixed. No result here is a strength statement.

## Independent review

One read-only review by Gemini Helium at high effort. It confirmed the score conversions and the stop, checked the hashes and ran no engine. Its findings on this study were checked against the data:

| Finding | Disposition |
|---|---|
| The check at equal switch counts lets the ordinary arm play third moves and use the network's change of mind | Confirmed, 71 third-move disputes. Both are named beside the table, with the row of 294 switches as the closest like-for-like comparison. Checking it showed a third asymmetry, forced switches above 255, which is named there too. The conclusion keeps its strength |
| Budgets are equal as limits only, one warm table stands against two cold ones, and the four forced-reply searches are missing from the resource table | Confirmed. The record now says that consumption was not measured, gives the info-line counter, describes the tables and lists the four searches |
| The opening summary did not mark its reading as post hoc | Fixed |
| `analyse.py` would fall back to the grader for an unscored child that is not forced, and `net_1.jsonl` is not in the data folder | Answered. The script is kept as it produced the numbers. The fallback was registered for terminal positions and no search reached it: all four unscored children are in `forced_all.jsonl`. `network/net_0.jsonl` joins the 400-evaluation records of both source files |

## Reproduction

`python3 reproduce.py` in the data folder rebuilds `analysis.txt` from the records, without running an engine. `python3 posthoc.py` rebuilds `posthoc.txt`, which includes the third-move sums and the node counter. `records/` holds the search results and grades with the fields these two read. `network/net_0.jsonl` holds the root values of the saved 400-evaluation search, joined from the two source files, so its hash differs from the source hashes in the registration. `ids.json` is unchanged. Full engine records are kept outside the repository. `SHA256SUMS` lists every file of the folder.
