"""Why the network loses played endgames that Classical wins: harness, engine or evaluation. It explains a failure and changes no verdict.

    python -I replay_endgames.py ENDGAME_ASSESSMENT.py JAR NETWORK RESULTS.jsonl OUT.json ID [ID ...]

Each game is searched again move by move in a fresh process, with the recorded moves of both sides, once as recorded and once with NnueDebug.
A search that differs from the record in move, score, depth or node count is a harness defect, a desync is an engine defect.
Then both evaluators score every position of the game with the attacker to move. OUT.fen holds those positions for parity_v2.py, the integer reference.
"""
import importlib.util
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import chess

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).resolve().parent))
    spec.loader.exec_module(module)
    return module


prepare = load("prepare", HERE / "prepare.py")
KEYS = ("move", "score_kind", "score", "depth", "nodes")


def main():
    tool_path, jar, network, results, out, *ids = sys.argv[1:]
    tool = load("endgame_assessment", tool_path)
    step1 = prepare.harness()
    rows = {r["id"]: r for r in map(json.loads, open(results, encoding="utf-8"))}
    argv = ["java", "--add-modules", "jdk.incubator.vector", "-jar", jar]

    def replay(job):
        name, debug = job
        r = rows[name]
        moves = r["game"]["moves"]
        turns, desync = range(0, len(moves), 2), 0  # the side Vex plays moves first in every position
        if debug:  # the harness of the tactical gate, because it also reads the engine's log
            e = step1.Engine(jar, network, debug=True)
            for k, v in tool.VEX_OPTIONS.items():
                if k != "EvalType":
                    e.send(f"setoption name {k} value {v}")
            seen = [e.search(r["fen"], moves[:k], f"go nodes {tool.VEX_NODES}", 180) for k in turns]
            e.close()
            desync = sum(x["desync"] for x in seen)
            seen = [dict(zip(KEYS, (x["bestmove"], x["kind"], x["value"], x["depth"], x["nodes"]))) for x in seen]
        else:
            with tool.Engine(argv, tool.VEX_OPTIONS | {"EvalType": "NNUE", "EvalFile": network, "StrictNnue": "true"}, time.monotonic() + 900) as e:
                seen = [e.search(r["fen"], moves[:k], tool.VEX_NODES) for k in turns]
        return {"searches": len(seen), "differ": sum(any(a[k] != b[k] for k in KEYS) for a, b in zip(seen, r["vex_searches"])), "desync": desync}

    jobs = [(i, d) for i in ids for d in (False, True)]
    with ThreadPoolExecutor(2) as pool:
        replays = dict(zip(jobs, pool.map(replay, jobs)))

    answer, fens = {}, []
    c, n = step1.Engine(jar, None), step1.Engine(jar, network)
    for i in ids:
        board, line = chess.Board(rows[i]["fen"]), []
        hero = board.turn
        for uci in [*rows[i]["game"]["moves"], None]:
            if board.turn == hero:
                fens.append(board.fen())
                line.append([c.static(board.fen(), False), n.static(board.fen(), True)])
            if uci:
                board.push_uci(uci)
        answer[i] = {"repeat": replays[i, False], "repeat_with_NnueDebug": replays[i, True],
                     "attacker_static": {"classical": [a for a, _ in line], "network": [b for _, b in line]},
                     "range": {"classical": [min(a for a, _ in line), max(a for a, _ in line)], "network": [min(b for _, b in line), max(b for _, b in line)]}}
        print(i, {k: v for k, v in answer[i].items() if k != "attacker_static"})
    c.close()
    n.close()
    Path(out).with_suffix(".fen").write_text("\n".join(fens) + "\n", encoding="utf-8")
    Path(out).write_text(json.dumps(answer) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
