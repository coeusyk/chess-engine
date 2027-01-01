"""Independent recheck of the two screens of PR #584. Shares no code with check.py or pair_screen.py.

Recomputes the results and the pair statistics from the raw games, and looks for an effect of low host memory: depth, thinking time and the
longest moves of each side, in blocks of games in the order they were finished. Usage: python3 recheck.py PGN LOG"""
import collections, math, re, statistics, sys

games, tags, body = [], {}, []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    line = line.rstrip("\r\n")
    m = re.match(r'\[(\w+) "(.*)"\]', line)
    if m:
        if body:
            games.append((tags, " ".join(body)))
            tags, body = {}, []
        tags[m[1]] = m[2]
    elif line:
        body.append(line)
games.append((tags, " ".join(body)))
print("games", len(games), "names", collections.Counter((t["White"], t["Black"]) for t, _ in games))

# results from the log, which names the pair partners by game number
log = open(sys.argv[2], encoding="utf-8", errors="replace").read()
res = {}
for n, w, b, r, why in re.findall(r"Finished game (\d+) \((\w+) vs (\w+)\): (\S+) \{(.*?)\}", log):
    res[int(n)] = (w, r, why)
w = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}
score = {n: (w[r] if side == "NEW" else 1 - w[r]) for n, (side, r, _) in res.items()}
print("log games", len(res), "endings", collections.Counter(re.sub(r"White|Black", "X", x[2]) for x in res.values()).most_common(8))
print("W D L of NEW", sum(s == 1 for s in score.values()), sum(s == .5 for s in score.values()), sum(s == 0 for s in score.values()))
pairs = [(score[n] + score[n + 1]) / 2 for n in range(1, len(res) + 1, 2)]
for n in range(1, len(res) + 1, 2):
    assert {res[n][0], res[n + 1][0]} == {"NEW", "OLD"}
p = statistics.fmean(pairs)
se = statistics.stdev(pairs) / math.sqrt(len(pairs))
elo = -400 * math.log10(1 / p - 1)
slope = 400 / (math.log(10) * p * (1 - p))
print(f"pairs {len(pairs)} score {p:.5f} Elo {elo:+.2f} SE {se*slope:.2f} threshold {-1.645*se*slope:.2f} verdict {'FAIL' if elo < -1.645*se*slope else 'PASS'}")
# opening pairs really share an opening: compare the starting position of game records with the same Round pair is not in the log, so by FEN count
print("openings", collections.Counter(collections.Counter(t.get("FEN", "") for t, _ in games).values()))

# play conditions
move = re.compile(r"\{\s*([+-]?[M\d.]+)/(\d+)\s+([\d.]+)s")
rows = []
for i, (t, text) in enumerate(games):
    side = 0 if " b " not in t.get("FEN", " w ") else 1
    ply = side
    for s, d, sec in move.findall(text):
        who = t["White"] if ply % 2 == 0 else t["Black"]
        rows.append((i, who, int(d), float(sec), ply))
        ply += 1
block = max(1, len(games) // 8)
print("block  depth NEW/OLD   seconds NEW/OLD   moves over 0.7 s NEW/OLD")
for k in range(0, len(games), block):
    r = [x for x in rows if k <= x[0] < k + block]
    f = lambda who, j: [x[j] for x in r if x[1] == who]
    print(f"{k:5}  {statistics.fmean(f('NEW',2)):.2f} {statistics.fmean(f('OLD',2)):.2f}   {statistics.fmean(f('NEW',3)):.4f} {statistics.fmean(f('OLD',3)):.4f}   "
          f"{sum(x > .7 for x in f('NEW',3))} {sum(x > .7 for x in f('OLD',3))}")
for who in ("NEW", "OLD"):
    d = [x[2] for x in rows if x[1] == who]; s = sorted(x[3] for x in rows if x[1] == who)
    print(who, "moves", len(d), "mean depth %.3f" % statistics.fmean(d), "mean s %.4f" % statistics.fmean(s), "p99 %.3f" % s[int(.99 * len(s))], "longest", s[-3:])
