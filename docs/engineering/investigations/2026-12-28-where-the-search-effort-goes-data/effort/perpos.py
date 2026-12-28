"""One row per position and evaluator from the three runs.
   python3 lab/perpos.py OUT.md all.jsonl oracle.jsonl late.jsonl"""
import json, sys


def load(f):
    return {(r["set"], r["i"], r["ev"]): r for r in map(json.loads, open(f))}


acc, ora, late = (load(f) for f in sys.argv[2:5])
UNION = ["order", "asp", "nullfail", "pvre", "singIs", "singNot", "redrep", "qrepeat", "lateqLmr", "lateqFull", "allLate4"]


def ratio(r, v, k, base=None):
    if not r or v not in r.get("v", {}):
        return "-"
    num = r["v"][v][k]["tot"]
    den = r["v"][base[0]][base[1]]["tot"] if base else r["tot1"]
    return "%.2f" % (num / den)


with open(sys.argv[1], "w") as o:
    o.write("Union share of each class in percent of all entries (classes overlap), then entries to the same depth as a ratio. "
            "window: perfect window / develop. null: null oracle / develop. order: (window + ordering, pass 3) / perfect window. "
            "lateDeep and late: hindsight late-quiet pruning, pass 3 / pass 1, both with aspiration off. qtt: union share under "
            "quiescence nodes a table bound would answer.\n\n")
    head = ["set", "pos", "eval", "D", "entries", "q%"] + [c + "%" for c in UNION] + ["qtt%", "window", "null", "order", "lateDeep", "late"]
    o.write("| " + " | ".join(head) + " |\n" + "|---" * len(head) + "|\n")
    for key in sorted(k for k in acc if k[:2] != ("bench31", 0)):  # see summarize.py
        a = acc[key]["passes"][0]
        x, y = ora.get(key), late.get(key)
        dev = y["v"]["dev"][0] if y and "dev" in y.get("v", {}) else None
        row = [key[0], str(key[1]), key[2], str(acc[key]["D"]), str(a["tot"]), "%.0f" % (100 * a.get("q", 0) / a["tot"])]
        row += ["%.1f" % (100 * a.get("incl." + c, 0) / a["tot"]) for c in UNION]
        row += ["%.1f" % (100 * dev.get("incl.qtt", 0) / dev["tot"]) if dev else "-",
                ratio(x, "asp", 1), ratio(x, "null", 1), ratio(x, "aspOrder", 2, ("asp", 1)),
                ratio(y, "lateDeep", 2, ("lateDeep", 0)), ratio(y, "late", 2, ("late", 0))]
        o.write("| " + " | ".join(row) + " |\n")
