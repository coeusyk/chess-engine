"""Search random positions late in the fifty-move count and record every mate score the engine prints.

Usage: python3 fuzz.py ENGINE.jar Classical|NNUE SEED COUNT MATES.jsonl

Positions have 4 to 10 men and a halfmove clock of 94 to 99, each searched after ucinewgame at a fixed depth or node
count, one thread. The same seed gives the same positions and limits, so two builds search the same set. Needs
python-chess. verify.py checks the recorded claims.
"""
import json
import random
import subprocess
import sys

import chess


def position(rng):
    while True:
        board = chess.Board(None)
        extra = rng.randint(2, 8)
        squares = rng.sample(range(64), 2 + extra)
        board.set_piece_at(squares[0], chess.Piece(chess.KING, True))
        board.set_piece_at(squares[1], chess.Piece(chess.KING, False))
        for square in squares[2:]:
            kind = rng.choices([chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN], [4, 3, 2, 2, 4])[0]
            if kind == chess.PAWN and chess.square_rank(square) in (0, 7):
                break
            board.set_piece_at(square, chess.Piece(kind, rng.random() < 0.5))
        else:
            board.turn = rng.random() < 0.5
            board.halfmove_clock = rng.choice([94, 95, 96, 97, 97, 98, 98, 98, 99])
            board.fullmove_number = 80
            if board.is_valid() and not board.is_game_over() and not board.is_insufficient_material():
                return board


def main(jar, evaluator, seed, count, out):
    rng = random.Random(seed)
    engine = subprocess.Popen(["java", "-Xmx512m", "--add-modules", "jdk.incubator.vector", "-jar", jar],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def send(line, until=None):
        engine.stdin.write(line + "\n")
        engine.stdin.flush()
        lines = []
        while until:
            text = engine.stdout.readline()
            if not text:
                sys.exit("the engine stopped")
            lines.append(text.rstrip())
            if lines[-1].startswith(until):
                return lines
        return lines

    send("uci", "uciok")
    send("setoption name Hash value %d" % rng.choice([1, 2, 16]))
    send("setoption name EvalType value " + evaluator)
    mates = 0
    with open(out, "w") as handle:
        for _ in range(count):
            fen = position(rng).fen(en_passant="fen")
            go = rng.choice(["go depth 1", "go depth 1", "go depth 2", "go depth 3", "go depth 5", "go nodes 20000"])
            send("ucinewgame")
            send("isready", "readyok")
            lines = send("position fen " + fen + "\n" + go, "bestmove")
            best = lines[-1].split()[1]
            for line in lines:
                if line.startswith("info ") and " score mate " in line:
                    mates += 1
                    mate = int(line.split(" score mate ")[1].split()[0])
                    pv = line.split(" pv ", 1)[1].split() if " pv " in line else []
                    handle.write(json.dumps({"fen": fen, "go": go, "mate": mate, "pv": pv, "best": best}) + "\n")
    send("quit")
    engine.wait()
    print(f"evaluator {evaluator} seed {seed} searches {count} mate lines {mates}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
