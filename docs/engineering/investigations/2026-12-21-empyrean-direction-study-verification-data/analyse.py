#!/usr/bin/env python3
"""Tables of the verification from search-records.zip, bench-fused.json and bench-width.json. Runs no search.

usage: analyse.py   (from this folder)
"""
import json
import statistics
import zipfile
from math import comb

BASE = "empyrean-1"


def mcnemar(gain, loss):
    n = gain + loss
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(gain, loss) + 1)) / 2 ** n) if n else 1.0


def paired(base, other, ok):
    gain = sum(ok(y) and not ok(x) for x, y in zip(base, other))
    loss = sum(ok(x) and not ok(y) for x, y in zip(base, other))
    return f"+{gain}/-{loss} p={mcnemar(gain, loss):.3f}"


def proven(x):
    return bool(x["score"]) and x["score"][0] == "mate" and x["score"][1] > 0


def mates(z):
    runs = {(r["network"].removesuffix(".nnue"), r["budget"]): r["rows"] for r in json.loads(z.read("mates.json"))}
    for (net, budget), rows in runs.items():
        base = runs[BASE, budget]
        longer = sum(x["score"][1] > x["m"] for x in rows if proven(x))
        shorter = sum(x["score"][1] < x["m"] for x in rows if proven(x))
        line = (f"{net:11s} {budget:>9,} nodes: proven {sum(map(proven, rows))} (longer than exact {longer}, shorter {shorter}), "
                f"solution move {sum(x['solution'] for x in rows)}")
        if net != BASE:
            line += f"; against {BASE}: proven {paired(base, rows, proven)}, move {paired(base, rows, lambda x: x['solution'])}"
        print(line)


def outcomes(z, kind):
    runs = {n: json.loads(z.read(f"outcome-{kind}-{n}.json"))["rows"] for n in (BASE, "s0a", "s512_base")}
    for net, rows in runs.items():
        for wdl, name in ((1, "won"), (0, "drawn")):
            r = [x for x in rows if x["wdl"] == wdl]
            scored = [x for x in r if x["score"]]
            passes = [(x["score"][1] > 0 if wdl else x["score"][0] == "cp" and abs(x["score"][1]) <= 100) for x in scored]
            line = (f"{kind:10s} {net:11s} {name:5s} n {len(r)}: result kept {sum(x['ok'] for x in r)}; score rule passes {sum(passes)}, "
                    f"fails with a correct move {sum(x['ok'] and not p for x, p in zip(scored, passes))}, "
                    f"passes with a wrong move {sum(p and not x['ok'] for x, p in zip(scored, passes))}")
            if net != BASE:
                line += "; against " + BASE + " " + paired([x for x in runs[BASE] if x["wdl"] == wdl], r, lambda x: x["ok"])
            print(line)


def bench(path, base):
    runs = json.load(open(path))
    for name in runs[0]:
        ratio = [r[name]["ms"] / r[base(name)]["ms"] for r in runs]
        same = runs[0][name]["per"] == runs[0][base(name)]["per"]
        print(f"{path} {name:9s} median {statistics.median(r[name]['ms'] for r in runs):7.0f} ms, nodes {runs[0][name]['nodes']:,}, against "
              f"{base(name)}: {statistics.median(ratio):.3f} [{min(ratio):.3f} to {max(ratio):.3f}], same 31 node counts {same}")


if __name__ == "__main__":
    with zipfile.ZipFile("search-records.zip") as records:
        mates(records)
        for kind in ("production", "raw"):
            outcomes(records, kind)
    bench("bench-fused.json", lambda n: n.replace("-dev", "-pre"))
    bench("bench-fused.json", lambda n: "e1-" + n.split("-")[1])
    bench("bench-width.json", lambda n: "w256")
