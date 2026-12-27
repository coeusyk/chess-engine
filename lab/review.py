"""Review probes for the bounds from the mate distance.
   python3 review.py probe TREE    adds one printing test to UnprovenMateScoreTest
   python3 review.py mutant TREE   keeps the verification predicate but never runs the verification pass
   python3 review.py report TREE   prints the failing tests of the last run"""
import glob
import pathlib
import sys
import xml.etree.ElementTree as ET

mode, tree = sys.argv[1], pathlib.Path(sys.argv[2])
base = tree / "engine-core/src"
searcher = base / "main/java/coeusyk/game/chess/core/search/Searcher.java"
test = base / "test/java/coeusyk/game/chess/core/search/UnprovenMateScoreTest.java"

PROBE = r'''
    @Test
    void reviewProbe() {
        for (boolean boundsOff : new boolean[] {false, true}) {
            SearchSwitches off = boundsOff ? SearchSwitches.withOff(Feature.MATE_VERIFY, Feature.MATE_DISTANCE)
                    : SearchSwitches.withOff(Feature.MATE_VERIFY);
            int total = 0, back = 0, bad = 0, mated = 0, matedBack = 0, matedBad = 0;
            for (Node node : nodes(n -> !n.proven())) {
                int score = search(node, off);
                boolean refuted = !claimIsProven(node, score);
                total++;
                if (score == node.score()) back++;
                if (refuted) bad++;
                if (node.alphaIsMated()) {
                    mated++;
                    if (score == node.score()) matedBack++;
                    if (refuted) matedBad++;
                    System.out.println("PROBE node bounds=" + (boundsOff ? "off" : "on") + " score=" + score
                            + " recorded=" + node.score() + " beta=" + node.beta() + " refuted=" + refuted + " " + node.fen());
                }
            }
            System.out.println("PROBE verification off, bounds " + (boundsOff ? "off" : "on") + ": refuted nodes " + total
                    + ", recorded score back " + back + ", claim refuted " + bad + "; mated window " + mated + ", back "
                    + matedBack + ", claim refuted " + matedBad);
        }
        // Parents of closed (ply 4, beta two above the lowest score) and of floored (four above) children.
        for (int above : new int[] {2, 4}) {
            for (boolean boundsOff : new boolean[] {false, true}) {
                int beta = -MATE + 4 + above;
                Node node = new Node("CLASSICAL", "", true, 0, 0, 4, 4, beta - 1, beta, 5,
                        "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", "");
                Searcher searcher = searcher(node,
                        boundsOff ? SearchSwitches.withOff(Feature.MATE_DISTANCE) : SearchSwitches.production());
                Board board = board(node.fen());
                int score = alphaBeta(searcher, board, node);
                System.out.println("PROBE corr above=" + above + " bounds=" + (boundsOff ? "off" : "on") + " score=" + score
                        + " beta=" + beta + " lowestCorrectionWhite=" + lowestCorrection(searcher, board));
            }
        }
    }

    // ---- How the correction works ----
'''


def replace(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1, old
    path.write_text(text.replace(old, new))


if mode == "probe":
    replace(test, "    // ---- How the correction works ----\n", PROBE)
elif mode == "mutant":
    replace(searcher, "if (searchingSkipped || !mustSearchSkippedMoves(", "if (true || searchingSkipped || !mustSearchSkippedMoves(")
else:
    ran, failed = 0, []
    for path in glob.glob(str(tree / "engine-core/target/surefire-reports/TEST-*.xml")):
        for case in ET.parse(path).getroot().iter("testcase"):
            ran += 1
            if case.find("failure") is not None or case.find("error") is not None:
                failed.append(case.get("name"))
    print(f"{tree.name}: {ran} tests run, {len(failed)} failed")
    for name in sorted(failed):
        print("    " + name)
