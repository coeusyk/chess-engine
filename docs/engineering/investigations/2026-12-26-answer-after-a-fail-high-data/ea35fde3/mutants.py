"""Plants one fault at a time in the rule of the answer after a fail high and lists the tests that fail.
   python3 mutants.py OUT.txt     from the repository root. Searcher.java is changed and put back."""
import glob
import pathlib
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

SEARCHER = pathlib.Path("engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java")
MUTANTS = [
    ("none", None, None),
    ("no rule at all", "if (failHigh == null || !failHighAnswerEnabled", "if (true || !failHighAnswerEnabled"),
    ("no mate condition", " || Math.abs(failHigh.bestScore) >= TB_WIN_SCORE\n", "\n"),
    ("no higher score condition", " || cut.bestScore > failHigh.bestScore\n", "\n"),
    ("no same move condition", "|| sameMove(failHigh.bestMove, lastDepthMove) ", ""),
    ("no clock condition", "\n                || !clockExpired.getAsBoolean()) {", ") {"),
    ("a move searched to the end again is not forgotten",
     "if (unconfirmedFailHigh != null && sameMove(move, unconfirmedFailHigh.bestMove)) {", "if (false) {"),
    ("the first of two fail highs is kept", "                unconfirmedFailHigh = iteration;",
     "                if (unconfirmedFailHigh == null) unconfirmedFailHigh = iteration;"),
    ("the score is not marked as a bound", "failHigh.principalVariation, true, false, true);",
     "failHigh.principalVariation, true, false, false);"),
]
TESTS = "FailHighAnswerTest,UciInfoLineTest"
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
        run = subprocess.run(["mvn", "-B", "-q", "-pl", "engine-core,engine-uci", "-am", "test", f"-Dtest={TESTS}",
                              "-Dsurefire.failIfNoSpecifiedTests=false", "-Dmaven.test.failure.ignore=true"], capture_output=True, text=True)
        ran, failed = 0, []
        for path in [p for d in REPORTS for p in glob.glob(d + "/TEST-*.xml")]:
            for case in ET.parse(path).getroot().iter("testcase"):
                ran += 1
                if case.find("failure") is not None or case.find("error") is not None:
                    failed.append(case.get("classname").rsplit(".", 1)[-1] + "." + case.get("name"))
        for line in [f"MUTANT {name}: maven exit {run.returncode}, {ran} tests run, {len(failed)} failed"] + ["    " + f for f in sorted(failed)]:
            print(line, flush=True)
            out.write(line + "\n")
        if run.returncode:
            print(run.stdout[-3000:], flush=True)
SEARCHER.write_text(original)
