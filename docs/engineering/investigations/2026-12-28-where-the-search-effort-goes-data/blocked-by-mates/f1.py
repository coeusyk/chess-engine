"""Were search candidates stopped by the cost of mate search? One-thread, node-limited or depth-bounded searches.
python3 lab/f1.py screen K N | depth classical|nnue | zz      (only moves, scores, lines and entry counts)"""
import importlib.util
import json
import math
import pathlib
import queue
import random
import re
import subprocess
import sys
import threading
import zipfile

import chess
import chess.engine

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/engineering/investigations"
spec = importlib.util.spec_from_file_location("step1", DATA / "2026-12-18-empyrean-1-qualification-data/step1.py")
step1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step1)

NET = str(ROOT / "networks/empyrean-1/empyrean-1.nnue")
SCORE = re.compile(r" score (cp|mate) (-?\d+)")
CANDS = ["dev", "493", "494", "490", "593", "587", "hist", "razor"]
OUT = ROOT / "lab-out"
STOCKFISH = "/usr/games/stockfish"


def arms(evals=("nnue", "classical")):
    """(candidate, bound, evaluator). Razoring is off with the network already, so its arm is Classical only."""
    return [(a, b, e) for e in evals for a in CANDS for b in (0, 1) if not (a == "razor" and e == "nnue")]


