"""mates_check.py OUT : the two short mates that h512_s8_a missed on 2026-12-23, at 1,000,000 and 10,000,000 nodes, on the build of #640 and on the candidate."""
import json
import sys

import lab
import rook

MATES = {"mates-60": ("8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1", "c3c4"), "mirror-4": ("4R3/8/8/1K3p2/5p2/2B5/2BNPp1R/4k1b1 w - - 0 1", "e2e4")}
rows = []
for jar in ("fix", "new"):
    for name, net in (("h512_s8_a", rook.H512), ("Empyrean I", True), ("Classical", False)):
        for ident, (fen, right) in MATES.items():
            for nodes in (1_000_000, 10_000_000):
                with lab.engine(jar, "", net) as vex:
                    vex.uci.send("ucinewgame")
                    s = vex.search(fen, [], nodes)
                rows.append({"jar": jar, "evaluator": name, "position": ident, "limit": nodes, "mating_move": right, **s})
                print(jar, name, ident, nodes, s["move"], "right" if s["move"] == right else "other", s["score_kind"], s["score"], "depth", s["depth"], flush=True)
open(sys.argv[1], "w").write("".join(json.dumps(r) + "\n" for r in rows))
