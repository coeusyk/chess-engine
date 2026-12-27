"""The candidate plays both sides from fixed openings at fixed nodes, to count how often the promotion rule acts in the
positions of games. No result of a game is recorded.
   python3 games.py JAR classical|NETWORK OPENINGS COUNT WORKER WORKERS NODES OUT.jsonl"""
import json
import subprocess
import sys

import chess

jar, ev, openings, count, worker, workers, nodes, out = sys.argv[1:9]
p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", "-jar", jar], stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)


def send(s):
    p.stdin.write(s + "\n")
    p.stdin.flush()


def until(prefix):
    seen = []
    for line in p.stdout:
        seen.append(line.rstrip())
        if line.startswith(prefix):
            return seen
    raise SystemExit("engine ended: " + str(seen[-3:]))


send("uci")
until("uciok")
for name, value in (("Hash", 16), ("OwnBook", "false"), ("SyzygyOnline", "false")):
    send(f"setoption name {name} value {value}")
if ev != "classical":
    send("setoption name StrictNnue value true")
    send("setoption name EvalFile value " + ev)
    send("setoption name EvalType value NNUE")
send("isready")
until("readyok")
fens = [line.strip() for line in open(openings) if line.strip()][:int(count)]
with open(out, "w") as f:
    for g in range(int(worker), len(fens), int(workers)):
        send("ucinewgame")
        send("isready")
        until("readyok")
        board, moves = chess.Board(fens[g]), []
        while not board.is_game_over(claim_draw=True) and len(moves) < 400:
            send("position fen " + fens[g] + (" moves " + " ".join(moves) if moves else ""))
            send("go nodes " + nodes)
            seen = until("bestmove")
            lab = [line.split()[3:] for line in seen if line.startswith("info string lab ")]
            if lab:
                f.write(json.dumps({"g": g, "ply": board.ply(), "men": chess.popcount(board.occupied),
                                    "c": [int(x) for x in lab[-1]]}) + "\n")
            move = chess.Move.from_uci(seen[-1].split()[1])
            assert move in board.legal_moves, (board.fen(), move)
            board.push(move)
            moves.append(move.uci())
send("quit")
p.wait(10)
