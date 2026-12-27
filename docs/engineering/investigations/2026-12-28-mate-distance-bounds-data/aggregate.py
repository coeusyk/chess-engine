"""Joins the shards, prints the tables of the record and writes one compact table per set.
   python3 aggregate.py RESULTSDIR OUTDIR
"Found": the last completed depth reports a mate for the side to move. "Plays": the move returned is the first move of a
mate that some arm reported for that position (the verifier's measure, which also counts an unfinished iteration)."""
import collections
import glob
import json
import math
import pathlib
import random
import sys

src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
rows = [json.loads(line) for p in glob.glob(f"{src}/**/*.jsonl", recursive=True) if "shorter" not in p
        for line in open(p) if line.strip()]
by = collections.defaultdict(dict)
for r in rows:
    by[r["set"], r["ev"], r["arm"]][r["id"]] = r
EVALS, ARMS = ("classical", "nnue"), ("base-i", "node-i", "both-i")


def geo(pairs):
    """Geometric mean of b/a with a 95 percent bootstrap interval over positions."""
    logs = [math.log(b / a) for a, b in pairs if a > 0 and b > 0]
    if not logs:
        return "none"
    rnd = random.Random(1)
    boot = sorted(sum(rnd.choices(logs, k=len(logs))) / len(logs) for _ in range(2000))
    return "%.3f [%.3f, %.3f] n=%d" % (math.exp(sum(logs) / len(logs)), math.exp(boot[50]), math.exp(boot[1949]), len(logs))


print("== parity: bench31 at depth 13 and middle40 at depth 12")
for ev in EVALS:
    a = {x: by["parity", ev, x] for x in ("base", "off", "on", "base-i", "both-i")}
    ids = sorted(a["base"])
    same = lambda x, y, sel: sum(a[x][i]["h"] == a[y][i]["h"] for i in sel)
    quiet = [i for i in ids if a["base-i"][i]["mw"] == 0]
    other = [i for i in ids if i not in quiet]
    print(f"{ev}: {len(ids)} positions. switch off = develop {same('off', 'base', ids)}. counts jar = plain jar: "
          f"develop {same('base-i', 'base', ids)}, both {same('both-i', 'on', ids)}")
    print(f"  develop tree without a mate window: {len(quiet)}, identical with the bounds {same('on', 'base', quiet)}. "
          f"with a mate window: {len(other)}, identical {same('on', 'base', other)}")
    total = {x: sum(a[x][i]["entries"] for i in ids) for x in ("base-i", "both-i")}
    print("  calls, both/develop: sum %.3f, geometric mean %s" % (
        total["both-i"] / total["base-i"], geo([(a["base-i"][i]["entries"], a["both-i"][i]["entries"]) for i in ids])))
    for x in ("base-i", "both-i"):
        print(f"  {x}: correction history writes {sum(a[x][i]['cw'] for i in ids)}, of a mate value "
              f"{sum(a[x][i]['mc'] for i in ids)}")


def found(r):
    return r.get("value", 0) > 0


for name in ("screen", "heldout"):
    table = {}
    for ev in EVALS:
        arm = {x: by[name, ev, x] for x in ARMS}
        known = [i for i in arm["base-i"] if arm["base-i"][i]["mate"]]
        win = collections.defaultdict(set)
        for x in ARMS:
            for i, r in arm[x].items():
                if found(r) and r.get("pv0"):
                    win[i].add(r["pv0"])
        plays = lambda x, i: arm[x][i]["best"] in win[i]
        short = [i for i in known if arm["base-i"][i]["mate"] <= 3]
        print(f"== {name}, {ev}: {len(arm['base-i'])} positions, {len(known)} known mates, {len(short)} in 3 or less, "
              "1,000,000 calls, Hash 64")
        for x in ARMS:
            a, base = arm[x], arm["base-i"]
            got = [i for i in known if found(a[i])]
            dist = collections.Counter("exact" if a[i]["value"] == a[i]["mate"] else
                                       "longer" if a[i]["value"] > a[i]["mate"] else "shorter" for i in got)
            checks = collections.Counter(r["check"] for r in a.values() if "check" in r)
            print(f"  {x}: found {len(got)}, in 3 or less {sum(found(a[i]) for i in short)}, gained "
                  f"{sum(found(a[i]) and not found(base[i]) for i in known)}, lost "
                  f"{sum(found(base[i]) and not found(a[i]) for i in known)} | exact {dist['exact']}, longer "
                  f"{dist['longer']} ({100 * dist['longer'] / max(1, len(got)):.2f} percent), shorter {dist['shorter']} | "
                  f"lines {dict(sorted(checks.items()))}")
            print(f"      plays {sum(plays(x, i) for i in known)}, gained "
                  f"{sum(plays(x, i) and not plays('base-i', i) for i in known)}, lost "
                  f"{sum(plays('base-i', i) and not plays(x, i) for i in known)}")
            if x != "base-i":
                both = [i for i in known if found(a[i]) and found(base[i])]
                print(f"      on the {len(both)} both report: longer {sum(a[i]['value'] > a[i]['mate'] for i in both)} "
                      f"against {sum(base[i]['value'] > base[i]['mate'] for i in both)} on develop; mate iteration calls "
                      f"{geo([(base[i]['mate_iter'], a[i]['mate_iter']) for i in both])}")
                print("      in 3 or less, reported by develop and not here:",
                      [i for i in short if found(base[i]) and not found(a[i])])
                for i in [i for i in known if found(base[i]) and not found(a[i])]:
                    print(f"      lost {i} mate {base[i]['mate']} develop {base[i]['value']} best {base[i]['best']} "
                          f"here {a[i]['best']} plays {plays(x, i)}")
            print(f"      correction history writes {sum(r.get('cw', 0) for r in a.values())}, of a mate value "
                  f"{sum(r.get('mc', 0) for r in a.values())}")
        for i, r in arm["base-i"].items():
            cells = table.setdefault(i, [str(r["mate"] or "-")])
            for x in ARMS:
                s = arm[x][i]
                cells.append(",".join([str(s.get("value", "-")), str(int(plays(x, i))), s.get("check", "-")[0],
                                       str(s.get("mate_iter", "-"))]))
    with open(dst / f"{name}.tsv", "w") as out:
        out.write("# id, mate in the file, then per evaluator and arm: reported mate, plays, line check "
                  "(v verified, t truncated), calls of the mate iteration\n")
        out.write("\t".join(["id", "mate"] + [f"{ev}:{x}" for ev in EVALS for x in ARMS]) + "\n")
        for i, cells in table.items():
            out.write("\t".join([i] + cells) + "\n")

