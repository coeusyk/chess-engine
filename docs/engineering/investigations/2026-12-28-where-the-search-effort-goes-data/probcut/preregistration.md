# ProbCut as one search candidate: preregistration

Written 2026-12-27, before the first run. Key `h1-probcut`. Reference: develop `22735a51`. Candidate branch `feat/probcut`, switch key `probcut`. Lab branch `lab/h1-probcut`. No match, no timing, no strength claim. A fixed-depth saving is not strength.

## Question

Does ProbCut reduce the calls Vex needs to a fixed depth without losing mates on moves played and without cutting wrongly more often than the null move does?

Hypothesis: a capture that keeps beta + margin in a search four plies shallower than the node almost always means the full search beats beta. Rivals: (1) the captures that would cut are already searched first and cut at once through quiescence and the table, so the trial search costs more than it saves; (2) the static value of one of the two evaluators is too noisy for the fixed margin, so the cuts are wrong more often than those of the rules already present.

## Primary form

Form read from Weiss `2b859db4` and Stash `8fb92724` (form only, no code taken).

Gate, all of:
- not a principal variation node (`beta - alpha == 1`), side to move not in check, not inside the singular verification search (as reverse futility, `inSingularitySearch`)
- effective depth at least 5
- alpha and beta outside the mate range and the tablebase range
- not fifty-move sensitive at this depth (same function as the table and reverse futility use)
- the table has no usable entry with depth at least `depth - 3` whose score is below raised beta

Raised beta = beta + 200. Source of 200: Weiss, and it equals this engine's `DELTA_MARGIN`.

Place in the node: after reverse futility, razoring and the null move, after move generation and ordering (so the node is not mated or stalemated), before the singular search. No second move generation.

Moves: in the node's own order (table move first, then captures by victim and attacker), only captures and queen promotions whose static exchange value is at least max(0, raised beta - static value). Static value is the corrected one the other rules use. Losing captures are never tried (Stash stops before them). A quiet queen promotion gets the exchange value of the promoted queen on its square.

Each such move: quiescence in the null window at raised beta first. Only when that reaches raised beta, a null window search at `depth - 4` (no singular flag, not after a null move, the node's extension count). When that reaches raised beta the node returns that score (a lower bound, fail soft, as both sources) and stores it as a lower bound at depth `depth - 3` with that move (as Stash). No correction history, killer or quiet history write. An abort returns alpha and stores nothing.

A mated claim cannot come out of the rule, because it returns only scores at or above raised beta with beta above the mate range (#584 is not touched). Quiescence has no table, no draw test for material and its own pruning, so its result is only a filter and is never returned.

## Alternative form (one)

The same rule with margin 320, which is 4 (the depth subtracted) times this engine's reverse futility margin of 80 per ply. Nothing else differs.

Choice rule: the primary form is judged first and is the candidate if it passes. The alternative becomes the candidate only if the primary is stopped and the alternative passes every criterion including the full suites. The report then says that two forms were tried.

## Positions

- Cost: `bench31` to depth 13 and `middle40` to depth 12.
- Mates: 1,550 known mates (1,050 of the registered screen and 500 held out from the razoring ablation record), the set and the played-move judge of study `f1-blocked-by-mates`.
- Audit: `bench31`, `middle40` and 60 game positions made new in the run: develop plays itself at 20,000 nodes a move from lines of `openings-v1.epd` drawn with seed 20261228, for 24, 32, 40 or 48 plies.

No constant was or will be chosen from these positions.

## Stop rule

The candidate is stopped if any holds:

(a) With the key off, any of the 31 bench positions (depth 13) or 40 middlegame positions (depth 12) differs from develop in any line, move, score or node count, with either evaluator.

(b) The full engine-core and engine-uci suites fail for a reason that is not a pin of the shape of the tree (node counts, best moves of `SearchRegressionTest`, lists of switch keys). No expectation of a mate, a mate distance, a score bound or a time limit is changed for any reason.

(c) On the 1,550 mates at 1,000,000 calls the moves played show a net loss with exact paired sign p below 0.05 with either evaluator, or a mate in 3 or less that develop plays and the candidate does not is still not played at 10,000,000.

(d) Calls to the fixed depth (alpha-beta plus quiescence entries), geometric mean of the per position ratio over the 71 positions with a 95 percent bootstrap interval over positions. Read in the strict sense: the candidate is stopped unless at least one evaluator has its whole interval below 1, and it is also stopped if the other evaluator's geometric mean is above 1.03.

(e) Audit of the cuts. At sampled cut nodes (up to 2 per rule, depth and position, reservoir sample) the position is searched from its FEN to the node's depth with that rule switched off (ProbCut cuts: develop; null move cuts: develop with `nmp` off; reverse futility cuts: develop with `rfp` off). The cut is wrong when the score is below beta. Null move and reverse futility cuts are sampled from develop. Stopped if with either evaluator the depth matched difference of wrong-cut rates, ProbCut minus null move (per depth rates weighted by the number of ProbCut cuts at that depth), has a 95 percent bootstrap interval over positions wholly above zero. With fewer than 300 audited ProbCut cuts for an evaluator the audit is inconclusive and the candidate is not qualified.

Also reported, not part of the rule: how often the rule is tried and cuts by depth, moves tried per try, calls spent in failed tries, size of the wrong cuts in centipawns, the reverse futility yardstick, moves changed.

## What the measures cannot show

Fixed-depth calls pointed the wrong way before in this engine. The audit reads the position without the game history and with a cold table, so it misjudges nodes whose value depends on repetition. A verification at the same depth is a reference, not the truth. Nothing here measures strength.

## Addendum 1, 2026-12-27, after the first results

Reason: the suites show three failures of one kind that the list in (b) does not name: tests that expect a singular extension to happen at depth 10 on one position. A diagnostic is added to tell a property of that one position from a general loss of singular extensions: the number of singular extensions applied per search, key off against key on, on `bench31` (depth 13) and `middle40` (depth 12) with both evaluators. It is not part of the stop rule and does not change it: (b) is read as written above, with its three named kinds of pin.

## Budget

About 100 minutes. One round of Actions runs, a second only to finish a failed job or to answer a question this file asks.
