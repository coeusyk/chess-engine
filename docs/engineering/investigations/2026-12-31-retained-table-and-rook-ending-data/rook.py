"""Task 4: rook against rook and bishop, the lone rook to move. Exact tables decide what is right.

    rook.py make                      the position files tt/rook/*.txt (seeds 201, 202, 203)
    rook.py keep LABEL SPEC NET FILE N NODES      one search from an empty table on each of the first N positions
    rook.py alone LABEL SPEC NET FILE NODES REF   each failing position of REF: its saving move and its chosen move, searched alone
    rook.py scores LABEL SPEC NET NODES N         score after a search on drawn and lost positions (tt/rook/classes.txt)
    rook.py hold LABEL SPEC NET MODE N            defend 40 moves, MODE kept or emptied

SPEC is JAR or JAR:flag,flag. NET is net (Empyrean I), h512 or classical. Results go to tt/rook/COMMAND-LABEL.jsonl.
"""
import json
import random
import sys

import chess

import lab

HERE = lab.HERE / "tt/rook"
H512 = lab.HERE.parent / "h512-heads/qualification/h512_s8_a.nnue"  # SHA-256 31adc06f...


def engine(spec, net):
    jar, _, flags = spec.partition(":")
    return lab.engine(jar, "", {"net": True, "classical": False, "h512": H512}[net], flags.split(",") if flags else ())


def place(rng, symbols):
    board = chess.Board(None)
    for square, symbol in zip(rng.sample(range(64), len(symbols)), symbols):
        board.set_piece_at(square, chess.Piece.from_symbol(symbol))
    board.turn = chess.BLACK
    return board if board.is_valid() and not board.is_check() and not board.is_game_over() else None


def saving(local, board):
    """The moves that keep a draw, or None when the position is not drawn."""
    wdl = local.tb.probe_wdl(board)
    if wdl != 0:
        return None
    keep = []
    for m in board.legal_moves:
        board.push(m)
        if board.is_insufficient_material() or not board.is_checkmate() and local.tb.probe_wdl(board) <= 0:
            keep.append(m)
        board.pop()
    return keep


def make():
    HERE.mkdir(parents=True, exist_ok=True)
    local = lab.Local()
    for name, seed, n in (("one-201", 201, 1000), ("one-203", 203, 1000)):
        rng, found = random.Random(seed), []
        while len(found) < n:
            b = place(rng, "KRBkr")
            if b and b.legal_moves.count() > 8:
                keep = saving(local, b)
                if keep and len(keep) == 1 and not b.is_capture(keep[0]):
                    found.append(b.fen())
        (HERE / f"{name}.txt").write_text("\n".join(found) + "\n")
    rng, found = random.Random(202), []
    while len(found) < 40:
        b = place(rng, "KRBkr")
        if b and saving(local, b) and not any(b.is_capture(m) for m in b.legal_moves):
            found.append(b.fen())
    (HERE / "hold-202.txt").write_text("\n".join(found) + "\n")
    rng, sets = random.Random(204), {0: [], -2: []}
    while min(map(len, sets.values())) < 1000:
        b = place(rng, "KRBkr")
        if not b or any(b.is_capture(m) for m in b.legal_moves):
            continue
        wdl = local.tb.probe_wdl(b)
        if wdl in sets and len(sets[wdl]) < 1000 and (wdl == 0 or local.tb.probe_dtz(b) < -6):
            sets[wdl].append(b.fen())
    (HERE / "classes.txt").write_text("".join(f"{'draw' if w == 0 else 'loss'}\t{f}\n" for w in (0, -2) for f in sets[w]))


def out(command, label, rows):
    with (HERE / f"{command}-{label}.jsonl").open("w", encoding="ascii") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)


def keep(label, spec, net, file, n, nodes):
    local, rows = lab.Local(), []
    fens = (HERE / file).read_text().splitlines()[:int(n)]
    with engine(spec, net) as vex:
        for fen in fens:
            vex.uci.send("ucinewgame")
            s = vex.search(fen, [], int(nodes))
            right = saving(local, chess.Board(fen))[0].uci()
            rows.append({"fen": fen, "right": right, **s, "kept": s["move"] == right, "limit": int(nodes)})
    out("keep", label, rows)
    print(json.dumps({"keep": label, "n": len(rows), "kept": sum(r["kept"] for r in rows)}))


def alone(label, spec, net, file, nodes, ref):
    failed = [r for r in map(json.loads, (HERE / f"keep-{ref}.jsonl").open()) if not r["kept"]]
    rows = []
    with engine(spec, net) as vex:
        for r in failed:
            row = {"fen": r["fen"], "right": r["right"], "chosen": r["move"]}
            for name in ("right", "chosen"):
                vex.uci.send("ucinewgame")
                s = vex.search(r["fen"], [], int(nodes), [row[name]])
                row[name + "_score"], row[name + "_depth"] = (s["score"] if s["score_kind"] == "cp" else s["score_kind"]), s["depth"]
            rows.append(row)
    out("alone", label, rows)
    print(json.dumps({"alone": label, "n": len(rows)}))


def scores(label, spec, net, nodes, n):
    rows = [l.split("\t") for l in (HERE / "classes.txt").read_text().splitlines()]
    pick = [r for c in ("draw", "loss") for r in [x for x in rows if x[0] == c][:int(n)]]
    res = []
    with engine(spec, net) as vex:
        for kind, fen in pick:
            vex.uci.send("ucinewgame")
            s = vex.search(fen, [], int(nodes))
            res.append({"class": kind, "fen": fen, **s})
    out("scores", label, res)
    print(json.dumps({"scores": label, "n": len(res)}))


def hold(label, spec, net, mode, n):
    """The attacker keeps the draw and picks the move that leaves the fewest saving moves, avoiding a position that occurred."""
    local, rows = lab.Local(), []
    for fen in (HERE / "hold-202.txt").read_text().splitlines()[:int(n)]:
        board, moves, result = chess.Board(fen), [], "held"
        with engine(spec, net) as vex:
            for _ in range(40):
                if mode == "emptied":
                    vex.uci.send("setoption name Hash value 64")  # a new, empty table; the histories stay
                s = vex.search(fen, moves, lab.ea.VEX_NODES)
                board.push_uci(s["move"])
                moves.append(s["move"])
                if board.is_game_over(claim_draw=True) or len(board.piece_map()) < 5:
                    result = "held" if local.tb.probe_wdl(board) <= 0 else "lost"
                    break
                if local.tb.probe_wdl(board) == 2:
                    result = "lost"
                    break
                options = []
                for m in sorted(board.legal_moves, key=chess.Move.uci):
                    if board.is_capture(m):
                        continue
                    board.push(m)
                    if board.is_stalemate():
                        board.pop()
                        continue
                    k = saving(local, board)
                    if k:
                        options.append((board.is_repetition(2), len(k), m.uci()))
                    board.pop()
                if not options:
                    break
                board.push_uci(min(options)[2])
                moves.append(min(options)[2])
                if board.is_game_over(claim_draw=True):
                    break
        rows.append({"fen": fen, "result": result, "plies": len(moves), "moves": moves})
    out("hold", label, rows)
    print(json.dumps({"hold": label, "n": len(rows), "held": sum(r["result"] == "held" for r in rows)}))


if __name__ == "__main__":
    {"make": make, "keep": keep, "alone": alone, "scores": scores, "hold": hold}[sys.argv[1]](*sys.argv[2:])
