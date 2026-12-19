"""The promotion case of KpkSearchTest on an unchanged jar: principal variation, score, and the position it ends in.

Usage: python promotion_case.py ENGINE.jar NETWORK.nnue OUT.json
Runs `go depth 1..4` from 8/4P3/8/8/8/8/5k2/K7 w for Classical and for the network, records every info line with a
principal variation, plays the final principal variation with python-chess and writes the end position's FEN, so that
its static scores can be read with LeafScores.java.
"""
import json
import subprocess
import sys

import chess

FEN = "8/4P3/8/8/8/8/5k2/K7 w - - 0 1"


def run(jar, network, depth):
    cmd = ["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", "-jar", jar]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    lines = ["uci"]
    if network:
        lines += ["setoption name EvalType value NNUE", "setoption name StrictNnue value true",
                  f"setoption name EvalFile value {network}"]
    lines += ["isready", "ucinewgame", f"position fen {FEN}", f"go depth {depth}"]
    p.stdin.write("\n".join(lines) + "\n")
    p.stdin.flush()
    infos, best = [], None
    for line in p.stdout:
        line = line.strip()
        if line.startswith("info") and " pv " in line:
            infos.append(line)
        if line.startswith("bestmove"):
            best = line.split()[1]
            break
    p.stdin.write("quit\n")
    p.stdin.flush()
    p.wait(timeout=30)
    last = infos[-1].split()
    score = last[last.index("score") + 1:last.index("score") + 3]
    pv = last[last.index("pv") + 1:]
    board = chess.Board(FEN)
    for m in pv:
        board.push_uci(m)
    return {"evaluator": "NNUE" if network else "Classical", "depth": depth, "bestmove": best, "score": score,
            "pv": pv, "pv_end_fen": board.fen(), "info": infos}


def main():
    jar, network, out = sys.argv[1:4]
    results = [run(jar, net, d) for net in (None, network) for d in (1, 2, 3, 4)]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1)
    for r in results:
        print(r["evaluator"], r["depth"], r["bestmove"], " ".join(r["score"]), " ".join(r["pv"]), "|", r["pv_end_fen"])


if __name__ == "__main__":
    main()
