"""The five registered questions about a short mate that the network misses (section 5 of the plan). It explains a failure and changes no verdict.

    python -I diagnose.py JAR NETWORK RESEARCH.jsonl STOCKFISH OUT.json ID [ID ...]

1 harness: the 10,000,000-node search again in a fresh process, compared with the record in move, score, depth and node count
2 test assumption: Stockfish 19 at 10,000,000 nodes on the position itself, and the proof of reachability.py
3 engine: the same search without the vector module and with NnueDebug. The positions of the mating line go to OUT.fen for parity_v2.py, the integer
  reference of #563, which compares their static scores
4 search: the same search with one pruning or reduction feature at a time switched off (-Dvex.off, a switch of the production jar)
5 evaluation: the static scores of both evaluators after every move of Stockfish's mating line, from the attacker's side
"""
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

import chess

HERE = Path(__file__).resolve().parent
FEATURES = ("nmp", "rfp", "razoring", "futility", "lmp", "lmr", "see_prune", "singular", "check_ext", "aspiration", "corr_hist", "quiet_hist", "q_delta", "q_see")
KEYS = ("bestmove", "kind", "value", "depth", "nodes")
GO = "go nodes 10000000 movetime 120000"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


harness = load("prepare", HERE / "prepare.py").harness()
unreachable = load("reachability", HERE / "reachability.py").unreachable
popen = subprocess.Popen


def engine(jar, network, jvm=(), vector=True, debug=False):
    """The registered harness's engine with other JVM arguments."""
    def start(command, **kw):
        assert command[:3] == ["java", "--add-modules", "jdk.incubator.vector"]
        return popen(["java", *(command[1:3] if vector else ()), *jvm, *command[3:]], **kw)
    harness.subprocess.Popen = start
    try:
        return harness.Engine(jar, network, debug=debug)
    finally:
        harness.subprocess.Popen = popen


def once(jar, network, fen, **kw):
    e = engine(jar, network, **kw)
    try:
        t = time.monotonic()
        r = e.search(fen, None, GO, 180)
        return {k: r[k] for k in KEYS} | {"seconds": round(time.monotonic() - t, 2)} | {"desync": r["desync"], "found": harness.found(r)}
    finally:
        e.close()


def stockfish(exe, fen, nodes=10_000_000):
    p = popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    for line in ("uci", "setoption name Threads value 1", "setoption name Hash value 64", "isready", "ucinewgame", f"position fen {fen}", f"go nodes {nodes}"):
        p.stdin.write(line + "\n")
    p.stdin.flush()
    last = ""
    for line in p.stdout:
        if line.startswith("info") and " pv " in line and " score " in line:
            last = line
        if line.startswith("bestmove"):
            break
    p.stdin.write("quit\n")
    p.stdin.flush()
    p.wait(20)
    words = last.split()
    i = words.index("score")
    return {"score": [words[i + 1], int(words[i + 2])], "depth": int(words[words.index("depth") + 1]), "pv": last.split(" pv ", 1)[1].split()}


def main():
    jar, network, research, exe, out, *ids = sys.argv[1:]
    recorded = {r["id"]: r for r in map(json.loads, open(research)) if r["eval"] == "nnue"}
    result, fens = {}, []
    for i in ids:
        r = recorded[i]
        fen = r["fen"]
        again = once(jar, network, fen)
        truth = stockfish(exe, fen)
        scalar, debug = once(jar, network, fen, vector=False), once(jar, network, fen, debug=True)
        off = {f: once(jar, network, fen, jvm=(f"-Dvex.off={f}",)) for f in FEATURES}
        line, board = [], chess.Board(fen)
        c, n = engine(jar, None), engine(jar, network)
        attacker = board.turn
        for ply, uci in enumerate([None, *truth["pv"]]):
            if uci:
                board.push(chess.Move.from_uci(uci))
            if board.is_game_over():
                line.append({"after": uci, "end": board.result()})
                break
            sign = 1 if board.turn == attacker else -1  # both evaluators print their score from the side to move
            line.append({"after": uci, "classical": sign * c.static(board.fen(), False), "network": sign * n.static(board.fen(), True), "check": board.is_check()})
            fens.append(board.fen())
        c.close()
        n.close()
        result[i] = {
            "fen": fen, "mate": r["mate"], "record": {k: r[k] for k in KEYS},
            "1_harness": {"again": again, "defect": any(again[k] != r[k] for k in KEYS)},
            "2_assumption": {"stockfish": truth, "unreachable": unreachable(chess.Board(fen)), "invalid": truth["score"][0] != "mate" or truth["score"][1] <= 0},
            "3_engine": {"scalar": scalar, "debug": debug, "defect": any(scalar[k] != r[k] for k in KEYS) or bool(debug["desync"])},
            "4_search": {"found_with_one_feature_off": [f for f in FEATURES if off[f]["found"]], "all": off},
            "5_static_scores_for_the_attacker": line}
        print(i, json.dumps({k: (v if k != "4_search" else v["found_with_one_feature_off"]) for k, v in result[i].items()})[:900], flush=True)
    Path(out).with_suffix(".fen").write_text("\n".join(fens) + "\n", encoding="utf-8")
    Path(out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
