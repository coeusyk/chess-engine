"""Classifies the registered tactical positions for the policy proposal of revision 5, slice P.

    python -I classify.py CLASSICAL.jsonl C.jsonl C_RESEARCH.jsonl STEP1.py OUT.tsv

Reachability uses necessary conditions only: no pawn on the first or last rank, and for each side the pawns plus the
promotions its material needs (queens beyond 1, rooks beyond 2, knights beyond 2, bishops beyond 1 per square colour)
at most 8. A position that fails them cannot arise from the initial position. Passing them does not prove a position
reachable. Promoted material is any such promotion. |static| is Classical's static score from the registered record.
"""
import collections
import importlib.util
import json
import sys

CLASSICAL, C, C_RES, STEP1, OUT = sys.argv[1:6]
spec = importlib.util.spec_from_file_location("step1", STEP1)
step1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step1)


def squares(board):
    rank = 8
    for row in board.split("/"):
        file = 0
        for ch in row:
            if ch.isdigit():
                file += int(ch)
            else:
                yield ch, file, rank
                file += 1
        rank -= 1


def material(fen):
    board = fen.split()[0]
    sides = {"w": collections.Counter(), "b": collections.Counter()}
    back_rank_pawn = False
    for ch, file, rank in squares(board):
        side = "w" if ch.isupper() else "b"
        piece = ch.lower()
        if piece == "b":
            piece = "bl" if (file + rank) % 2 == 1 else "bd"
        if piece == "p" and rank in (1, 8):
            back_rank_pawn = True
        sides[side][piece] += 1
    return sides, back_rank_pawn


def promotions(c):
    return (max(0, c["q"] - 1) + max(0, c["r"] - 2) + max(0, c["n"] - 2)
            + max(0, c["bl"] - 1) + max(0, c["bd"] - 1))


def classify(fen):
    sides, back = material(fen)
    need = {s: promotions(c) for s, c in sides.items()}
    unreachable = back or any(sides[s]["p"] + need[s] > 8 for s in sides)
    promoted = any(need[s] > 0 for s in sides)
    return unreachable, promoted, need, {s: sides[s]["p"] for s in sides}


cls = {r["id"]: r for r in map(json.loads, open(CLASSICAL))}
net = {r["id"]: r for r in map(json.loads, open(C))}
res = {r["id"]: r for r in map(json.loads, open(C_RES))}
rows = []
for i, r in cls.items():
    unreachable, promoted, need, pawns = classify(r["fen"])
    static = r.get("static")
    extreme = static is not None and abs(static) >= 2000
    kind = "unreachable" if unreachable else ("promoted" if promoted else ("extreme" if extreme else "practical"))
    n = net[i]
    c_found = step1.found(n) or (i in res and step1.found(res[i]))
    rows.append(dict(id=i, source=i.split("-")[0].split(".")[0], kind=kind, mate=r.get("mate"), static=static,
                     promotions_w=need["w"], promotions_b=need["b"], pawns_w=pawns["w"], pawns_b=pawns["b"],
                     classical_found=step1.found(r), c_found_1m=step1.found(n), c_found_after_research=c_found))

with open(OUT, "w") as f:
    keys = list(rows[0])
    f.write("\t".join(keys) + "\n")
    for r in rows:
        f.write("\t".join(str(r[k]) for k in keys) + "\n")

print("kind\tsource\tpositions\tknown mates\tmates <= 3\tClassical found\tC found at 1M\tC still missing mates <= 3 found by Classical")
for kind in ("practical", "extreme", "promoted", "unreachable"):
    for source in ("mates", "src", "mirror", "wac"):
        g = [r for r in rows if r["kind"] == kind and r["source"] == source]
        if not g:
            continue
        mates = [r for r in g if r["mate"]]
        short_missing = [r["id"] for r in mates if r["mate"] <= 3 and r["classical_found"] and not r["c_found_after_research"]]
        print(f"{kind}\t{source}\t{len(g)}\t{len(mates)}\t{sum(r['mate'] <= 3 for r in mates)}\t"
              f"{sum(r['classical_found'] for r in mates)}\t{sum(r['c_found_1m'] for r in mates)}\t{short_missing}")
for r in rows:
    if r["kind"] in ("unreachable",):
        print("unreachable:", r["id"], "promotions w/b", r["promotions_w"], r["promotions_b"], "pawns w/b", r["pawns_w"], r["pawns_b"],
              "Classical", r["classical_found"], "C", r["c_found_after_research"])
