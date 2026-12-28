# Preregistration: does the present match protocol waste real gains over 20 nights

Written before the first run of `sim.py`. Later changes are appended with a reason.

## Question

With about 150,000 games (20 nights of 5 hours at 1,500 games an hour) and only about a dozen simple search features to test, does kind 5 of the testing policy (one feature at a time, SPRT [0, 10] capped at 8,000 games, then [-10, 0] with Classical) give the most expected adopted strength?

## Hypotheses

- H: it does not. Match time is not the binding constraint when candidates are few, so a design with the same alpha and beta and more games for each candidate adopts more expected Elo inside the same budget.
- Rival: it does. Simple features are mostly worth either a lot or nothing, so [0, 10] catches what matters, and a finer test spends games on near zero candidates or runs out of budget.

## Method

No engine, no match, no Actions run. The sequential test is treated as a Brownian motion with drift (e1 - e0)(theta - (e0 + e1)/2) K and variance (e1 - e0)^2 K per game, K = 1.24e-5 (the policy's formula). Pass probability and expected length under a cap come from the exact first passage series, and priors over theta are integrated on a grid. A second K of 1.59e-5 is a sensitivity case (draw rate 48 percent, as in the Empyrean I screen of #495).

## Check of the instrument

The script must reproduce what the policy and `search-development.md` state, or nothing from it is used:

- [0, 10] capped at 8,000: theta 3, 5, 8, 10 pass about 1/6, 1/3, 2/3, 5/6.
- [-10, 0] capped at 8,000: a true -3 passes about 57 percent, a true -5 about one time in three.
- Prior N(4, 7): a candidate costs about 3.0 hours, against 5.2 with [0, 5] capped at 10,000, and accepted Elo per hour is about 1.7 times as high.

## Designs compared

Each keeps alpha = beta = 0.05 and lower bound 0, so a change worth 0 passes at most 5 percent of the time: [0, 10] cap 8,000 and 16,000; [0, 8] cap 12,000; [0, 5] cap 10,000, 16,000 and 20,000. Every accepted candidate then pays the [-10, 0] Classical check capped at 8,000.

## Priors

Generic N(4, 7) (the policy's), sceptical N(2, 5), optimistic N(8, 8). A second view uses one prior for each named feature, fixed here as judgement, anchored where a source exists, and halved as a sensitivity case (mean halved, spread kept):

| Feature | mean | sd | Anchor |
|---|---|---|---|
| continuation history, order only (built) | 12 | 8 | Weiss follow-up history commit 514cbe83 |
| late quiets on the static value (#588) | 10 | 8 | external review, built here |
| node type and depth reduction (#593, on hold) | 8 | 8 | Weiss d97a6869 |
| history term in late move reductions | 7 | 7 | Weiss c6978ba7 |
| history pruning | 7 | 5 | Stash 02bfa43d, c86b3bc3 |
| static exchange pruning of quiets | 7 | 7 | Stash 415ca437, 2fb0a6d6, b6e62c8c |
| capture history | 4 | 5 | Stash a43164ae, Weiss 721ceaf4 |
| table in quiescence | 10 | 8 | none named |
| multicut and negative extension | 5 | 4 | Stash dad68314, 07b3c88e, Weiss d1dc0a05 |
| ProbCut | 4 | 5 | Stash 8fb92724, Weiss 2b859db4 |
| non pawn correction history | 10 | 10 | Stash dcc25ed6 |

## Falsification rule

H is rejected if, under the generic prior and both values of K, no design gives at least 10 percent more expected adopted Elo than the present one for 12 candidates inside 150,000 games.

## Groups

Groups of 2, 3 and 4 iid features are compared with the same features one at a time (effects additive, a rejected group dropped whole). Value and games are reported for each feature.

## What this cannot show

It says nothing about the size of any feature's effect. Those are inputs.

## Budget

One local script under one second of processor time.
