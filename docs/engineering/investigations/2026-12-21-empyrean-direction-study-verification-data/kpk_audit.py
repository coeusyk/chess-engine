#!/usr/bin/env python3
"""The study's six raw KPK cases judged by the move instead of by the score.

The study passed a drawn case only when the score was within 100 cp of zero. This reads the moves it recorded and asks the
Syzygy tables whether each one keeps the result. It runs no search.

usage: kpk_audit.py STUDY_RESULTS_ENGINE_DIR SYZYGY_DIR
"""
import collections
import glob
import json
import sys

import chess
import chess.syzygy

per_case, per_net = collections.OrderedDict(), []
with chess.syzygy.open_tablebase(sys.argv[2]) as tb:
    for path in sorted(glob.glob(sys.argv[1] + "/kpk-raw-*.json")):
        data = json.load(open(path))
        kept = 0
        for case in data["kpk_raw"]["cases"]:
            board = chess.Board(case["fen"])
            before = tb.probe_wdl(board)
            board.push(chess.Move.from_uci(case["best"]))
            after = 2 if board.is_checkmate() else 0 if board.is_stalemate() or board.is_insufficient_material() else -tb.probe_wdl(board)
            entry = per_case.setdefault(case["fen"], {"wdl": before, "side": case["fen"].split()[1], "kept": 0, "n": 0, "score": []})
            entry["kept"] += before == after
            entry["n"] += 1
            entry["score"].append(case["cp"] if case["mate"] is None else f"M{case['mate']}")
            kept += before == after
        per_net.append((data["name"], data["kpk_raw"]["passed"], kept))
print("network: passed by the study's score rule, moves that keep the result (of 6)")
print(", ".join(f"{n} {p} {k}" for n, p, k in per_net))
for fen, e in per_case.items():
    cp = [s for s in e["score"] if isinstance(s, int)]
    print(f"{fen}  tablebase {'win' if e['wdl'] > 0 else 'draw' if e['wdl'] == 0 else 'loss'} for the side to move, "
          f"result kept {e['kept']} of {e['n']}, scores {min(cp)} to {max(cp)} cp")
