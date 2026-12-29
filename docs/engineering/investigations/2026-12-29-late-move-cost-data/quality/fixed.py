"""Fixed depth and fixed node output of two jars over real games: every info line without time and speed, and the move. Extended position commands, as a GUI sends them."""
import json, re, subprocess, sys
def out(jar, args, games):
    p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    def ask(t, w):
        p.stdin.write(t + "\n"); p.stdin.flush(); r = []
        for l in p.stdout:
            r.append(re.sub(r" (time|nps|hashfull) \d+", "", l.strip()))
            if l.startswith(w): return r
    ask("uci", "uciok"); ask("setoption name Hash value 16\nisready", "readyok"); o = []
    for g in games:
        ask("ucinewgame\nisready", "readyok")
        for n in range(6, len(g["moves"]), 22):
            pos = f"position fen {g['fen']} moves {' '.join(g['moves'][:n])}"
            o.append(ask(pos + "\ngo depth 8", "bestmove")); o.append(ask(pos + "\ngo nodes 20000", "bestmove"))
    ask("quit", "zzz"); return o
G = [json.loads(l) for l in open(sys.argv[1])]
for args in ([], ["--eval-type", "NNUE", "--eval-file", sys.argv[4]]):
    a, b = (out(j, args, G) for j in sys.argv[2:4]); print("Empyrean I" if args else "Classical", len(a), "searches, lines", sum(map(len, a)), "different:", sum(x != y for x, y in zip(a, b)))
