"""Malformed positions against a packaged jar, one process for each case: python3 bad_fen.py JAR
Each case sends a valid game position, a refused one, isready, go, then another valid position and go."""
import subprocess
import sys

START = "position startpos moves e2e4"  # Black to move, so a White answer would show a changed position
CASES = {
    "one rank": "position fen nonsense w - - 0 1",
    "nine files": "position fen rnbqkbnrr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "bad piece": "position fen rnbqkbnx/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "bad side": "position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x KQkq - 0 1",
    "bad castling": "position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w ABCD - 0 1",
    "bad en passant": "position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq z9 0 1",
    "bad counter": "position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - x 1",
    "huge counter": "position fen rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 99999999999 1",
    "no king": "position fen 8/8/8/8/8/8/4P3/4K3 w - - 0 1",
    "own pawn on last rank": "position fen 4k2P/8/8/8/8/8/8/4K3 w - - 0 1",
    "king can be taken": "position fen 4k3/4Q3/8/8/8/8/8/4K3 w - - 0 1",
    "en passant on the last rank": "position fen 8/pP6/8/8/8/8/k7/4K3 w - a8 0 1 moves b7a8 a2a3 e1e2",
    "en passant on the last rank, Black": "position fen 4k3/K7/8/8/8/8/Pp6/8 b - a1 0 1 moves b2a1 a7a6 e8e7",
    "en passant on the own king": "position fen k7/8/3K4/3pP3/8/8/8/8 w - d6 0 1 moves e5d6",
    "adjacent kings": "position fen 8/8/8/8/8/8/4k3/4K3 w - - 0 1",
    "short":"position fen 4k3/8/8/8/8/8/8/4K3 w",
    "refused with moves": "position fen nonsense w - - 0 1 moves e7e5 g1f3",
    "bad move token": "position startpos moves e2e4 zz99 e7",
}
fail = 0
for name, bad in CASES.items():
    p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", sys.argv[1]], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)

    def ask(lines, end):
        try:
            p.stdin.write("".join(x + "\n" for x in lines))
            p.stdin.flush()
        except OSError:
            return None
        out = []
        for line in p.stdout:
            out.append(line.strip())
            if line.startswith(end):
                return out
        return None

    ask(["uci"], "uciok")
    ready = ask([START, bad, "isready"], "readyok")
    first = ready and ask(["go depth 4"], "bestmove")
    after = first and ask(["position fen 6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "go depth 4"], "bestmove")
    alive = after is not None and p.poll() is None
    if alive:
        p.stdin.write("quit\n")
        p.stdin.flush()
        p.wait(10)
    else:
        p.kill()
    refused = [x for x in (ready or []) if "position refused" in x]
    black = bool(first) and first[-1].split()[1][1] in "78"
    good = alive and black and after[-1].split()[1] == "a1a8" and (bool(refused) or name == "bad move token")
    fail += not good
    print("ok  " if good else "FAIL", name, "|", refused, "|", first and first[-1], "|", after and after[-1])
print("failing cases", fail, "of", len(CASES))
