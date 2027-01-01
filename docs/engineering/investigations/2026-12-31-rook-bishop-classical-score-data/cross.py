"""cross.py make | in JAR NET kept|emptied [N] | out JAR NET [N] | compare NET : kept table scores across the change of the evaluator (plan F2b), 2,000,000 nodes"""
import json
import random
import sys

import chess

import grid
import lab
import rcset
import rook

D = rcset.D / "cross"
NODES = 2_000_000


def make(seed="227", size="200"):
    """in.jsonl: KRBPvKR, the lone rook takes the pawn and draws, then the first quiet reply that leaves one saving move, which takes nothing.
    out.jsonl: the starts of take-224, whose only saving move is the capture, each with one drawn position inside the ending."""
    local, rng, inside, outside = lab.Local(), random.Random(int(seed)), [], []
    while len(inside) < int(size):
        b = rcset.place(rng, "KRBPkr", False)
        takes = [m for m in b.legal_moves if b.piece_type_at(m.to_square) == chess.PAWN] if b else []
        if len(takes) != 1:
            continue
        start = b.fen()
        b.push(takes[0])
        for m in sorted(b.legal_moves, key=chess.Move.uci):
            if b.is_capture(m):
                continue
            b.push(m)
            k = [] if b.is_game_over() else rook.saving(local, b) or []
            if len(k) == 1 and not b.is_capture(k[0]) and b.legal_moves.count() > 3:
                inside.append({"start": start, "moves": [takes[0].uci(), m.uci()], "good": [k[0].uci()], "fen": b.fen()})
                break
            b.pop()
    for r in map(json.loads, (rcset.D / "sets/take-224.jsonl").open()):
        b = chess.Board(r["fen"])
        b.push_uci(r["good"][0])
        for m in sorted(b.legal_moves, key=chess.Move.uci):
            b.push(m)
            if not b.is_game_over() and len(b.piece_map()) == 5 and rook.saving(local, b):
                outside.append({"start": r["fen"], "moves": [r["good"][0], m.uci()]})
                break
            b.pop()
    D.mkdir(exist_ok=True)
    for name, rows_ in (("in", inside), ("out", outside)):
        (D / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_))
        print(name, len(rows_))


def rows(name, n):
    return [json.loads(l) for l in (D / f"{name}.jsonl").open()][:int(n)]


def save(name, out, n):
    if int(n) == 100000:
        (D / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))
    print(name, sum(r["kept"] for r in out), "of", len(out), flush=True)


def into(jar, net, table, n="100000"):
    out = []
    with rook.engine(jar, net) as vex:
        for r in rows("in", n):
            vex.uci.send("ucinewgame")
            vex.search(r["start"], [], NODES)
            if table == "emptied":
                vex.uci.send("setoption name Hash value 64")
            s = vex.search(r["start"], r["moves"], NODES)
            out.append({"fen": r["fen"], **s, "kept": s["move"] in r["good"]})
    save(f"in-{jar}-{net}-{table}", out, n)


def back(jar, net, n="100000"):
    """One position inside for each start, then the start itself."""
    out = []
    with rook.engine(jar, net) as vex:
        for r in rows("out", n):
            start = r["start"]
            vex.uci.send("ucinewgame")
            vex.search(start, r["moves"], NODES)
            s = vex.search(start, [], NODES)
            out.append({"fen": start, **s, "kept": s["move"] == r["moves"][0]})
    save(f"out-{jar}-{net}", out, n)


def compare(net):
    load = lambda f: {r["fen"]: r["kept"] for r in map(json.loads, (D / f"{f}.jsonl").open())}  # noqa: E731
    a, e, b = (load(f"in-{x}-{net}-{y}") for x, y in (("root", "kept"), ("root", "emptied"), ("alt", "kept")))
    for name, x, y in (("kept against #641", a, b), ("kept against emptied", a, e), ("emptied against #641", e, b)):
        n, up, down, d, lo, hi, p = grid.pair(x, y)
        print(f"{net} narrower form, {name}: {sum(x.values())} and {sum(y.values())} of {n} | +{up} -{down} | {d:+.1f} [{lo:+.1f}, {hi:+.1f}] p {p:.4f}")


if __name__ == "__main__":
    {"make": make, "in": into, "out": back, "compare": compare}[sys.argv[1]](*sys.argv[2:])
