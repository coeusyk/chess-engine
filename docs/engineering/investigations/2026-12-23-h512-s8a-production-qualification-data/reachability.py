"""Which registered tactical positions can be proven unreachable? Decided from the position alone, before any search.

    python -I reachability.py suite MATES_TSV OUT.tsv      classify the 1,070 registered positions
    python -I reachability.py games MATCH.pgn              count wrongly flagged positions among positions that did arise

The proof uses one invariant. A side starts with eight pawns, one queen, two rooks, two knights, and one bishop on each square colour. Material
beyond that can only come from promotions, a promotion uses up one pawn, and pawns never come back. So for each side
    pawns on the board + queens beyond 1 + rooks beyond 2 + knights beyond 2 + light-square bishops beyond 1 + dark-square bishops beyond 1 <= 8
holds after every legal move from the initial position, and so does "no pawn on the first or last rank". A position that breaks either
cannot arise. The converse is not claimed: a position that passes may still be unreachable, and it stays release-blocking.

A wrong castling right or en passant square in the FEN does not count as proof. It is a flaw of the notation, and the same placement without it
can be reachable. Such positions are listed and stay release-blocking.

The library python-chess 2.0 has its own check for impossible material. When it is present its verdict is printed beside this one.
"""
import sys
from pathlib import Path

import chess
import chess.pgn

import_path = Path(__file__).resolve().parent
LIGHT = chess.BB_LIGHT_SQUARES


def needed(board, color):
    """(pawns, promotions that the material needs at least)"""
    count = lambda piece: len(board.pieces(piece, color))  # noqa: E731
    bishops = int(board.pieces(chess.BISHOP, color))
    light, dark = bin(bishops & LIGHT).count("1"), bin(bishops & ~LIGHT).count("1")
    return count(chess.PAWN), (max(0, count(chess.QUEEN) - 1) + max(0, count(chess.ROOK) - 2) + max(0, count(chess.KNIGHT) - 2)
                               + max(0, light - 1) + max(0, dark - 1))


def unreachable(board):
    """The reason, or None when nothing is proven."""
    if int(board.pieces(chess.PAWN, chess.WHITE) | board.pieces(chess.PAWN, chess.BLACK)) & chess.BB_BACKRANKS:
        return "a pawn on the first or last rank"
    for color, name in ((chess.WHITE, "white"), (chess.BLACK, "black")):
        pawns, promotions = needed(board, color)
        if pawns + promotions > 8:
            return f"{name} has {pawns} pawns and material that needs at least {promotions} promotions, {pawns + promotions} of 8 pawns"
    return None


def suite(mates_tsv, out):
    import importlib.util
    spec = importlib.util.spec_from_file_location("prepare", import_path / "prepare.py")
    prepare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prepare)
    rows = prepare.harness().tactical_positions(mates_tsv)
    library = getattr(chess, "STATUS_TOO_MUCH_MATERIAL", None)
    diagnostic, notation, disagree = [], [], 0
    with open(out, "w", encoding="utf-8") as f:
        f.write("id\tmate\tclass\treason\n")
        for r in rows:
            board = chess.Board(r["fen"])
            why = unreachable(board)
            clean = board.copy()
            clean.castling_rights, clean.ep_square = board.clean_castling_rights(), None
            flawed = why is None and board.castling_rights != board.clean_castling_rights()
            if library is not None:
                disagree += bool(clean.status() & library) != (why is not None)
            diagnostic += [(r["id"], why)] if why else []
            notation += [r["id"]] if flawed else []
            f.write(f"{r['id']}\t{r['mate'] or ''}\t{'diagnostic' if why else 'blocking'}\t{why or ('castling right without king or rook in place' if flawed else '')}\n")
    print(f"{len(rows)} positions, {len(rows) - len(diagnostic)} blocking, {len(diagnostic)} diagnostic")
    for i, why in diagnostic:
        print(f"diagnostic: {i}: {why}")
    print(f"flawed castling right, blocking: {len(notation)}: {', '.join(notation)}")
    print(f"python-chess {chess.__version__}: " + (f"{disagree} verdicts differ from its own material check" if library is not None else "has no material check"))


def games(pgn):
    n = flagged = promoted = 0
    with open(pgn, encoding="utf-8", errors="replace") as f:
        while (game := chess.pgn.read_game(f)) is not None:
            board = game.board()
            for move in game.mainline_moves():
                board.push(move)
                n += 1
                flagged += unreachable(board) is not None
                promoted += needed(board, chess.WHITE)[1] + needed(board, chess.BLACK)[1] > 0
    print(f"{n} positions that arose in games, {promoted} of them with promoted material: {flagged} flagged as unreachable")
    raise SystemExit(bool(flagged) or not n)


if __name__ == "__main__":
    {"suite": suite, "games": games}[sys.argv[1]](*sys.argv[2:])
