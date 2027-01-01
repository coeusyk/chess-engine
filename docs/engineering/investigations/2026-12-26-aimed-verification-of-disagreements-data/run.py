#!/usr/bin/env python3
"""Aimed against ordinary computation on moves that Vex and a network dispute (issue #581, Vex side only).

usage: run.py smoke
       run.py base|alone|mpv|ordinary|aimed|sf19|sf11 [PART PARTS]     (resumable, one engine per process)
       run.py selftest
Analysis is in analyse.py. Environment: SF19_EXE and SF11_EXE name the grader programs (grading and smoke only).
MAX_SECONDS (default 520) ends a job cleanly; run it again to resume. Standard library only.
"""
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # the folder that holds the checkouts
WORKTREE = ROOT / "chess-engine-wt-disagreement"
ROOTS = WORKTREE / "docs/engineering/investigations/2026-12-25-external-research-review-data/disagreement/roots.tsv"
NET = ROOT / "vex-research-package-20261225/extract/opus/sandbox/lead/confirm3"
JAR = HERE / "vex.jar"
NNUE = WORKTREE / "networks/empyrean-1/empyrean-1.nnue"
OUT = HERE / "out"

BASE_NODES, ALONE_NODES, ORDINARY_NODES, CHILD_NODES, GRADE11_NODES = 256_000, 512_000, 768_000, 256_000, 1_000_000


class Engine:
    def __init__(self, cmd, options, cwd=None):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1, cwd=cwd)
        self.send("uci")
        self.wait("uciok")
        for name, val in options:
            self.send(f"setoption name {name} value {val}")
        self.send("isready")
        self.wait("readyok")

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def wait(self, token):
        lines = []
        for line in self.p.stdout:
            lines.append(line.rstrip())
            if line.startswith(token):
                return lines
        raise SystemExit(f"engine closed before {token}")

    def search(self, fen, moves, go):
        """One search from an empty table. Returns parse() of the output."""
        self.send("ucinewgame")
        self.send("isready")
        self.wait("readyok")
        self.send(f"position fen {fen}" + (" moves " + " ".join(moves) if moves else ""))
        self.send("go " + go)
        return parse(self.wait("bestmove"))

    def close(self):
        self.send("quit")
        self.p.wait(timeout=20)


def parse(lines):
    """bestmove, nodes, and per MultiPV line the score [kind, n] and first move of the deepest complete depth."""
    depths, nodes = {}, 0
    for line in lines:
        t = line.split()
        if not t or t[0] != "info" or "string" in t:
            continue
        if "nodes" in t:
            nodes = max(nodes, int(t[t.index("nodes") + 1]))
        if "score" not in t or "lowerbound" in t or "upperbound" in t:
            continue
        i = t.index("score")
        k = int(t[t.index("multipv") + 1]) if "multipv" in t else 1
        depth = int(t[t.index("depth") + 1]) if "depth" in t else 0
        move = t[t.index("pv") + 1] if "pv" in t else None
        depths.setdefault(depth, {})[k] = [move, [t[i + 1], int(t[i + 2])]]
    wanted = max((len(v) for v in depths.values()), default=0)
    best = max((d for d, v in depths.items() if len(v) == wanted), default=None)
    pvs = [depths[best][k] for k in sorted(depths[best])] if best is not None else []
    return {"move": lines[-1].split()[1], "score": pvs[0][1] if pvs else None, "lines": pvs, "nodes": nodes,
            "depth": best}


def vex(multipv=1):
    cmd = ["java", "-Xmx384m", "-XX:+UseSerialGC", "--add-modules", "jdk.incubator.vector", "-jar", str(JAR)]
    return Engine(cmd, [("Hash", 16), ("Threads", 1), ("EvalType", "NNUE"), ("StrictNnue", "true"),
                        ("EvalFile", NNUE), ("MultiPV", multipv)])


def grader(name):
    exe = os.environ[{"sf19": "SF19_EXE", "sf11": "SF11_EXE"}[name]]
    return Engine([exe], [("Hash", 64), ("Threads", 1)], cwd=str(Path(exe).parent))


def roots():
    return {int(r["id"]): r for r in csv.DictReader(open(ROOTS), delimiter="\t")}


def network():
    """id -> (move of the 400 evaluation search, {move: Q for the side to move, visited moves only})."""
    ids = json.load(open(NET / "ids.json"))
    found = {}
    for path in sorted(NET.glob("net_[0-9].jsonl")):
        for line in open(path):
            rec = json.loads(line)
            if rec[1] == 400:
                found[ids[rec[0]]] = (rec[2], rec[6])
    return found


def load(phase):
    """All records of a phase, keyed by id or (id, move)."""
    done = {}
    for path in OUT.glob(f"{phase}_*.jsonl"):
        for line in open(path):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut off by a killed job
            done[tuple(rec["key"]) if isinstance(rec["key"], list) else rec["key"]] = rec
    return done


def disputes(rows, base):
    return [i for i, r in rows.items() if base[i]["move"] != r["N400_move"]]


def other_trigger(rows, base, mpv, value):
    """As many positions as there are disputes, smallest gap between Vex's two best moves first.
    Returns {id: candidate move}: the base move as in the aimed arm, or, where that is the network's move, the best
    MultiPV move that is not."""
    ranked = sorted((value(m["lines"][0][1]) - value(m["lines"][1][1]), i) for i, m in mpv.items() if len(m["lines"]) > 1)
    chosen = {}
    for _, i in ranked[:len(disputes(rows, base))]:
        n = rows[i]["N400_move"]
        chosen[i] = base[i]["move"] if base[i]["move"] != n else next(m for m, _ in mpv[i]["lines"] if m != n)
    return chosen


