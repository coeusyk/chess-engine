"""The four wins the network did not keep: per ply, is Classical's mop-up term active, and what do the tablebase answers
cached by the endgame assessment say about progress?

Step 1 (python lost_wins.py fens) writes lost-wins-plies.tsv for EndingScores.java.
Step 2 (python lost_wins.py report) reads lost-wins-scores.tsv and endgame/tablebase-cache.jsonl, writes lost-wins.json.
"""
import json
import sys

import chess

IDS = ("mate-knbk", "mate-kbbk", "queen-knight-pawn", "imbalance-saavedra")


def games():
    for ev in ("classical", "nnue"):
        for line in open(f"endgame/{ev}/results.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if r["id"] in IDS:
                yield ev, r


def epd(fen):
    return " ".join(fen.split(" ")[:4])


def fens():
    with open("lost-wins-plies.tsv", "w", encoding="utf-8") as out:
        for ev, r in games():
            board = chess.Board(r["fen"])
            out.write(f"{r['id']}/{ev}/0\t{r['id']}\t{board.fen()}\n")
            for i, m in enumerate(r["game"]["moves"], 1):
                board.push_uci(m)
                out.write(f"{r['id']}/{ev}/{i}\t{r['id']}\t{board.fen()}\n")


def report():
    cache = {}
    for line in open("endgame/tablebase-cache.jsonl", encoding="utf-8"):
        c = json.loads(line)
        cache[epd(c["fen"])] = c
    scores = {}
    lines = open("lost-wins-scores.tsv", encoding="utf-8").read().splitlines()
    head = lines[0].split("\t")
    for line in lines[1:]:
        d = dict(zip(head, line.split("\t")))
        scores[d["id"]] = d
    out = {}
    for ev, r in games():
        board = chess.Board(r["fen"])
        attacker = board.turn
        plies = []
        for i in range(len(r["game"]["moves"]) + 1):
            if i:
                board.push_uci(r["game"]["moves"][i - 1])
            s = scores[f"{r['id']}/{ev}/{i}"]
            sign = 1 if attacker == chess.WHITE else -1
            tb = cache.get(epd(board.fen()))
            # dtz from the attacker's side: the cache answers for the side to move.
            dtz = None
            if tb and tb.get("dtz") is not None:
                dtz = tb["dtz"] if board.turn == attacker else -tb["dtz"]
            plies.append({"ply": i, "material": "".join(sorted(p.symbol() for p in board.piece_map().values())),
                          "net": sign * int(s["net"]), "classical": sign * int(s["classical"]),
                          "mopup": sign * int(s["mopup_weighted"]), "halfmove": board.halfmove_clock,
                          "tb": tb.get("category") if tb else None, "dtz_attacker": dtz})
        active = [p for p in plies if p["mopup"] != 0]
        mats = []
        for p in plies:
            if not mats or mats[-1][0] != p["material"]:
                mats.append([p["material"], p["ply"]])
        known = [p for p in plies if p["dtz_attacker"] is not None]
        out[f"{r['id']}/{ev}"] = {
            "plies": len(plies) - 1, "result": r["game"]["result"],
            "material_sequence": mats,
            "mopup_active_share": round(len(active) / len(plies), 3),
            "mopup_range": [min((p["mopup"] for p in active), default=0), max((p["mopup"] for p in active), default=0)],
            "net_first_last": [plies[0]["net"], plies[-1]["net"]],
            "tablebase_known_plies": len(known),
            "dtz_first_last": [known[0]["dtz_attacker"], known[-1]["dtz_attacker"]] if known else None,
            "dtz_min_abs": min((abs(p["dtz_attacker"]) for p in known), default=None),
            "final_halfmove": plies[-1]["halfmove"],
        }
    json.dump(out, open("lost-wins.json", "w", encoding="utf-8"), indent=1)
    for k, v in out.items():
        print(k, json.dumps(v))


if __name__ == "__main__":
    {"fens": fens, "report": report}[sys.argv[1]]()
