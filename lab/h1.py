"""ProbCut study. One thread per engine, fixed depth or node limit, new game before each position.
python3 lab/h1.py sig | screen K N | audit classical|nnue
Arms of one instrumented jar (lab-jars/cand.jar): dev = key off, pc200 = the candidate, pc320 = the alternative."""
import json
import math
import random
import subprocess
import sys

import chess

import f1

OUT = f1.OUT
ROOT = f1.ROOT
OFF = "-Dvex.off=probcut"
ARMS = {"dev": [OFF], "pc200": [], "pc320": ["-Dlab.pcm=320"]}
EVALS = ("classical", "nnue")


def engine(e, props, hash_mb=64):
    return f1.Engine("dev", 0, e, hash_mb=hash_mb, extra=props)


def fens(name):
    return [x for x in (ROOT / "lab" / f"{name}.fens").read_text().split("\n") if x.strip()]


# ---------------------------------------------------------------- key off identity and calls to a fixed depth

def sig():
    OUT.mkdir(exist_ok=True)
    jobs = []
    for ev in EVALS:
        for name, d in (("bench31", 13), ("middle40", 12)):
            for label, jar, props in (("base", "base", []), ("pureoff", "pure", [OFF]), ("laboff", "cand", [OFF]),
                                      ("pure", "pure", []), ("lab", "cand", [])):
                jobs.append((ev, name, d, label, jar, props))

    def run(job):
        ev, name, d, label, jar, props = job
        subprocess.run(["python3", "lab/sig.py", f"lab-jars/{jar}.jar", f1.NET if ev == "nnue" else ev,
                        f"lab/{name}.fens", str(d), f"lab-out/sig-{ev}-{name}-{label}.json", *props],
                       check=True, stdout=subprocess.DEVNULL)

    f1.parallel(jobs, run)
    for ev in EVALS:
        for name in ("bench31", "middle40"):
            rows = {x: json.load(open(OUT / f"sig-{ev}-{name}-{x}.json")) for x in ("base", "pureoff", "laboff", "pure", "lab")}
            for a, b in (("pureoff", "base"), ("laboff", "base"), ("lab", "pure")):
                same = sum(x["lines"] == y["lines"] for x, y in zip(rows[a], rows[b]))
                print(f"SIG {ev} {name}: {a} identical to {b} on {same} of {len(rows[b])}")

    calls, moves = {}, {}

    def count(job):
        arm, ev = job
        p = engine(ev, ARMS[arm] + ["-Dlab.count=true"], hash_mb=16)
        for name, d in (("bench31", 13), ("middle40", 12)):
            for i, fen in enumerate(fens(name)):
                lines = p.search(fen, f"go depth {d} nodes 2000000000")
                hit = [x for x in lines if x.startswith(f"info string lab depth {d} entries ")]
                calls[(arm, ev, name, i)] = int(hit[-1].split()[6])
                moves[(arm, ev, name, i)] = f1.parse(lines)["best"]
        p.close()

    f1.parallel([(a, ev) for ev in EVALS for a in ARMS], count)
    json.dump([{"arm": a, "e": e, "set": s, "i": i, "calls": c, "best": moves[(a, e, s, i)]}
               for (a, e, s, i), c in sorted(calls.items())], open(OUT / "calls.json", "w"), separators=(",", ":"))
    rng = random.Random(1)
    for ev in EVALS:
        for arm in ("pc200", "pc320"):
            for label, names in (("bench31", ("bench31",)), ("middle40", ("middle40",)), ("all71", ("bench31", "middle40"))):
                keys = [k for k in calls if k[0] == arm and k[1] == ev and k[2] in names]
                ratios = [calls[k] / calls[("dev", *k[1:])] for k in keys]
                total = sum(calls[k] for k in keys) / sum(calls[("dev", *k[1:])] for k in keys)
                changed = sum(moves[k] != moves[("dev", *k[1:])] for k in keys)
                print(f"CALLS {ev} {arm} {label} | n {len(ratios)} | gm (95%) {f1.geomean(ratios, rng, 10000)} | "
                      f"total {total:.3f} | moves changed {changed}")


# ---------------------------------------------------------------- mate screen

