"""enter.py JAR NET SET N OUT : games that enter rook and bishop against rook. Vex defends with the lone rook for 40 moves and keeps its table. The attacker keeps
the draw and leaves the fewest saving moves. It does not leave a piece to be taken while it has another move, which the attacker of rook.hold did:
its games were over after 3 to 5 half-moves. SET is a set of rcset or hold-202, the starts of rook.hold, which lie inside the ending. A game is lost when the exact tables say so after a move of Vex."""
import contextlib
import json
import os
import random
import sys
from collections import Counter

import chess

import lab
import rcset
import rook

jar, net, name, n, out = sys.argv[1:]
lab.ea.VEX_OPTIONS["Threads"] = int(os.environ.get("THREADS", 1))
NODES = int(os.environ.get("NODES", lab.ea.VEX_NODES))  # NODES=0: random legal moves in place of Vex, the control
rng = random.Random(226)
STOCKFISH = os.environ["STOCKFISH"] if os.environ.get("ATTACKER") == "stockfish" else None  # 200,000 nodes a move, one thread, no tables
local, rows = lab.Local(), []


def over(b):
    """The game has ended. A third repetition counts when it has happened, not when the side to move could bring it about."""
    return b.is_game_over() or b.is_repetition(3) or b.is_fifty_moves()


if name == "hold-202":
    starts = [{"fen": f, "good": None} for f in (rook.HERE / "hold-202.txt").read_text().splitlines()]
else:
    starts = [json.loads(l) for l in (rcset.D / f"sets/{name}.jsonl").open()]
for r in starts[:int(n)]:
    board, moves, result = chess.Board(r["fen"]), [], "held"
    sf = lab.ea.Engine([STOCKFISH], {"Threads": 1, "Hash": 64}, lab.FOREVER) if STOCKFISH else contextlib.nullcontext()
    with rook.engine(jar, net) as vex, sf as attacker:
        for _ in range(40):
            s = vex.search(r["fen"], moves, NODES) if NODES else {"move": rng.choice(sorted(m.uci() for m in board.legal_moves))}
            entering = not moves
            board.push_uci(s["move"])
            moves.append(s["move"])
            if entering and r["good"] and s["move"] not in r["good"]:
                result = "lost on entry"
                break
            if over(board):  # Vex has just moved, so this is a draw, or a mate it gave
                break
            if local.probe(board)[0] == "win":
                result = "lost"
                break
            if len(board.piece_map()) < 5:
                break
            if attacker:
                m = attacker.search(r["fen"], moves, 200_000)["move"]
                board.push_uci(m)
                moves.append(m)
                if over(board):
                    result = "lost" if board.is_checkmate() else "held"
                    break
                if len(board.piece_map()) < 5:
                    result = "lost" if local.probe(board)[0] == "loss" else "held"
                    break
                continue
            options = []
            for m in sorted(board.legal_moves, key=chess.Move.uci):
                if board.is_capture(m):
                    continue
                board.push(m)
                if not board.is_stalemate():
                    k = rook.saving(local, board)
                    if k:
                        options.append((any(board.is_capture(x) for x in k), board.is_repetition(2), len(k), m.uci()))
                board.pop()
            if not options:
                break
            m = min(options)[3]
            board.push_uci(m)
            moves.append(m)
            if over(board):
                break
    rows.append({"fen": r["fen"], "result": result, "moves": moves})
open(out, "w").write("".join(json.dumps(r) + "\n" for r in rows))
print(jar, net, name, dict(Counter(r["result"] for r in rows)), "mean half-moves", round(sum(len(r["moves"]) for r in rows) / len(rows), 1), "over 60", sum(len(r["moves"]) > 60 for r in rows))
