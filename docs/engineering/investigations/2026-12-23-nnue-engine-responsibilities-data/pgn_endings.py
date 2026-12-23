"""How often finished matches reach small endings, and who changes the tablebase outcome there. Reads PGNs and local Syzygy files, runs no engine.

    python -I pgn_endings.py SYZYGY_DIR PGN [PGN ...]

For every position with at most 5 men that a player has to move in, the move is judged by the tablebase outcome before and after it (win, draw, loss under the fifty-move rule).
"lone minor" counts moves of a side that has exactly one knight or bishop, pawns, and no rook or queen: the positions a stricter zugzwang guard would touch.
"""
import collections
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess
import chess.pgn
import chess.syzygy

tables = None


def outcome(board):
    """2 win, 0 draw (cursed and blessed included), -2 loss, for the side to move, with the halfmove clock."""
    try:
        w = tables.probe_wdl(board)
        if abs(w) < 2 or board.halfmove_clock == 0:
            return 2 if w == 2 else -2 if w == -2 else 0
        return (2 if w > 0 else -2) if abs(tables.probe_dtz(board)) + board.halfmove_clock <= 100 else 0
    except (KeyError, chess.syzygy.MissingTableError):
        return None


def material(board):
    s = lambda c: "K" + "".join(p * len(board.pieces(t, c)) for p, t in zip("QRBNP", (5, 4, 3, 2, 1)))  # noqa: E731
    return "v".join(sorted((s(True), s(False)), key=lambda x: (-len(x), x)))


def owned(board):
    if board.pawns:
        return chess.popcount(board.pawns) == 1 and chess.popcount(board.occupied) == 3
    return any(chess.popcount(board.occupied_co[c]) == 1 for c in (True, False))


def scan(job):
    global tables
    syzygy, path, part, parts = job
    tables = chess.syzygy.open_tablebase(syzygy)
    c, lost, reached = collections.Counter(), [], collections.Counter()
    with open(path, encoding="utf-8", errors="replace") as f:
        k = -1
        while True:
            k += 1
            if k % parts != part:
                if not chess.pgn.skip_game(f):
                    break
                continue
            game = chess.pgn.read_game(f)
            if game is None:
                break
            c["games"] += 1
            names = {True: game.headers["White"], False: game.headers["Black"]}
            c["adjudicated"] += "adjudication" in game.headers.get("Termination", "")
            board, seen = game.board(), set()
            for move in game.mainline_moves():
                men, who = chess.popcount(board.occupied), names[board.turn]
                c["moves"] += 1
                mine = board.occupied_co[board.turn]
                if not mine & (board.queens | board.rooks) and mine & board.pawns and chess.popcount(mine & (board.knights | board.bishops)) == 1:
                    c["moves with a lone minor"] += 1
                    seen.add("lone minor")
                if men <= 5 and not board.castling_rights:
                    before = outcome(board)
                    group = "owned" if owned(board) else f"{men} men"
                    seen.add(group)
                    if men <= 4 and group != "owned":
                        reached[material(board)] += (material(board), k) not in seen
                        seen.add((material(board), k))
                    board.push(move)
                    after = outcome(board)
                    if before is not None and after is not None:
                        c[f"{who} | {group} | moves"] += 1
                        if -after < before:
                            c[f"{who} | {group} | outcome lost"] += 1
                            board.pop()
                            lost.append([k + 1, who, group, material(board), board.fen(), move.uci(), before, -after, game.headers["Result"]])
                            board.push(move)
                else:
                    board.push(move)
            for s in seen:
                if isinstance(s, str):
                    c[f"games with {s}"] += 1
    return c, lost, reached


def main():
    syzygy, *pgns = sys.argv[1:]
    jobs = [(syzygy, p, i, 3) for p in pgns for i in range(3)]
    out = {}
    with ProcessPoolExecutor(6) as pool:
        for (_, p, _, _), (c, lost, reached) in zip(jobs, pool.map(scan, jobs)):
            o = out.setdefault("/".join(Path(p).parts[-3:-1]), [collections.Counter(), [], collections.Counter()])
            o[0] += c
            o[1] += lost
            o[2] += reached
    for name, (c, lost, reached) in out.items():
        print("\n==", name)
        print({k: v for k, v in sorted(c.items()) if "|" not in k})
        for k, v in sorted(c.items()):
            if "|" in k:
                print("  ", k, v)
        print("   4 men outside the rule, games:", dict(reached.most_common(12)))
        for x in sorted(lost):
            print("   lost", x)


if __name__ == "__main__":
    board = chess.Board("8/4K3/8/8/4Q3/8/1p6/k7 w - - 0 1")
    assert material(board) == "KPvKQ" and not owned(board) and owned(chess.Board("8/8/8/4k3/8/8/3KBN2/8 w - - 0 1"))
    main()
