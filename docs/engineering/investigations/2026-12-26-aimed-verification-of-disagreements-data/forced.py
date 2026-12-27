#!/usr/bin/env python3
"""Deviation from the registration, found by the completeness check before any result was read.

A child position with one legal reply gets no score: Vex plays it without searching. For those, Vex searches the
position after the forced reply (further, while the next side is forced too) at the same visit limit, so the aimed
evidence stays Vex's own. Stockfish 19 (SF19_EXE) confirms that each skipped position has exactly one legal move.
"""
import json
import sys

sys.dont_write_bytecode = True

import run

rows = run.roots()
todo = {k: r["move"] for k, r in run.load("aimed").items() if r["score"] is None}
vex, judge = run.vex(), run.grader("sf19")
with open(run.OUT / "forced_0.jsonl", "w") as out:
    for (i, m), reply in sorted(todo.items()):
        moves, got = [m], {"score": None, "move": reply}
        while got["score"] is None:
            judge.send(f"position fen {rows[i]['fen']} moves {' '.join(moves)}")
            judge.send("go perft 1")
            count = judge.wait("Nodes searched")[-1]
            assert count.split()[-1] == "1", (i, moves, count)
            moves.append(got["move"])
            got = vex.search(rows[i]["fen"], moves, f"nodes {run.CHILD_NODES}")
        out.write(json.dumps({"key": [i, m], "score": got["score"], "plies": len(moves)}) + "\n")
        print(i, m, "forced line", moves[1:], "score found after", len(moves), "plies")
vex.close()
judge.close()
