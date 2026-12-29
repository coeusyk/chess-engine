"""Drives an instrumented candidate jar, which writes its counters when it ends.

Arguments: scratch folder, instrumented jar, mode (games or deep), count.
games: every k-th sampled game position, 300000 nodes each. deep: random queen and rook endings at clocks 60 to 83,
to depth 18, to look for a table store whose subtree met the fifty-move rule inside quiescence.
"""
import json
import random
import subprocess
import sys

import chess

out, jar, mode, count = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
rng = random.Random(7)


def positions():
    if mode == "games":
        sample = [json.loads(line) for line in open(out + "/sample.jsonl")]
        for s in rng.sample(sample, min(count, len(sample))):
            yield "position fen " + s["fen"] + (" moves " + " ".join(s["moves"]) if s["moves"] else ""), "go nodes 300000"
        return
    made = 0
    sets = ["Qq", "Qqp", "QqPp", "Qr", "Qrr", "QPPqpp", "QRqr", "QBqb", "QNqn"]
    while made < count:
        b = chess.Board(None)
        squares = rng.sample(range(64), 12)
        for symbol, square in zip("Kk" + rng.choice(sets), squares):
            b.set_piece_at(square, chess.Piece.from_symbol(symbol))
        if any(chess.square_rank(s) in (0, 7) for s in b.pieces(chess.PAWN, True) | b.pieces(chess.PAWN, False)):
            continue
        b.turn = rng.choice((True, False))
        b.halfmove_clock = rng.randint(60, 82)
        if not b.is_valid() or not any(b.legal_moves):
            continue
        made += 1
        yield "position fen " + b.fen(), "go depth 18 nodes 3000000"


p = subprocess.Popen(["java", "-Xmx512m", "-Dprobe.out=" + out + "/probe-" + mode + ".txt", "-jar", jar],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)


def until(prefix):
    while True:
        line = p.stdout.readline()
        if not line:
            raise RuntimeError("engine ended")
        if line.startswith(prefix):
            return line


p.stdin.write("uci\n")
until("uciok")
searched = 0
for position, go in positions():
    p.stdin.write("ucinewgame\n" + position + "\n" + go + "\n")
    until("bestmove")
    searched += 1
p.stdin.write("quit\n")
p.wait(timeout=60)
print(mode, "searched", searched)
