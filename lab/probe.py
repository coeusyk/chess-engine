"""Depth probe of one position with the key on and off: move, score and line per depth.
   python3 probe.py JAR NETWORK FEN MAXDEPTH"""
import re
import subprocess
import sys

jar, network, fen, depth = sys.argv[1:5]
for ev in ("classical", "nnue"):
    for off in ([], ["-Dvex.off=promo_order"]):
        uci = ["uci", "setoption name Hash value 16", "setoption name OwnBook value false",
               "setoption name SyzygyOnline value false"]
        if ev == "nnue":
            uci += ["setoption name StrictNnue value true", "setoption name EvalFile value " + network,
                    "setoption name EvalType value NNUE"]
        uci += ["ucinewgame", "position fen " + fen, "go depth " + depth]
        p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", *off, "-jar", jar],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        p.stdin.write("\n".join(uci) + "\n")
        p.stdin.flush()
        for line in p.stdout:
            m = re.match(r"info depth (\d+).*? score (\S+ -?\d+).*? pv (.*)", line)
            if m:
                print(ev, "key", "off" if off else "on", "depth", m[1], m[2], "pv", " ".join(m[3].split()[:6]))
            if line.startswith("bestmove"):
                break
        p.stdin.write("quit\n")
        p.stdin.flush()
        p.wait(10)
