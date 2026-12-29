#!/usr/bin/env python3
"""Merge the raw tables of measure.py and judge.py into the tables kept in this folder, and print the counts.

  summarize.py RAW OUT

RAW holds bench-d*-*.tsv, scan-*.tsv, moves-d8-*.tsv and judged-*.tsv. The builds are called develop and branch. The
moves tables of the second position set end in -q1000.
"""
import math
import pathlib
import sys

EVALS = ("classical", "nnue")
BUILDS = ("develop", "branch")
SETS = {"real200": "", "queens1000": "-q1000"}


def rows(path):
    return [line.split("\t") for line in path.read_text().splitlines()]


def pct(before, after):
    return "%+.2f%%" % (100.0 * (after - before) / before)


def typical(a, b, k):
    """Geometric mean of the per position ratios of column k, as a change. A few mate searches dominate the sums."""
    logs = [math.log(int(y[k]) / int(x[k])) for x, y in zip(a, b) if int(x[k]) > 0 and int(y[k]) > 0]
    return "%+.2f%%" % (100.0 * (math.exp(sum(logs) / len(logs)) - 1))


def main():
    raw, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    here = pathlib.Path(__file__).resolve().parent
    bench_fens = (here / "bench31.fen").read_text().splitlines()
    summary = []

    per_position = ["depth\tevaluator\tindex\tqueens\t" + "\t".join(
        "%s_%s" % (b, c) for b in BUILDS for c in ("nodes", "qnodes", "q_makes", "moves_made", "move", "score"))]
    for depth in (11, 13):
        for ev in EVALS:
            a = rows(raw / ("bench-d%d-%s-develop.tsv" % (depth, ev)))[1:]
            b = rows(raw / ("bench-d%d-%s-branch.tsv" % (depth, ev)))[1:]
            queens = ["both" if "q" in f.split()[0] and "Q" in f.split()[0]
                      else "one" if "q" in f.split()[0].lower() else "none" for f in bench_fens]
            for i, (x, y) in enumerate(zip(a[:-1], b[:-1])):
                per_position.append("\t".join([str(depth), ev, x[0], queens[i]] + x[1:] + y[1:]))
            x, y = a[-1], b[-1]
            summary.append("bench depth %d %s total: " % (depth, ev) + ", ".join(
                "%s %s to %s (%s)" % (name, x[k], y[k], pct(int(x[k]), int(y[k])))
                for k, name in ((1, "nodes"), (2, "qnodes"), (3, "q makes"), (4, "moves made"))))
            for kind in ("both", "none"):
                idx = [i for i in range(len(queens)) if queens[i] == kind]
                n0, n1 = (sum(int(t[i][1]) for i in idx) for t in (a, b))
                q0, q1 = (sum(int(t[i][2]) for i in idx) for t in (a, b))
                summary.append("  %d positions with %s queens: nodes %s, qnodes %s"
                               % (len(idx), "both" if kind == "both" else "no", pct(n0, n1), pct(q0, q1)))
            up = sum(int(y[1]) > int(x[1]) for x, y in zip(a[:-1], b[:-1]))
            down = sum(int(y[1]) < int(x[1]) for x, y in zip(a[:-1], b[:-1]))
            moved = sum(x[5] != y[5] for x, y in zip(a[:-1], b[:-1]))
            summary.append("  positions with more nodes %d, with fewer %d, equal %d, other best move %d"
                           % (up, down, len(a) - 1 - up - down, moved))
            summary.append("  geometric mean of the per position ratios: nodes %s, qnodes %s"
                           % (typical(a[:-1], b[:-1], 1), typical(a[:-1], b[:-1], 2)))
    (out / "bench-per-position.tsv").write_text("\n".join(per_position) + "\n")

    failing = ["evaluator\tfen\treference\tdevelop\tbranch"]
    for ev in EVALS:
        a, b = (rows(raw / ("scan-%s-%s.tsv" % (ev, v)))[1:] for v in BUILDS)
        assert [r[:2] for r in a] == [r[:2] for r in b]
        for x, y in zip(a, b):
            if x[3] == "1" or y[3] == "1":
                failing.append("\t".join([ev, x[0], x[1], x[2], y[2]]))
        gaps = [[int(r[1]) - int(r[2]) for r in t if r[3] == "1"] for t in (a, b)]
        summary.append("scan %s: %d children, false fail lows %d to %d, mean shortfall %d to %d cp, "
                       "children with another returned value %d" % (
                           ev, len(a), len(gaps[0]), len(gaps[1]), round(sum(gaps[0]) / max(1, len(gaps[0]))),
                           round(sum(gaps[1]) / max(1, len(gaps[1]))), sum(x[2] != y[2] for x, y in zip(a, b))))
    (out / "scan-failing.tsv").write_text("\n".join(failing) + "\n")

    judged = ["set\tevaluator\tfen\tdevelop\tdevelop_cp\tbranch\tbranch_cp\tbetter"]
    for name, suffix in SETS.items():
        offs = ("", "-off") if name == "real200" else ("",)
        head, table = ["fen"], {}
        for ev in EVALS:
            for build in BUILDS:
                for off in offs:
                    t = rows(raw / ("moves-d8-%s-%s%s%s.tsv" % (ev, build, suffix, off)))[1:]
                    head.append("%s_%s%s" % (ev, build, off.replace("-", "_")))
                    for r in t:
                        table.setdefault(r[0], []).append(r[1])
        (out / ("moves-%s.tsv" % name)).write_text(
            "\t".join(head) + "\n" + "".join(fen + "\t" + "\t".join(m) + "\n" for fen, m in table.items()))
        for ev in EVALS:
            data = {(b, off): rows(raw / ("moves-d8-%s-%s%s%s.tsv" % (ev, b, suffix, off)))[1:]
                    for b in BUILDS for off in offs}
            if "-off" in offs:
                assert data["develop", "-off"] == data["branch", "-off"], "delta off must not depend on the table"
                for build in BUILDS:
                    on, off = data[build, ""], data[build, "-off"]
                    summary.append("%s depth 8 %s: %s differs from delta off in %d moves and %d scores" % (
                        name, ev, build, sum(x[1] != y[1] for x, y in zip(on, off)),
                        sum(x[2] != y[2] for x, y in zip(on, off))))
            a, b = data["develop", ""], data["branch", ""]
            nodes = [sum(int(r[3]) for r in t) for t in (a, b)]
            qnodes = [sum(int(r[4]) for r in t) for t in (a, b)]
            summary.append("%s depth 8 %s: develop to branch, %d moves and %d scores change, nodes %s, qnodes %s" % (
                name, ev, sum(x[1] != y[1] for x, y in zip(a, b)), sum(x[2] != y[2] for x, y in zip(a, b)),
                pct(*nodes), pct(*qnodes)))
            diffs = [int(y[3]) + int(y[4]) - int(x[3]) - int(x[4]) for x, y in zip(a, b)]
            summary.append("  geometric mean of the per position ratios: nodes %s, qnodes %s; largest one position "
                           "difference %+d nodes and qnodes of %+d in all"
                           % (typical(a, b, 3), typical(a, b, 4), max(diffs, key=abs), sum(diffs)))
            j = rows(raw / ("judged-%s%s.tsv" % (ev, suffix)))[1:]
            judged.extend("\t".join([name, ev, r[0], r[1], r[2], r[3], r[4],
                                     {"first": "develop", "second": "branch"}.get(r[5], r[5])]) for r in j)
            summary.append("  Stockfish on the changed moves: branch better %d, develop better %d, within 30 cp %d" % (
                sum(r[5] == "second" for r in j), sum(r[5] == "first" for r in j), sum(r[5] == "within" for r in j)))
    (out / "judged.tsv").write_text("\n".join(judged) + "\n")
    (out / "summary.txt").write_text("\n".join(summary) + "\n")
    print("\n".join(summary))


if __name__ == "__main__":
    main()
