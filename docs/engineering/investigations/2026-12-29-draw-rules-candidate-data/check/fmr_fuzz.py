"""Mate claims of short searches at high halfmove clocks against an exhaustive reference.

The reference is python-chess plus the full-width AND/OR search below: no pruning, the fifty-move rule at clock 100
with a mate on the hundredth half move standing, stalemate and dead material as draws.
Arguments: scratch folder, develop jar, candidate jar, number of positions, seed.
"""
import collections
import json
import random
import sys

import chess

from uci import Engine

sys.setrecursionlimit(10000)
memo = {}


def drawn_now(b):
    return b.halfmove_clock >= 100 or b.is_stalemate() or b.is_insufficient_material()


def wins(b, plies):
    """The side to move can force mate within `plies` half moves."""
    key = (b._transposition_key(), b.halfmove_clock, plies, 1)
    if key in memo:
        return memo[key]
    result = False
    moves = sorted(b.legal_moves, key=lambda m: not b.gives_check(m))
    for m in moves:
        if plies == 1 and not b.gives_check(m):
            break
        b.push(m)
        if b.is_checkmate():
            result = True
        elif plies >= 3 and not drawn_now(b):
            result = loses(b, plies - 1)
        b.pop()
        if result:
            break
    memo[key] = result
    return result


def loses(b, plies):
    """The side to move is mated within `plies` half moves whatever it plays. The position is not yet terminal."""
    key = (b._transposition_key(), b.halfmove_clock, plies, 0)
    if key in memo:
        return memo[key]
    result = any(b.legal_moves)
    for m in list(b.legal_moves):
        b.push(m)
        if b.is_checkmate() or drawn_now(b) or not wins(b, plies - 1):
            result = False
        b.pop()
        if not result:
            break
    memo[key] = result
    return result


def claim_is_true(fen, mate):
    b = chess.Board(fen)
    if mate > 0:
        return wins(b, 2 * mate - 1)
    return loses(b, 2 * -mate)


def move_keeps_claim(fen, mate, uci):
    b = chess.Board(fen)
    if mate <= 0:
        return True
    b.push_uci(uci)
    if b.is_checkmate():
        return True
    return mate >= 2 and not drawn_now(b) and loses(b, 2 * mate - 2)


SETS = [("Q", "r"), ("Q", ""), ("R", ""), ("QP", "q"), ("Q", "rb"), ("Q", "n"), ("RR", "q"), ("RB", "r"), ("QR", "q"),
        ("BB", "r"), ("BN", "r"), ("Q", "rr"), ("RP", "r"), ("QB", "qn"), ("QPP", "qpp"), ("RNP", "rp"), ("Q", "bn"),
        ("R", "b"), ("RN", "q"), ("QN", "rbp")]


def position(rng):
    while True:
        white, black = rng.choice(SETS)
        if rng.random() < 0.5:
            white, black = black.upper(), white.lower()
        b = chess.Board(None)
        edge = [s for s in range(64) if chess.square_file(s) in (0, 7) or chess.square_rank(s) in (0, 7)]
        squares = list(range(64))
        rng.shuffle(squares)
        wk = rng.choice(edge) if rng.random() < 0.4 else squares.pop()
        bk = rng.choice(edge) if rng.random() < 0.6 else squares.pop()
        if wk == bk or chess.square_distance(wk, bk) <= 1:
            continue
        b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
        b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
        squares = [s for s in squares if s not in (wk, bk)]
        bad = False
        for symbol in white + black:
            s = squares.pop()
            if symbol in "Pp" and chess.square_rank(s) in (0, 7):
                bad = True
            b.set_piece_at(s, chess.Piece.from_symbol(symbol))
        b.turn = rng.choice((chess.WHITE, chess.BLACK))
        b.halfmove_clock = rng.choice((95, 96, 97, 97, 98, 98, 98, 99, 99))
        b.fullmove_number = 80
        if bad or not b.is_valid() or not any(b.legal_moves) or b.is_insufficient_material():
            continue
        if not b.is_check() and not any(b.gives_check(m) for m in b.legal_moves):
            continue
        return b.fen()


def main():
    out, dev, cand, count, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    rng = random.Random(seed)
    engines = {(b, e): Engine(j, e) for b, j in (("dev", dev), ("cand", cand)) for e in ("classical", "nnue")}
    depths = (1, 2, 3, 4, 6, 8)
    claims = collections.Counter()
    false = collections.Counter()
    bad_move = collections.Counter()
    true_by_position = collections.defaultdict(set)
    examples = []
    differ = collections.Counter()
    searches = 0
    for i in range(count):
        fen = position(rng)
        memo.clear()
        for depth in depths:
            answers = {}
            for (build, ev), engine in engines.items():
                best, score, _, _ = engine.search("position fen " + fen, "go depth %d" % depth)
                searches += 1
                answers[(build, ev)] = (best, score)
                if not score or score[0] != "mate" or score[2]:
                    continue
                mate = score[1]
                claims[(build, ev)] += 1
                ok = claim_is_true(fen, mate)
                if not ok:
                    false[(build, ev)] += 1
                    examples.append({"build": build, "eval": ev, "fen": fen, "depth": depth, "move": best, "mate": mate,
                                     "kind": "false claim"})
                else:
                    true_by_position[(build, ev, mate > 0, fen)].add(abs(mate))
                    if not move_keeps_claim(fen, mate, best):
                        bad_move[(build, ev)] += 1
                        examples.append({"build": build, "eval": ev, "fen": fen, "depth": depth, "move": best,
                                         "mate": mate, "kind": "true claim, move does not keep it"})
            for ev in ("classical", "nnue"):
                differ[ev] += answers[("dev", ev)] != answers[("cand", ev)]
        if (i + 1) % 250 == 0:
            print("positions", i + 1, "claims", dict(claims), "false", dict(false), flush=True)
    for engine in engines.values():
        engine.close()
    print("positions", count, "searches", searches)
    for key in sorted(claims):
        print(key, "mate claims", claims[key], "false", false[key], "true claims with a move that loses it",
              bad_move[key])
    for ev in ("classical", "nnue"):
        print(ev, "searches whose move or score differs between the builds", differ[ev])
        for side in (True, False):
            d = {k[3] for k in true_by_position if k[:3] == ("dev", ev, side)}
            c = {k[3] for k in true_by_position if k[:3] == ("cand", ev, side)}
            print(ev, "positions with a true %s claim at some depth: develop %d candidate %d, only develop %d, only candidate %d"
                  % ("mate" if side else "mated", len(d), len(c), len(d - c), len(c - d)))
            for fen in sorted(d - c)[:5]:
                examples.append({"build": "cand", "eval": ev, "fen": fen, "kind": "true claim of develop not made",
                                 "side": side})
    with open(out + "/fmr-examples-%d.jsonl" % seed, "w") as f:
        for e in examples:
            f.write(json.dumps(e) + "\n")


if __name__ == "__main__":
    main()
