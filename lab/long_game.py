"""Long but legal move lists against a packaged jar: python3 long_game.py JAR
The game shuffles knights and moves a pawn now and then, so that it is not one long repetition."""
import subprocess
import sys

import chess


def game(plies):
    """Legal knight moves with a White pawn move every 80 plies. The f pawn stays, it would block the knight."""
    b, out = chess.Board(), []
    pawns = iter(f"{f}2{f}3" for f in "abcdgh")
    quiet = ["g1f3", "g8f6", "f3g1", "f6g8"]
    while len(out) < plies:
        p = next(pawns, None) if len(out) % 80 == 0 else None
        m = [p] if p else []
        for u in m + quiet:
            mv = chess.Move.from_uci(u)
            if mv in b.legal_moves:
                b.push(mv)
                out.append(u)
                break
        else:
            raise SystemExit("no scripted move")
    return out


for plies in (400, 600, 700, 760, 767, 768, 800):
    p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", sys.argv[1]], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    text = "uci\nisready\nposition startpos moves " + " ".join(game(plies)) + "\nisready\ngo depth 8\n"
    try:
        p.stdin.write(text)
        p.stdin.flush()
        lines = []
        for line in p.stdout:
            lines.append(line.strip())
            if line.startswith("bestmove"):
                break
        ready = sum(x == "readyok" for x in lines)
        best = [x for x in lines if x.startswith("bestmove")]
    except OSError:
        ready, best = 0, []
    if best:
        p.stdin.write("quit\n")
        p.stdin.flush()
    err = p.communicate(timeout=20)[1] if best else p.stderr.read()
    first = [x for x in err.splitlines() if "Exception" in x][:1]
    print(plies, "plies: readyok", ready, "of 2,", best or "no bestmove", "exit", p.poll(), first)
