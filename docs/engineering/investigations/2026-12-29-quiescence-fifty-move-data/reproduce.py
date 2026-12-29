"""Play each position of positions.tsv with an engine jar and judge the move it chooses.

Usage: python3 reproduce.py ENGINE.jar SYZYGY_DIR [Classical|NNUE]

SYZYGY_DIR holds the three and four man Syzygy tables. Needs python-chess. The engine is given a normal clock
(60 s and 1 s increment): a mate found at depth 1 ends the search at once.
"""
import csv
import pathlib
import subprocess
import sys

import chess
import chess.syzygy

from oracle import outcome

jar, syzygy, evaluator = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "Classical")
engine = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


def send(line, until=None):
    engine.stdin.write(line + "\n")
    engine.stdin.flush()
    lines = []
    while until:
        lines.append(engine.stdout.readline().rstrip())
        if lines[-1].startswith(until):
            return lines
        if engine.poll() is not None:
            sys.exit("the engine stopped")
    return lines


tables = chess.syzygy.open_tablebase(syzygy)
send("uci", "uciok")
send("setoption name EvalType value " + evaluator)
thrown = total = 0
with open(pathlib.Path(__file__).with_name("positions.tsv"), newline="") as handle:
    for row in csv.DictReader(handle, delimiter="\t"):
        send("ucinewgame")
        send("isready", "readyok")
        lines = send("position fen " + row["fen"] + "\ngo wtime 60000 btime 60000 winc 1000 binc 1000", "bestmove")
        best = lines[-1].split()[1]
        scores = [line.split(" score ")[1].split(" nodes")[0] for line in lines if " score " in line]
        result = outcome(chess.Board(row["fen"]), best, tables)
        if result == "undecided" and best == row["winning_moves"]:
            result = "recorded move"
        total += 1
        thrown += result == "draws"
        print(f'{row["fen"]} | bestmove {best} | score {scores[-1] if scores else "none"} | {result}')
send("quit")
print(f"{evaluator}: {thrown} of {total} positions answered with a drawing move")
