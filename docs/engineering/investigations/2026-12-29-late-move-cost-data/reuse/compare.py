"""Sends one stream to two jars and compares every line of output without times. "?go" is stopped or hit, only its legal end is awaited. "!go" only clears the tables."""
import re, subprocess, sys, time
def run(jar, stream):
    p = subprocess.Popen(["java", "-Xmx700m", "--add-modules", "jdk.incubator.vector", "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1); o = []
    def send(x): p.stdin.write(x + "\n"); p.stdin.flush()
    def until(w):
        r = []
        for l in p.stdout:
            r.append(re.sub(r" (time|nps|hashfull) \d+", "", l.rstrip()))
            if l.startswith(w): return r
        raise RuntimeError("engine ended: " + jar)
    send("uci"); until("uciok"); send("isready"); until("readyok")
    for x in stream:
        if x.startswith("?"):
            send(x[1:]); time.sleep(0.02); send("ponderhit" if "ponder" in x else "stop"); until("bestmove"); o.append((x, []))
        elif x.startswith("!"): send(x[1:]); until("bestmove"); o.append((x, []))
        elif x.startswith("go"): send(x); o.append((x, until("bestmove")))
        else: send(x); send("isready"); o.append((x, until("readyok")))
    send("quit"); p.wait(10); return o
S = open(sys.argv[3]).read().split("\n")[:-1]; a, b = run(sys.argv[1], S), run(sys.argv[2], S); bad = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
print(sys.argv[3], "commands", len(a), "compared searches", sum(x.startswith("go") for x in S), "output lines", sum(len(y) for _, y in a), "different", len(bad))
for i in bad[:2]: print("  ", a[i][0][:200], a[i][1][-1:], b[i][1][-1:], "before it:", S[i - 1][:150])
