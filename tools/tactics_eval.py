"""Best move tactical control: how many `bm` positions of an EPD a jar + JVM option variant solves at a fixed time.

    uv run --no-project --with chess python tools/tactics_eval.py JAR OUT_JSON EPD MOVETIME_MS "JVM OPTS"

The EPD uses SAN best moves (engine-core/src/test/resources/regression/wac.epd). python-chess converts them to UCI.
"""
import json
import re
import sys
import time
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rfp_variant_eval import Eng  # noqa: E402


def main():
    jar, out, epd, movetime, jvm = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5].split()
    eng = Eng(jar, jvm)
    rows, solved, nodes = [], 0, 0
    t0 = time.time()
    for line in Path(epd).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"(\S+ \S+ \S+ \S+)\s+bm ([^;]+);", line)
        if not m:
            continue
        board = chess.Board(m.group(1) + " 0 1")
        accepted = set()
        for san in m.group(2).split():
            try:
                accepted.add(board.parse_san(san).uci())
            except ValueError:
                pass
        r = eng.search(board.fen(), 0, movetime)
        ok = r["bestmove"] in accepted
        solved += ok
        nodes += r["nodes"] or 0
        rows.append({"fen": m.group(1), "bestmove": r["bestmove"], "accepted": sorted(accepted), "ok": ok, "nodes": r["nodes"]})
    eng.close()
    summary = {"jar": Path(jar).name, "jvm": " ".join(jvm), "movetime_ms": movetime, "positions": len(rows), "solved": solved,
               "nodes": nodes, "elapsed_s": round(time.time() - t0)}
    Path(out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
