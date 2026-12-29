#!/usr/bin/env python3
"""Writes WDL and DTZ values computed by python-chess, the reference of SyzygyProbeTest.

usage: generate_expected.py OUT PER_TABLE SEED TABLE_DIR...

For every table in the folders: PER_TABLE random legal positions and up to three checkmates and three stalemates. With
pawns on both sides also PER_TABLE positions with a legal en passant capture, and for KPvKP twenty where that capture is
the only legal move. Each line is FEN|wdl|dtz, and dtz is '-' where python-chess needs a table the folders do not have.
"""
import itertools
import os
import random
import sys

import chess
import chess.syzygy


def place(names, squares, turn, flip):
    board = chess.Board(None)
    pieces = [(chess.WHITE, symbol) for symbol in names[0]] + [(chess.BLACK, symbol) for symbol in names[1]]
    for (colour, symbol), square in zip(pieces, squares):
        board.set_piece_at(square, chess.Piece(chess.PIECE_SYMBOLS.index(symbol.lower()), colour ^ flip))
    board.turn = turn
    return board


def random_board(names, rng):
    squares = rng.sample(range(64), len(names[0]) + len(names[1]))
    return place(names, squares, rng.random() < 0.5, rng.random() < 0.5)


def add_en_passant(board):
    """Marks a pawn of the side not to move as just having advanced two squares, if it then can be captured."""
    step = 8 if board.turn == chess.BLACK else -8
    rank = 3 if board.turn == chess.BLACK else 4
    for square in board.pieces(chess.PAWN, not board.turn):
        if chess.square_rank(square) != rank:
            continue
        if board.piece_at(square - step) is None and board.piece_at(square - 2 * step) is None:
            board.ep_square = square - step
            if board.is_valid() and board.has_legal_en_passant():
                return True
    board.ep_square = None
    return False


def only_en_passant(board):
    moves = list(board.legal_moves)
    return bool(moves) and all(board.is_en_passant(move) for move in moves)


def positions(name, count, rng):
    names = name.split("v")
    found = 0
    while found < count:
        board = random_board(names, rng)
        if board.is_valid():
            found += 1
            yield board
    mates = stalemates = 0
    for _ in range(40000):
        board = random_board(names, rng)
        if not board.is_valid():
            continue
        if mates < 3 and board.is_checkmate():
            mates += 1
            yield board
        elif stalemates < 3 and board.is_stalemate():
            stalemates += 1
            yield board
    if "P" not in names[0] or "P" not in names[1]:
        return
    found = 0
    while found < count:
        board = random_board(names, rng)
        if board.is_valid() and add_en_passant(board):
            found += 1
            yield board
    if name == "KPvKP":
        forced = []
        for turn in (chess.WHITE, chess.BLACK):
            rank = 4 if turn == chess.WHITE else 3
            for pawn_file, other_file in itertools.permutations(range(8), 2):
                if abs(pawn_file - other_file) != 1:
                    continue
                pawns = (chess.square(pawn_file, rank), chess.square(other_file, rank))
                for king, other_king in itertools.permutations(set(range(64)) - set(pawns), 2):
                    squares = (king, pawns[0], other_king, pawns[1])
                    board = place(names, squares, turn, turn == chess.BLACK)
                    if board.is_valid() and add_en_passant(board) and only_en_passant(board):
                        forced.append(board)
        yield from rng.sample(forced, min(20, len(forced)))


def main():
    out, per_table, seed, folders = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    tablebase = chess.syzygy.Tablebase()
    for folder in folders:
        tablebase.add_directory(folder)
    names = sorted({f[:-5] for folder in folders for f in os.listdir(folder) if f.endswith(".rtbw")})
    lines = []
    for name in names:
        rng = random.Random(f"{seed}/{name}")
        for board in positions(name, per_table, rng):
            try:
                wdl = tablebase.probe_wdl(board)
            except chess.syzygy.MissingTableError:
                continue
            try:
                dtz = tablebase.probe_dtz(board)
            except chess.syzygy.MissingTableError:
                dtz = "-"
            lines.append(f"{board.fen()}|{wdl}|{dtz}\n")
    with open(out, "w") as handle:
        handle.writelines(dict.fromkeys(lines))


if __name__ == "__main__":
    main()
