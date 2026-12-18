"""Score FENs with one Vex evaluator through UCI. Usage: score.py JAR EVAL(classical|net path) MODE(eval|nodes N) FENS OUT SHARD/OF

One FEN per line in FENS. Writes one integer per line (side to move centipawns, mate as +/-32000-ish sign kept). Stops if an answer takes over 20 s.
"""
import re
import subprocess
import sys
import threading

jar, ev, mode, fens, out, shard = sys.argv[1:7]
k, of = map(int, shard.split("/"))
rows = [l.rstrip("\n") for l in open(fens)]
p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx700m", "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)


def send(s):
    p.stdin.write(s + "\n")


def until(pred):
    t = threading.Timer(20, p.kill)
    t.start()
    last = None
    try:
        for line in p.stdout:
            if "Failed to load" in line or "falling back" in line.lower():
                raise SystemExit(line)
            last = line
            if pred(line):
                return line, seen
            seen.append(line)
        raise SystemExit("engine stopped, last line " + repr(last))
    finally:
        t.cancel()


seen = []
send("setoption name Hash value 16")
if ev != "classical":
    send("setoption name StrictNnue value true")
    send("setoption name EvalFile value " + ev)
    send("setoption name EvalType value NNUE")
send("isready")
until(lambda l: l.startswith("readyok"))
final = re.compile(r"final\s+([+-]?\d+)\s+cp") if ev == "classical" else re.compile(r"int16 score\s+([+-]?\d+) cp")
score = re.compile(r"score (cp|mate) (-?\d+)")
with open(out + "." + str(k), "w") as f:
    for i in range(k, len(rows), of):
        seen = []
        if mode == "eval":
            send("position fen " + rows[i])
            send("eval")
            line, _ = until(lambda l: final.search(l))
            v = int(final.search(line).group(1))
            if ev != "classical":
                until(lambda l: "oracle score" in l)
        else:
            send("ucinewgame")
            send("position fen " + rows[i])
            send("go nodes " + mode)
            until(lambda l: l.startswith("bestmove"))
            s = [m for m in (score.search(x) for x in seen) if m]
            v = None
            if s:
                kind, n = s[-1].groups()
                v = int(n) if kind == "cp" else (32000 if int(n) > 0 else -32000)
        f.write(f"{i}\t{v}\n")
send("quit")
p.wait(20)
