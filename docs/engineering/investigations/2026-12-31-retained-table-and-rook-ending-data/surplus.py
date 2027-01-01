"""Task 6, first prediction: are deeper old scores higher for the attacker than a search of the asked depth?

    surplus.py log N          repeat the first N games of the candidate of seed 2, the exact old scores that end a node go to tt/surplus/log.tsv
    surplus.py check K        K deeper and K equal ones, drawn at random: fresh searches from an empty table to the asked and to the stored depth
    surplus.py report
"""
import json
import random
import statistics as st
import sys

import lab

D = lab.HERE / "tt/surplus"


def log(n):
    D.mkdir(parents=True, exist_ok=True)
    games = [r for r in map(json.loads, open("pop-kbbk2.jsonl")) if r["jar"] == "new" and r["off"] == ""][:int(n)]
    for g in games:
        with lab.engine("tt5", "", False, (f"-Ddiag.log={D / 'log.tsv'}",)) as vex:
            for k in range(0, len(g["moves"]), 2):
                assert vex.search(g["fen"], g["moves"][:k], lab.ea.VEX_NODES)["move"] == g["moves"][k], "the log changes the search"
    print("games", len(games), "rows", sum(1 for _ in open(D / "log.tsv")))


def fresh(vex, fen, depth):
    vex.uci.send("ucinewgame")
    vex.uci.send("position fen " + fen)
    vex.uci.send(f"go depth {depth}")
    lines, _ = vex.uci.read_until(lambda s: s.startswith("bestmove"), 120)
    kind, value = [s for s in lines if " score " in s and " pv " in s][-1].split(" score ")[1].split()[:2]
    return int(value) if kind == "cp" else None


def check(k):
    rows = [l.rstrip("\n").split("\t") for l in open(D / "log.tsv")]
    rows = [{"fen": r[0], "stored": int(r[1]), "asked": int(r[2]), "old": int(r[3]), "age": int(r[4]), "ply": int(r[5])} for r in rows]
    rows = [r for r in rows if r["asked"] >= 1 and abs(r["old"]) < 20000 and r["stored"] <= 14]
    rng, out = random.Random(7), []
    with lab.engine("new", "", False) as vex:
        for name, keep in (("deeper", lambda r: r["stored"] > r["asked"]), ("equal", lambda r: r["stored"] == r["asked"])):
            pool = {(r["fen"], r["stored"], r["asked"]): r for r in rows if keep(r)}
            for r in rng.sample(sorted(pool.values(), key=lambda r: (r["fen"], r["stored"], r["asked"])), min(int(k), len(pool))):
                sign = 1 if " w " in r["fen"] else -1
                a = fresh(vex, r["fen"], r["asked"])
                s = a if r["stored"] == r["asked"] else fresh(vex, r["fen"], r["stored"])
                out.append({**r, "class": name, "old_attacker": sign * r["old"], "fresh_asked": None if a is None else sign * a, "fresh_stored": None if s is None else sign * s})
    (D / "check.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))
    print("rows", len(rows), "deeper", sum(r["stored"] > r["asked"] for r in rows), "equal", sum(r["stored"] == r["asked"] for r in rows))


def report():
    R = [json.loads(l) for l in open(D / "check.jsonl")]
    for name in ("deeper", "equal"):
        g = [r for r in R if r["class"] == name]
        u = [r for r in g if r["fresh_asked"] is not None and r["fresh_stored"] is not None]
        for what, f in (("old minus fresh at the asked depth", lambda r: r["old_attacker"] - r["fresh_asked"]), ("old minus fresh at the stored depth", lambda r: r["old_attacker"] - r["fresh_stored"])):
            d = [f(r) for r in u]
            h = 1.96 * st.stdev(d) / len(d) ** .5
            print(f"{name:7s} n {len(d)} (mates left out {len(g) - len(u)}), {what}: mean {st.mean(d):+.1f} cp [{st.mean(d) - h:+.1f}, {st.mean(d) + h:+.1f}], median {st.median(d):+.0f}, positive {sum(x > 0 for x in d)}, negative {sum(x < 0 for x in d)}, stored {st.mean(r['stored'] for r in u):.1f} asked {st.mean(r['asked'] for r in u):.1f}")


if __name__ == "__main__":
    {"log": log, "check": check, "report": report}[sys.argv[1]](*sys.argv[2:])
