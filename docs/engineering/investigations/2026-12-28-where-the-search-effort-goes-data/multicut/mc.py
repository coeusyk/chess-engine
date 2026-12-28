"""Study of the multicut of the singular search. One thread per engine, fixed depth or node limit, no timing.
python3 lab/mc.py sig | depth classical|nnue | screen K N | audit classical|nnue DEPTH"""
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
from concurrent.futures import ThreadPoolExecutor

import chess
import chess.engine
import chess.pgn

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/engineering/investigations"
NET = str(ROOT / "networks/empyrean-1/empyrean-1.nnue")
OUT = ROOT / "lab-out"
STOCKFISH = "/usr/games/stockfish"
SCORE = re.compile(r" score (cp|mate) (-?\d+)")
OFF = "-Dvex.off=multicut"
COUNTERS = ("entries sing singpv holds elig would failed failedcalls wouldcalls right wrong negext negextpv cuts").split()


class Engine:
    def __init__(self, jar, ev, hash_mb, props=()):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", *props, "-jar", jar],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1)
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


def pooled(jobs, start, work, workers=4):
    """Runs work(engine, job) on `workers` threads, one engine per thread."""
    q, out, failed = queue.Queue(), {}, []
    for i, job in enumerate(jobs):
        q.put((i, job))

    def loop():
        engine = start()
        while True:
            try:
                i, job = q.get_nowait()
            except queue.Empty:
                break
            try:
                out[i] = work(engine, job)
            except Exception as x:
                failed.append(f"{i}: {x!r}")
                break
        engine.close()

    threads = [threading.Thread(target=loop) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if failed or len(out) != len(jobs):
        raise SystemExit("failed: " + "; ".join(failed[:5]))
    return [out[i] for i in range(len(jobs))]


def fens(name):
    return [x for x in (ROOT / "lab" / f"{name}.fens").read_text().split("\n") if x.strip()]


SETS = (("bench31", 13), ("middle40", 12))


def cost_positions():
    return [(name, fen, depth) for name, depth in SETS for fen in fens(name)]


def counters(lines, depth):
    hit = [x for x in lines if x.startswith(f"info string lab depth {depth} ")]
    words = hit[-1].split()[5:]
    return {k: int(v) for k, v in zip(words[::2], words[1::2])}


# ---------------------------------------------------------------- key off against the develop jar

def sig():
    runs = [(ev, arm, name, d) for ev in ("classical", "nnue") for arm in ("base", "off") for name, d in SETS]

    def run(r):
        ev, arm, name, d = r
        jar = "lab-jars/base.jar" if arm == "base" else "lab-jars/cand.jar"
        subprocess.run(["python3", "lab/sig.py", jar, "classical" if ev == "classical" else NET, f"lab/{name}.fens",
                        str(d), str(OUT / f"sig-{ev}-{arm}-{name}.json"), *([OFF] if arm == "off" else [])], check=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run, runs))
    bad = 0
    for ev in ("classical", "nnue"):
        for name, d in SETS:
            a, b = (json.load(open(OUT / f"sig-{ev}-{arm}-{name}.json")) for arm in ("base", "off"))
            same = sum(x["lines"] == y["lines"] for x, y in zip(a, b))
            bad += len(a) - same
            print(f"SIG {ev} {name} depth {d}: identical {same} of {len(a)}, nodes {sum(x['nodes'] for x in a)} "
                  f"and {sum(y['nodes'] for y in b)}")
    assert bad == 0


# ---------------------------------------------------------------- calls to a fixed depth, and the ceiling

def interval(ratios, rng, draws=4000):
    logs = [math.log(x) for x in ratios]
    n = len(logs)
    means = sorted(sum(rng.choices(logs, k=n)) / n for _ in range(draws))
    return tuple(round(math.exp(x), 4) for x in (sum(logs) / n, means[int(0.025 * draws)], means[int(0.975 * draws)]))


def depth(ev):
    positions = cost_positions()
    arms = {}
    for arm, props in (("off", [OFF]), ("on", [])):
        def work(engine, p):
            name, fen, d = p
            lines = engine.search(fen, f"go depth {d}")
            return {"set": name, "fen": fen, "best": lines[-1].split()[1], **counters(lines, d)}

        arms[arm] = pooled(positions, lambda: Engine("lab-jars/cand.jar", ev, 16, ["-Dlab.count=true", *props]), work)
        print("done", arm, flush=True)
    json.dump(arms, open(OUT / f"depth-{ev}.json", "w"), separators=(",", ":"))
    rng = random.Random(1)
    for name in ("bench31", "middle40", "all"):
        pick = [i for i, p in enumerate(positions) if name in ("all", p[0])]
        off, on = [arms["off"][i] for i in pick], [arms["on"][i] for i in pick]
        t = {k: sum(x[k] for x in off) for k in COUNTERS}
        print(f"CEIL {ev} {name} positions {len(pick)} " + " ".join(f"{k}={t[k]}" for k in COUNTERS))
        print(f"CEIL {ev} {name} share of calls in would-cut move loops {t['wouldcalls'] / t['entries']:.4f}, "
              f"share in failed tries {t['failedcalls'] / t['entries']:.4f}, "
              f"singularBeta>=beta {t['holds'] / max(1, t['sing']):.4f}, would-cut per singular search "
              f"{t['would'] / max(1, t['sing']):.4f}")
        ratios = [b["entries"] / a["entries"] for a, b in zip(off, on)]
        print(f"DEPTH {ev} {name} on/off geomean and 95% {interval(ratios, rng)} total "
              f"{sum(b['entries'] for b in on) / t['entries']:.4f} cuts {sum(b['cuts'] for b in on)} "
              f"singular {sum(b['sing'] for b in on)} positions changed {sum(x != 1 for x in ratios)} "
              f"best moves changed {sum(a['best'] != b['best'] for a, b in zip(off, on))}")


