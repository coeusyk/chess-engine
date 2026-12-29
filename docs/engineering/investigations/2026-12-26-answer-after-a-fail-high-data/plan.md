# Fail high answer: plan, fixed before any count

Written 2026-12-25 about 23:28Z. Seen before writing: the brief, the text of #383 and the comments of #356, `searchRootWithAspiration`, `searchRoot` and `isExactRootScore`. Nothing about fail highs has been counted in any log.

## The old logs do not suffice

The logs of the time by effort study hold, per finished root move, the best move so far and whether it is exact, and a marker at each pass start. They hold no window, no score per move and not which move was searched. So neither the kind of a failed pass nor whether the failing move was searched again can be known. A new log is needed: the same 2,956 positions (1,000 Classical and 1,956 NNUE, all that were logged), same settings (fresh `Searcher`, 16 MB, contempt 0, one thread, 1,000,000 calls, `empyrean-1.nnue`), same commit `722c336a`, with a temporary root logger in a copy of `Searcher` outside the worktrees. Cost: about 12 minutes at 4 threads, in locked jobs under 10 minutes. Logged per pass: depth, calls, alpha, beta. Per finished root move: calls, move searched, its score, best move so far, whether exact. Per finished iteration: depth, calls, best move, score.

## 1. The case

A search is cut at H calls inside the iteration of depth d. The records of depth d with calls <= H are read in order. A finished root move with score >= beta of its pass is a fail high: m becomes that move, s its score. A later pass that finishes a search of m clears m (a new fail high of m sets it again). The case holds when m is set at the cut: this is the cut pass following one or more fail highs of the same depth, with the last failing move not yet finished in it.

- A fail low after a fail high searches every root move, m included, so it clears m. While that pass has not reached m, m stands.
- The rule does not apply when s is a mate or tablebase score (|s| >= 99,744). Today's move is played then. A mated score of the previous depth does not stop the rule.
- Today's move at H is the best move of the running pass when its score is exact, otherwise the move of the last finished iteration (#383, as the engine does).
- The candidate move is m in the case, today's move otherwise. It plays m whatever exact result for a third move the running pass holds. How often that happens is reported.

## 2. Budgets

- Sample A, own clock: the current rule simulated as in the time study (`analysis.sim`, k 4,174 Classical and 2,961 NNUE calls per ms). A cut exists when the simulated search ends at the hard limit, H = hard limit in calls. H above 1,000,000 cannot be replayed and is left out.
- Sample B, fixed budgets for every position: 10, 15, 22, 33, 50, 75, 110, 160, 240 and 330 thousand calls.
- The test uses all cuts from A and B with H <= 333,333, a third of the reference. A and B are also reported alone.

## 3. Measure

Only cuts where m differs from today's move count. The reference is the final move of the 1,000,000 call search of the same position.

- The unit of the test is the position. For each position, count the cuts where m equals the reference and today's move does not, and the reverse. The position counts for m when the first number is larger, for today's move when the second is, and is left out on a tie.
- Static loss: every child position after m, today's move and the reference move is searched with 1,000,000 calls on a fresh searcher, value = minus its score, clipped to 1,000 cp, loss = value of the reference move minus value of the move. Averaged per position over its cuts, then over positions.
- Reported: depth of the cut iteration against depth of the reference, and the ratio of the budgets (at least 3 in the test).
- Frequency: share of all moves of the saved matches with the case at the own clock cut and m different from today's move, from sample A, each position weighted by the number of searched moves of its game. The simulator reaches the hard limit less often than the matches did (12.0 and 16.5% against 22.2 and 27.3%). The criterion uses the unscaled figure. A figure scaled by that ratio is reported only. Also reported per 100 moves and per engine and game.

## 4. Decision

Build only if all hold:

1. pooled over both evaluators, positions for m against positions for today's move: exact one sided sign test p < 0.05;
2. more positions for m than for today's move with each evaluator;
3. the pooled mean of (loss of m minus loss of today's move) is not above 0;
4. the frequency of section 3 is at least 0.3%.

Otherwise drop. No other rule, filter, budget list or reference after the counts are seen.

## 5. What makes the study invalid

- Any position whose new log differs from the old one in final move or in the finished iterations (depth, calls, move, score).
- A cut where the replayed today's move differs from the real engine cut by a node budget, checked on up to 400 cuts of the case with both evaluators.
- A pass log that contradicts the aspiration code (a fail high that is not the last move of its pass).
