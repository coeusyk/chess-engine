"""Fixed depth searches of two builds on the same positions, within a band of halfmove clocks.

Usage: python3 compare.py REFERENCE.jar CANDIDATE.jar DEPTH LOWEST_CLOCK HIGHEST_CLOCK

400 positions per evaluator, 200 from random playouts and 200 random endgames of 4 to 10 men, each given a clock in
the band and searched after ucinewgame, one thread. Printed: how many positions differ in the best move or in any
info line (time and speed left out), and the nodes of the last info line summed over the positions. Needs python-chess.
"""
import random
import re
import subprocess
import sys

import chess


def playout(rng):
    while True:
        board = chess.Board()
        for _ in range(rng.randint(8, 70)):
            moves = list(board.legal_moves)
            if not moves:
                break
            zeroing = [move for move in moves if board.is_zeroing(move)]
            board.push(rng.choice(zeroing) if zeroing and rng.random() < 0.4 else rng.choice(moves))
        if not board.is_game_over():
            return board


def endgame(rng):
    while True:
        board = chess.Board(None)
        extra = rng.randint(2, 8)
        squares = rng.sample(range(64), 2 + extra)
        board.set_piece_at(squares[0], chess.Piece(chess.KING, True))
        board.set_piece_at(squares[1], chess.Piece(chess.KING, False))
        for square in squares[2:]:
            kind = rng.choices([chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN], [3, 3, 2, 2, 4])[0]
            if kind == chess.PAWN and chess.square_rank(square) in (0, 7):
                break
            board.set_piece_at(square, chess.Piece(kind, rng.random() < 0.5))
        else:
            board.turn = rng.random() < 0.5
            board.fullmove_number = 60
            if board.is_valid() and not board.is_game_over() and not board.is_insufficient_material():
                return board


def search(jar, evaluator, fens, depth):
    engine = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar],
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
    send("setoption name Hash value 16")
    send("setoption name EvalType value " + evaluator)
    results = []
    for fen in fens:
        send("ucinewgame")
        send("isready", "readyok")
        lines = send("position fen " + fen + "\ngo depth %d" % depth, "bestmove")
        results.append([re.sub(r" (time|nps) \d+", "", line) for line in lines
                        if line.startswith("info depth") or line.startswith("bestmove")])
    send("quit")
    engine.wait()
    return results


def nodes(results):
    total = 0
    for lines in results:
        counts = [int(found.group(1)) for found in (re.search(r" nodes (\d+)", line) for line in lines) if found]
        total += counts[-1] if counts else 0
    return total


def main(reference, candidate, depth, lowest, highest):
    rng = random.Random(20261229)
    boards = [playout(rng) for _ in range(200)] + [endgame(rng) for _ in range(200)]
    fens = []
    for board in boards:
        board.halfmove_clock = rng.randint(lowest, highest)
        fens.append(board.fen())
    for evaluator in ("Classical", "NNUE"):
        a = search(reference, evaluator, fens, depth)
        b = search(candidate, evaluator, fens, depth)
        moves = sum(x[-1].split()[1] != y[-1].split()[1] for x, y in zip(a, b))
        outputs = sum(x != y for x, y in zip(a, b))
        print(f"{evaluator} depth {depth} clocks {lowest}-{highest} positions {len(fens)} best move differs {moves} "
              f"output differs {outputs} nodes {nodes(a)} to {nodes(b)}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