# ---------------------------------------------------------------- known mates, moves played

def mate_positions():
    spec = importlib.util.spec_from_file_location("step1", DATA / "2026-12-18-empyrean-1-qualification-data/step1.py")
    step1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(step1)
    rows = [{"id": r["id"], "fen": r["fen"], "mate": r["mate"], "set": "screen"}
            for r in step1.tactical_positions(ROOT / "lab/mates.tsv") if r["mate"]]
    z = zipfile.ZipFile(DATA / "2026-12-19-empyrean-1-razoring-ablation-data/results.zip")
    held = [json.loads(x) for x in z.read("rows-disjoint.jsonl").decode().splitlines() if x.strip()]
    rows += [{"id": f"held-{r['id']}", "fen": r["fen"], "mate": abs(int(r["mate"])), "set": "held"} for r in held]
    for i, r in enumerate(rows):
        r["i"] = i
    return step1, rows


def parse(lines):
    info = [x for x in lines if x.startswith("info depth") and " pv " in x and SCORE.search(x)]
    last = info[-1] if info else ""
    kind, value = SCORE.search(last).groups() if last else (None, None)
    d = re.search(r" depth (\d+)", last)
    return {"kind": kind, "value": int(value) if value else None, "depth": int(d.group(1)) if d else None,
            "pv": last.split(" pv ", 1)[1].split() if last else [], "best": lines[-1].split()[1]}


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


JARS = {"dev": "lab-jars/base.jar", "cand": "lab-jars/cand.jar"}


def screen(k, n):
    step1, everything = mate_positions()
    rows = everything[k::n]
    by_i = {r["i"]: r for r in rows}

    def run(arm):
        a, ev = arm
        engine = Engine(JARS[a], ev, 64)
        mine = []
        for r in rows:
            got = parse(engine.search(r["fen"], "go nodes 1000000"))
            mine.append({"a": a, "e": ev, "i": r["i"], "k": got["kind"], "v": got["value"], "d": got["depth"],
                         "m": got["best"], "c": step1.check_pv(r["fen"], got),
                         "first": got["pv"][0] if got["pv"] else None})
        engine.close()
        print("done", a, ev, flush=True)
        return mine

    arms = [(a, ev) for ev in ("classical", "nnue") for a in JARS]
    with ThreadPoolExecutor(4) as pool:
        results = [x for mine in pool.map(run, arms) for x in mine]

    proven = {}
    for x in results:
        if x["c"] == "verified":
            proven.setdefault(x["i"], set()).add(x["first"])
    verdict, local, engines = {}, threading.local(), []

    def judge(key):
        if not hasattr(local, "sf"):
            local.sf = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
            local.sf.configure({"Threads": 1, "Hash": 128})
            engines.append(local.sf)
        verdict[key] = forces_mate(local.sf, by_i[key[0]]["fen"], key[1])

    def mates(i, m):
        return m in proven.get(i, ()) or verdict.get((i, m), False)

    pending = sorted({(x["i"], x["m"]) for x in results if x["m"] not in proven.get(x["i"], ())})
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(judge, pending))
        for x in results:
            x["played"] = mates(x["i"], x["m"])
        dev = {(x["e"], x["i"]): x["played"] for x in results if x["a"] == "dev"}
        again = [x for x in results if x["a"] == "cand" and by_i[x["i"]]["mate"] <= 3 and dev[(x["e"], x["i"])]
                 and not x["played"]]

        def rerun(x):
            engine = Engine(JARS["cand"], x["e"], 64)
            got = parse(engine.search(by_i[x["i"]]["fen"], "go nodes 10000000"))
            engine.close()
            x["again_m"] = got["best"]

        list(pool.map(rerun, again))
        list(pool.map(judge, sorted({(x["i"], x["again_m"]) for x in again
                                     if x["again_m"] not in proven.get(x["i"], ())} - set(verdict))))
        for x in again:
            x["again_played"] = mates(x["i"], x["again_m"])
    for engine in engines:
        engine.quit()
    with open(OUT / f"mates-{k}.jsonl", "w") as f:
        for x in results:
            x.pop("first")
            r = by_i[x["i"]]
            x.update(id=r["id"], mate=r["mate"], set=r["set"])
            f.write(json.dumps(x, separators=(",", ":")) + "\n")
    print(f"shard {k}: {len(rows)} positions, {len(results)} searches, {len(again)} searched again at 10M")