def screen(k, n):
    rows = f1.positions()[k::n]
    by_i = {r["i"]: r for r in rows}
    results = []

    def run(job):
        arm, e = job
        p = engine(e, ARMS[arm])
        for r in rows:
            got = f1.parse(p.search(r["fen"], "go nodes 1000000 movetime 60000"))
            check = f1.step1.check_pv(r["fen"], got)
            results.append({"a": arm, "e": e, "i": r["i"], "k": got["kind"], "v": got["value"], "d": got["depth"],
                            "m": got["best"], "c": check, "first": got["pv"][0] if got["pv"] else None})
        p.close()
        print(f"done {arm} {e}", flush=True)

    f1.parallel([(a, e) for e in EVALS for a in ARMS], run)

    proven = {}
    for x in results:
        if x["c"] == "verified":
            proven.setdefault(x["i"], set()).add(x["first"])
    verdict = {}
    local = f1.threading.local()
    engines = []

    def judge(key):
        if not hasattr(local, "sf"):
            local.sf = chess.engine.SimpleEngine.popen_uci(f1.STOCKFISH)
            local.sf.configure({"Threads": 1, "Hash": 128})
            engines.append(local.sf)
        verdict[key] = f1.forces_mate(local.sf, by_i[key[0]]["fen"], key[1])

    def mates(i, m):
        return m in proven.get(i, ()) or verdict.get((i, m), False)

    pending = sorted({(x["i"], x["m"]) for x in results if x["m"] not in proven.get(x["i"], ())})
    f1.parallel(pending, judge)
    print(f"stockfish judged {len(pending)} moves, {sum(verdict.values())} of them mate", flush=True)
    for x in results:
        x["played"] = mates(x["i"], x["m"])

    dev = {(x["e"], x["i"]): x["played"] for x in results if x["a"] == "dev"}
    again = [x for x in results if x["a"] != "dev" and by_i[x["i"]]["mate"] <= 3 and dev[(x["e"], x["i"])]
             and not x["played"]]
    for x in again:
        p = engine(x["e"], ARMS[x["a"]])
        got = f1.parse(p.search(by_i[x["i"]]["fen"], "go nodes 10000000 movetime 120000"))
        p.close()
        if got["best"] not in proven.get(x["i"], ()) and (x["i"], got["best"]) not in verdict:
            judge((x["i"], got["best"]))
        x["again_m"], x["again_played"] = got["best"], mates(x["i"], got["best"])
    for sf in engines:
        sf.quit()
    OUT.mkdir(exist_ok=True)
    with open(OUT / f"rows-{k}.jsonl", "w") as f:
        for x in results:
            x.pop("first")
            x["mate"] = by_i[x["i"]]["mate"]
            f.write(json.dumps(x, separators=(",", ":")) + "\n")
    print(f"shard {k}: {len(rows)} positions, {len(results)} searches, {len(again)} searched again at 10M")


# ---------------------------------------------------------------- audit of the cuts

RULES = ("probcut", "nmp", "rfp")
VERIFY_OFF = ("-Dvex.off=probcut", "-Dvex.off=probcut,nmp", "-Dvex.off=probcut,rfp")


def game_positions():
    """60 positions from develop against itself (classical, 20,000 nodes a move), so both evaluators audit the same."""
    book = (ROOT / "docs/architecture/research/release-strength-sprt-v0.5.7-v0.6.0/openings-v1.epd")
    lines = [x for x in book.read_text().split("\n") if x.strip()]
    picks = list(enumerate(random.Random(20261228).sample(lines, 60)))
    out = {}

    def play(job):
        i, line = job
        start = " ".join(line.split()[:4]) + " 0 1"
        board = chess.Board(start)
        p = engine("classical", [OFF], hash_mb=16)
        for _ in range((24, 32, 40, 48)[i % 4]):
            if board.is_game_over(claim_draw=True):
                break
            moves = " ".join(m.uci() for m in board.move_stack)
            p.send(f"position fen {start}" + (f" moves {moves}" if moves else ""))
            p.send("go nodes 20000")
            board.push_uci(p.until("bestmove")[-1].split()[1])
        p.close()
        while board.move_stack and (board.is_check() or board.is_game_over(claim_draw=True)):
            board.pop()
        out[i] = board.fen()

    f1.parallel(picks, play)
    return [out[i] for i in range(60)]


