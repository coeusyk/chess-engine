# Base clock rule under measured values of time: preregistration

Written before any engine run of this study. Later changes are appended at the end with a reason.

## Question

TimeManager.configureClock sets soft = remaining / clamp(50 - k, 15, 40) + 3/4 increment - overhead, hard = min(remaining / 3, 2 soft) - overhead, with 50 ms floors and a cap of half the clock, where k is the number of full moves already played in the position given. Is strength left behind, and is there one simple rule that is better under measured values of time?

Not in scope: time by effort, thinking longer after a fail low, the iteration start policy, the answer after a fail high. The stability scale stays as it is. Only the soft limit form changes. The hard limit, the floors and the cap stay as they are.

## Hypothesis, rivals, predictions

H: the present rule gives too little time to some stage (and holds too much clock at the end), so that another soft limit form collects more expected points at the same total clock.
Rival 1: the present rule is near the best that the clock and the move number allow (flat optimum). Predicts: best policy minus present rule is small (under 10 Elo in the model) and no simple rule reaches 5 Elo.
Rival 2: the apparent gain comes from assumed weights (equal value of a doubling everywhere). Predicts: with measured weights (value of time lower late in the game, because positions there are decided or simple) the gain shrinks or changes sign.
Rival 3: the gain comes from noise in the weights. Predicts: the rule chosen on half of the games loses most of its gain on the other half, or the sign changes across the weight profiles.

## Sample

