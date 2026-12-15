"""Two checks after the pilot, run from this folder.

    python followup.py reference SYZYGY_DIR    the cached answers for at most four pieces against local Syzygy files (python-chess)
    python followup.py failures VEX.jar        the four moves that lost the outcome, searched again with the game's history:
                                               from an empty table at three limits, then in one process through the whole game
"""
import json
import sys
import time
from pathlib import Path

import chess
import chess.syzygy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "tools"))
import endgame_assessment as ea  # noqa: E402


def expected(wdl, dtz, clock):
    """The service's category from a Syzygy result, with the clock counted."""
    if wdl == 0:
        return "draw"
    real = abs(wdl) == 2 and abs(dtz) + clock <= 100
    return ("win" if real else "cursed-win") if wdl > 0 else ("loss" if real else "blessed-loss")


def reference(folder):
    checked = moves = 0
    different = []
    with chess.syzygy.open_tablebase(folder) as tables:
        for line in (HERE / "tablebase-cache.jsonl").read_text(encoding="ascii").splitlines():
            entry = json.loads(line)
            board = chess.Board(entry["fen"])
            if len(board.piece_map()) > 4:
                continue
            pairs = [(board.fen(), entry["category"])]
            checked += 1
            for move in entry["moves"]:
                board.push_uci(move["uci"])
                if not board.is_checkmate() and not board.is_stalemate():
                    pairs.append((board.fen(), move["category"]))
                    moves += 1
                board.pop()
            for fen, category in pairs:
                b = chess.Board(fen)
                want = expected(tables.probe_wdl(b), tables.probe_dtz(b), b.halfmove_clock)
                if want != category:
                    different.append([fen, category, want])
    print(json.dumps({"positions": checked, "moves": moves, "different": different}, indent=1))


def failures(jar):
    cache = ea.Tablebase(HERE / "followup-cache.jsonl", 10, time.monotonic() + 600)
    for line in (HERE / "results.jsonl").read_text(encoding="ascii").splitlines():
        record = json.loads(line)
        game = record["game"]
        if game["result"] != "degraded":
            continue
        before = game["moves"][:-1]
        board = chess.Board(record["fen"])
        for move in before:
            board.push_uci(move)
        tested = []
        for nodes in (2_000_000, 20_000_000, 60_000_000):
            argv = ["java", "--add-modules", "jdk.incubator.vector", "-jar", jar]
            with ea.Engine(argv, ea.VEX_OPTIONS, time.monotonic() + 120) as vex:
                found = vex.search(record["fen"], before, nodes)
            kept = ea.first_move(cache.get(board.fen()), found["move"])["correct"]
            tested.append([nodes, found["move"], found["depth"], found["score_kind"], found["score"], kept])
        with ea.Engine(argv, ea.VEX_OPTIONS, time.monotonic() + 300) as vex:
            own = [k for k in range(len(game["moves"])) if k % 2 == 0]
            replay = [vex.search(record["fen"], game["moves"][:k], ea.VEX_NODES) for k in own]
        same = sum(a["move"] == game["moves"][k] for a, k in zip(replay, own))
        print(json.dumps({"id": record["id"], "position": board.fen(), "played": game["move"], "before": game["before"],
                          "after": game["after"], "scores_in_game": [s["score"] for s in record["vex_searches"]][-6:],
                          "searched_again": tested, "same_process_moves_equal": [same, len(own)],
                          "same_process_last_search": replay[-1]}), flush=True)


if __name__ == "__main__":
    {"reference": reference, "failures": failures}[sys.argv[1]](sys.argv[2])