def parse_lab(lines):
    """The counters and samples printed after the last completed iteration."""
    heads = [i for i, x in enumerate(lines) if x.startswith("info string lab depth ")]
    block = lines[heads[-1]:]
    head = block[0].split()
    got = {"entries": int(head[6]), "topfailed": int(head[8]), "topcut": int(head[10]), "pc": {}, "seen": {}, "fen": []}
    for x in block:
        t = x.split()
        if x.startswith("info string labpc "):
            got["pc"][int(t[3])] = [int(v) for v in t[4:10]]
        elif x.startswith("info string labseen "):
            got["seen"][(int(t[3]), int(t[4]))] = int(t[5])
        elif x.startswith("info string labfen "):
            got["fen"].append((int(t[3]), int(t[4]), int(t[5]), int(t[6]), int(t[7]), " ".join(t[8:])))
    return got


def audit(e):
    OUT.mkdir(exist_ok=True)
    positions = [("bench31", f, 13) for f in fens("bench31")] + [("middle40", f, 12) for f in fens("middle40")]
    positions += [("games60", f, 12) for f in game_positions()]
    (OUT / "games60.fens").write_text("\n".join(f for s, f, _ in positions if s == "games60") + "\n")
    report = {}

    def sample(job):
        arm, todo = job
        p = engine(e, ARMS[arm] + ["-Dlab.count=true", "-Dlab.audit=true"])
        for i, (name, fen, d) in todo:
            report[(arm, i)] = parse_lab(p.search(fen, f"go depth {d} nodes 2000000000"))
        p.close()

    indexed = list(enumerate(positions))
    f1.parallel([(a, indexed[k::2]) for a in ("dev", "pc200", "pc320") for k in range(2)], sample)

    # ProbCut cuts come from the two candidate arms, null move and reverse futility cuts from develop.
    todo = []
    for (arm, i), r in sorted(report.items()):
        for rule, d, beta, value, ply, fen in r["fen"]:
            if d >= 5 and (rule == 0) == (arm != "dev"):
                todo.append({"arm": arm, "pos": i, "rule": rule, "d": d, "beta": beta, "value": value, "ply": ply, "fen": fen})
    print(f"{len(todo)} cuts to verify", flush=True)

    def verify(job):
        rule, items = job
        p = engine(e, [VERIFY_OFF[rule]])
        for x in items:
            got = f1.parse(p.search(x["fen"], f"go depth {x['d']} nodes 2000000000"))
            x["kind"], x["score"], x["reached"] = got["kind"], got["value"], got["depth"]
        p.close()

    f1.parallel([(rule, [x for x in todo if x["rule"] == rule][k::4]) for rule in range(3) for k in range(4)], verify)

    done = [x for x in todo if x["kind"]]
    print(f"verified {len(done)} of {len(todo)} (the rest ended without a score)")
    for x in done:
        x["wrong"] = x["score"] < 0 if x["kind"] == "mate" else x["score"] < x["beta"]
    json.dump(done, open(OUT / f"audit-{e}.json", "w"), separators=(",", ":"))
    json.dump([{"arm": a, "pos": i, "set": positions[i][0], "entries": r["entries"], "topfailed": r["topfailed"],
                "topcut": r["topcut"], "pc": r["pc"], "seen": [[k[0], k[1], v] for k, v in r["seen"].items()]}
               for (a, i), r in report.items()], open(OUT / f"counters-{e}.json", "w"), separators=(",", ":"))

    rng = random.Random(1)
    n = len(positions)
    for arm in ("pc200", "pc320"):
        total = [0] * 6
        by_depth = {}
        for i in range(n):
            for d, v in report[(arm, i)]["pc"].items():
                row = by_depth.setdefault(d, [0] * 6)
                for k in range(6):
                    row[k] += v[k]
                    total[k] += v[k]
        entries = sum(report[(arm, i)]["entries"] for i in range(n))
        failed = sum(report[(arm, i)]["topfailed"] for i in range(n))
        cut = sum(report[(arm, i)]["topcut"] for i in range(n))
        print(f"RULE {e} {arm}: reached {total[0]} denied-by-table {total[1]} tried {total[2]} moves {total[3]} "
              f"reduced-searches {total[4]} cuts {total[5]} | calls {entries}, in failed outermost tries {failed} "
              f"({failed / entries:.1%}), in cutting ones {cut} ({cut / entries:.1%})")
        for d in sorted(by_depth):
            print(f"RULE {e} {arm} depth {d}: reached, denied, tried, moves, searches, cuts {by_depth[d]}")

        # Per position: cuts of each rule at each depth, and the audited and wrong samples.
        cuts = [{} for _ in range(n)]
        seen = [{} for _ in range(n)]
        for i in range(n):
            for source in (arm, "dev"):
                for (rule, d), v in report[(source, i)]["seen"].items():
                    if (rule == 0) == (source == arm):
                        seen[i][(rule, d)] = v
        for x in done:
            if x["rule"] == 0 and x["arm"] != arm:
                continue
            row = cuts[x["pos"]].setdefault((x["rule"], x["d"]), [0, 0])
            row[0] += 1
            row[1] += x["wrong"]

        def rates(picks):
            a, w = {}, {}
            for i in picks:
                for key, (m, bad) in cuts[i].items():
                    row = a.setdefault(key, [0, 0])
                    row[0] += m
                    row[1] += bad
                for key, v in seen[i].items():
                    w[key] = w.get(key, 0) + v
            return a, w

        def matched(picks, other):
            a, w = rates(picks)
            depths = [d for (rule, d) in a if rule == 0 and (other, d) in a]
            weight = sum(w.get((0, d), 0) for d in depths)
            if not weight:
                return None
            mine = sum(w.get((0, d), 0) * a[(0, d)][1] / a[(0, d)][0] for d in depths) / weight
            theirs = sum(w.get((0, d), 0) * a[(other, d)][1] / a[(other, d)][0] for d in depths) / weight
            return mine, theirs

        draws = [rng.choices(range(n), k=n) for _ in range(2000)]
        for other in (1, 2):
            point = matched(range(n), other)
            if point is None:
                print(f"AUDIT {e} {arm} against {RULES[other]}: no common depth")
                continue
            diffs = sorted(m[0] - m[1] for m in (matched(p, other) for p in draws) if m)
            print(f"AUDIT {e} {arm} against {RULES[other]}: depth matched wrong-cut rate {point[0]:.3%} against "
                  f"{point[1]:.3%}, difference {point[0] - point[1]:+.3%} "
                  f"[{diffs[int(0.025 * len(diffs))]:+.3%}, {diffs[int(0.975 * len(diffs))]:+.3%}]")
        a, w = rates(range(n))
        for rule, d in sorted(a):
            m, bad = a[(rule, d)]
            print(f"AUDITD {e} {arm} {RULES[rule]} depth {d}: audited {m} wrong {bad} ({bad / m:.1%}), cuts in the run {w.get((rule, d), 0)}")
        for rule in range(3):
            mine = [x for x in done if x["rule"] == rule and (rule != 0 or x["arm"] == arm)]
            gaps = sorted(x["beta"] - x["score"] for x in mine if x["wrong"] and x["kind"] == "cp")
            mated = sum(x["wrong"] and x["kind"] == "mate" for x in mine)
            q = [gaps[int(f * (len(gaps) - 1))] for f in (0.25, 0.5, 0.75, 0.9, 1)] if gaps else []
            print(f"GAP {e} {arm} {RULES[rule]}: audited {len(mine)} wrong {sum(x['wrong'] for x in mine)} "
                  f"(mated {mated}), cp below beta at quartiles, 90% and max {q}")


