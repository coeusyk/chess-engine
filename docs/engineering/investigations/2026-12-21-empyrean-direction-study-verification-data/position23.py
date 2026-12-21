#!/usr/bin/env python3
"""Bench position 23: is the node jump of the H=512 network a fault or an ordinary difference of the search tree?

Each search starts from an empty table and runs to a fixed depth. Per completed depth the node count, move and score are
recorded. The arms are the networks, the table sizes, the search features switched off one at a time, and the
neighbouring positions after each legal root move. NnueDebug compares the incremental accumulators with a rebuild.

usage: position23.py --jar JAR --out OUT.json --network NAME=FILE [NAME=FILE ...]
"""
import argparse
import json
import re
import statistics
import subprocess

import chess

FEN = "r3r1k1/6pp/bq2p3/p1pn4/Pn1N4/1B3P2/1PP2QBP/3RR1K1 w - - 0 24"  # BenchRunner, the 23rd of 31
BENCH_NODES = {"empyrean-1": 122_443, "s0a": 108_726, "s512_base": 833_372}  # the study's bench, position 23, depth 13
FEATURES = ("nmp", "rfp", "razoring", "futility", "lmp", "lmr", "singular", "aspiration")


def search(jar, network, fen, depth, hash_mb=16, off=None, debug=False):
    cmd = ["java", "--add-modules", "jdk.incubator.vector"] + ([f"-Dvex.off={off}"] if off else []) + ["-jar", jar]
    commands = ["uci", "setoption name EvalType value NNUE", f"setoption name EvalFile value {network}",
                "setoption name StrictNnue value true", f"setoption name Hash value {hash_mb}"]
    commands += ["setoption name NnueDebug value true"] if debug else []
    commands += ["isready", "ucinewgame", f"position fen {fen}", f"go depth {depth}"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    p.stdin.write("\n".join(commands) + "\n")
    p.stdin.flush()
    text = []
    for line in p.stdout:
        text.append(line.strip())
        if line.startswith("bestmove"):
            break
    p.stdin.write("quit\n")
    p.stdin.flush()
    text += p.communicate(timeout=20)[0].splitlines()
    iterations = [(int(m[1]), f"{m[2]} {m[3]}", int(m[4]), m[5]) for m in
                  (re.search(r"depth (\d+) .*?score (cp|mate) (-?\d+) nodes (\d+) .*? pv (\S+)", s) for s in text) if m]
    return {"iterations": iterations, "nodes": iterations[-1][2], "move": iterations[-1][3], "score": iterations[-1][1],
            "desync": sum("desync" in s for s in text)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--jar", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--network", nargs="+", required=True)
    a = p.parse_args()
    nets, out = dict(n.split("=", 1) for n in a.network), {}
    for name, net in nets.items():
        r = out[name] = {}
        r["depth16"] = search(a.jar, net, FEN, 16)
        print(f"{name:10s} cumulative nodes by depth:", " ".join(f"{d}:{n}({mv},{s})" for d, s, n, mv in r["depth16"]["iterations"] if d >= 8), flush=True)
        r["debug"] = search(a.jar, net, FEN, 13, debug=True)
        r["hash"] = {h: search(a.jar, net, FEN, 13, hash_mb=h) for h in (8, 16, 32, 64, 256)}
        if r["hash"][16]["nodes"] != BENCH_NODES.get(name, r["hash"][16]["nodes"]):
            raise SystemExit(f"{name}: {r['hash'][16]['nodes']} nodes at depth 13, the bench has {BENCH_NODES[name]}")
        r["off"] = {f: search(a.jar, net, FEN, 13, off=f) for f in FEATURES}
        print(f"{name:10s} desync reports {r['debug']['desync']}  depth 13 by hash:", {h: x["nodes"] for h, x in r["hash"].items()}, flush=True)
        print(f"{name:10s} depth 13 with one feature off:", {f: x["nodes"] for f, x in r["off"].items()}, flush=True)
        board, near = chess.Board(FEN), {}
        for move in list(board.legal_moves):
            board.push(move)
            near[move.uci()] = search(a.jar, net, board.fen(), 12)["nodes"]
            board.pop()
        r["neighbours"] = near
        v = sorted(near.values())
        print(f"{name:10s} {len(v)} positions one move later, depth 12: median {statistics.median(v):.0f}, max {v[-1]}, max/median {v[-1] / statistics.median(v):.1f}", flush=True)
    json.dump(out, open(a.out, "w"))


if __name__ == "__main__":
    main()
