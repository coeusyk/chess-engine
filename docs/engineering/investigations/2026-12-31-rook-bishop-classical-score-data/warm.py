"""warm.py JAR OUT [N] [emptied] : depth reached with 2,000,000 nodes in bare-king endings on a table that two earlier searches of the same game have filled (plan F2d)"""
import json
import sys

import chess

import lab

jar, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 50
local, rows = lab.Local(), []
with lab.engine(jar) as vex:
    for name, least in (("kbbk", 20), ("krk", 16)):
        for fen in lab.positions(name, n, 228, least):
            # The same moves for every build, from the exact tables: the shortest win against the longest defence, two half-moves between searches.
            b, moves, depth = chess.Board(fen), [], []
            vex.uci.send("ucinewgame")
            for k in range(3):
                if "emptied" in sys.argv:
                    vex.uci.send("setoption name Hash value 64")  # the histories stay
                s = vex.search(fen, moves, 2_000_000)
                depth.append(s["depth"])
                for _ in range(2):
                    answers = [(x["uci"], x["category"], abs(x["dtz"])) for x in local.get(b.fen())["moves"]]
                    m = chess.Move.from_uci(min((a for a in answers if a[1] == "loss"), key=lambda a: (a[2], a[0]))[0] if b.turn else max(answers, key=lambda a: (a[2], a[0]))[0])
                    b.push(m)
                    moves.append(m.uci())
            rows.append({"set": name, "fen": fen, "depths": depth})
open(out, "w").write("".join(json.dumps(r) + "\n" for r in rows))
print(jar, {name: [round(sum(r["depths"][i] for r in rows if r["set"] == name) / n, 2) for i in range(3)] for name in ("kbbk", "krk")})
