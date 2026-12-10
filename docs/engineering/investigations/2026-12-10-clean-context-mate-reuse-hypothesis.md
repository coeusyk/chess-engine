# Clean-context reuse of forced mates: a hypothesis for #287

Date: 2026-12-10. Refs #287. Status: hypothesis only. Nothing was built or run, nothing is scheduled, and the mate-range guard of #305 stays as it is.

## Why this is recorded

The transposition-table study of the same date (`docs/architecture/research/2026-12-10-tt-architecture-research.md`) proposed two rules for reusing mate-range scores. The rule that matched a short context fingerprint was not accepted. The other rule needs no fingerprint and no table change, and it is kept here on its own so that it is not lost with the rejected design.

## The hypothesis

`applyTtBound` refuses every stored score in the mate range, because the table key does not contain the repetition history (#287, #305). The hypothesis is that one class of prober can be exempted without any exposure to history: a node whose halfmove clock is 0.

The argument has two steps.

Step 1, what a clean context is. A node entered by a capture or a pawn move has an empty repetition window. `Board.isRepetitionDraw` scans from `current - 2` down to `max(repetitionFloor, current - halfmoveClock)`, and with a clock of 0 that range is empty. Below such a node the only draws the rules can adjudicate are repetitions between two nodes of its own subtree and fifty-move draws counted from 0. Every other history of the same position contains both kinds, and may contain more.

Step 2, monotonicity. A genuine proof of a forced mate is a tree in which the attacker has one move at each of its nodes, the defender has every legal move answered at each of its nodes, and every line ends in checkmate. No node of that tree is adjudicated as a draw, since a drawn node would be a leaf worth a draw. A context that adjudicates fewer draws leaves every node of the tree as it was. A proof found under any history is therefore a proof at a clean node of the same position, at the same distance.

The rule would apply in the proof direction only. A positive mate score would be used as a lower bound and a negative one as an upper bound. The other half of an exact mate score says that no faster mate exists, and that half is not monotone: fewer draws can open a shorter mate.

## A genuine proof against a mate-range bound

Step 2 is about proofs. What Vex stores is a score whose magnitude is at or above `MATE_SCORE - MAX_PLY`, and that is a weaker thing. The independent review of the study read the search for ways such a score can arise without a proof below it. It found the following.

| Path | Source | Effect |
| --- | --- | --- |
| Losing-capture pruning skips the saving move | `Searcher.canPruneLosingCapture`, applied in the move loop at non-PV nodes that are not in check, at depth 2 or less. It has no mate-window guard and no guard on `bestScore`. | If the only move that avoids mate is a capture that loses material by SEE, the node returns a mated score that is false. |
| Every move is skipped | The same predicate, then `if (bestScore == -INF) return alpha`. | The node returns its `alpha`. In a mate-range window that is a mate score no line supports, and the parent can record a mate one ply faster than the known one. |
| Futility pruning in an ordinary window | `canApplyFutilityPruning` tests the window and not the result. | Quiet moves are skipped, the searched moves all lose to mate, and the node stores a mated upper bound although the skipped moves were never refuted. This path was identified in the study's own source check and was not examined by the review. |

The review confirmed the paths that are sound. Quiescence searches every evasion when in check, so a mate found there is real. The null-move cutoff returns `beta` and refuses a mate-range `beta`. Reverse futility, razoring and late move pruning refuse a mate-range window, and late move pruning also requires a searched move above the mated range. Aborted searches never reach the store.

The present guard limits the effect of such a score without removing it. A mate-range entry never cuts, so an unsupported mate in the table is not reused as a cutoff. That does not mean the score heals. The same pruning can produce the same score on the next visit, the score still travels up the tree inside the search that produced it, and the singular-extension test reads mate-range stored scores. A reuse rule would add one more way for an unsupported mate to persist, for the rest of the game.

These mechanisms are confirmed by reading the source. No false mate has been reproduced, and whether any position reaches them under the shipped defaults is not known.

One more case breaks step 1. A node entered by a null move is not on the repetition stack (`makeNullMove` pushes no key), so no descendant can repeat it. A stored result from such a node was found under fewer draws than a clean node of the same position has, since the clean node can be repeated by its own descendants. The subset relation of step 2 then points the wrong way.

## What would have to be true before this is tested

The hypothesis is about entries that are proofs. An entry does not say whether it is one. Two conditions would both be needed:

1. A proof mark on the entry, set only when the move loop skipped no move and every result it used was a terminal mate or itself marked. This is a property of how the score was produced and cannot be recovered from the score.
2. No mark for a result stored at a null child.

Neither is proposed here. A proof mark needs a bit in the entry and bookkeeping through every return path of `alphaBeta`, and the 2026-11-24 investigation already declined that kind of tracking for an effect it could not measure.

The review also noted a detail for any future version: the mate test should be made on the score after `scoreFromTT`, because at a deep prober the adjusted value can fall below the mate threshold.

## Evidence on whether it would matter

The #305 record shows the guard changing 24 of 31 bench positions and lowering the bench total by 3.40 percent, and it shows first-round move times of 6.24 s without the guard and 6.77 s with it in one conversion run. Neither number says how many blocked hits sit at clean nodes or how many of those are proofs. No census has been run and none is scheduled.

## Disposition

Kept as an open idea under #287, which keeps its deferred status. The mate-range cutoff guard of #305 and the fifty-move guard of #259 stay as they are. The hypothesis is sound for genuine proofs and not applicable to Vex's mate-range entries as they exist.

The pruning paths of the table above are a finding in their own right, independent of the transposition table. They are tracked in #495, which separates the mechanisms confirmed in the source from the consequences under the shipped defaults, which are not verified.
