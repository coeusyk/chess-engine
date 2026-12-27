"""Applies one change at a time to Board.java, runs the long game tests and lists the ones that fail.
   python3 mutants.py OUT.txt"""
import glob
import pathlib
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

BOARD = pathlib.Path("engine-core/src/main/java/coeusyk/game/chess/core/models/Board.java")
RESERVE = "reserveHistory(zobristSP + 1 + SEARCH_HEADROOM);"
MUTANTS = [
    ("none", None, None),
    ("makeMove reserves nothing above the game", RESERVE, "reserveHistory(zobristSP + 1);"),
    ("headroom 128", "SEARCH_HEADROOM = 160;", "SEARCH_HEADROOM = 128;"),
    ("keys above the initial length are not popped", "if (zobristSP > 0) {",
     "if (zobristSP > 0 && zobristSP <= UNMAKE_POOL_SIZE) {"),
    ("makeMove never grows", RESERVE, ";"),
    ("growth drops the position keys", "zobristStack = Arrays.copyOf(zobristStack, grown);",
     "zobristStack = new long[grown];"),
    ("snapshot trusts the half move clock",
     "int first = Math.max(repetitionFloor, zobristSP - 1 - Math.max(0, halfmoveClock));",
     "int first = zobristSP - 1 - Math.max(0, halfmoveClock);"),
]
REPORTS = ["engine-core/target/surefire-reports", "engine-uci/target/surefire-reports"]

original = BOARD.read_text()
with open(sys.argv[1], "w") as out:
    for name, old, new in MUTANTS:
        text = original
        if old is not None:
            assert text.count(old) == 1, name
            text = text.replace(old, new)
        BOARD.write_text(text)
        for d in REPORTS:
            shutil.rmtree(d, ignore_errors=True)
        run = subprocess.run(["mvn", "-B", "-q", "-pl", "engine-core,engine-uci", "-am", "test",
                              "-Dtest=BoardLongGameTest,UciLongGameTest",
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
BOARD.write_text(original)
