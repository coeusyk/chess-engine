"""Positions from the stored Stage 1 games, for the evaluation scoreboard (eval_scoreboard.py --games-fens).

Needs python-chess, which the trainer does not depend on. Run from the repository root:

    uv run --no-project --with chess python trainer/scripts/extract_stage1_game_positions.py OUT.txt tools/output/nnue-ladder-stage1-2026-12-02

Takes every position where the NNUE side (the player named NEW) is to move, from its full move 3 to 15 (the opening book is move 1 and the
first moves are in book), skips the first six games of each run because their cold start plays at depth 2 or 3, drops positions repeated
across games by their first four FEN fields, and keeps every k-th of the rest so that at most `--limit` remain. Deterministic.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable, List

FIRST_MOVE, LAST_MOVE, SKIP_GAMES = 3, 15, 6


def positions_from_pgn(handle, skip_games: int = SKIP_GAMES) -> Iterable[str]:
    import chess.pgn

    index = 0
    while True:
        game = chess.pgn.read_game(handle)
        if game is None:
            return
        index += 1
        if index <= skip_games:
            continue
        new_is_white = game.headers.get("White") == "NEW"
        board = game.board()
        for move in game.mainline_moves():
            if (board.turn == new_is_white) and FIRST_MOVE <= board.fullmove_number <= LAST_MOVE:
                yield board.fen()
            board.push(move)


def collect(pgn_paths: List[Path], limit: int) -> List[str]:
    seen = set()
    fens: List[str] = []
    for path in sorted(pgn_paths):
        with open(path, encoding="utf-8", errors="replace") as handle:
            for fen in positions_from_pgn(handle):
                key = " ".join(fen.split(" ")[:4])
                if key not in seen:
                    seen.add(key)
                    fens.append(fen)
    step = max(1, -(-len(fens) // limit))
    return fens[::step][:limit]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("run_root", type=Path, help="folder holding one sub-folder per run, each with a match.pgn")
    ap.add_argument("--limit", type=int, default=4000)
    args = ap.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} already exists; refusing to overwrite")
    paths = sorted(args.run_root.glob("*/match.pgn"))
    if not paths:
        raise SystemExit(f"no */match.pgn under {args.run_root}")
    fens = collect(paths, args.limit)
    args.out.write_text("\n".join(fens) + "\n", encoding="ascii")
    print(f"{len(fens)} positions from {len(paths)} runs", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
