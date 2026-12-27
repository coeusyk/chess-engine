"""Adds the alpha-beta mate distance clip (-Dlab.mdp=true) and the per-depth entry count to a candidate tree, by anchor.
   python3 inject.py SEARCHER.java"""
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
text = path.read_text()


def after(anchor, added):
    global text
    assert text.count(anchor) == 1, anchor
    text = text.replace(anchor, anchor + added)


def before(anchor, added):
    global text
    assert text.count(anchor) == 1, anchor
    text = text.replace(anchor, added + anchor)


before("    private static final int INF = 1_000_000;", """    private static final boolean LAB_MDP = Boolean.getBoolean("lab.mdp");
    private static final boolean LAB_COUNT = Boolean.getBoolean("lab.count");
    private long labEntries;
""")
before("        int effectiveDepth = depth;\n        boolean sideToMoveInCheck", """        if (LAB_MDP) {
            alpha = Math.max(alpha, -MATE_SCORE + ply);
            beta = Math.min(beta, MATE_SCORE - ply - 1);
            if (alpha >= beta) {
                return alpha;
            }
        }

""")
after("        if (ACCT) acctAbEntries++;\n", "        labEntries++;\n")
after("        quiescenceNodes++;\n\n        if (ply > seldepth)"[:len("        quiescenceNodes++;\n")], "        labEntries++;\n") if text.count("        quiescenceNodes++;\n") == 1 else None
after("        aborted = false;\n        timeStats.reset();\n", "        labEntries = 0;\n")
before("            // Stop before starting the next depth if the soft time budget or node budget is", """            if (LAB_COUNT) {
                System.out.println("info string lab depth " + depth + " entries " + labEntries + " score " + bestScore + " mw 0");
            }

""")
path.write_text(text)