# ---------------------------------------------------------------- singular extensions, key off against key on

def singular():
    got = {}

    def run(job):
        arm, ev = job
        p = engine(ev, ARMS[arm] + ["-Dlab.count=true"], hash_mb=16)
        for name, d in (("bench31", 13), ("middle40", 12)):
            for i, fen in enumerate(fens(name)):
                lines = p.search(fen, f"go depth {d} nodes 2000000000")
                hit = [x for x in lines if x.startswith(f"info string lab depth {d} entries ")]
                got[(arm, ev, name, i)] = int(hit[-1].split()[12])
        p.close()

    f1.parallel([(a, ev) for ev in EVALS for a in ("dev", "pc200")], run)
    for ev in EVALS:
        for name in ("bench31", "middle40"):
            keys = [k for k in got if k[0] == "pc200" and k[1] == ev and k[2] == name]
            on = [got[k] for k in keys]
            off = [got[("dev", *k[1:])] for k in keys]
            print(f"SINGULAR {ev} {name}: extensions key off {sum(off)}, key on {sum(on)} | positions with any: "
                  f"off {sum(x > 0 for x in off)}, on {sum(x > 0 for x in on)} of {len(keys)} | fewer {sum(a < b for a, b in zip(on, off))} "
                  f"more {sum(a > b for a, b in zip(on, off))}")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "singular":
        singular()
    elif mode == "sig":
        sig()
    elif mode == "screen":
        screen(int(sys.argv[2]), int(sys.argv[3]))
    else:
        audit(sys.argv[2])
