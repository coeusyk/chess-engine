"""Positions and runs of plan B (2026-12-31).

    rcset.py make                                     rc/sets/{defence-221,attack-222,before-223}.jsonl and the sets of seed 211: position and the moves that keep its result
    rcset.py run SET JAR NET NODES [N]                one search from an empty table for each position, to rc/runs/SET-NODES/JAR-NET.jsonl
    rcset.py compare SET NODES NET [NET ...]          combo against alt, or the build named in the variable BUILD
NET is net (Empyrean I), h512 or classical.
"""
import json
import os
import random
import sys
import time

import chess

import grid
import lab
import rook

D = lab.HERE / "rc"
VALUE = {"win": 2, "cursed-win": 1, "maybe-win": 2, "draw": 0, "blessed-loss": -1, "maybe-loss": -2, "loss": -2}


def used():
    return {l for f in ("one-201", "one-203", "hold-202") for l in (rook.HERE / f"{f}.txt").read_text().split("\n")} | \
        {l.split("\t")[1] for l in (rook.HERE / "classes.txt").read_text().splitlines()}


def place(rng, symbols, white):
    b = rook.place(rng, symbols)
    if b is None:
        return None
    b.turn = white
    return b if b.is_valid() and not b.is_check() and not b.is_game_over() else None


def keeping(probe, b):
    """The moves after which the side to move still has the result it had. Wins and losses that the fifty-move rule draws count as draws."""
    clip = lambda v: 0 if abs(v) < 2 else v  # noqa: E731
    here, good = clip(probe(b)), []
    for m in b.legal_moves:
        b.push(m)
        after = 2 if b.is_checkmate() else 0 if b.is_stalemate() or b.is_insufficient_material() else -clip(probe(b))
        b.pop()
        if after >= here:
            good.append(m.uci())
    return here, good


def make():
    (D / "sets").mkdir(parents=True, exist_ok=True)
    wdl, old = lab.Local().tb.probe_wdl, used()
    for name, seed, white, most in (("defence-221", 221, False, 1), ("attack-222", 222, True, 2)):
        rng, rows = random.Random(seed), {}
        while len(rows) < 300:
            b = place(rng, "KRBkr", white)
            if b is None or b.legal_moves.count() <= 8 or b.fen() in old:
                continue
            here, good = keeping(wdl, b)
            if here == (2 if white else 0) and 0 < len(good) <= most and not any(b.is_capture(chess.Move.from_uci(u)) for u in good):
                rows[b.fen()] = good
        write(name, rows)
    for name in ("krnkr", "krpkr", "krkb", "krkn"):
        write(name + "-211", {f: keeping(wdl, chess.Board(f))[1] for f in (rook.HERE / f"{name}-211.txt").read_text().splitlines()})
    tables = lab.ea.Tablebase(D / "six-men-cache.jsonl", 900, time.monotonic() + 1800)
    rng, rows = random.Random(223), {}
    while len(rows) < 150:
        extra, white = (("KRBkrp", True), ("KRBPkr", False))[len(rows) % 2]  # the side to move can take the pawn, which enters the class
        b = place(rng, extra, white)
        if b is None or not any(b.is_capture(m) and b.piece_type_at(m.to_square) == chess.PAWN for m in b.legal_moves):
            continue
        e = tables.get(b.fen())
        side = lambda c: 0 if abs(VALUE[c]) < 2 else VALUE[c]  # noqa: E731
        good = [m["uci"] for m in e["moves"] if -side(m["category"]) >= side(e["category"])]
        if 0 < len(good) <= b.legal_moves.count() / 2:
            rows[b.fen()] = good
    write("before-223", rows)
    print("requests", tables.stats)


def make2(size="150"):
    """KRBPvKR: seed 224, the lone rook's only saving move takes the pawn. Seed 225, won with the side of the pawn to move."""
    side = lambda c: 0 if abs(VALUE[c]) < 2 else VALUE[c]  # noqa: E731
    before = {json.loads(l)["fen"] for l in (D / "sets/before-223.jsonl").open()}
    tables = lab.ea.Tablebase(D / "six-men-cache.jsonl", 3000, time.monotonic() + 3 * 3600)
    wdl = lab.Local().tb.probe_wdl
    for name, seed, white in (("take-224", 224, False), ("won-225", 225, True)):
        rng, rows = random.Random(seed), {}
        while len(rows) < int(size):
            b = place(rng, "KRBPkr", white)
            if b is None or b.fen() in before or b.legal_moves.count() < 6:
                continue
            if not white:  # settled with the local tables first: a capture of the pawn that draws
                takes = [m for m in b.legal_moves if b.piece_type_at(m.to_square) == chess.PAWN]
                if len(takes) != 1:
                    continue
                b.push(takes[0])
                draws = abs(wdl(b)) < 2
                b.pop()
                if not draws:
                    continue
            e = tables.get(b.fen())
            good = [m["uci"] for m in e["moves"] if -side(m["category"]) >= side(e["category"])]
            if (white and side(e["category"]) == 2 and 0 < len(good) <= b.legal_moves.count() / 2) or \
                    (not white and side(e["category"]) == 0 and good == [takes[0].uci()]):
                rows[b.fen()] = good
        write(name if size == "150" else name + "-try", rows)
    print("requests", tables.stats)


def write(name, rows):
    (D / f"sets/{name}.jsonl").write_text("".join(json.dumps({"fen": f, "good": g}) + "\n" for f, g in rows.items()))
    print(name, len(rows), "mean number of good moves", round(sum(map(len, rows.values())) / len(rows), 2), flush=True)


def run(name, jar, net, nodes, n="100000"):
    rows = [json.loads(l) for l in (D / f"sets/{name}.jsonl").open()][:int(n)]
    out = D / f"runs/{name}-{nodes}/{jar}-{net}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    with rook.engine(jar, net) as vex, part.open("w") as f:
        for r in rows:
            vex.uci.send("ucinewgame")
            s = vex.search(r["fen"], [], int(nodes))
            f.write(json.dumps({"fen": r["fen"], **s, "kept": s["move"] in r["good"]}) + "\n")
    done = [json.loads(l) for l in part.open()]
    assert len(done) == len(rows)
    part.rename(out)
    print(name, jar, net, nodes, sum(r["kept"] for r in done), "of", len(done))


def compare(name, nodes, *nets):
    load = lambda jar, net: {r["fen"]: r for r in map(json.loads, (D / f"runs/{name}-{nodes}/{jar}-{net}.jsonl").open())}  # noqa: E731
    for net in nets:
        a, b = load(os.environ.get("BUILD", "combo"), net), load("alt", net)
        n, x, y, d, lo, hi, p = grid.pair(*({f: r["kept"] for f, r in g.items()} for g in (a, b)))
        print(f"{name} {nodes} {net}: without {sum(r['kept'] for r in b.values())}, with {sum(r['kept'] for r in a.values())} of {n} | gained {x} lost {y} | {d:+.1f} points [{lo:+.1f}, {hi:+.1f}] p {p:.4f} | other move in {sum(a[f]['move'] != b[f]['move'] for f in a)}")


if __name__ == "__main__":
    {"make": make, "make2": make2, "run": run, "compare": compare}[sys.argv[1]](*sys.argv[2:])