Source: the archived 2,000-game match at 5+0.05 with Empyrean I (the #584 qualification, match.pgn), both sides' moves. k = index of the mover's own move after the book opening (0 based), which equals the moveNumber the engine used in that match. Strata: k in 0-9, 10-19, 20-29, 30-39, 40-59, 60+. 500 positions per stratum (3,000 in all), at most 2 from a game, decided positions included. Games are split into halves A and B by opening pair (pair number mod 2), 250 positions per stratum per half. Fixed random seed 20261227.

## Measures

For each position and each evaluator (Classical and Empyrean I): one cold-table search of develop 22735a51, Threads 1, Hash 16, position given with its move history, `go nodes 1000000` (every tenth position 4,000,000). After each completed iteration the reported node count and the best move are recorded. The move at budget t is the move of the last iteration completed within t reported nodes. Budgets t = 2,000 x 2^i.

Reference: Stockfish from the Ubuntu package of the runner, Threads 1, cleared hash, `searchmoves` on each distinct chosen move, 700,000 nodes per move. A score is turned into expected points with a logistic E = 1 / (1 + exp(-a cp)), a fitted by maximum likelihood on the results of the sampled games (mate scores are 1 or 0). The reference's own win-draw-loss output is the second conversion (sensitivity).

Value of a doubling at stage s and budget t: mean over positions of E(move at 2t) - E(move at t), with a bootstrap over games. Time is mapped from reported nodes to milliseconds of the match host with the median over sampled positions of (nodes this probe needs to finish the depth recorded in the match / recorded time), per stratum.

Primary weights model: value of a doubling = g_s x 2^(-alpha log2(t / t0)) (one shape for all stages, one scale per stage), fitted per evaluator. Sensitivities: isotonic per stage curves; one pooled curve for all stages; the four corner profiles (alpha at its 2.5 and 97.5 percentile; scales of strata 0-29 at the low end with strata 30+ at the high end, and the reverse).

## Model

State (k, clock). Survival S(k) = share of games of the match in which the mover reaches move k. Time used for a move = min(f x soft, hard) + lag, with f drawn from the empirical distribution of (recorded time / computed soft limit) per stratum, clocks rebuilt from the recorded times. lag = the empirical excess over the hard limit where positive. Expected points lost = sum over k of S(k) x loss(stratum of k, time used). Elo = 695 x difference in expected points.

Calibration: the model's gain from doubling base and increment under the present rule is compared with the measured 123 Elo per doubling. A rule's gain is reported raw (695 x expected points) and as doubling equivalent (raw / model doubling x 123). The gate uses the smaller of the two.

## Rules compared

- P0: the present rule.
- R1: soft = remaining / D + f x increment - overhead. D in 10..60, f in {0.75, 1.0}.
- R2: form of Stockfish's rule for increment games: timeLeft = max(1, remaining + 49 increment - 52 overhead), share = min(0.0121431 + (ply + 2.94693)^0.461073 x min(0.0029869 + 0.00033554 log10(remaining / 1000), 0.004905), 0.213035 remaining / timeLeft), soft = c x share x timeLeft. c in 0.6..3.0, ply = 2k.
- R3: the present form with other constants: divisor = clamp(M - k, lo, 40), soft = remaining / divisor + 3/4 increment - overhead. M in 30..80, lo in 6..30.
- BEST: backward induction over (k, clock), soft chosen per state (a ceiling, not a candidate).

Constants are chosen on half A (weights of half A), by the mean over both evaluators and 5+0.05, 10+0.1, 60+0.6 of the gate quantity, among constants that keep the reserve at every time control. The family reported as the candidate is the one with the fewest constants within 1 Elo of the best family on half A. Its gain is reported with the weights of half B.

## Time controls and lengths

5+0.05, 10+0.1, 60+0.6, 10+0, 60+0. Assumed for the last four: the same f, lag, survival and node speed as in the 5+0.05 match. Longer games: S(k) stretched to S(k/2), and fixed lengths of 150 and 250 moves.

## Reserve

Worst case: every move takes min(f999 x soft, hard) + lagmax (f999 = 99.9th percentile of f, lagmax = the largest recorded excess over the hard limit, at least 10 ms). The reserve is broken where clock - used < 30 ms. With an increment a candidate must not break it within 500 moves. Without an increment the first broken move must not come earlier than under the present rule.

## Gate

A candidate is built only if one simple rule (R1, R2 or R3), with constants chosen on half A, has all of:
1. gain of at least 5 Elo on half B with the measured weights (smaller of raw and doubling equivalent), for each evaluator;
2. a 95 percent bootstrap interval (over games, 1,000 resamples of the weight positions) that excludes zero, for each evaluator;
3. a positive sign for both evaluators at every time control and length above, and under every weight profile and both score conversions;
4. the reserve never broken.

Otherwise the result is fail (the estimate is under 5 Elo, or a sign changes) or undecided (the estimate reaches 5 Elo but its interval includes zero).

## What would falsify the idea

BEST minus P0 under 5 Elo on half B (nothing to gain by any rule of this kind), or no simple rule passing 1 to 4.

## Limits known in advance

Expected points of single moves do not add up exactly to a game result. The opponents are self-play copies, so a change of tempo is shared. The probe uses a cold table and iteration boundaries, and the match played with a warm table and aborted iterations at the hard limit. The reference is stronger than Vex but not perfect. No strength claim follows without a match.

## Budget

About 90 minutes in all. One engine study on GitHub Actions (about 30 minutes) and one analysis run (a few minutes).

## Amendments, written after study run 52178906750 was started and before any of its results was read

1. The gain of at least 5 Elo and the bootstrap interval of gate conditions 1 and 2 are taken at 5+0.05, the time control of the data. The sign condition 3 covers the other time controls and lengths.
2. Budgets: t = 2,000 to 512,000 reported nodes for every position; 1,024,000 and 2,048,000 only for the every tenth position searched with 4,000,000 calls. Reason: `go nodes` counts calls, which are more than reported nodes, so a 1,000,000 call search does not reach 1,000,000 reported nodes.
3. Node speed: Classical uses the per stratum speed of Empyrean I, because the match only measured the latter. Sensitivity: speed halved and doubled.
4. For "fewest constants", R1 is split into two families with one constant each (f = 1.0 and f = 0.75); R2 has one constant, R3 has two.
5. Time used is min(f x soft, hard + typical lag), where f already contains the lag of ordinary moves. Typical lag is the median excess over the hard limit among the moves that reached it.

## Amendment 6, after the first run failed in the parser, before any engine result existed

Run 52178906750 stopped on a move without a comment, which the parser skipped. The fixed parser gives the recorded ply count for all 2,000 games (951 of 240,058 moves have no comment; they count as 1 ms and are left out of f and of the node speed). The same check showed the recorded excess over the computed hard limit: 30 ms at the 99th percentile, 43 ms at the 99.9th, 96 ms at most. With the reserve as written (every move takes the hard limit plus the largest excess, broken under 30 ms) the present rule breaks its own reserve with a 50 ms increment, because the floors and the cap alone give that. The criterion would reject every rule for a property it does not change. It is replaced by:

- worst case: every move takes the hard limit plus the 99th percentile excess; broken means the move takes more than the clock (a loss). With an increment no break within 500 moves; without, not earlier than under the present rule;
- the model with the empirical f: the probability of a loss on time is not above the present rule's, and the expected number of moves a game made with under 100 ms on the clock is reported beside it.

## Amendment 7, made AFTER the first results were read (analysis run 52182882292)

A defect of the measurement was found. A 1,000,000 call search completes its last iteration at a median of about 200,000 reported nodes, not at 512,000 or more as assumed, so the move "at 256k" and "at 512k" was usually the move at about 200k and the value of those doublings read near zero by construction (1 to 2 percent of moves changing). Correction: a doubling counts for a position only where the search covered it, up to 128,000 reported nodes for the 1,000,000 call searches and up to 512,000 for the 4,000,000 call searches. Beyond that the curve is the fitted shape. Also the present rule's floor constant 15 is added to the values of lo in R3, so that the present rule is a member of that family. Both analyses are reported; the first one is the preregistered reading and the corrected one is labelled as made after looking.
