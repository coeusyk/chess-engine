"""Adds counts to a Searcher, by anchor, without changing the tree: entries (alpha-beta plus quiescence), windows that
arrive holding a mate score, correction history writes and those of a mate value. One line per completed depth.
   python3 instrument.py SEARCHER.java"""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_text()


def edit(anchor, before="", after=""):
    global text
    assert text.count(anchor) == 1, anchor
    text = text.replace(anchor, before + anchor + after)


edit("    private static final int INF = 1_000_000;", before="    private long labEntries, labWindows, labWrites, labMateWrites;\n")
edit("        if (ACCT) acctAbEntries++;\n", after="        labEntries++;\n")
edit("        quiescenceNodes++;\n", after="        labEntries++;\n")
edit("            return boundaryScore(board, ply);\n        }\n", after="""
        if ((alpha > -INF && Math.abs(alpha) >= MATE_SCORE - MAX_PLY) || (beta < INF && Math.abs(beta) >= MATE_SCORE - MAX_PLY)) {
            labWindows++;
        }
""")
edit("                int corrError = bestScore - staticEvalRaw;\n",
     before="                labWrites++;\n                if (Math.abs(bestScore) >= MATE_SCORE - MAX_PLY) labMateWrites++;\n")
edit("        aborted = false;\n        timeStats.reset();\n",
     after="        labEntries = 0;\n        labWindows = 0;\n        labWrites = 0;\n        labMateWrites = 0;\n")
edit("            // Stop before starting the next depth if the soft time budget or node budget is", before=
     """            System.out.println("info string lab depth " + depth + " entries " + labEntries + " score " + bestScore
                    + " mw " + labWindows + " cw " + labWrites + " mc " + labMateWrites);

""")
path.write_text(text)
