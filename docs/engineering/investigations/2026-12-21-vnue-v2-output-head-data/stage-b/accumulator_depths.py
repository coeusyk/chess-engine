#!/usr/bin/env python3
"""The accumulator check of the protocol (section 4, item 2) again, with the completed depth of every search.

`accumulators.sh` sends the next position after a fixed pause and counts best moves, so its total does not show that
each search reached depth 11. Here the next position is sent only after the best move of the one before. The positions
are the same 100. Run under the shared host lock:

  python3 accumulator_depths.py JAR NETWORK.nnue OUT.json
"""
import json
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
DEPTH = 11


def run(jar, network, fens):
    p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar], text=True, bufsize=1,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    rows, desync, loaded = [], 0, False

    def until(token):
        nonlocal desync, loaded
        lines = []
        for line in p.stdout:
            desync += "desync" in line.lower()
            loaded |= "NNUE network loaded" in line
            lines.append(line)
            if line.startswith(token):
                return lines
        raise RuntimeError("the engine ended early")

    for name, value in (("StrictNnue", "true"), ("NnueDebug", "true"), ("EvalFile", network), ("EvalType", "NNUE")):
        p.stdin.write(f"setoption name {name} value {value}\n")
    p.stdin.write("isready\n")
    until("readyok")
    for fen in fens:
        p.stdin.write(f"ucinewgame\nposition fen {fen}\ngo depth {DEPTH}\n")
        info = [line.split() for line in until("bestmove") if line.startswith("info ") and " nodes " in line and " depth " in line]
        last = info[-1] if info else []
        rows.append({"fen": fen, "depth": int(last[last.index("depth") + 1]) if last else 0,
                     "nodes": int(last[last.index("nodes") + 1]) if last else 0})
    p.stdin.write("quit\n")
    p.stdin.close()
    desync += p.stdout.read().lower().count("desync")
    assert p.wait() == 0 and loaded
    return rows, desync


def main():
    jar, network, out = sys.argv[1:]
    fens = [f for f in (HERE / "sets" / "parity-positions.txt").read_text(encoding="utf-8").split("\n") if f][::2]
    assert len(fens) == 100
    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(lambda i: run(jar, network, fens[i::4]), range(4)))
    rows = [r for part, _ in parts for r in part]
    result = {"network": pathlib.Path(network).name, "searches": len(rows),
              "completed_depth_11": sum(r["depth"] == DEPTH for r in rows), "nodes": sum(r["nodes"] for r in rows),
              "desync_reports": sum(d for _, d in parts), "rows": rows}
    pathlib.Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print({k: v for k, v in result.items() if k != "rows"}, [r for r in rows if r["depth"] != DEPTH])


if __name__ == "__main__":
    main()
