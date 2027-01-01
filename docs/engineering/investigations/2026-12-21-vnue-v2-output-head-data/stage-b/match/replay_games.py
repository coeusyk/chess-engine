#!/usr/bin/env python3
"""Replays every game of a match with python-chess, without the tools that ran or validated it.

  moves          every move is legal, every opening is in the book
  normal ends    the final position has the mate, stalemate, bare material, fifty moves or threefold repetition of the result
  adjudication   the registered rules are applied to the scores in the comments, ply by ply. Resign: the losing side at -400 cp
                 or less and the other at +400 cp or more, 5 times in a row each. Draw: from move 40, 16 plies in a row within
                 10 cp, counted anew from every capture and pawn move. That restart was found by trying it: with it the rule
                 fires at the last ply of every adjudicated draw of this match and of the match of #562, without it at an
                 earlier ply in 17 and 7 games. A rule has to fire at the last ply of an adjudicated game and at no earlier ply
                 of any game. At the last ply of a game that ended by the rules of chess it may fire too, because that end
                 comes first
  clocks         5 s and 0.05 s per move, rebuilt from the printed times. They have two digits, and a move without a comment
                 has no time, so this is a rough check. The termination in the PGN is what counts as a loss on time

usage: replay_games.py --pgn match.pgn --book noob_3moves.epd [--out OUT.json] [--workers 6]
"""
import argparse
import collections
import io
import json
import re
from multiprocessing import Pool

import chess.pgn

COMMENT = re.compile(r"([+-]?)(M?)(\d+(?:\.\d+)?)/(\d+)\s+([\d.]+)s")


def fired(comments):
    """(ply, result) of every ply at which one of the two rules holds. One (cp, depth, seconds, restarts the draw count) per
    ply, with cp None for a move without a score."""
    level, bad, good, out = 0, [0, 0], [0, 0], []
    for ply, (cp, depth, _, restarts) in enumerate(comments, 1):
        side = (ply - 1) % 2
        if cp is None or depth == 0:
            level = bad[side] = good[side] = 0
            continue
        level = 0 if restarts else level
        level = level + 1 if abs(cp) <= 10 else 0
        bad[side] = bad[side] + 1 if cp <= -400 else 0
        good[side] = good[side] + 1 if cp >= 400 else 0
        if ply // 2 >= 40 and level >= 16:
            out.append((ply, "1/2-1/2"))
        elif bad[side] >= 5 and good[1 - side] >= 5:
            out.append((ply, "0-1" if side == 0 else "1-0"))
    return out


def replay(block):
    game = chess.pgn.read_game(io.StringIO(block))
    result, kind = game.headers["Result"], game.headers.get("Termination", "normal")
    comments, board = [], game.board()
    for node in game.mainline():
        restarts = board.is_zeroing(node.move)
        board.push(node.move)
        text = node.comment if isinstance(getattr(node, "comment", None), str) else " ".join(node.comments)
        found = COMMENT.search(text)
        if found:
            sign, mate, value, depth, seconds = found.groups()
            cp = (100_000 if mate else round(float(value) * 100)) * (-1 if sign == "-" else 1)
            comments.append((cp, int(depth), float(seconds), restarts))
        else:
            comments.append((None, 0, 0.0, restarts))
    clocks, lowest = [5.0, 5.0], 5.0
    for ply, entry in enumerate(comments):
        clocks[ply % 2] -= entry[2]
        lowest = min(lowest, clocks[ply % 2])
        clocks[ply % 2] += 0.05

    end, explained, rules = kind, True, fired(comments)
    if kind == "adjudication":
        explained = rules == [(len(comments), result)]
    elif rules:
        explained = kind == "normal" and rules[0][0] == len(comments)
    if kind == "normal" and result != "*":
        if board.is_checkmate():
            end, holds = "mate", result == ("0-1" if board.turn else "1-0")
        else:
            drawn = {"stalemate": board.is_stalemate(), "material": board.is_insufficient_material(),
                     "fifty moves": board.halfmove_clock >= 100, "threefold": board.is_repetition(3)}
            end = next((name for name, there in drawn.items() if there), "unexplained")
            holds = end != "unexplained" and result == "1/2-1/2"
        explained = explained and holds
    white = game.headers["White"]
    return {"end": end, "explained": explained, "errors": len(game.errors), "lowest": lowest,
            "round": f"{white} {game.headers['FEN']}", "last_plies": comments[-12:] if not explained else None, "rules": rules[:3],
            "bare": {white: sum(e[0] is None for e in comments[0::2]), game.headers["Black"]: sum(e[0] is None for e in comments[1::2])},
            "opening": " ".join(game.headers["FEN"].split()[:4])}


if __name__ == "__main__":
    win, none, level = [(500, 9, 0.1, False), (-500, 9, 0.1, False)] * 5, (None, 0, 0.0, False), (-9, 9, 0.1, False)
    assert fired(win) == [(10, "1-0")] and fired(win[:9]) == [] and fired([none] + win) == [(11, "0-1")]
    assert fired(win[:4] + [none] + win[5:]) == [] and fired([level] * 80) == [(80, "1/2-1/2")]
    assert fired([level] * 65 + [(0, 9, 0.1, True)] + [level] * 14) == []
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pgn", required=True)
    ap.add_argument("--book", required=True)
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    with open(a.book, encoding="utf-8") as f:
        book = {" ".join(line.split()[:4]) for line in f}
    with open(a.pgn, encoding="utf-8") as f:
        blocks = [b for b in re.split(r"(?m)^(?=\[Event )", f.read()) if b.strip()]
    with Pool(a.workers) as pool:
        games = pool.map(replay, blocks, 20)
    odd = [g for g in games if not g["explained"]]
    text = json.dumps({
        "games_in_pgn": len(games), "ends": dict(collections.Counter(g["end"] for g in games)),
        "games_with_illegal_or_unreadable_moves": sum(1 for g in games if g["errors"]),
        "openings_not_in_the_book": sum(1 for g in games if g["opening"] not in book),
        "games_whose_end_is_not_explained": [{k: g[k] for k in ("round", "end", "rules", "last_plies")} for g in odd],
        "moves_without_a_score": {s: sum(g["bare"][s] for g in games) for s in ("NEW", "OLD")},
        "rebuilt_clock_lowest_seconds": round(min(g["lowest"] for g in games), 3),
        "games_with_a_rebuilt_clock_below_zero": sum(1 for g in games if g["lowest"] < 0),
    }, indent=2)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
