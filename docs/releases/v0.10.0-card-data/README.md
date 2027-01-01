# Data of the v0.10.0 release card

The tree on the [release card](../v0.10.0-card.svg) is drawn from `moves.csv`, 170 quiet moves from searches recorded before v0.10.0.

**What it shows.** Each twig is one recorded move. The moves are grouped by search depth (the six limbs, from 8 plies and more at the top to 3 at the bottom), then by their place in the move order (5th to 8th, 9th to 16th, later). The pruning rule of v0.10.0 was applied to the records afterwards. It retains 47 of the 170 moves, drawn in green, and would now prune 123, drawn in grey.

**What it does not show.** It is not the tree of one search: the moves come from many searches, and a limb is a group and no line of play. The recorded engine did not have the rule, so it searched the grey moves too. The records are also older than the move ordering by continuation history that v0.10.0 added. No Elo figure follows from the picture.

## Source

| What | Value |
|---|---|
| Study | [Where the search effort goes](../../engineering/investigations/2026-12-28-where-the-search-effort-goes.md), "Ordering signals and late quiet moves", with its [preregistration](../../engineering/investigations/2026-12-28-where-the-search-effort-goes-data/redesign/preregistration.md) |
| Recorded on | 2026-12-27 UTC, develop `63c497ad` with a recording probe that leaves the search as it is, tag `archive/lab-d2-search-redesign` (`ffea12c8`) |
| Searches | 376 positions with the Classical evaluator, 400,000 search calls each, one thread |
| Records | 426,762, one in 61 of the quiet moves that late move reductions reduce. `records-classical.csv`, unpacked, SHA-256 `cd32912f9eb558c451e67cb2e81e855f348165fd9b0e1fa3dc99bc1ef7a32fbe`. Two runs gave the same bytes |
| Rule | `Searcher.canPruneLateQuietOnStatic` of v0.10.0, repeated as `pruned` in [`tools/release_card.py`](../../../tools/release_card.py). On all records it prunes 315,025 (73.8 percent), in the sample 72.4 percent |

The records are 6 MB packed and are not in the repository. `d2_collect.py` of the study writes them again with an engine built from the tag.

## Drawing it again

```bash
python docs/releases/v0.10.0-card-data/select_moves.py records-classical.csv.gz > docs/releases/v0.10.0-card-data/moves.csv
python tools/release_card.py docs/releases/v0.10.0-card.json
```

The first line is only needed to repeat the selection, which is described in the script. The second draws the card from the files here. It needs fontTools and uharfbuzz in the versions of [CI](../../../.github/workflows/ci.yml), refuses a changed `moves.csv`, and gives the same bytes every time. The PNG on the release page is the SVG rendered at 1280 by 640 with CairoSVG 2.8.2.

## Two cards for one version

The tag `v0.10.0` was made before this artwork was chosen and holds an earlier card, a grid of the results of the first match. Tags do not move here, so the tagged source keeps it. The release page shows the card of this folder. The engine and the files of the release are the same with either.
