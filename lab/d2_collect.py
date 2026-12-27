"""One engine over the study positions at a node limit, with the probe writing records.
   python3 d2_collect.py JAR EVAL(classical|PATH.nnue) NODES PART PARTS OUT.csv"""
import glob, subprocess, sys

jar, ev, nodes, part, parts, out = sys.argv[1:7]


def positions():
    seen = []
    files = ["lab/bench31.fens", "lab/middle40.fens"] + sorted(
        f for f in glob.glob("bench/nnue-corpus/*.epd") if not f.endswith("random-legal.epd"))
    for path in files:
        for line in open(path).read().split("\n"):
            f = line.split()
            if len(f) < 4 or line.startswith("#"):
                continue
            clocks = f[4:6] if len(f) >= 6 and f[4].isdigit() and f[5].isdigit() else ["0", "1"]
            fen = " ".join(f[:4] + clocks)
            if fen not in seen:
                seen.append(fen)
    return seen


p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", "-Dvex.d2.out=" + out,
                      "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                     text=True, bufsize=1)


def send(s):
    p.stdin.write(s + "\n")
    p.stdin.flush()


def until(token):
    for line in p.stdout:
        if line.startswith(token):
            return line
    raise SystemExit("engine ended")


send("uci")
until("uciok")
send("setoption name Hash value 16")
if ev != "classical":
    send("setoption name StrictNnue value true")
    send("setoption name EvalFile value " + ev)
    send("setoption name EvalType value NNUE")
send("isready")
until("readyok")
mine = positions()[int(part)::int(parts)]
for fen in mine:
    send("ucinewgame")
    send("isready")
    until("readyok")
    send("position fen " + fen)
    send("go nodes " + nodes)
    until("bestmove")
send("quit")
p.wait(60)
print(ev.split("/")[-1], "part", part, "positions", len(mine))
