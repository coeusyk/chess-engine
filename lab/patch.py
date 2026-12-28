"""Cuts one rule out of a Searcher, by anchor.
   python3 patch.py nomove|noext SEARCHER.java
   nomove: the move bound and its floor. noext: the mating-threat leaf extension."""
import pathlib
import sys

PATCHES = {
    "nomove": [("if (mateDistanceEnabled && alpha >= MATE_SCORE - ply - 3 && !board.givesCheck(move)) {", "if (false) {"),
               ("            bestScore = Math.max(bestScore, alphaOrig);\n", "")],
    "noext": [("currentExtensionsUsed < maxExtensions && alpha >= MATE_SCORE - MAX_PLY) {", "false) {")],
}
path = pathlib.Path(sys.argv[2])
text = path.read_text()
for old, new in PATCHES[sys.argv[1]]:
    assert text.count(old) == 1, old
    text = text.replace(old, new)
path.write_text(text)