# ---------------------------------------------------------------- audit of the cuts

def game_positions():
    out = []
    for path in sorted(glob.glob(str(DATA / "*manual-games/games/*.pgn"))):
        game = chess.pgn.read_game(open(path))
        board = game.board()
        for ply, move in enumerate(game.mainline_moves(), 1):
            board.push(move)
            if ply in (20, 30, 40, 50) and not board.is_check() and any(board.legal_moves):
                out.append(board.fen())
    return out[:60]


AUDIT = re.compile(r"info string audit k=(\d) d=(\d+) pv=(\d) beta=(-?\d+) cut=(-?\d+) v=(-?\d+)")


def audit(ev, root_depth):
    positions = [("bench31", f) for f in fens("bench31")] + [("middle40", f) for f in fens("middle40")]
    positions += [("game", f) for f in game_positions()]
    assert sum(p[0] == "game" for p in positions) == 60
    with open(OUT / f"audit-{ev}.tsv", "w") as out:
        out.write("mode\tposition\tset\tkind\tdepth\tpv\tbeta\tcut\tv\n")
        for mode, props in (("multicut", []), ("yardstick", [OFF])):
            def work(engine, p):
                return [AUDIT.match(x).groups() for x in engine.search(p[1], f"go depth {root_depth}")
                        if x.startswith("info string audit ")]

            got = pooled(positions, lambda: Engine("lab-jars/cand.jar", ev, 16, [f"-Dlab.audit={mode}", *props]), work)
            for i, rows in enumerate(got):
                for row in rows:
                    out.write("\t".join([mode, str(i), positions[i][0], *row]) + "\n")
            print("done", mode, sum(map(len, got)), "audited cuts", flush=True)
    report(ev)


def share(rows):
    return sum(r["wrong"] for r in rows) / len(rows) if rows else None


def report(ev):
    lines = open(OUT / f"audit-{ev}.tsv").read().splitlines()[1:]
    rows = []
    for x in lines:
        mode, i, name, k, d, pv, beta, cut, v = x.split("\t")
        rows.append({"i": int(i), "k": int(k), "d": int(d), "pv": int(pv), "err": int(beta) - int(v),
                     "wrong": int(v) < int(beta)})
    for k, label in enumerate(("multicut", "nullmove", "rfp")):
        for bucket, lo, hi in (("all", 0, 999), ("1-7", 1, 7), ("8-9", 8, 9), ("10-11", 10, 11), ("12+", 12, 999),
                               ("8+", 8, 999)):
            sel = [r for r in rows if r["k"] == k and lo <= r["d"] <= hi]
            if not sel:
                continue
            errs = sorted(r["err"] for r in sel if r["wrong"])
            q = (lambda p: errs[min(len(errs) - 1, int(p * len(errs)))]) if errs else (lambda p: 0)
            print(f"AUDIT {ev} {label} depth {bucket}: cuts {len(sel)} wrong {len(errs)} share {share(sel):.4f} "
                  f"short of beta median {q(0.5)} p90 {q(0.9)} max {errs[-1] if errs else 0} "
                  f"wrong by 50+ {sum(e >= 50 for e in errs)} 100+ {sum(e >= 100 for e in errs)} "
                  f"200+ {sum(e >= 200 for e in errs)} pv cuts {sum(r['pv'] for r in sel)}")

    def difference(sample):
        mc = [r for r in sample if r["k"] == 0 and r["d"] >= 8]
        null = [r for r in sample if r["k"] == 1 and r["d"] >= 8]
        if not mc or not null:
            return None
        by = {}
        for r in null:
            by.setdefault(r["d"], []).append(r)
        expected = sum(share(by.get(r["d"], null)) for r in mc) / len(mc)
        return share(mc), expected, share(mc) - expected

    point = difference(rows)
    if point is None:
        print(f"RULE_E {ev}: no multicut or no null cut at depth 8 and more")
        return
    groups = {}
    for r in rows:
        groups.setdefault(r["i"], []).append(r)
    keys, rng, draws = sorted(groups), random.Random(1), []
    for _ in range(2000):
        got = difference([r for key in rng.choices(keys, k=len(keys)) for r in groups[key]])
        if got:
            draws.append(got[2])
    draws.sort()
    print(f"RULE_E {ev}: multicut wrong share {point[0]:.4f}, null move at the same depths {point[1]:.4f}, "
          f"difference {point[2]:+.4f} [{draws[int(0.025 * len(draws))]:+.4f}, {draws[int(0.975 * len(draws))]:+.4f}]")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mode = sys.argv[1]
    if mode == "sig":
        sig()
    elif mode == "depth":
        depth(sys.argv[2])
    elif mode == "screen":
        screen(int(sys.argv[2]), int(sys.argv[3]))
    else:
        audit(sys.argv[2], int(sys.argv[3]))
