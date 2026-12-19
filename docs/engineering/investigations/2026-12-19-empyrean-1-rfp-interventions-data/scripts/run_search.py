"""One UCI search with the registered tactical harness's options, with diagnostic system properties.

Usage: python run_search.py JAR NETWORK EVAL FEN OUT_PREFIX [PROP=VALUE ...]
  EVAL is nnue or classical. The properties are passed as -DPROP=VALUE through JDK_JAVA_OPTIONS.
  Writes OUT_PREFIX.err (stderr, the trace) and OUT_PREFIX.out (the UCI output).
  The go command is the registered re-search: go nodes 10000000 movetime 120000.
"""
import os
import subprocess
import sys

jar, net, ev, fen, out = sys.argv[1:6]
props = sys.argv[6:]
env = dict(os.environ, JDK_JAVA_OPTIONS=" ".join("-D" + p for p in props))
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
