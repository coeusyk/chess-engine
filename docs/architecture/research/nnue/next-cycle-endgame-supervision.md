# Next network: exact endgame labels and the make-up of the endgame data

**Status, 2026-12-31:** two candidate directions, recorded so that the next research cycle starts from what is known. Nothing here is approved. No training, no data preparation and no download follows from this file.

## What is measured, and what is assumed

| | Statement | Evidence |
|---|---|---|
| **Measured** | In rook and bishop against rook the networks evaluate worse than Classical. With the same search at 20,000,000 nodes Classical finds 6.7 points more of the only saving moves than Empyrean I and 8.0 more than `h512_s8_a`. | 300 random positions, exact tables, [record of 2026-12-31](../../../engineering/investigations/2026-12-31-retained-table-and-rook-ending.md) |
| **Measured** | This does not hold for small endings in general. Classical leads in none of four other classes and is worse in rook and pawn against rook. | the same record |
| **Measured** | 58 percent of the decided training positions of that class carry a label below 100 cp for the winner. | the whole training file against exact tables, checked by a second reader |
| **Assumed** | The labels are the reason for the weakness. | An observation across five classes. Rook and knight against rook has fewer decided positions, a fifth of them labelled as level, and the networks do well there. No network was trained with corrected labels |

A weakness that has been measured does not make its assumed cause true. The first experiment of either direction has to test the cause.

## What was tried before

- **A larger share of endgame positions with the same labels did not help.** The arm `TE` of 2026-12-20 raised positions with seven men or fewer to 8.05 percent of the file. It improved some endgame figures slightly and made others worse, among them the drawn defences ([result](../../../engineering/investigations/2026-12-20-empyrean-successor-slice2-slice3-result.md)). It was a short continuation of Empyrean I, and the [direction study](../../../engineering/investigations/2026-12-20-empyrean-direction-study.md) later found that training from the start takes up such mixtures better.
- **Rows labelled from tables were deferred,** for two reasons that still stand: a target of win, draw or loss is flat, so it gives no direction inside a won ending, and the licence statements of the public copies of the tables disagree.
- **Static figures did not predict the search.** In the direction study they ran against the rate of mates found. A new network has to be judged by the moves it plays.

## Direction 1: exact labels where exact knowledge exists

**Question:** does a network trained with labels that agree with the tables choose better moves in the classes whose labels are wrong today?

- **Smallest test:** the same recipe, seed and file twice. The only difference is that positions with five men or fewer whose label contradicts the exact result get a corrected one. Positions whose label agrees keep it, so the slope inside won endings survives.
- **Open: what a corrected label is.** A fixed score for a win brings back the flat target. Candidates are a score that depends on the distance to the next capture or pawn move, or the result as a second target next to the score. The distance is no distance to mate and must not be used as one.
- **Judged by** saving and winning moves on new positions, in rook and bishop against rook and in classes with good labels, where nothing may get worse. The evaluator must score the class itself during that test: `classicalOwns` hides the network wherever Classical answers.
- **It would refute the assumed cause** if the labels are corrected and the saving moves stay as they are.

## Direction 2: which endgame positions are in the file

**Question:** does the choice of positions matter once the labels are right?

- The file has 115,370 positions of rook and bishop against rook, and about 2,750 of them are decided. In about 1,200 of those the lone rook is to move, which is the side that has to find the saving moves.
- **What would change** is the share of decided positions and of positions near the border between draw and loss, class by class, with the total share of endgames kept. That differs from `TE`, which raised all classes together and kept their labels.
- **Order:** after direction 1, or as a second factor of the same experiment. Alone it would add positions with wrong labels, which is what `TE` did.

## Before either can start

- An owner decision for the cycle, with its own plan and thresholds.
- The licence of the tables settled, or the tables generated anew.
- The known reproducibility gap of the training file closed or stated again: 127 positions were left out by a list that is not published.
- **If it succeeds,** the entry for rook and bishop against rook in `classicalOwns`, should it be merged, is tested against the new network and removed when it no longer helps.
