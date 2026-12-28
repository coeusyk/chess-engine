"""Applies one change at a time to Searcher.java, runs the tests of the rule and lists the ones that fail.
   python3 mutants.py OUT.txt"""
import glob
import pathlib
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

SEARCHER = pathlib.Path("engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java")
MOVE = "if (mateDistanceEnabled && alpha >= MATE_SCORE - ply - 3 && !board.givesCheck(move)) {"
GUARD = ("bestScore >= MATE_SCORE - MAX_PLY && bestScore == alphaOrig\n"
         "                            || bestScore <= -(MATE_SCORE - MAX_PLY) && bestScore == beta)")
BOUND = "TTBound bound = resolveBound(bestScore, alphaOrig, beta);"
MUTANTS = [
    ("none", None, None),
    ("no rule at all", "this.mateDistanceEnabled = switches.on(SearchSwitches.Feature.MATE_DISTANCE);",
     "this.mateDistanceEnabled = false;"),
    ("upper node bound one ply tighter", "beta = Math.min(beta, MATE_SCORE - ply - 1);",
     "beta = Math.min(beta, MATE_SCORE - ply - 2);"),
    ("lower node bound one ply tighter", "alpha = Math.max(alpha, -MATE_SCORE + ply);",
     "alpha = Math.max(alpha, -MATE_SCORE + ply + 1);"),
    ("move bound one ply earlier", MOVE, MOVE.replace("- ply - 3", "- ply - 4")),
    ("check test inverted", MOVE, MOVE.replace("!board.givesCheck", "board.givesCheck")),
    ("floor removed", "            bestScore = Math.max(bestScore, alphaOrig);\n", ""),
    ("correction history guard removed", " && !mateScoreOfTheWindow) {", ") {"),
    ("guard without the cut on a mated beta",
     "\n                            || bestScore <= -(MATE_SCORE - MAX_PLY) && bestScore == beta)", ")"),
    ("guard without the fail low on a winning alpha",
     "bestScore >= MATE_SCORE - MAX_PLY && bestScore == alphaOrig\n                            || ", ""),
    ("mate verification never runs", "if (searchingSkipped || !mustSearchSkippedMoves(",
     "if (true || !mustSearchSkippedMoves("),
    # The mutants of the review of b407dd30 and their neighbours.
    ("guard threshold at the node's own ply", GUARD, GUARD.replace("MATE_SCORE - MAX_PLY", "MATE_SCORE - ply - 5")),
    ("move bound only at the threshold itself", MOVE, MOVE.replace("alpha >=", "alpha ==")),
    ("floored node stored as exact", BOUND,
     "TTBound bound = alphaOrig >= MATE_SCORE - ply - 3 && bestScore == alphaOrig\n"
     "                    ? TTBound.EXACT : resolveBound(bestScore, alphaOrig, beta);"),
    ("floored node stores another score", "scoreToTT(bestScore, ply), bound);",
     "scoreToTT(alphaOrig >= MATE_SCORE - ply - 3 && bestScore == alphaOrig ? 0 : bestScore, ply), bound);"),
    ("captures and promotions not skipped", MOVE,
     MOVE.replace("!board.givesCheck(move)", "!board.givesCheck(move) && isQuietMove(board, move)")),
    ("en passant checks skipped", MOVE,
     MOVE.replace("!board.givesCheck(move)", "(!board.givesCheck(move) || Move.isEnPassant(move))")),
    ("skip condition reads the entry alpha", MOVE, MOVE.replace("alpha >=", "alphaOrig >=")),
    # Added on a417664c: the guard widened to every mate value, and each half widened alone.
    ("guard widened to every mate value", "(" + GUARD, "(Math.abs(bestScore) >= MATE_SCORE - MAX_PLY)"),
    ("guard widened to every winning value", "bestScore >= MATE_SCORE - MAX_PLY && bestScore == alphaOrig",
     "bestScore >= MATE_SCORE - MAX_PLY"),
    ("guard widened to every mated value", "bestScore <= -(MATE_SCORE - MAX_PLY) && bestScore == beta",
     "bestScore <= -(MATE_SCORE - MAX_PLY)"),
    # Added after the review of the branch.
    ("node with every move skipped not verified while the bounds are on",
     "if (searchingSkipped || !mustSearchSkippedMoves(",
     "if (searchingSkipped || (bestScore == -INF && mateDistanceEnabled) || !mustSearchSkippedMoves("),
    ("floored fail low claims one more than alpha", "bestScore = Math.max(bestScore, alphaOrig);",
     "bestScore = Math.max(bestScore, alphaOrig + 1);"),
]
TESTS = "MateDistanceBoundTest,UciGoMateTest,UnprovenMateScoreTest"
REPORTS = ["engine-core/target/surefire-reports", "engine-uci/target/surefire-reports"]

original = SEARCHER.read_text()
with open(sys.argv[1], "w") as out:
    for name, old, new in MUTANTS:
        text = original
        if old is not None:
            assert text.count(old) == 1, name
            text = text.replace(old, new)
        SEARCHER.write_text(text)
        for d in REPORTS:
            shutil.rmtree(d, ignore_errors=True)
        run = subprocess.run(["mvn", "-B", "-q", "-o", "-pl", "engine-core,engine-uci", "-am", "test", f"-Dtest={TESTS}",
                              "-Dsurefire.failIfNoSpecifiedTests=false", "-Dmaven.test.failure.ignore=true"],
                             capture_output=True, text=True)
        ran, failed = 0, []
        for path in [p for d in REPORTS for p in glob.glob(d + "/TEST-*.xml")]:
            for case in ET.parse(path).getroot().iter("testcase"):
                ran += 1
                if case.find("failure") is not None or case.find("error") is not None:
                    failed.append(case.get("classname").rsplit(".", 1)[-1] + "." + case.get("name"))
        line = f"MUTANT {name}: maven exit {run.returncode}, {ran} tests run, {len(failed)} failed"
        for text_line in [line] + ["    " + f for f in sorted(failed)]:
            print(text_line, flush=True)
            out.write(text_line + "\n")
        if run.returncode:
            print(run.stdout[-3000:], flush=True)
SEARCHER.write_text(original)
