"""Quality of late moves (#601). quality.py GAMES.jsonl DEVELOP.jar STOCKFISH OUT.jsonl [engine args]. Late: hard limit of 5 ms or less. At most 300 positions, evenly spread, more than one legal move."""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
games, jar, sf, out = sys.argv[1:5]; args = sys.argv[5:]
P = []
for l in open(games):
    g = json.loads(l)
    P += [(g["fen"], g["moves"][:r[2]], g["moves"][r[2]], r[3], g["game"]) for r in g["rows"] if len(r) > 8 and r[20] <= 5 and r[2] < len(g["moves"])]
f = subprocess.run(["java", "-cp", f"{jar}:.", "First"], input="\n".join(f"{p[0]}|{' '.join(p[1])}" for p in P) + "\n", capture_output=True, text=True).stdout.split("\n")
P = [(*p, x.split()[1]) for p, x in zip(P, f) if int(x.split()[0]) > 1]; n = len(P); k = min(300, n); P = [P[i * n // k] for i in range(k)]
class E:
    def __init__(s, cmd):
        s.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    def ask(s, t, w):
        s.p.stdin.write(t + "\n"); s.p.stdin.flush(); r = []
        for l in s.p.stdout:
            r.append(l.strip())
            if l.startswith(w): return r
v = E(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar, *args]); v.ask("uci", "uciok"); v.ask("setoption name Hash value 16\nisready", "readyok"); at = {}
for fen, m, played, clock, game, first in P:  # the floor of develop: a soft limit of 50 ms and a hard one of 100, one engine and nothing else running
    if at.get("g") != game: v.ask("ucinewgame\nisready", "readyok"); at["g"] = game
    c = max(1, int(clock)); at[len(m), game] = v.ask(f"position fen {fen} moves {' '.join(m)}\ngo wtime {c} btime {c} winc 0 binc 0", "bestmove")[-1].split()[1]
v.p.kill()
def judge(part):
    e = E([sf]); e.ask("uci", "uciok"); e.ask("setoption name UCI_ShowWDL value true\nsetoption name Hash value 64\nisready", "readyok"); R = []
    for fen, m, played, clock, game, first in part:
        def val(move=None):
            o = e.ask(f"position fen {fen} moves {' '.join(m)}\ngo depth 16" + (f" searchmoves {move}" if move else ""), "bestmove"); l = [x for x in o if " wdl " in x and "bound" not in x][-1]
            w, d, _ = map(int, re.search(r"wdl (\d+) (\d+) (\d+)", l).groups()); return (w + d / 2) / 1000, o[-1].split()[1]
        best, bm = val(); names = {"late": played, "floor50": at[len(m), game], "first": first}; cache = {bm: best}
        for x in names.values():
            if x not in cache: cache[x] = val(x)[0]
        top = max(cache.values()); R.append({"game": game, "ply": len(m), "best": top, "moves": names, "loss": {a: round(top - cache[x], 4) for a, x in names.items()}})
    e.p.kill(); return R
with ThreadPoolExecutor(8) as pool: R = [r for x in pool.map(judge, [P[i::8] for i in range(8)]) for r in x]
open(out, "w").write("\n".join(json.dumps(r) for r in R) + "\n")
import statistics as st, random
print(f"{games.rsplit('/', 1)[-1]}: {n} late positions with a choice, {len(R)} judged, {len({r['game'] for r in R})} games, best value between 0.1 and 0.9 in {sum(.1 < r['best'] < .9 for r in R)}")
for a in ("late", "floor50", "first"):
    x = [r["loss"][a] for r in R]; print(f"  {a:8} mean loss {100 * st.mean(x):6.2f} points per 100, losing 5 or more: {sum(i >= .05 for i in x)}, 20 or more: {sum(i >= .2 for i in x)}")
random.seed(1); G = sorted({r["game"] for r in R}); D = {g: [r["loss"]["late"] - r["loss"]["floor50"] for r in R if r["game"] == g] for g in G}
b = sorted(st.mean([z for g in random.choices(G, k=len(G)) for z in D[g]]) for _ in range(4000)); print("  late minus floor50, 95 percent over games: %.2f to %.2f" % (100 * b[100], 100 * b[3900]))
