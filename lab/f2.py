"""Round 2: is a mate missed in round 1 found later or not at all?
python3 lab/f2.py again | gomate
again: every position of lab/again.tsv (develop played the mate at 1,000,000 entries, the arm did not) at 10,000,000
entries and, where still missed, at 100,000,000. gomate: entries and score at every depth on the go mate positions."""
import sys
import threading
from math import comb

import chess
import chess.engine

from f1 import OUT, ROOT, SCORE, STOCKFISH, Engine, forces_mate, parallel, parse, positions, step1


def again():
    cases = [x.split("\t") for x in (ROOT / "lab/again.tsv").read_text().split("\n") if x]
    lock, local, engines, done = threading.Lock(), threading.local(), [], []

    def run(case):
        a, b, e, i, ident, mate, fen, known = case
        known = set(known.split(","))
        found = None
        for nodes in (10_000_000, 100_000_000):
            engine = Engine(a, int(b), e)
            got = parse(engine.search(fen, f"go nodes {nodes} movetime 600000"))
            engine.close()
            mates = got["best"] in known
            if not mates:
                if not hasattr(local, "sf"):
                    local.sf = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
                    local.sf.configure({"Threads": 1, "Hash": 128})
                    engines.append(local.sf)
                mates = forces_mate(local.sf, fen, got["best"])
            if mates:
                found = nodes
                break
        line = (f"AGAIN {a} bound={b} {e} {ident} #{mate} {'found at ' + str(found) if found else 'not at 100M'} "
                f"move {got['best']} score {got['kind']} {got['value']} depth {got['depth']}")
        with lock:
            done.append(line)
        print(line, flush=True)

    parallel(cases, run)
    for engine in engines:
        engine.quit()
    OUT.mkdir(exist_ok=True)
    (OUT / "again.txt").write_text("\n".join(sorted(done)) + "\n")


# The two positions of UciGoMateTest where only a mate longer than the one asked for exists. "go mate 2" goes on past
# that mate, so the depths the test waits for (two further ones) are searched; "go depth" alone stops at it.
GOMATE = [("longer-only-a", "1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1", 13),
          ("longer-only-b", "1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1", 13)]


def gomate():
    out, lock = [], threading.Lock()
    jobs = [(a, b) for a in ("dev", "493", "494", "490", "593", "587", "hist", "razor") for b in (0, 1)]

    def run(arm):
        a, b = arm
        engine = Engine(a, b, "classical", extra=["-Dlab.count=true"])
        for name, fen, depth in GOMATE:
            lines = engine.search(fen, f"go mate 2 depth {depth} nodes 400000000")
            entries, score = {}, {}
            for x in lines:
                if x.startswith("info string lab depth "):
                    entries[int(x.split()[4])] = int(x.split()[-1])
                elif x.startswith("info depth") and SCORE.search(x):
                    kind, value = SCORE.search(x).groups()
                    score[int(x.split()[2])] = (kind, int(value))
            first = next((d for d in sorted(score) if score[d][0] == "mate" and score[d][1] > 0), None)
            after = [entries.get(first + k) for k in (0, 1, 2)] if first else []
            row = f"GOMATE {name} {a} bound={b} first mate depth {first} {score.get(first)} entries at it, +1, +2: {after}"
            with lock:
                out.append(row)
            print(row, flush=True)
        engine.close()

    parallel(jobs, run)
    OUT.mkdir(exist_ok=True)
    (OUT / "gomate.txt").write_text("\n".join(sorted(out)) + "\n")


# The held out rows at 240,000 entries, the budget at which razoring off was first seen to gain mates.
def razor240():
    rows = [r for r in positions() if r["set"] == "held"]
    res, verdict = {}, {}

    def run(arm):
        engine = Engine(arm[0], arm[1], "classical")
        res[arm] = [parse(engine.search(r["fen"], "go nodes 240000 movetime 60000")) for r in rows]
        engine.close()

    parallel([(a, b) for a in ("dev", "razor") for b in (0, 1)], run)
    proven = [{g[i]["pv"][0] for g in res.values() if step1.check_pv(r["fen"], g[i]) == "verified"}
              for i, r in enumerate(rows)]
    sf = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
    sf.configure({"Threads": 4, "Hash": 512})
    for i, r in enumerate(rows):
        for m in {g[i]["best"] for g in res.values()} - proven[i]:
            verdict[(i, m)] = forces_mate(sf, r["fen"], m)
    sf.quit()
    measures = {
        "solved within length": lambda g, i: g[i]["kind"] == "mate" and 0 < g[i]["value"] <= rows[i]["mate"],
        "reported": lambda g, i: g[i]["kind"] == "mate" and g[i]["value"] > 0,
        "played": lambda g, i: g[i]["best"] in proven[i] or verdict.get((i, g[i]["best"]), False)}
    out = []
    for b in (0, 1):
        for name, f in measures.items():
            x = [(f(res[("razor", b)], i), f(res[("dev", b)], i)) for i in range(len(rows))]
            g, lost = sum(1 for m, r in x if m and not r), sum(1 for m, r in x if r and not m)
            n = g + lost
            p = 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(g, lost) + 1)) / 2 ** n)
            out.append(f"RAZOR240 bound={b} {name}: razoring off {sum(m for m, _ in x)} against develop "
                       f"{sum(r for _, r in x)} of {len(rows)} (+{g} -{lost}, p {p:.2g})")
    print("\n".join(out))
    OUT.mkdir(exist_ok=True)
    (OUT / "razor240.txt").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    {"again": again, "gomate": gomate, "razor240": razor240}[sys.argv[1]]()