def value(score):
    """Expected score of the side to move from a UCI score. 3200 cp for a mate, 'mate 0' is mated."""
    kind, n = score
    if kind == "mate":
        n = 3200 if n > 0 else -3200
    return 1 / (1 + 10 ** (-max(-3200, min(3200, n)) / 400))


def jobs(phase, rows):
    """[(key, fen, moves, go)] for one phase. Later phases read the earlier ones."""
    if phase in ("base", "alone", "mpv"):
        nodes = ALONE_NODES if phase == "alone" else BASE_NODES
        return [(i, r["fen"], [], f"nodes {nodes}") for i, r in rows.items()]
    base = load("base")
    assert len(base) == len(rows), "run base to the end first"
    if phase == "ordinary":
        return [(i, rows[i]["fen"], [], f"nodes {ORDINARY_NODES}") for i in disputes(rows, base)]
    mpv = load("mpv")
    assert len(mpv) == len(rows), "run mpv to the end first"
    pairs = {(i, m) for i in disputes(rows, base) for m in (base[i]["move"], rows[i]["N400_move"])}
    for i, c in other_trigger(rows, base, mpv, value).items():
        pairs |= {(i, c), (i, rows[i]["N400_move"])}
    if phase == "aimed":
        return [((i, m), rows[i]["fen"], [m], f"nodes {CHILD_NODES}") for i, m in sorted(pairs)]
    alone, ordinary = load("alone"), load("ordinary")
    assert len(alone) == len(rows) and len(ordinary) == len(disputes(rows, base)), "run alone and ordinary first"
    for i, r in rows.items():
        pairs |= {(i, m) for m in (base[i]["move"], alone[i]["move"], r["N400_move"], r["D400_move"])}
        if i in ordinary:
            pairs.add((i, ordinary[i]["move"]))
    go = "depth 16" if phase == "sf19" else f"nodes {GRADE11_NODES}"
    return [((i, m), rows[i]["fen"], [m], go) for i, m in sorted(pairs)]


def run(phase, part, parts):
    rows = roots()
    OUT.mkdir(exist_ok=True)
    done = load(phase)
    todo = [j for n, j in enumerate(jobs(phase, rows)) if n % parts == part and j[0] not in done]
    if not todo:
        print(phase, "part", part, "nothing left")
        return
    engine = grader(phase) if phase in ("sf19", "sf11") else vex(2 if phase == "mpv" else 1)
    stop = time.time() + float(os.environ.get("MAX_SECONDS", 520))
    count = 0
    with open(OUT / f"{phase}_{part}.jsonl", "a") as out:
        for key, fen, moves, go in todo:
            if time.time() > stop:
                break
            out.write(json.dumps({"key": key, **engine.search(fen, moves, go)}) + "\n")
            out.flush()
            count += 1
    engine.close()
    print(phase, "part", part, "done", count, "left", len(todo) - count)


def smoke():
    """Three rows fixed before any run (ids 0 to 2): engines answer, saved moves and grades are reproduced."""
    rows = roots()
    three = [rows[i] for i in (0, 1, 2)]
    v = vex()
    for r in three:
        got = v.search(r["fen"], [], f"nodes {BASE_NODES}")
        print("vex 256k", r["id"], got["move"], "saved", r["B256_move"], got["score"], "nodes", got["nodes"])
    mated = v.search("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", [], "nodes 1000")
    print("vex on a mated position", mated["move"], mated["score"])
    v.close()
    two = vex(2)
    got = two.search(three[0]["fen"], [], f"nodes {BASE_NODES}")
    print("vex multipv 2", got["lines"], "nodes", got["nodes"])
    two.close()
    for name, go in (("sf19", "depth 16"), ("sf11", f"nodes {GRADE11_NODES}")):
        g = grader(name)
        for r in three:
            for arm in ("B256", "N400"):
                got = g.search(r["fen"], [r[arm + "_move"]], go)
                saved = r[arm + "_sf19"] if name == "sf19" else "-"
                print(name, r["id"], r[arm + "_move"], got["score"], "saved", saved, "depth", got["depth"])
        mated = g.search("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1", [], go)
        print(name, "on a mated position", mated["move"], mated["score"])
        g.close()
    net = network()
    print("network records", len(net), "move mismatches",
          sum(net[i][0] != r["N400_move"] for i, r in rows.items()), "jar sha256",
          hashlib.sha256(JAR.read_bytes()).hexdigest())


def selftest():
    out = ["info depth 3 multipv 1 score cp 50 nodes 10 pv e2e4", "info depth 3 multipv 2 score cp 10 nodes 20 pv d2d4",
           "info depth 4 multipv 1 score cp 60 nodes 30 pv e2e4", "info string score nodes 99",
           "info depth 4 multipv 1 score cp 90 lowerbound nodes 40 pv g1f3", "bestmove e2e4 ponder e7e5"]
    got = parse(out)
    assert got["depth"] == 3 and got["score"] == ["cp", 50] and got["lines"][1][0] == "d2d4" and got["nodes"] == 40
    assert value(["cp", 0]) == 0.5 and value(["mate", 0]) < 0.001 < value(["cp", -400]) < value(["mate", 2])
    rows = {1: {"N400_move": "a"}, 2: {"N400_move": "a"}}
    base = {1: {"move": "a"}, 2: {"move": "b"}}
    mpv = {1: {"lines": [["a", ["cp", 1]], ["c", ["cp", 0]]]}, 2: {"lines": [["b", ["cp", 90]], ["a", ["cp", 0]]]}}
    assert disputes(rows, base) == [2] and other_trigger(rows, base, mpv, value) == {1: "c"}
    print("selftest ok")


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "selftest":
        selftest()
    elif what == "smoke":
        smoke()
    else:
        run(what, int(sys.argv[2]) if len(sys.argv) > 2 else 0, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