print("== move bound keep rule, held out: both against the node bound alone")
for ev in EVALS:
    arm = {x: by["heldout", ev, x] for x in ARMS}
    known = [i for i in arm["base-i"] if arm["base-i"][i]["mate"]]
    win = collections.defaultdict(set)
    for x in ARMS:
        for i, r in arm[x].items():
            if found(r) and r.get("pv0"):
                win[i].add(r["pv0"])
    plays = lambda x, i: arm[x][i]["best"] in win[i]
    ids = [i for i in known if found(arm["node-i"][i]) and found(arm["both-i"][i])]
    print(f"  {ev}: mate iteration calls {geo([(arm['node-i'][i]['mate_iter'], arm['both-i'][i]['mate_iter']) for i in ids])}; "
          f"moves played gained {sum(plays('both-i', i) and not plays('node-i', i) for i in known)}, lost "
          f"{sum(plays('node-i', i) and not plays('both-i', i) for i in known)}")

print("== mating-threat leaf extension off (diagnostic), screen, 1,000,000 calls")
for ev in EVALS:
    for x, y in (("base-i", "base-noext-i"), ("both-i", "both-noext-i"), ("base-noext-i", "both-noext-i")):
        a, b = by["screen", ev, x], by["screen", ev, y]
        known = [i for i in a if a[i]["mate"]]
        ids = [i for i in known if found(a[i]) and found(b[i])]
        longer = lambda s: sum(found(s[i]) and s[i]["value"] > s[i]["mate"] for i in known)
        print(f"  {ev} {y} against {x}: found {sum(found(b[i]) for i in known)} against {sum(found(a[i]) for i in known)}, "
              f"gained {sum(found(b[i]) and not found(a[i]) for i in known)}, lost "
              f"{sum(found(a[i]) and not found(b[i]) for i in known)}, longer {longer(b)} against {longer(a)}; "
              f"mate iteration calls {geo([(a[i]['mate_iter'], b[i]['mate_iter']) for i in ids])}")
    for x, y in (("base-i", "base-noext-i"), ("both-i", "both-noext-i"), ("base-noext-i", "both-noext-i")):
        a, b = by["after", ev, x], by["after", ev, y]
        ids = [i for i in a if len(a[i]["entries"]) == 3 and len(b[i]["entries"]) == 3]
        print(f"  {ev} after the first mate, {y} against {x}: completed {sum(len(r['entries']) == 3 for r in b.values())} "
              f"against {sum(len(r['entries']) == 3 for r in a.values())}; calls of the two depths "
              f"{geo([(a[i]['entries'][2] - a[i]['entries'][0], b[i]['entries'][2] - b[i]['entries'][0]) for i in ids])}")
    for x in ("base-noext-i", "both-noext-i"):
        for i, r in sorted(by["named", ev, x].items()):
            print(f"  {ev} {x} {i}: first mate at depth {r['found']}, calls {r['entries']}, mate {r['mates']}")

print("== go mate 1 on every 8th mate of 3 or more: calls of the two depths after the first mate")
with open(dst / "after.tsv", "w") as out:
    out.write("set\tev\tarm\tid\tmate\tfirst_mate_depth\tcumulative_calls_from_it\treported\n")
    for ev in EVALS:
        arm = {x: by["after", ev, x] for x in ARMS}
        done = lambda x, i: len(arm[x][i]["entries"]) == 3
        for x in ARMS:
            for i, r in arm[x].items():
                out.write(f"after\t{ev}\t{x}\t{i}\t{r['mate']}\t{r['found']}\t{r['entries']}\t{r['mates']}\n")
        for x in ("node-i", "both-i"):
            ids = [i for i in arm[x] if done(x, i) and done("base-i", i)]
            ratio = geo([(arm["base-i"][i]["entries"][2] - arm["base-i"][i]["entries"][0],
                          arm[x][i]["entries"][2] - arm[x][i]["entries"][0]) for i in ids])
            print(f"  {ev} {x}: completed {sum(done(x, i) for i in arm[x])} of {len(arm[x])} (develop "
                  f"{sum(done('base-i', i) for i in arm[x])}), ratio over {len(ids)} {ratio}")
    print("== named positions: cumulative calls at each depth from the first mate, and the mate reported")
    for ev in EVALS:
        for x in ARMS:
            for i, r in sorted(by["named", ev, x].items()):
                out.write(f"named\t{ev}\t{x}\t{i}\t-\t{r['found']}\t{r['entries']}\t{r['mates']}\n")
                print(f"  {ev} {x} {i}: first mate at depth {r['found']}, calls {r['entries']}, mate {r['mates']}")

print("== mates reported shorter than the file")
for p in glob.glob(f"{src}/**/shorter.jsonl", recursive=True):
    for line in open(p):
        print(" ", line.strip())
