"""Positions before each Vex move in the external games, with Vex's and the opponent's recorded scores.
Usage: ext.py <out dir> <pgn> <tag> [<pgn> <tag> ...]. Scores are read from the move that carries the comment."""
import re, sys
import chess.pgn

out = sys.argv[1]
rx = re.compile(r"^([+-](?:M\d+|\d+\.\d+))/(\d+)")


def score(c):
    m = rx.match(c.strip())
    if not m:
        return None, None
    s = m.group(1)
    v = (3200 if s[0] == "+" else -3200) if "M" in s else int(round(float(s) * 100))
    return max(-3200, min(3200, v)), int(m.group(2))


fens, meta = [], []
for k in range(2, len(sys.argv), 2):
    with open(sys.argv[k]) as f:
        g = 0
        while (game := chess.pgn.read_game(f)) is not None:
            g += 1
            vex = chess.WHITE if game.headers["White"].startswith("Vex") else chess.BLACK
            res = {"1-0": 1, "0-1": 0, "1/2-1/2": .5}[game.headers["Result"]]
            res = res if vex == chess.WHITE else 1 - res
            nodes = list(game.mainline())
            for i, nd in enumerate(nodes):
                b = nd.parent.board()
                if b.turn != vex:
                    continue
                s, d = score(" ".join(nd.comments))
                o, od = score(" ".join(nodes[i + 1].comments)) if i + 1 < len(nodes) else (None, None)
                fens.append(b.fen())
                cap = b.is_capture(nd.move)
                meta.append([sys.argv[k + 1], g, i, 1 if vex else -1, res, s, d, o, od, int(b.is_check()), int(cap)])
open(out + "/out/ext_fens.txt", "w").write("\n".join(fens) + "\n")
open(out + "/out/ext_meta.tsv", "w").write("\n".join("\t".join("" if x is None else str(x) for x in r) for r in meta) + "\n")
print(len(fens), "positions before a Vex move")
# how the losses develop, read from the opponent's own score
import collections
by = collections.defaultdict(list)
for r in meta:
    if r[7] is not None:
        by[r[0], r[1]].append(r)
for tag in sorted({r[0] for r in meta}):
    L = [v for (t, _), v in by.items() if t == tag and v[0][4] == 0]
    jump, span, lag = [], [], []
    for v in L:
        o = [r[7] for r in v]
        hi = next((i for i, x in enumerate(o) if x >= 300), None)
        if hi is None:
            continue
        lo = max((i for i in range(hi) if o[i] < 100), default=-1)
        span.append(hi - lo)
        seq = o[max(lo, 0): hi + 1]
        jump.append(max([b - a for a, b in zip(seq, seq[1:])] or [0]))
        lag.append(v[hi][5] if v[hi][5] is not None else 0)
    span.sort(); jump.sort(); lag.sort(); q = lambda x, p: x[int(p * (len(x) - 1))]
    print(tag, "losses", len(L), "| Vex moves from opponent <+1 to >=+3: quartiles", [q(span, p) for p in (.25, .5, .75)],
          "| largest single step cp", [q(jump, p) for p in (.25, .5, .75)], "| Vex's own score at that moment", [q(lag, p) for p in (.25, .5, .75)],
          "| one step of 200+:", sum(j >= 200 for j in jump), "of", len(jump))
