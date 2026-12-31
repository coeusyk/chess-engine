"""Task 2b and 4a: does the static evaluation carry the exact result?

    static.py kbbk        2,000 won positions of two bishops against a king, White to move: Classical against the distance to mate
    static.py rook        the drawn and lost positions of tt/rook/classes.txt: Empyrean I and Classical
"""
import json
import random
import re
import sys

import chess

import lab

OUT = lab.HERE / "tt"


def ranks(v):
    order, r, i = sorted(range(len(v)), key=v.__getitem__), [0.0] * len(v), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            r[k] = (i + j) / 2
        i = j + 1
    return r


def rho(x, y):
    a, b = ranks(x), ranks(y)
    m = (len(a) - 1) / 2
    return sum((p - m) * (q - m) for p, q in zip(a, b)) / (sum((p - m) ** 2 for p in a) * sum((q - m) ** 2 for q in b)) ** 0.5


def auc(high, low):
    r = ranks(high + low)
    return (sum(r[:len(high)]) - len(high) * (len(high) - 1) / 2) / (len(high) * len(low))


def value(vex, fen):
    vex.uci.send("position fen " + fen)
    vex.uci.send("eval")
    vex.uci.send("isready")
    lines, _ = vex.uci.read_until(lambda s: s.startswith("readyok"), 30)
    text = "\n".join(lines)
    found = re.search(r"search uses Classical ([+-]\d+)", text) or re.search(r"final\s+([+-]\d+) cp", text) or \
        re.search(r"(?:oracle|final) score\s+([+-][\d.]+)", text)
    return float(found.group(1))


def kbbk():
    fens, local, rows = lab.positions("kbbk", 2000, 205, 2), lab.Local(), []
    with lab.engine("new") as vex:
        for fen in fens:
            board = chess.Board(fen)
            here, children = local.probe(board)[1], []
            for m in board.legal_moves:
                board.push(m)
                c, d = local.probe(board)
                if c in ("loss", "blessed-loss") and not board.is_checkmate():
                    children.append((abs(d), board.fen()))
                board.pop()
            rows.append({"fen": fen, "dtz": here, "static": value(vex, fen), "children": children})
        for r in rows[:300]:
            r["child_static"] = [(d, -value(vex, f)) for d, f in r["children"]]
            del r["children"]
    for r in rows[300:]:
        del r["children"]
    (OUT / "static-kbbk.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("all won positions: rank correlation of the score with nearness to mate", round(rho([r["static"] for r in rows], [-r["dtz"] for r in rows]), 3))
    for lo, hi in ((2, 12), (13, 18), (19, 24), (25, 40)):
        g = [r for r in rows if lo <= r["dtz"] <= hi]
        print(f"  distance {lo} to {hi}: n {len(g)}, mean score {sum(r['static'] for r in g) / len(g):.0f}, correlation {rho([r['static'] for r in g], [-r['dtz'] for r in g]):.3f}")
    best = [r for r in rows[:300] if len({d for d, _ in r["child_static"]}) > 1]
    top = sum(max(r["child_static"], key=lambda c: c[1])[0] == min(d for d, _ in r["child_static"]) for r in best)
    chance = sum(sum(d == min(x for x, _ in r["child_static"]) for d, _ in r["child_static"]) / len(r["child_static"]) for r in best)
    print(f"  the move with the best static score is a fastest move in {top} of {len(best)}, by chance {chance:.0f}")


def rook():
    rows = [l.split("\t") for l in (OUT / "rook/classes.txt").read_text().splitlines()]
    res = []
    for net in (True, False):
        with lab.engine("new", net=net) as vex:
            v = [(k, f, value(vex, f)) for k, f in rows]
        res += [{"net": net, "class": k, "fen": f, "static": x} for k, f, x in v]
        d, l = [x for k, _, x in v if k == "draw"], [x for k, _, x in v if k == "loss"]
        print("Empyrean I" if net else "Classical", "draws", len(d), "mean", round(sum(d) / len(d)), "losses", len(l), "mean", round(sum(l) / len(l)), "area under the curve", round(auc(d, l), 3))
    (OUT / "rook/static.jsonl").write_text("".join(json.dumps(r) + "\n" for r in res))


if __name__ == "__main__":
    assert abs(rho([1, 2, 3, 4], [2, 4, 6, 9]) - 1) < 1e-9 and auc([3, 4], [1, 2]) == 1 and auc([1, 2], [1, 2]) == 0.5
    {"kbbk": kbbk, "rook": rook}[sys.argv[1]]()
