#!/usr/bin/env python3
"""Run one DeltaCounts mode against one engine jar and write its table. Counts only, no times.

  measure.py bench JAR LABEL EVALUATOR --depth 13 --fens bench31.fen --out DIR
  measure.py scan  JAR LABEL EVALUATOR --fens queen-capture-children.fen --out DIR
  measure.py moves JAR LABEL EVALUATOR --depth 8 --fens real200.fen [--delta-off] --out DIR
  measure.py children JAR --fens parents.fen --count 1689 > queen-capture-children.fen

EVALUATOR is "classical" or the path of a network file (the file is then called "nnue" in the table name).
"""
import argparse
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def run(jar, classes, jvm, args):
    cp = "%s%s%s" % (classes, ":" if sys.platform != "win32" else ";", jar)
    cmd = ["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", *jvm, "-cp", cp,
           "coeusyk.game.chess.core.search.DeltaCounts", *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["bench", "scan", "moves", "children"])
    p.add_argument("jar")
    p.add_argument("label", nargs="?", default="")
    p.add_argument("evaluator", nargs="?", default="classical")
    p.add_argument("--depth", type=int, default=8)
    p.add_argument("--fens", required=True)
    p.add_argument("--count", type=int, default=1689)
    p.add_argument("--delta-off", action="store_true")
    p.add_argument("--out")
    a = p.parse_args()
    fens = str(pathlib.Path(a.fens).resolve())
    jar = str(pathlib.Path(a.jar).resolve())
    with tempfile.TemporaryDirectory() as classes:
        subprocess.run(["javac", "-cp", jar, "-d", classes, str(HERE / "DeltaCounts.java")], check=True,
                       capture_output=True, text=True)
        if a.mode == "children":
            sys.stdout.write(run(jar, classes, [], ["children", fens, str(a.count)]))
            return
        evaluator = a.evaluator if a.evaluator == "classical" else str(pathlib.Path(a.evaluator).resolve())
        kind = "classical" if a.evaluator == "classical" else "nnue"
        if a.mode == "bench":
            out = run(jar, classes, ["-Dvex.nodeAccounting=true"], ["bench", fens, str(a.depth), evaluator])
            name = "bench-d%d-%s-%s.tsv" % (a.depth, kind, a.label)
        elif a.mode == "scan":
            out = run(jar, classes, [], ["scan", fens, evaluator])
            name = "scan-%s-%s.tsv" % (kind, a.label)
        else:
            jvm = ["-Dvex.off=q_delta"] if a.delta_off else []
            out = run(jar, classes, jvm, ["moves", fens, str(a.depth), evaluator])
            name = "moves-d%d-%s-%s%s.tsv" % (a.depth, kind, a.label, "-off" if a.delta_off else "")
    target = pathlib.Path(a.out) / name
    target.write_text(out)
    print(target.name, len(out.splitlines()), "lines")


if __name__ == "__main__":
    main()
