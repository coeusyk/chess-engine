"""Addendum A4: an engine of another family judges the positions where two arms chose different moves.

python -I independent.py jobs              writes corpus/independent.tsv and corpus/deep.tsv
python -I independent.py judge DIR JOBS    Bagatur 5.5c from DIR (bin/BagaturEngine.jar), rows to judge/bagatur.jsonl
python -I independent.py report            the same positions by every judge
"""
import json
import queue
import subprocess
import sys
import threading
from pathlib import Path

import chess
import numpy as np

HERE = Path(__file__).resolve().parent.parent
NODES = 1_500_000
fen = dict(l.split("\t") for l in (HERE / "corpus/quality.tsv").read_text().split("\n") if l)
PAIRS = (("search", "sf19-emp1", "vex-dev-emp1"), ("evaluator", "vex-dev-sfnet", "vex-dev-emp1"))


def moves(arm, budget=300_000):
    rows = (json.loads(l) for l in (HERE / f"runs/quality/{arm}.jsonl").open())
    return {r["id"]: r["move"] for r in rows if r["budget"] == budget}


def sample():
    played = {a: moves(a) for p in PAIRS for a in p[1:]}
    rng = np.random.default_rng(20261229)
    for name, a, b in PAIRS:
        differ = [i for i in fen if played[a][i] != played[b][i]]
        for i in rng.permutation(differ)[:600]:
            yield name, str(i), played[a][i], played[b][i], len(differ)


def jobs():
    rows = {(i, m) for _, i, a, b, _ in sample() for m in (a, b)}
    (HERE / "corpus/independent.tsv").write_text("".join(f"{i}\t{fen[i]}\t{m}\n" for i, m in sorted(rows)))
    deep = [(i, m) for name, i, a, b, _ in sample() if name == "search" for m in (a, b)][:1000]
    (HERE / "corpus/deep.tsv").write_text("".join(f"{i}\t{fen[i]}\t{m}\n" for i, m in deep))
    print(len(rows), "pairs for Bagatur,", len(deep), "for the deep check")


def judge(folder, n):
    out = HERE / "judge/bagatur.jsonl"
    done = {(r["id"], r["move"]) for r in map(json.loads, out.open())} if out.exists() else set()
    todo, lock, fh = queue.Queue(), threading.Lock(), out.open("a")
    for l in (HERE / "corpus/independent.tsv").read_text().split("\n"):
        if l and (l.split("\t")[0], l.split("\t")[2]) not in done:
            todo.put(l.split("\t"))

    def work():
        p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx640M", "-Djava.library.path=./bin", "-cp",
                              "./bin/BagaturEngine.jar", "bagaturchess.uci.run.BagaturMain_1Core"], cwd=folder, text=True, bufsize=1,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        say = lambda s: p.stdin.write(s + "\n")
        for s in ("uci", "setoption name Logging Policy value none", "setoption name OwnBook value false", "setoption name SyzygyPath value <empty>"):
            say(s)
        while True:
            try:
                i, f, m = todo.get_nowait()
            except queue.Empty:
                break
            b = chess.Board(f)
            b.push_uci(m)
            row = {"id": i, "move": m, "nodes": NODES}
            if b.is_game_over():
                row.update(e=1.0 if b.is_checkmate() else 0.5, cp=None)
            else:
                say("ucinewgame")
                say(f"position fen {b.fen()}")
                say(f"go nodes {NODES}")
                last = None
                while True:
                    line = p.stdout.readline()
                    if not line:
                        raise RuntimeError("engine died")
                    if line.startswith("info") and " score " in line:
                        last = line.split()
                    if line.startswith("bestmove"):
                        break
                k = last.index("score")
                kind, v = last[k + 1], int(last[k + 2])
                cp = v if kind == "cp" else (30_000 if v > 0 else -30_000)
                row.update(e=round(1 / (1 + 10 ** (max(-4000, min(4000, cp)) / 400)), 4), cp=[kind, -v], seen=int(last[last.index("nodes") + 1]))
            with lock:
                fh.write(json.dumps(row) + "\n")
                fh.flush()
        say("quit")

    ts = [threading.Thread(target=work) for _ in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    print("judged", todo.qsize(), "left")


def report():
    rng = np.random.default_rng(20261229)
    print("Mean expected score of the first arm's move minus the second's, thousandths, on positions where they differ\n")
    print("| Comparison | Judge | positions | difference [95%] | first better | second better |\n|---|---|---|---|---|---|")
    rows = list(sample())
    for name, a, b in PAIRS:
        for f, label in (("sf18", "Stockfish 18, 1,000,000 nodes"), ("deep", "Stockfish 18, 5,000,000 nodes"), ("sf19", "Stockfish 19, 1,000,000 nodes"),
                         ("bagatur", "Bagatur 5.5c, 1,500,000 nodes")):
            path = HERE / f"judge/{f}.jsonl"
            if not path.exists() or (f == "deep" and name != "search"):  # the deep set was drawn for the search comparison only
                continue
            v = {(r["id"], r["move"]): r["e"] for r in map(json.loads, path.open())}
            d = np.array([v[i, x] - v[i, y] for n, i, x, y, _ in rows if n == name and (i, x) in v and (i, y) in v])
            if len(d) < 100:
                continue
            lo, hi = np.percentile(d[rng.integers(0, len(d), (4000, len(d)))].mean(1), [2.5, 97.5])
            print(f"| {name}: {a} over {b} | {label} | {len(d)} | {1000 * d.mean():+.1f} [{1000 * lo:+.1f}, {1000 * hi:+.1f}] | "
                  f"{np.mean(d > 0.01):.0%} | {np.mean(d < -0.01):.0%} |")
        print(f"\n{name}: the arms differ on {next(r[4] for r in rows if r[0] == name)} of {len(fen)} positions\n")


if sys.argv[1] == "judge":
    judge(sys.argv[2], int(sys.argv[3]))
else:
    {"jobs": jobs, "report": report}[sys.argv[1]]()
