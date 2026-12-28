#!/usr/bin/env python3
"""What two archived native matches say about the time a move is charged beyond its limit (#601).

    python3 -I screen_charges.py > screen_charges.txt

Standard library only. It reads the PGN files of the two screens of #495 (5+0.05, native Windows, 6 games at a time,
Cute Chess 1.5.1) from the data folder of that record, and the clock rule of develop from frontier.py. It times nothing.

Cute Chess 1.5.1 writes "score/depth time" after a move. The time is what it took off the clock: whole milliseconds
below 100 ms, two decimals of a second from 100 ms on. A move answered without any info line has no comment. Cute Chess
starts a clock at base plus increment (TimeControl::initialize), so 5+0.05 starts at 5,050 ms.

"0.10s" is therefore one-sided: it stands for 100 to 105 ms, because 99 ms prints as "0.099s". A clock rebuilt from
the printed times is left high by 0 to 5 ms for every earlier move of that side printed so. Other two-decimal values
round both ways, so the clock rebuilt for one side can be off by tens of ms in either direction. The times of single
moves below 100 ms are exact.
"""
import collections
import gzip
import hashlib
import importlib.util
import os
import re
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
SCREENS = [("Classical", "run-classical"), ("Empyrean I", "run-empyrean")]
PGN = os.path.join(HERE, "..", "2026-12-25-mate-verification-data", "desktop", "%s", "match.pgn.gz")
BASE, INC = 5000, 50
UNTIMED_MS = 1.0          # charge assumed for a move without a comment
SHORT = 160               # clocks below this are "short"


def load_rules():
    spec = importlib.util.spec_from_file_location("frontier", os.path.join(HERE, "frontier.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_games(path):
    """One list per game of (side, moves already played, charged ms or None, commented)."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        text = handle.read().replace("\r", "")
    games = []
    for block in text.split("[Event ")[1:]:
        head, body = block.split("\n\n", 1)
        fen = re.search(r'\[FEN "([^"]*)"\]', head).group(1).split()
        black_first, first = fen[1] == "b", int(fen[5])
        moves = []
        for token in re.findall(r"\{[^}]*\}|[^\s{}]+", body.replace("\n", " ")):
            if token.startswith("{"):
                found = re.match(r"\{\s*(?:\S+/\d+\s+)?([\d.]+)s\b", token)
                if found:
                    moves[-1][2] = float(found.group(1)) * 1000.0
                continue
            if re.match(r"^\d+\.+$", token) or token in ("1-0", "0-1", "1/2-1/2", "*"):
                continue
            half = len(moves) + black_first
            moves.append([half % 2, first - 1 + half // 2, None])
        games.append(moves)
    return games


def clocks(moves, start):
    """(side, moves played, clock before the move, charged ms or None) for every move."""
    clock = [float(start), float(start)]
    out = []
    for side, played, time in moves:
        out.append((side, played, clock[side], time))
        clock[side] += INC - (UNTIMED_MS if time is None else time)
    return out


def cluster(values):
    """Median of the densest 3 ms window."""
    count = collections.Counter(int(v) for v in values)
    low = max(range(min(count) - 2, max(count) + 1), key=lambda a: count[a] + count[a + 1] + count[a + 2])
    window = sorted(v for v in values if low <= int(v) < low + 3)
    return window[len(window) // 2]


def report(name, path, rules):
    with open(path, "rb") as handle:
        digest = hashlib.sha256(handle.read()).hexdigest()
    games = read_games(path)
    plies = sum(len(g) for g in games)
    untimed = sum(1 for g in games for m in g if m[2] is None)
    print("\n== %s screen" % name)
    print("pgn sha256", digest)
    print("games %d, moves %d, moves without a timed comment %d" % (len(games), plies, untimed))
    for start in (BASE, BASE + INC):
        over = sum(1 for g in games for _, _, clock, t in clocks(g, start) if t is not None and t > clock)
        print("clock starting at %d ms: moves charged more than the clock rebuilt for them: %d" % (start, over))

    fixed, short, tails, times, one_sided, limits = [], [], [], [], [], []
    for game in games:
        rows = clocks(game, BASE + INC)
        for side in (0, 1):
            own = [(played, clock, t) for s, played, clock, t in rows if s == side]
            last_long = max((i for i, (_, _, t) in enumerate(own) if t is not None and t >= 100), default=-1)
            tail, charged = [], []
            for i, (played, clock, t) in enumerate(own):
                if t is None:
                    continue
                limits.append(rules.develop(int(clock), INC, played)[1])
                if all(rules.develop(int(clock) + d, INC, played)[1] == 100 for d in range(-60, 61)):
                    fixed.append(t)
                if clock < SHORT:
                    short.append(t)
                    if i > last_long:
                        tail.append(t - (int(clock) - rules.OVERHEAD) // 2)
                        charged.append(t)
            if len(tail) >= 20:
                tails.append(tail)
                times.append(charged)
                one_sided.append(sum(t == 100 for _, _, t in own))

    cut = [t for t in fixed if t >= 100]
    print("smallest hard limit at a rebuilt clock: %d ms (an artefact of rounding if the line on late moves says so)"
          % min(limits))
    print("hard limit 100 ms at every clock within 60 ms of the rebuilt one: %d moves" % len(fixed))
    print("  charged 100 ms or more: %d; of these printed above 0.10s (106 ms or more): %d"
          % (len(cut), sum(1 for t in cut if t > 100)))
    print("rebuilt clock below %d ms: %d moves, charged 100 ms or more: %d, largest: %.0f"
          % (SHORT, len(short), sum(1 for t in short if t >= 100), max(short)))
    centres = [cluster(tail) for tail in tails]
    spread = [value - centre for tail, centre in zip(tails, centres) for value in tail]
    ordered = sorted(centres)
    print("sides with 20 or more such moves after their last move of 100 ms: %d, moves %d" % (len(tails), len(spread)))
    print("  charge minus (clock - 30) / 2, centre of each side's cluster: mean %.2f ms, standard error %.2f, "
          "median %.1f, quartiles %.1f and %.1f, sd %.2f"
          % (statistics.mean(centres), statistics.stdev(centres) / len(centres) ** 0.5, statistics.median(centres),
             ordered[len(ordered) // 4], ordered[3 * len(ordered) // 4], statistics.stdev(centres)))
    print("  moves against their own side's centre: within 1 ms %.1f%%, more than 2 ms below %.1f%%, "
          "more than 2 ms above %d, largest %.1f ms above"
          % (100.0 * sum(abs(v) <= 1 for v in spread) / len(spread),
             100.0 * sum(v < -2 for v in spread) / len(spread), sum(v > 2 for v in spread), max(spread)))
    usual = sorted(statistics.median(t for t, v in zip(charged, tail) if abs(v - centre) <= 1)
                   for charged, tail, centre in zip(times, tails, centres))
    print("  late moves of a side, the charge of those within 1 ms of the centre, median per side: %.0f to %.0f ms"
          " (limit + c, from single times, no rebuilt clock)" % (usual[0], usual[-1]))
    print("  moves printed 0.10s by those sides, mean per side: %.2f, so the figure above is low by 0 to %.1f ms"
          % (statistics.mean(one_sided), 2.5 * statistics.mean(one_sided)))


def main():
    rules = load_rules()
    print("Time charged by Cute Chess 1.5.1 in the two screens of #495. Native Windows, 5+0.05, 6 games at a time.")
    for name, folder in SCREENS:
        report(name, PGN % folder, rules)


if __name__ == "__main__":
    main()
