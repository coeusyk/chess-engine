"""Depth and time per move for each side, from a Cute Chess PGN. Usage: move_stats.py MATCH.pgn   (standard library only)

Replaces the per-move part of analyze.py, which gives the n-th comment of a game to the n-th move. Cute Chess writes no comment for some moves,
for example when only one legal move exists, so after such a move analyze.py gave the figures to the wrong side. Results do not depend on this.
"""
import re
import statistics
import sys

EVAL = re.compile(r"^([+-]?(?:M?\d+(?:\.\d+)?))/(\d+) ([\d.]+)s")
depth, secs, missing = {}, {}, {}
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
for block in [b for b in re.split(r"(?m)^(?=\[Event\s)", text) if b.strip()]:
    tags = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', block))
    moves = []
    for m in re.finditer(r"\{([^}]*)\}|([^\s{}]+)", block.split("\n\n", 1)[1]):
        if m[1] is not None:
            moves[-1][1] = m[1]
        elif not re.fullmatch(r"\d+\.+|1-0|0-1|1/2-1/2|\*", m[2]):
            moves.append([m[2], ""])
    assert len(moves) == int(tags["PlyCount"])
    white_first = tags["FEN"].split()[1] == "w"
    for i, (_, comment) in enumerate(moves):
        side = tags["White"] if (i % 2 == 0) == white_first else tags["Black"]
        e = EVAL.match(comment)
        if e:
            depth.setdefault(side, []).append(int(e[2]))
            secs.setdefault(side, []).append(float(e[3]))
        else:
            missing[side] = missing.get(side, 0) + 1
for side in sorted(depth):
    d = sorted(depth[side])
    print(f"{side}  moves {len(d)}  depth mean {statistics.mean(d):.2f} median {statistics.median(d)} p10 {d[len(d) // 10]} p90 {d[9 * len(d) // 10]}  seconds {statistics.mean(secs[side]):.4f}  without a comment {missing.get(side, 0)}")
