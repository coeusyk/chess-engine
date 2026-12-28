"""Requalification of continuation history on develop. One-thread, node-limited or depth-bounded searches only.

python3 lab/requal.py sig | depth | ctx K N | screen K N     (on a runner)
python3 lab/requal.py analyse RUN_DIR                        (over the downloaded artifacts, standard library only)
"""
import glob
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

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/engineering/investigations"
NET = str(ROOT / "networks/empyrean-1/empyrean-1.nnue")
SCORE = re.compile(r" score (cp|mate) (-?\d+)")
EVALS = ("classical", "nnue")
SETS = (("bench31", 13), ("middle40", 12))
STOCKFISH = "stockfish"  # 18, from the path; the runs of 4da982fe used 17.1
OUT = ROOT / "lab-out"


def fens(name):
    return [x for x in (ROOT / "lab" / f"{name}.fens").read_text().split("\n") if x.strip()]


class Engine:
    def __init__(self, jar, ev, hash_mb, props=()):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", *props, "-jar",
                                   f"lab-jars/{jar}.jar"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci")
        self.until("uciok")
        options = [("Hash", hash_mb), ("OwnBook", "false"), ("SyzygyOnline", "false")]
        if ev == "nnue":
            options += [("StrictNnue", "true"), ("EvalFile", NET), ("EvalType", "NNUE")]
        for name, value in options:
            self.send(f"setoption name {name} value {value}")
        self.send("isready")
        boot = self.until("readyok")
        if ev == "nnue":
            assert any("490f82163824" in x for x in boot) and not any("without the vector" in x for x in boot), boot

    def send(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def until(self, prefix):
        lines = []
        for line in self.p.stdout:
            lines.append(line.rstrip())
            if line.startswith(prefix):
                return lines
        raise RuntimeError(f"engine ended with status {self.p.wait()}: {lines[-5:]}")

    def search(self, fen, go):
        self.send("ucinewgame")
        self.send("isready")
        self.until("readyok")
        self.send(f"position fen {fen}")
        self.send(go)
        return self.until("bestmove")

    def close(self):
        """Quits and returns what the engine printed on the way out."""
        self.send("quit")
        rest = self.p.stdout.read()
        self.p.wait(30)
        return rest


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
                failed.append(f"{str(j)[:80]}: {x!r}")

    threads = [threading.Thread(target=loop) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if failed:
        raise SystemExit("failed jobs: " + "; ".join(failed[:5]))


def step1():
    spec = importlib.util.spec_from_file_location("step1", DATA / "2026-12-18-empyrean-1-qualification-data/step1.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def positions(s1):
    rows = [{"id": r["id"], "fen": r["fen"], "mate": r["mate"], "set": "screen"}
            for r in s1.tactical_positions(ROOT / "lab/mates.tsv") if r["mate"]]
    z = zipfile.ZipFile(DATA / "2026-12-19-empyrean-1-razoring-ablation-data/results.zip")
    held = [json.loads(x) for x in z.read("rows-disjoint.jsonl").decode().splitlines() if x.strip()]
    rows += [{"id": f"held-{r['id']}", "fen": r["fen"], "mate": abs(int(r["mate"])), "set": "held"} for r in held]
    for i, r in enumerate(rows):
        r["i"] = i
    return rows


# ---------------------------------------------------------------- key off, and the instruments against the plain jars

# name: (jar, properties)
VARIANTS = {"base": ("base", ()), "cand": ("cand", ()), "off": ("cand", ("-Dvex.off=cont_hist",)),
            "lqoff": ("cand", ("-Dvex.off=late_quiet_static",)), "old": ("old", ()),
            "diag": ("diag", ()), "basecount": ("basecount", ("-Dlab.count=true",)),
            "candcount": ("candcount", ("-Dlab.count=true",))}


def sig():
    jobs = [(name, ev, s, d) for name in VARIANTS for ev in EVALS for s, d in SETS]

    def run(job):
        name, ev, s, d = job
        jar, props = VARIANTS[name]
        subprocess.run([sys.executable, "lab/sig.py", f"lab-jars/{jar}.jar", "classical" if ev == "classical" else NET,
                        f"lab/{s}.fens", str(d), f"lab-out/{ev}-{s}-{name}.json", *props],
                       check=True, stdout=subprocess.DEVNULL)

    parallel(jobs, run)

    def load(ev, s, name):
        rows = json.load(open(OUT / f"{ev}-{s}-{name}.json"))
        for r in rows:
            r["lines"] = [x for x in r["lines"] if not x.startswith("info string")]
        return rows

    bad = []
    for ev in EVALS:
        for s, d in SETS:
            for name, ref, must in (("off", "base", True), ("lqoff", "old", True), ("basecount", "base", True), ("candcount", "cand", True),
                                    ("diag", "cand", True), ("cand", "base", False)):
                a, b = load(ev, s, name), load(ev, s, ref)
                same = sum(x["lines"] == y["lines"] for x, y in zip(a, b))
                changed = sum(x["lines"][-1] != y["lines"][-1] for x, y in zip(a, b))
                print(f"SIG {ev} {s} depth {d}: {name} identical to {ref} on {same} of {len(b)}, best move changed "
                      f"{changed}, nodes {sum(r['nodes'] for r in a)} against {sum(r['nodes'] for r in b)}")
                if must and (same != len(b) or len(a) != len(b)):
                    bad.append(f"{ev} {s} {name}")

    # The check must be able to fail: with a planted defect it has to halt.
    r = subprocess.run([sys.executable, "lab/sig.py", "lab-jars/diag.jar", "classical", "lab/bench31.fens", "13",
                        "lab-out/broken.json", "-Dlab.break=true"], capture_output=True, text=True)
    print("CONTROL planted defect:", "reported" if r.returncode and "MISMATCH" in r.stderr else "NOT REPORTED",
          r.stderr.strip()[-200:])
    if not (r.returncode and "MISMATCH" in r.stderr):
        bad.append("planted defect not reported")
    if bad:
        raise SystemExit("FAIL: " + ", ".join(bad))


# ---------------------------------------------------------------- context check

def ctx(k, n):
    s1 = step1()
    jobs = [(ev, "mates", positions(s1)[k::n][w::2], w) for ev in EVALS for w in range(2)]
    if k == 0:
        jobs += [(ev, f"{s}:{d}", fens(s), 0) for ev in EVALS for s, d in SETS]
    totals, lock = [], threading.Lock()

    def run(job):
        ev, what, rows, _ = job
        engine = Engine("diag", ev, 64 if what == "mates" else 16)
        for row in rows:
            if what == "mates":
                engine.search(row["fen"], "go nodes 1000000 movetime 60000")
            else:
                engine.search(row, f"go depth {what.split(':')[1]}")
        out = engine.close()
        counts = json.loads(re.findall(r"lab diag (\[.*\])", out)[-1])
        with lock:
            totals.append({"eval": ev, "what": what.split(":")[0], "positions": len(rows), "counts": counts,
                           "skips": json.loads(re.findall(r"lab skipdiag (\[.*\])", out)[-1])})
        print(f"done {ev} {what} {len(rows)} {counts} {totals[-1]['skips']}", flush=True)

    parallel(jobs, run)
    json.dump(totals, open(OUT / f"ctx-{k}.json", "w"))


# ---------------------------------------------------------------- entries to a fixed depth

def geomean(ratios, rng, draws=4000):
    logs = [math.log(x) for x in ratios]
    n = len(logs)
    means = sorted(sum(rng.choices(logs, k=n)) / n for _ in range(draws))
    return tuple(round(math.exp(x), 3) for x in (sum(logs) / n, means[int(0.025 * draws)], means[int(0.975 * draws)]))


def depth():
    data, lock = {}, threading.Lock()

    def run(job):
        jar, ev = job
        engine = Engine(jar, ev, 16, ("-Dlab.count=true",))
        for name, d in SETS:
            out = []
            for fen in fens(name):
                lines = engine.search(fen, f"go depth {d}")
                hit = [x for x in lines if x.startswith(f"info string lab depth {d} entries ")]
                out.append({"entries": int(hit[-1].split()[-1]), "best": parse(lines)["best"]})
            with lock:
                data[(jar, ev, name)] = out
        engine.close()
        print(f"done {jar} {ev}", flush=True)

    parallel([(j, e) for j in ("basecount", "candcount") for e in EVALS], run)
    json.dump([{"jar": j, "eval": e, "set": s, "rows": v} for (j, e, s), v in data.items()],
              open(OUT / "depth.json", "w"), separators=(",", ":"))
    rng = random.Random(1)
    for ev in EVALS:
        for name, d in SETS:
            a, b = data[("candcount", ev, name)], data[("basecount", ev, name)]
            gm = geomean([x["entries"] / y["entries"] for x, y in zip(a, b)], rng)
            total = sum(x["entries"] for x in a) / sum(y["entries"] for y in b)
            print(f"DEPTH {ev} {name} depth {d} positions {len(a)}: entries candidate over develop gm {gm[0]} "
                  f"(95% {gm[1]} to {gm[2]}), total {total:.3f} ({sum(x['entries'] for x in a)} against "
                  f"{sum(y['entries'] for y in b)}), best move changed {sum(x['best'] != y['best'] for x, y in zip(a, b))}")


# ---------------------------------------------------------------- known mates

def screen(k, n):
    import chess
    import chess.engine

    s1 = step1()
    rows = positions(s1)[k::n]
    by_i = {r["i"]: r for r in rows}
    results, lock = [], threading.Lock()

    def one(engine, r, go):
        got = parse(engine.search(r["fen"], go))
        return got, s1.check_pv(r["fen"], got)

    def legal(fen, move):
        try:
            return chess.Move.from_uci(move) in chess.Board(fen).legal_moves
        except ValueError:
            return False

    def run(arm):
        jar, ev = arm
        engine = Engine(jar, ev, 64)
        mine = []
        for r in rows:
            got, check = one(engine, r, "go nodes 1000000 movetime 60000")
            mine.append({"a": jar, "e": ev, "i": r["i"], "k": got["kind"], "v": got["value"], "d": got["depth"],
                         "m": got["best"], "c": check, "legal": legal(r["fen"], got["best"]),
                         "first": got["pv"][0] if got["pv"] else None})
        engine.close()
        with lock:
            results.extend(mine)
        print(f"done {jar} {ev}", flush=True)

    parallel([(j, e) for e in EVALS for j in ("base", "cand")], run)

    # A move mates if a verified mate line of either build starts with it, or Stockfish proves it.
    proven = {}
    for x in results:
        if x["c"] == "verified":
            proven.setdefault(x["i"], set()).add(x["first"])
    verdict, local, engines = {}, threading.local(), []

    def start(path):
        sf = chess.engine.SimpleEngine.popen_uci(path)
        sf.configure({"Threads": 1, "Hash": 128})
        engines.append(sf)
        return sf

    def judge(key):
        i, m = key
        if not hasattr(local, "sf"):
            local.sf = start(STOCKFISH)
        board = chess.Board(by_i[i]["fen"])
        move = chess.Move.from_uci(m)
        if move not in board.legal_moves:
            verdict[key] = False
            return
        board.push(move)
        if board.is_checkmate():
            verdict[key] = True
            return
        board.pop()
        try:
            verdict[key] = proves(local.sf, board, move)
        except chess.engine.EngineTerminatedError:  # Stockfish 18 crashes on a board with more pieces than a game can have
            with lock:
                engines.remove(local.sf)
            local.sf = start(STOCKFISH)
            second = start("/usr/games/stockfish")
            verdict[key] = proves(second, board, move)
            print(f"judged by the second Stockfish: {by_i[i]['id']} {m} {verdict[key]}", flush=True)

    def proves(sf, board, move):
        with sf.analysis(board, chess.engine.Limit(nodes=3_000_000), root_moves=[move]) as analysis:
            for info in analysis:
                score = info.get("score")
                if score and not info.get("upperbound") and score.relative.is_mate() and score.relative.mate() > 0:
                    return True
        return False

    def mates(i, m):
        return m in proven.get(i, ()) or verdict.get((i, m), False)

    def reported(x):
        return x["k"] == "mate" and x["v"] > 0

    parallel(sorted({(x["i"], x["m"]) for x in results if x["m"] not in proven.get(x["i"], ())}), judge)
    print(f"stockfish judged {len(verdict)} moves, {sum(verdict.values())} of them mate", flush=True)
    for x in results:
        x["played"] = mates(x["i"], x["m"])

    # A mate in 3 or less that develop reports or plays and the candidate does not: again at ten times the budget.
    dev = {(x["e"], x["i"]): x for x in results if x["a"] == "base"}
    again = []
    for x in results:
        d = dev[(x["e"], x["i"])]
        if x["a"] == "cand" and by_i[x["i"]]["mate"] <= 3:
            x["missed"] = [name for name, a, b in (("reported", reported(x), reported(d)),
                                                   ("played", x["played"], d["played"])) if b and not a]
            if x["missed"]:
                again.append(x)

    def rerun(x):
        engine = Engine(x["a"], x["e"], 64)
        got, check = one(engine, by_i[x["i"]], "go nodes 10000000 movetime 120000")
        engine.close()
        if got["best"] not in proven.get(x["i"], ()) and (x["i"], got["best"]) not in verdict:
            judge((x["i"], got["best"]))
        x["again"] = {"m": got["best"], "k": got["kind"], "v": got["value"], "d": got["depth"], "c": check,
                      "reported": got["kind"] == "mate" and got["value"] > 0, "played": mates(x["i"], got["best"])}

    parallel(again, rerun)
    for engine in engines:
        engine.quit()
    with open(OUT / f"rows-{k}.jsonl", "w") as f:
        for x in results:
            x.pop("first")
            f.write(json.dumps(x, separators=(",", ":")) + "\n")
    with open(OUT / f"positions-{k}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(f"shard {k}: {len(rows)} positions, {len(results)} searches, {len(again)} searched again at 10M")


# ---------------------------------------------------------------- analysis

def sign(gained, lost):
    n = gained + lost
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(gained, lost) + 1)) / 2 ** n)


def analyse(run_dir):
    def load(pattern):
        return [json.loads(x) for p in sorted(glob.glob(f"{run_dir}/**/{pattern}", recursive=True)) for x in open(p)]

    pos = {r["i"]: r for r in load("positions-*.jsonl")}
    rows = {(x["a"], x["e"], x["i"]): x for x in load("rows-*.jsonl")}
    sets = {"screen": [i for i in pos if pos[i]["set"] == "screen"], "held": [i for i in pos if pos[i]["set"] == "held"],
            "all": list(pos)}
    print("positions", len(pos), {k: len(v) for k, v in sets.items()}, "rows", len(rows))
    measures = {"reported": lambda x: x["k"] == "mate" and x["v"] > 0, "played": lambda x: x["played"]}
    for e in EVALS:
        for m, f in measures.items():
            for name, ids in sets.items():
                pairs = [(f(rows[("cand", e, i)]), f(rows[("base", e, i)])) for i in ids]
                gained = sum(c and not b for c, b in pairs)
                lost = sum(b and not c for c, b in pairs)
                print(f"MATE {e} {m} {name}: develop {sum(b for _, b in pairs)} candidate {sum(c for c, _ in pairs)} "
                      f"gained {gained} lost {lost} p {sign(gained, lost):.3g}")
        for m in measures:
            short = [i for i in pos if pos[i]["mate"] <= 3]
            lost = [i for i in short if m in rows[("cand", e, i)].get("missed", ())]
            stays = [i for i in lost if not rows[("cand", e, i)]["again"][m]]
            gained = sum(measures[m](rows[("cand", e, i)]) and not measures[m](rows[("base", e, i)]) for i in short)
            listed = " ".join(f"{pos[i]['id']}(#{pos[i]['mate']},10M {'found' if i not in stays else 'MISSED'})"
                              for i in lost)
            print(f"SHORT {e} {m}: mates in 3 or less {len(short)}, newly missed {len(lost)}, newly found {gained}, "
                  f"still missed at 10M {len(stays)}: {listed}")
        for jar in ("base", "cand"):
            mine = [x for x in rows.values() if x["a"] == jar and x["e"] == e]
            checks = {}
            for x in mine:
                checks[x["c"]] = checks.get(x["c"], 0) + 1
            wrong = [pos[x["i"]]["id"] for x in mine if x["c"] == "wrong"]
            illegal = [pos[x["i"]]["id"] for x in mine if not x["legal"]]
            print(f"LINES {e} {jar}: {checks}, wrong {wrong}, illegal {illegal}")
    total = {}
    for p in glob.glob(f"{run_dir}/**/ctx-*.json", recursive=True):
        for t in json.load(open(p)):
            key = (t["eval"], t["what"])
            old = total.get(key, [0] * 6)
            total[key] = [a + b for a, b in zip(old, [t["positions"], *t["counts"]])]
    print("context: positions, nodes checked, second passes, moves searched in them, updates, updates in a second pass")
    for key, v in sorted(total.items()):
        print("CTX", *key, v)
    print("CTX all", [sum(c) for c in zip(*total.values())] if total else None)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode in ("ctx", "screen"):
        {"ctx": ctx, "screen": screen}[mode](int(sys.argv[2]), int(sys.argv[3]))
    elif mode == "analyse":
        analyse(sys.argv[2])
    else:
        {"sig": sig, "depth": depth}[mode]()