class Engine:
    def __init__(self, a, b, e, hash_mb=64, extra=()):
        jar = "lab-jars/cand.jar" if a in ("dev", "razor") else f"lab-jars/{a}.jar"
        props = list(extra) + (["-Dlab.mdp=true"] if b else []) + (["-Dvex.off=razoring"] if a == "razor" else [])
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", *props, "-jar", jar],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1)
        self.send("uci")
        self.until("uciok")
        options = [("Hash", hash_mb), ("OwnBook", "false"), ("SyzygyOnline", "false")]
        if e == "nnue":
            options += [("StrictNnue", "true"), ("EvalFile", NET), ("EvalType", "NNUE")]
        for name, value in options:
            self.send(f"setoption name {name} value {value}")
        self.send("isready")
        boot = self.until("readyok")
        if e == "nnue":
            assert any("490f82163824" in x for x in boot), boot

    def send(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def until(self, prefix):
        lines = []
        for line in self.p.stdout:
            lines.append(line.rstrip())
            if line.startswith(prefix):
                return lines
        raise RuntimeError("engine ended: " + str(lines[-5:]))

    def search(self, fen, go):
        self.send("ucinewgame")
        self.send("isready")
        self.until("readyok")
        self.send(f"position fen {fen}")
        self.send(go)
        return self.until("bestmove")

    def close(self):
        self.send("quit")
        self.p.wait(30)


def parse(lines):
    info = [x for x in lines if x.startswith("info depth") and " pv " in x and SCORE.search(x)]
    last = info[-1] if info else ""
    kind, value = SCORE.search(last).groups() if last else (None, None)
    depth = re.search(r" depth (\d+)", last)
    return {"kind": kind, "value": int(value) if value else None, "depth": int(depth.group(1)) if depth else None,
            "pv": last.split(" pv ", 1)[1].split() if last else [], "best": lines[-1].split()[1]}


def parallel(jobs, work, workers=4):
    q = queue.Queue()
    for j in jobs:
        q.put(j)
    failed = []

    def loop():
        while True:
            try:
                j = q.get_nowait()
            except queue.Empty:
                return
            try:
                work(j)
            except Exception as x:
                failed.append(f"{j}: {x!r}")

    threads = [threading.Thread(target=loop) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if failed:
        raise SystemExit("failed jobs: " + "; ".join(failed[:5]))


# ---------------------------------------------------------------- mate screen and held out rows

def positions():
    rows = [{"id": r["id"], "fen": r["fen"], "mate": r["mate"], "set": "screen"}
            for r in step1.tactical_positions(ROOT / "lab/mates.tsv") if r["mate"]]
    z = zipfile.ZipFile(DATA / "2026-12-19-empyrean-1-razoring-ablation-data/results.zip")
    held = [json.loads(x) for x in z.read("rows-disjoint.jsonl").decode().splitlines() if x.strip()]
    rows += [{"id": f"held-{r['id']}", "fen": r["fen"], "mate": abs(int(r["mate"])), "set": "held"} for r in held]
    for i, r in enumerate(rows):
        r["i"] = i
    return rows


def forces_mate(sf, fen, uci):
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    board.push(move)
    if board.is_checkmate():
        return True
    board.pop()
    with sf.analysis(board, chess.engine.Limit(nodes=3_000_000), root_moves=[move]) as analysis:
        for info in analysis:
            score = info.get("score")
            if score and not info.get("upperbound") and score.relative.is_mate() and score.relative.mate() > 0:
                return True
    return False


def screen(k, n):
    rows = positions()[k::n]
    by_i = {r["i"]: r for r in rows}
    results, lock = [], threading.Lock()

    def run(arm):
        a, b, e = arm
        engine = Engine(a, b, e)
        mine = []
        for r in rows:
            got = parse(engine.search(r["fen"], "go nodes 1000000 movetime 60000"))
            check = step1.check_pv(r["fen"], got)
            mine.append({"a": a, "b": b, "e": e, "i": r["i"], "k": got["kind"], "v": got["value"], "d": got["depth"],
                         "m": got["best"], "c": check, "first": got["pv"][0] if got["pv"] else None})
        engine.close()
        with lock:
            results.extend(mine)
        print(f"done {a} bound={b} {e}", flush=True)

    parallel(arms(), run)

    # The reference: a move mates if a verified mate line of any arm starts with it, or Stockfish proves it.
    proven = {}
    for x in results:
        if x["c"] == "verified":
            proven.setdefault(x["i"], set()).add(x["first"])
    pending = sorted({(x["i"], x["m"]) for x in results if x["m"] not in proven.get(x["i"], ())})
    verdict = {}
    local = threading.local()
    engines = []

    def stockfish():
        if not hasattr(local, "sf"):
            local.sf = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
            local.sf.configure({"Threads": 1, "Hash": 128})
            engines.append(local.sf)
        return local.sf

    def judge(key):
        i, m = key
        verdict[key] = forces_mate(stockfish(), by_i[i]["fen"], m)

    def mates(i, m):
        return m in proven.get(i, ()) or verdict.get((i, m), False)

    parallel(pending, judge)
    print(f"stockfish judged {len(pending)} moves, {sum(verdict.values())} of them mate", flush=True)
    for x in results:
        x["played"] = mates(x["i"], x["m"])

    # A mate in 3 or less that develop plays and the candidate does not, at the same bound setting: again at 10M.
    dev = {(x["b"], x["e"], x["i"]): x["played"] for x in results if x["a"] == "dev"}
    again = [x for x in results if x["a"] != "dev" and by_i[x["i"]]["mate"] <= 3 and dev[(x["b"], x["e"], x["i"])]
             and not x["played"]]

    def rerun(x):
        engine = Engine(x["a"], x["b"], x["e"])
        got = parse(engine.search(by_i[x["i"]]["fen"], "go nodes 10000000 movetime 120000"))
        engine.close()
        x["again_m"], x["again_k"], x["again_v"] = got["best"], got["kind"], got["value"]
        if got["best"] not in proven.get(x["i"], ()) and (x["i"], got["best"]) not in verdict:
            judge((x["i"], got["best"]))
        x["again_played"] = mates(x["i"], got["best"])

    parallel(again, rerun)
    for engine in engines:
        engine.quit()
    OUT.mkdir(exist_ok=True)
    with open(OUT / f"rows-{k}.jsonl", "w") as f:
        for x in results:
            x.pop("first")
            f.write(json.dumps(x, separators=(",", ":")) + "\n")
    with open(OUT / f"positions-{k}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(f"shard {k}: {len(rows)} positions, {len(results)} searches, {len(again)} searched again at 10M")


# ---------------------------------------------------------------- entries to a fixed depth

def geomean(ratios, rng, draws=4000):
    logs = [math.log(x) for x in ratios]
    n = len(logs)
    means = sorted(sum(rng.choices(logs, k=n)) / n for _ in range(draws))
    return tuple(round(math.exp(x), 3) for x in (sum(logs) / n, means[int(0.025 * draws)], means[int(0.975 * draws)]))


def depth(ev):
    sets = [(name, [x for x in (ROOT / "lab" / f"{name}.fens").read_text().split("\n") if x.strip()], d)
            for name, d in (("bench31", 13), ("middle40", 12))]
    data, lock = {}, threading.Lock()

    def run(arm):
        a, b, e = arm
        engine = Engine(a, b, e, hash_mb=16, extra=["-Dlab.count=true"])
        for name, fens, d in sets:
            out = []
            for fen in fens:
                lines = engine.search(fen, f"go depth {d} nodes 400000000")
                hit = [x for x in lines if x.startswith(f"info string lab depth {d} entries ")]
                got = parse(lines)
                out.append({"entries": int(hit[-1].split()[-1]) if hit and got["depth"] == d else None,
                            "best": got["best"]})
            with lock:
                data[(a, b, name)] = out
        engine.close()
        print(f"done {a} bound={b}", flush=True)

    parallel(arms((ev,)), run)
    OUT.mkdir(exist_ok=True)
    json.dump([{"a": a, "b": b, "set": s, "rows": v} for (a, b, s), v in data.items()],
              open(OUT / f"depth-{ev}.json", "w"), separators=(",", ":"))
    rng = random.Random(1)
    print("set arm bound | positions | entries over develop, same bound (gm, 95%) | total ratio | own bound over no bound | best moves changed against develop")
    for name, fens, d in sets:
        for a in CANDS:
            for b in (0, 1):
                if (a, b, name) not in data:
                    continue
                mine, ref, own = data[(a, b, name)], data[("dev", b, name)], data[(a, 0, name)]
                pairs = [(m["entries"], r["entries"]) for m, r in zip(mine, ref) if m["entries"] and r["entries"]]
                selfp = [(m["entries"], o["entries"]) for m, o in zip(mine, own) if m["entries"] and o["entries"]]
                changed = sum(m["best"] != r["best"] for m, r in zip(mine, ref))
                print(f"DEPTH {ev} {name} {a} {b} | {len(pairs)}/{len(fens)} | {geomean([p / q for p, q in pairs], rng)} | "
                      f"{sum(p for p, _ in pairs) / sum(q for _, q in pairs):.3f} | "
                      f"{geomean([p / q for p, q in selfp], rng)} | {changed}")


# ---------------------------------------------------------------- zugzwang check of the null move reduction

# Chess Programming Wiki, page "Null Move Test-Positions", all five positions with the best moves it gives.
ZZ = [("zugzwang.001", "8/8/p1p5/1p5p/1P5p/8/PPP2K1p/4R1rk w - - 0 1", "Rf1"),
      ("zugzwang.002", "1q1k4/2Rr4/8/2Q3K1/8/8/8/8 w - - 0 1", "Kh6"),
      ("zugzwang.003", "7k/5K2/5P1p/3p4/6P1/3p4/8/8 w - - 0 1", "g5"),
      ("zugzwang.004", "8/6B1/p5p1/Pp4kp/1P5r/5P1Q/4q1PK/8 w - - 0 32", "Qxh4"),
      ("zugzwang.005", "8/8/1p1r1k2/p1pPN1p1/P3KnP1/1P6/8/3R4 b - - 0 1", "Nxd5")]


def zz():
    table, lock = {}, threading.Lock()
    jobs = [(a, b, e) for e in ("classical", "nnue") for a in ("dev", "493") for b in (0, 1)]

    def run(arm):
        a, b, e = arm
        engine = Engine(a, b, e)
        for ident, fen, _ in ZZ:
            lines = engine.search(fen, "go depth 22 nodes 100000000")
            byd = {}
            for x in lines:
                if x.startswith("info depth") and " pv " in x and SCORE.search(x):
                    d = int(x.split()[2])
                    kind, value = SCORE.search(x).groups()
                    byd[d] = (x.split(" pv ", 1)[1].split()[0], ("#" if kind == "mate" else "") + value)
            with lock:
                table[(ident, a, b, e)] = byd
        engine.close()
        print(f"done {a} {b} {e}", flush=True)

    parallel(jobs, run)
    sf = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
    sf.configure({"Threads": 4, "Hash": 512})
    print("reference engine:", sf.id["name"])
    reference = {}
    for ident, fen, bm in ZZ:
        board = chess.Board(fen)
        best = board.parse_san(bm).uci()
        moves = {best} | {m for k, byd in table.items() if k[0] == ident for m, _ in byd.values()}
        scores = {}
        for m in sorted(moves):
            info = sf.analyse(board, chess.engine.Limit(nodes=30_000_000), root_moves=[chess.Move.from_uci(m)])
            s = info["score"].relative
            scores[m] = f"#{s.mate()}" if s.is_mate() else str(s.score())
        top = sf.analyse(board, chess.engine.Limit(nodes=60_000_000))
        t = top["score"].relative
        reference[ident] = {"wiki": best, "top": top["pv"][0].uci(),
                            "top_score": f"#{t.mate()}" if t.is_mate() else str(t.score()), "moves": scores}
        print("REF", ident, json.dumps(reference[ident]), flush=True)
    sf.quit()
    OUT.mkdir(exist_ok=True)
    json.dump({"reference": reference, "table": [{"id": i, "a": a, "b": b, "e": e, "depths": v}
                                                 for (i, a, b, e), v in table.items()]},
              open(OUT / "zz.json", "w"), separators=(",", ":"))
    for ident, _, _ in ZZ:
        for e in ("classical", "nnue"):
            for b in (0, 1):
                for a in ("dev", "493"):
                    byd = table[(ident, a, b, e)]
                    print("ZZ", ident, e, f"bound={b}", a, " ".join(f"{d}:{m}/{s}" for d, (m, s) in sorted(byd.items())))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "screen":
        screen(int(sys.argv[2]), int(sys.argv[3]))
    elif mode == "depth":
        depth(sys.argv[2])
    else:
        zz()
