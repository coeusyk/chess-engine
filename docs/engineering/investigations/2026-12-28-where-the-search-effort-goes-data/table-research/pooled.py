"""Call ratios pooled over hash sizes and evaluators, bootstrap over positions. python3 pooled.py DIR [DIR...]"""
import glob, json, math, random, sys

rows = [json.loads(l) for d in sys.argv[1:] for f in glob.glob(d + "/**/study-*.jsonl", recursive=True) for l in open(f)]
random.seed(1)
for budget, size in sorted({(r["budget"], r["hash"]) for r in rows}):
    R = [r for r in rows if r["budget"] == budget and r["hash"] == size]
    for v in sorted({v for r in R for v in r["v"] if v != "ref"}):
        out = []
        for label, evs in (("classical", ("classical",)), ("nnue", ("nnue",)), ("both", ("classical", "nnue"))):
            by = {}
            for r in R:
                if r["ev"] in evs and v in r["v"]:
                    by.setdefault(r["fen"], []).append(math.log(r["v"][v]["calls"] / r["v"]["ref"]["calls"]))
            x = [sum(a) / len(a) for a in by.values()]
            s = sorted(sum(random.choices(x, k=len(x))) for _ in range(2000))
            out.append("%s %.3f [%.3f, %.3f] n=%d" % (label, math.exp(sum(x) / len(x)), math.exp(s[50] / len(x)),
                                                      math.exp(s[1949] / len(x)), len(x)))
        print(budget, size, "%-12s" % v, " | ".join(out))
