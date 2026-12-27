"""Long but legal move lists against a packaged jar: python3 long_game.py JAR classical|NETWORK
"mixed" shuffles knights and moves a White pawn every 80 plies (six pawn moves, then reversible only).
"quiet" shuffles knights and nothing else, so the whole game is one reversible stretch."""
import subprocess
import sys

import chess


def game(plies, pawns):
    """Legal knight moves. The f pawn stays, it would block the knight."""
    b, out = chess.Board(), []
    queue = iter(f"{f}2{f}3" for f in "abcdgh") if pawns else iter(())
    quiet = ["g1f3", "g8f6", "f3g1", "f6g8"]
    while len(out) < plies:
        p = next(queue, None) if len(out) % 80 == 0 else None
        for u in ([p] if p else []) + quiet:
            mv = chess.Move.from_uci(u)
            if mv in b.legal_moves:
                b.push(mv)
                out.append(u)
                break
        else:
            raise SystemExit("no scripted move")
    return out, b


jar, ev = sys.argv[1:3]
for kind, sizes in (("mixed", (400, 767, 768, 800, 2000, 6000)), ("quiet", (600, 640, 700, 767, 768, 1000, 3000))):
    for plies in sizes:
        moves, board = game(plies, kind == "mixed")
        p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        net = "" if ev == "classical" else (f"setoption name StrictNnue value true\nsetoption name EvalFile value {ev}\n"
                                            "setoption name EvalType value NNUE\n")
        text = f"uci\n{net}isready\nposition startpos moves {' '.join(moves)}\nisready\ngo depth 12\n"
        lines = []
        try:
            p.stdin.write(text)
            p.stdin.flush()
            for line in p.stdout:
                lines.append(line.strip())
                if line.startswith("bestmove"):
                    break
        except OSError:
            pass
        ready = sum(x == "readyok" for x in lines)
        best = next((x.split()[1] for x in lines if x.startswith("bestmove")), None)
        if best:
            p.stdin.write("quit\n")
            p.stdin.flush()
        err = p.communicate(timeout=60)[1]
        first = next((x for x in err.splitlines() if "Exception" in x), "")
        legal = best is not None and chess.Move.from_uci(best) in board.legal_moves
        print(jar.split("/")[-1], "classical" if ev == "classical" else "nnue", kind, plies, "plies: readyok", ready,
              "of 2, bestmove", best, "legal", legal, "exit", p.poll(), first)
