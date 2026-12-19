"""Attribute a missed short mate to search rules, from a diagnostic trace of the mating root move's subtree.

    python -I attribute.py TRACE FEN MATE_MOVES [ITERATION ...]

A node is "on the mating track" when the side to move can still be mated within the plies left of the root's mate
(checked exactly with python-chess). At white's on-track nodes the report counts how the node ended (razoring,
reverse futility, null move, table cut, quiescence at the horizon, or a full expansion) and which mating moves were
skipped there by futility, late move pruning or the losing-capture rule. Nothing here runs the engine.
"""
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache

import chess

LINE = re.compile(r"^T it=(\d+) pass=(\d+) ply=(\d+) path=(\S*) (.*)$")


def board_after(fen, path):
    b = chess.Board(fen)
    for m in path:
        b.push_uci(m)
    return b


def mates_in(b, n):
    for mv in b.legal_moves:
        b.push(mv)
        ok = b.is_checkmate() or (n > 1 and not b.is_game_over() and all_lose(b, n - 1))
        b.pop()
        if ok:
            return True
    return False


def all_lose(b, n):
    if b.is_checkmate():
        return True
    if b.is_game_over():
        return False
    for mv in list(b.legal_moves):
        b.push(mv)
        ok = mates_in(b, n)
        b.pop()
        if not ok:
            return False
    return True


def make_on_track(fen, mate_moves):
    total = 2 * mate_moves - 1

    @lru_cache(maxsize=None)
    def on_track(path):
        if "null" in path:
            return False
        b = board_after(fen, path)
        left = total - len(path)
        if left < 0:
            return False
        if len(path) % 2 == 0:
            return left >= 1 and mates_in(b, (left + 1) // 2)
        return b.is_checkmate() or (left >= 2 and all_lose(b, left // 2))

    return on_track


def main():
    trace, fen, mate_moves = sys.argv[1], sys.argv[2], int(sys.argv[3])
    iters = {int(x) for x in sys.argv[4:]}
    on_track = make_on_track(fen, mate_moves)
    exits = defaultdict(Counter)
    skipped = defaultdict(Counter)
    examples = defaultdict(list)
    gaps = defaultdict(list)  # alpha minus static eval at white's on-track nodes with depth 1 or 2 and a finite, non-mate alpha
    for line in open(trace, encoding="utf-8"):
        m = LINE.match(line.rstrip("\n"))
        if not m:
            continue
        it, ps, ply, path, rest = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4), m.group(5)
        if iters and it not in iters:
            continue
        p = tuple(path.split("-")) if path else ()
        if len(p) % 2 == 1 or not on_track(p):
            continue  # only white's on-track nodes
        key = f"it={it}"
        if rest.lstrip().startswith("move="):
            mv = re.search(r"move=(\S+)", rest).group(1)
            skip = re.search(r"skip=(\S+)", rest)
            if skip and on_track(p + (mv,)):
                skipped[key][skip.group(1)] += 1
                if len(examples[key + skip.group(1)]) < 3:
                    examples[key + skip.group(1)].append("-".join(p + (mv,)))
            continue
        ex = re.search(r"exit=(\S+)", rest)
        se, a, d = re.search(r" se=(-?\d+)", rest), re.search(r"\ba=(-?\d+)", rest), re.search(r"\bd=(\d+)", rest)
        if ex and se and a and d and 1 <= int(d.group(1)) <= 2 and abs(int(a.group(1))) < 90000:
            gaps[key].append(int(a.group(1)) - int(se.group(1)))
        if ex:
            kind = ex.group(1)
            if kind == "END":
                score = int(re.search(r"score=(-?\d+)", rest).group(1))
                kind = "END-mate" if score > 90000 else "END-no-mate"
            exits[key][kind] += 1
            if len(examples[key + kind]) < 3:
                examples[key + kind].append(f"{'-'.join(p)} [{rest[:90]}]")
    for key in sorted(set(exits) | set(skipped), key=lambda k: int(k[3:])):
        print(key, "white on-track node exits:", dict(exits[key]), "| mating moves skipped:", dict(skipped[key]))
        g = sorted(gaps[key])
        if g:
            print(f"    alpha minus static eval at depth 1-2: n={len(g)} median={g[len(g) // 2]} min={g[0]} max={g[-1]}"
                  f" at least 300: {sum(x >= 300 for x in g)}")
        for k in sorted(examples):
            if k.startswith(key) and k[len(key):] in ("RAZOR", "RFP", "NULLCUT", "TT", "FUTILITY", "LMP", "SEE", "HORIZON"):
                print("   ", k[len(key):], "e.g.", examples[k][0])


if __name__ == "__main__":
    main()
