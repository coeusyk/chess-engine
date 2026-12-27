"""The per position figures of round 2: division of the positions, depth against mate length, and where the line moves
were tried (discovery half). Needs no chess library.  python3 details.py lab/late.tsv ROUND2_ARTIFACT_DIR"""
import collections
import glob
import gzip
import json
import statistics
import sys

ALL = "lmr+prune+null+rfp+razor+tt"


def board(fen):
    squares, rank = {}, 8
    for row in fen.split()[0].split("/"):
        file = 0
        for c in row:
            if c.isdigit():
                file += int(c)
            else:
                squares[file, rank] = c
                file += 1
        rank -= 1
    return squares


def square(s):
    return ord(s[0]) - 97, int(s[1])


def play(b, move):
    """Makes a legal UCI move and returns whether it captured."""
    a, z = square(move[:2]), square(move[2:4])
    piece = b.pop(a)
    if piece in "Pp" and a[0] != z[0] and z not in b:
        b.pop((z[0], a[1]), None)
    captured = z in b
    if len(move) > 4:
        piece = move[4].upper() if piece.isupper() else move[4]
    b[z] = piece
    if piece in "Kk" and abs(z[0] - a[0]) == 2:
        old, new = (7, 5) if z[0] == 6 else (0, 3)
        b[new, a[1]] = b.pop((old, a[1]))
    return captured


def in_check(b, white):
    king = next(s for s, p in b.items() if p == ("K" if white else "k"))
    for (f, r), p in b.items():
        if p.isupper() == white:
            continue
        df, dr, t = king[0] - f, king[1] - r, p.lower()
        if t == "p" and abs(df) == 1 and dr == (1 if p.isupper() else -1):
            return True
        if t == "n" and sorted((abs(df), abs(dr))) == [1, 2]:
            return True
        straight, diagonal = df == 0 or dr == 0, abs(df) == abs(dr)
        if t == "r" and straight or t == "b" and diagonal or t == "q" and (straight or diagonal):
            sf, sr = (df > 0) - (df < 0), (dr > 0) - (dr < 0)
            x, y = f + sf, r + sr
            while (x, y) != king and (x, y) not in b:
                x, y = x + sf, y + sr
            if (x, y) == king:
                return True
    return False


def line_moves(fen, line):
    """(kind, mover is the solver) of every move of the line."""
    b, white, out = board(fen), fen.split()[1] == "w", []
    for k, move in enumerate(line):
        mover = white if k % 2 == 0 else not white
        captured = play(b, move)
        kind = "check" if in_check(b, not mover) else "capture" if captured else "promotion" if len(move) > 4 else "quiet"
        out.append((kind, k % 2 == 0))
    return out


def main():
    late = {(f[0], f[5]): f for f in (line.rstrip("\n").split("\t") for line in open(sys.argv[1], encoding="utf-8"))}
    rows = [json.loads(t) for p in glob.glob(sys.argv[2] + "/lab-out-s*/causes-*.jsonl") for t in open(p)]
    for ev in ("classical", "nnue"):
        group = [p for p in rows if p["eval"] == ev and p["class"] == "A" and p["v"].get("base")]
        division, excess, same = collections.Counter(), [], 0
        for p in group:
            base = p["v"]["base"]
            gain = {n: base[0] / v[0] if v else 0 for n, v in p["v"].items() if n != "base"}
            last = p["causes"][-1][1] if p.get("causes") else "none"
            division["combined switch cheaper" if gain[ALL] >= 1.25 else
                     "combined switch dearer" if gain[ALL] <= 0.8 else "combined switch level"] += 1
            division["last block " + last] += 1
            f = late[p["id"], ev]
            moves = line_moves(f[1], f[4].split())
            required = len(moves) - sum(kind == "check" for kind, _ in moves[:-1])
            excess.append(base[1] - required)
            same += bool(p["v"][ALL]) and p["v"][ALL][1] == base[1]
        print(ev, len(group), dict(division))
        print(ev, "discovery depth less (plies less checks): quartiles", statistics.quantiles(excess, n=4),
              "4 or more", sum(x >= 4 for x in excess), "same depth with all switches", same)
        index = collections.defaultdict(list)
        for path in glob.glob(f"{sys.argv[2]}/lab-out-s*/trace-{ev}-late-*.jsonl.gz"):
            for text in gzip.open(path, "rt"):
                r = json.loads(text)
                f = late[r["id"], ev]
                if r["variant"] != "base" or f[6] != "A" or f[8] != "0":
                    continue
                last = {k: row[7] for _, trace in r.get("trace", []) for k, row in enumerate(trace) if row[5] >= 0}
                for k, (kind, solver) in enumerate(line_moves(r["fen"], r["line"].split())):
                    if k and k in last:
                        index["solver" if solver else "defender", kind].append(last[k])
        for key, v in sorted(index.items()):
            print(ev, "discovery half, move index", key, "n", len(v), "median", statistics.median(v),
                  "8 or later", sum(x >= 8 for x in v))


main()
