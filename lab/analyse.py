"""Summaries of the mate cost study. python3 -I analyse.py DIR (the downloaded shard artifacts). Light: stdlib only."""
import collections
import json
import math
import pathlib
import random
import sys

root = pathlib.Path(sys.argv[1])
rows = collections.defaultdict(list)
for f in sorted(root.rglob("*.jsonl")):
    mode, arm, ev, _ = f.stem.split("-")
    rows[mode, arm, ev] += [json.loads(x) for x in f.read_text().split("\n") if x]
EVS, ARMS = ("classical", "nnue"), ("off", "mdp", "noq", "checks", "stop", "prune")
random.seed(1)


def gmean(ratios, n=1000):
    if not ratios:
        return "none"
    logs = [math.log(r) for r in ratios]
    boot = sorted(sum(random.choices(logs, k=len(logs))) / len(logs) for _ in range(n))
    return "%.3f [%.3f, %.3f] n=%d" % (math.exp(sum(logs) / len(logs)), math.exp(boot[int(.025 * n)]),
                                        math.exp(boot[int(.975 * n)]), len(logs))


def found(r):
    return r.get("kind") == "mate" and r["value"] > 0


print("== parity: identical info lines against base (bench31 depth 13 + middle40 depth 12)")
for ev in EVS:
    base = {(r["set"], r["k"]): r for r in rows["parity", "base", ev]}
    off = {(r["set"], r["k"]): r for r in rows["parity", "off", ev]}
    for arm in ARMS:
        cur = rows["parity", arm, ev]
        diff = [r for r in cur if r["lines"] != base[r["set"], r["k"]]["lines"]]
        clean = [r for r in diff if off[r["set"], r["k"]]["done"][-1]["mw"] == 0]
        print(ev, arm, "identical %d of %d; differing with no mate window in the off tree: %d" % (len(cur) - len(diff), len(cur), len(clean)),
              [(r["set"], r["k"], off[r["set"], r["k"]]["done"][-1]["mw"]) for r in diff][:12])
    print(ev, "positions with a real mate window in the off tree:", sum(1 for r in off.values() if r["done"][-1]["mw"]), "of", len(off))

print("== screen at 1,000,000 nodes")
for ev in EVS:
    data = {a: {r["id"]: r for r in rows["screen", a, ev]} for a in ARMS}
    off = data["off"]
    known = [i for i, r in off.items() if r["mate"]]
    for arm in ARMS:
        d = data[arm]
        if not d:
            continue
        f = [i for i in known if found(d[i])]
        gained = [i for i in f if not found(off[i])]
        lost = [i for i in known if found(off[i]) and not found(d[i])]
        short3 = [i for i in known if off[i]["mate"] <= 3]
        print(ev, arm, "rows %d found %d gained %d lost %d; mate<=3 found %d of %d" % (
            len(d), len(f), len(gained), len(lost), sum(found(d[i]) for i in short3), len(short3)))
        print("   distance: exact %d longer %d shorter %d" % (
            sum(d[i]["value"] == d[i]["mate"] for i in f), sum(d[i]["value"] > d[i]["mate"] for i in f),
            sum(d[i]["value"] < d[i]["mate"] for i in f)),
            "shorter:", [(i, d[i]["value"], d[i]["mate"], d[i]["check"]) for i in f if d[i]["value"] < d[i]["mate"]][:6])
        print("   lines:", dict(collections.Counter(d[i]["check"] for i in d if d[i].get("kind") == "mate")))
        print("   lost ids:", [i.split("-row")[0] for i in lost][:30])
        if arm == "off":
            continue
        both = [i for i in known if found(off[i]) and found(d[i])]
        print("   on %d found by both: shorter than off %d, longer than off %d, same move %d, proof depth earlier %d later %d" % (
            len(both), sum(d[i]["value"] < off[i]["value"] for i in both), sum(d[i]["value"] > off[i]["value"] for i in both),
            sum(d[i]["best"] == off[i]["best"] for i in both), sum(d[i]["mate_depth"] < off[i]["mate_depth"] for i in both),
            sum(d[i]["mate_depth"] > off[i]["mate_depth"] for i in both)))
        for key in ("mate_iter_entries", "mate_entries_total"):
            print("   %s / off, gmean:" % key, gmean([d[i][key] / off[i][key] for i in both]),
                  "sum %d vs %d" % (sum(d[i][key] for i in both), sum(off[i][key] for i in both)))
        for k in (2, 3, 4, 5):
            sub = [i for i in both if (off[i]["mate"] == k if k < 5 else off[i]["mate"] >= 5)]
            print("      mate %s%d iteration:" % (">=" if k == 5 else "", k), gmean([d[i]["mate_iter_entries"] / off[i]["mate_iter_entries"] for i in sub]))
        big = [i for i in both if off[i]["mate_iter_entries"] >= 50_000]
        print("      off mate iteration >= 50k entries:", gmean([d[i]["mate_iter_entries"] / off[i]["mate_iter_entries"] for i in big]))
        other = [i for i in d if off[i]["done"] and d[i]["done"] and not off[i]["done"][-1]["mw"]
                 and d[i]["done"][-1]["depth"] == off[i]["done"][-1]["depth"] and d[i]["done"][-1]["entries"] != off[i]["done"][-1]["entries"]]
        print("   searches with no mate window in off but different entries:", len(other), [i.split("-row")[0] for i in other][:8])

print("== after the first mate: go mate 1, two more completed depths")
for ev in EVS:
    data = {a: {r["id"]: r for r in rows["after", a, ev]} for a in ARMS}

    def extra(r):
        d = r.get("done") or []
        k = next((k for k, x in enumerate(d) if abs(x["score"]) >= 99872), None)
        return None if k is None or k + 2 >= len(d) else (d[k + 2]["entries"] - d[k]["entries"])

    for arm in ARMS:
        d = data[arm]
        if not d:
            continue
        print(ev, arm, "positions", len(d), "completed two depths after the mate", sum(extra(r) is not None for r in d.values()))
        if arm != "off":
            ids = [i for i in d if i in data["off"] and extra(d[i]) and extra(data["off"][i])]
            print("   two depths after mate / off:", gmean([extra(d[i]) / extra(data["off"][i]) for i in ids]),
                  "sum %d vs %d" % (sum(extra(d[i]) for i in ids), sum(extra(data["off"][i]) for i in ids)))

print("== named positions")
for ev in EVS:
    for arm in ARMS:
        for r in rows["named", arm, ev]:
            d = r.get("done") or []
            mates = [(x["depth"], x["entries"], x["score"]) for x in d if abs(x["score"]) >= 99872]
            head = "%s %s %s %s" % (ev, arm, r["id"].split("-row")[0], r.get("hash", r.get("limit")))
            if "hash" in r:
                k = next((k for k, x in enumerate(d) if abs(x["score"]) >= 99872), None)
                print(head, "completed depths after mate:", [(x["depth"], x["entries"], 100000 - x["score"] if x["score"] > 0 else -(100000 + x["score"])) for x in d[k:]] if k is not None else ("none", d[-1] if d else None),
                      "before", d[k - 1]["entries"] if k else None, r.get("check"))
            else:
                print(head, r.get("kind"), r.get("value"), "depth", r.get("depth"), "first mate", mates[:1], r.get("best"), r.get("check"))
