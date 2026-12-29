"""Judges moves with a reference engine: python -I judge.py ENGINE PAIRS.tsv OUT.jsonl NODES JOBS

PAIRS has id, fen, move. Each distinct pair is searched once from the position after the move, from an empty table, one thread,
Hash 64. e is the expected score of the side that moved, 1 - (w + d/2)/1000 of the engine's own win, draw and loss figures.
Terminal positions are scored by the rules. Pairs already in OUT are skipped.
"""
import json
import queue
import subprocess
import sys
import threading
from pathlib import Path

import chess

engine, pairs, out, nodes, jobs = sys.argv[1], sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
done = set()
if out.exists():
    for line in out.open():
        r = json.loads(line)
        done.add((r["id"], r["move"]))
todo = queue.Queue()
seen = set(done)
for line in open(pairs):
    i, fen, move = line.rstrip("\n").split("\t")
    if (i, move) not in seen:
        seen.add((i, move))
        todo.put((i, fen, move))
print(todo.qsize(), "to judge,", len(done), "done before", flush=True)
lock = threading.Lock()
fh = out.open("a")


def terminal(board):
    if board.is_checkmate():
        return 1.0
    if board.is_stalemate() or board.is_insufficient_material():
        return 0.5
    return None


def work():
    p = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def say(s):
        p.stdin.write(s + "\n")

    def until(word):
        last = None
        while True:
            line = p.stdout.readline()
            if not line:
                raise RuntimeError("engine died")
            if " wdl " in line and "bound" not in line:
                last = line
            if line.startswith(word):
                return last

    say("uci")
    until("uciok")
    for name, value in (("Threads", 1), ("Hash", 64), ("UCI_ShowWDL", "true")):
        say(f"setoption name {name} value {value}")
    while True:
        try:
            i, fen, move = todo.get_nowait()
        except queue.Empty:
            break
        board = chess.Board(fen)
        board.push_uci(move)
        row = {"id": i, "move": move, "nodes": nodes}
        t = terminal(board)
        if t is not None:
            row.update(e=t, cp=None, wdl=None)
        else:
            say("ucinewgame")
            say(f"position fen {fen} moves {move}")
            say(f"go nodes {nodes}")
            f = until("bestmove").split()
            s = f.index("score")
            w, d, l = (int(x) for x in f[f.index("wdl") + 1:f.index("wdl") + 4])
            row.update(e=round(1 - (w + d / 2) / 1000, 4), cp=[f[s + 1], -int(f[s + 2])], wdl=[l, d, w])
        with lock:
            fh.write(json.dumps(row) + "\n")
            fh.flush()
    say("quit")


threads = [threading.Thread(target=work) for _ in range(jobs)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print("judged", flush=True)
