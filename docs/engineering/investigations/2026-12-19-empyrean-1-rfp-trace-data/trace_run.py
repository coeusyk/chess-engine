"""Run one traced search over UCI with the registered tactical harness's options and keep everything it prints.

Usage: python trace_run.py JAR NETWORK EVAL FEN ROOT_MOVE ITERS OUT_PREFIX [OFF]
  EVAL is nnue or classical. ITERS is a comma list of iterations to trace. OFF is an optional vex.off value.
  Writes OUT_PREFIX.err (the trace on stderr) and OUT_PREFIX.out (the UCI output).
"""
import os
import subprocess
import sys

jar, net, ev, fen, root, iters, out = sys.argv[1:8]
off = sys.argv[8] if len(sys.argv) > 8 else ""
opts = ["-Ddiag.trace.root=" + root, "-Ddiag.trace.iters=" + iters, "-Ddiag.trace.maxPly=6", "-Ddiag.trace.roots=true"]
if off:
    opts.append("-Dvex.off=" + off)
env = dict(os.environ, JDK_JAVA_OPTIONS=" ".join(opts))
cmds = ["setoption name Threads value 1", "setoption name Hash value 64", "setoption name OwnBook value false",
        "setoption name SyzygyOnline value false"]
if ev == "nnue":
    cmds += ["setoption name StrictNnue value true", "setoption name EvalFile value " + net,
             "setoption name EvalType value NNUE"]
cmds += ["isready", "ucinewgame", "position fen " + fen, "go nodes 10000000 movetime 120000"]
with open(out + ".err", "w") as err, open(out + ".out", "w") as uci:
    p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=err, text=True, env=env)
    p.stdin.write("\n".join(cmds) + "\n")
    p.stdin.flush()
    for line in p.stdout:
        uci.write(line)
        if line.startswith("bestmove"):
            break
    p.stdin.write("quit\n")
    p.stdin.flush()
    p.wait(timeout=60)
