"""Joins the shards and prints everything to the job log, because the log is what can be read back.
   python3 aggregate.py RESULTSDIR OUTDIR
"Found": the last completed depth reports a mate for the side to move. "Plays": the move returned is the first move of a
mate that one of the three builds reported for that position and evaluator (also an unfinished iteration). The sign
tests are exact and two-sided on the positions where only one of the two builds has the property.
The registered rules are those of docs/engineering/investigations/2026-12-28-mate-distance-bounds.md."""
import base64
import collections
import glob
import gzip
import hashlib
import json
import math
import pathlib
import random
import sys

src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
EVALS, ARMS, SETS = ("classical", "nnue"), ("base-i", "node-i", "both-i"), ("screen", "heldout")
NAME = {"base-i": "develop", "node-i": "node", "both-i": "both"}
PAIRS = (("both-i", "base-i"), ("node-i", "base-i"), ("both-i", "node-i"))
SIZE = {"screen": 1070, "heldout": 500}

by = collections.defaultdict(dict)
for path in glob.glob(f"{src}/**/*.jsonl", recursive=True):
    if "shorter" not in path and "lab-out-moves" not in path:
        for line in open(path):
            if line.strip():
                r = json.loads(line)
                by[r["set"], r["ev"], r["arm"]][r["id"]] = r
if not by:
    print("no rows of the mate screens in this run")
    sys.exit(0)


def found(r):
    return r.get("value", 0) > 0


def longer(r):
    return found(r) and r["value"] > r["mate"]


def sign_p(a, b):
    """Exact two-sided sign test of a against b."""
    n = a + b
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n)


def geo(pairs):
    """Geometric mean of b/a with a 95 percent bootstrap interval over positions."""
    logs = [math.log(b / a) for a, b in pairs if a > 0 and b > 0]
    if not logs:
        return None, "none"
    rnd = random.Random(1)
    boot = sorted(sum(rnd.choices(logs, k=len(logs))) / len(logs) for _ in range(2000))
    mean = math.exp(sum(logs) / len(logs))
    return mean, "%.3f [%.3f, %.3f] n=%d" % (mean, math.exp(boot[50]), math.exp(boot[1949]), len(logs))


def ids_text(ids):
    """One line, without the common prefix."""
    return " ".join(i.removeprefix("mates-") for i in sorted(ids, key=lambda i: (len(i), i))) or "none"


print("== builds")
jars = sorted({p: open(p).read() for p in glob.glob(f"{src}/**/jars-*.txt", recursive=True)}.items())
for text in sorted({t for _, t in jars}):
    print(text, end="")
print(f"shards with a jar list: {len(jars)}, distinct lists: {len({t for _, t in jars})}")

complete = True
for s in SETS:
    for ev in EVALS:
        for arm in ARMS:
            if len(by[s, ev, arm]) != SIZE[s]:
                complete = False
                print(f"INCOMPLETE {s} {ev} {arm}: {len(by[s, ev, arm])} of {SIZE[s]} positions")
print("complete" if complete else "INCOMPLETE: the figures below are not results")

verdicts, table = [], collections.defaultdict(dict)
for s in SETS:
    for ev in EVALS:
        arm = {x: by[s, ev, x] for x in ARMS}
        ids = sorted(set(arm["base-i"]) & set(arm["node-i"]) & set(arm["both-i"]))
        known = [i for i in ids if arm["base-i"][i]["mate"]]
        short = [i for i in known if arm["base-i"][i]["mate"] <= 3]
        win = collections.defaultdict(set)
        for x in ARMS:
            for i in ids:
                if found(arm[x][i]) and arm[x][i].get("pv0"):
                    win[i].add(arm[x][i]["pv0"])
        plays = {x: {i for i in known if arm[x][i]["best"] in win[i]} for x in ARMS}
        got = {x: {i for i in known if found(arm[x][i])} for x in ARMS}
        for i in ids:
            for x in ARMS:
                r = arm[x][i]
                table[s, i].setdefault("mate", str(r["mate"] or "-"))
                table[s, i][ev, x] = ",".join([str(r.get("value", "-")), str(int(r["best"] in win[i])),
                                               r.get("check", "-")[0], str(r.get("mate_iter", "-"))])

        print(f"\n== {s}, {ev}: {len(ids)} positions, {len(known)} known mates, {len(short)} in 3 or less, "
              "1,000,000 calls, Hash 64")
        print("build    plays found in<=3 | exact longer shorter  longer/found | lines verified truncated other")
        for x in ARMS:
            dist = collections.Counter("exact" if arm[x][i]["value"] == arm[x][i]["mate"] else
                                       "longer" if longer(arm[x][i]) else "shorter" for i in got[x])
            checks = collections.Counter(r["check"] for r in arm[x].values() if "check" in r)
            other = sum(v for k, v in checks.items() if k not in ("verified", "truncated"))
            print(f"{NAME[x]:8} {len(plays[x]):5} {len(got[x]):5} {sum(i in got[x] for i in short):5} | "
                  f"{dist['exact']:5} {dist['longer']:6} {dist['shorter']:7}  "
                  f"{100 * dist['longer'] / max(1, len(got[x])):6.2f} pct | {checks['verified']:14} "
                  f"{checks['truncated']:9} {other:5}")
            if other:
                verdicts.append(f"FAIL illegal or wrong line: {s} {ev} {NAME[x]} {dict(checks)}")

        print("comparison        | found gained lost p       | plays gained lost p")
        for c, b in PAIRS:
            fg, fl, pg, pl = got[c] - got[b], got[b] - got[c], plays[c] - plays[b], plays[b] - plays[c]
            print(f"{NAME[c]:7} vs {NAME[b]:7}| {len(fg):12} {len(fl):4} {sign_p(len(fg), len(fl)):.2g} | "
                  f"{len(pg):12} {len(pl):4} {sign_p(len(pg), len(pl)):.2g}")

        print("longer mates      | common n  longer cand ref | only cand only ref p | newly found: longer of n")
        for c, b in PAIRS:
            common = got[c] & got[b]
            oc = sum(longer(arm[c][i]) and not longer(arm[b][i]) for i in common)
            ob = sum(longer(arm[b][i]) and not longer(arm[c][i]) for i in common)
            new = got[c] - got[b]
            print(f"{NAME[c]:7} vs {NAME[b]:7}| {len(common):8}  {sum(longer(arm[c][i]) for i in common):11} "
                  f"{sum(longer(arm[b][i]) for i in common):3} | {oc:9} {ob:8} {sign_p(oc, ob):.2g} | "
                  f"{sum(longer(arm[c][i]) for i in new)} of {len(new)}")

        print("correction history writes, and those of a mate value: " + ", ".join(
            f"{NAME[x]} {sum(r.get('cw', 0) for r in arm[x].values())} and {sum(r.get('mc', 0) for r in arm[x].values())}"
            for x in ARMS))

        print("calls of the mate iteration, positions both report (geometric mean, 95 percent bootstrap):")
        ratio = {}
        for c, b in PAIRS:
            common = sorted(got[c] & got[b])
            ratio[c, b], text = geo([(arm[b][i]["mate_iter"], arm[c][i]["mate_iter"]) for i in common])
            print(f"  {NAME[c]} over {NAME[b]}: {text}")

        for c, b in PAIRS[:2]:
            missed_found = [i for i in short if i in got[b] and i not in got[c]]
            missed_plays = [i for i in short if i in plays[b] and i not in plays[c]]
            print(f"mate in 3 or less newly missed, {NAME[c]} vs {NAME[b]}: found [{ids_text(missed_found)}] "
                  f"plays [{ids_text(missed_plays)}]")
        for c, b in PAIRS:
            for label, sets in (("found", got), ("plays", plays)):
                print(f"ids {NAME[c]} vs {NAME[b]} {label} gained: {ids_text(sets[c] - sets[b])}")
                print(f"ids {NAME[c]} vs {NAME[b]} {label} lost: {ids_text(sets[b] - sets[c])}")
        for i in sorted(got["base-i"] - got["both-i"]):
            print(f"  lost {i} mate {arm['base-i'][i]['mate']} develop {arm['base-i'][i]['value']} best "
                  f"{arm['base-i'][i]['best']} both {arm['both-i'][i]['best']} plays {int(i in plays['both-i'])}")

        for label, sets in (("found", got), ("plays", plays)):
            missed = [i for i in short if i in sets["base-i"] and i not in sets["both-i"]]
            g, l = len(sets["both-i"] - sets["base-i"]), len(sets["base-i"] - sets["both-i"])
            verdicts.append(f"{'PASS' if not missed and g > l else 'FAIL'} no mate in 3 or less newly missed and more "
                            f"gained than lost: {s} {ev} {label}: missed {len(missed)}, gained {g}, lost {l}")
        rate = {x: (sum(longer(arm[x][i]) for i in got[x]), len(got[x])) for x in ("base-i", "both-i")}
        ok = rate["both-i"][0] * max(1, rate["base-i"][1]) <= rate["base-i"][0] * max(1, rate["both-i"][1])
        verdicts.append(f"{'PASS' if ok else 'FAIL'} longer mates per mate found not above develop's rate: {s} {ev}: "
                        f"both {rate['both-i'][0]} of {rate['both-i'][1]}, develop {rate['base-i'][0]} of "
                        f"{rate['base-i'][1]}")
        if s == "heldout":
            g, l = len(plays["both-i"] - plays["node-i"]), len(plays["node-i"] - plays["both-i"])
            mean = ratio["both-i", "node-i"]
            verdicts.append(f"{'PASS' if mean is not None and mean <= 0.75 and l <= g else 'FAIL'} move bound keep "
                            f"rule (calls at most 0.75 of node, moves lost not above gained): {ev}: ratio "
                            f"{mean if mean is None else round(mean, 3)}, gained {g}, lost {l}")

if not any(v.startswith("FAIL illegal") for v in verdicts):
    verdicts.insert(0, "PASS no illegal or wrong line in any build, set or evaluator")

print("\n== mates reported shorter than the file, with Stockfish on each")
shorter = set()
for p in glob.glob(f"{src}/**/shorter.jsonl", recursive=True):
    shorter.update(line.strip() for line in open(p) if line.strip())
for line in sorted(shorter):
    print(line)
print(f"{len(shorter)} positions. The rule (no mate shorter than the true distance) is read from these lines.")

print("\n== registered rules, both against develop")
for v in verdicts:
    print(v)

tsv = ["set\tid\tmate\t" + "\t".join(f"{ev}:{x}" for ev in EVALS for x in ARMS)]
for (s, i), cells in sorted(table.items()):
    tsv.append("\t".join([s, i, cells["mate"]] + [cells[ev, x] for ev in EVALS for x in ARMS]))
raw = ("\n".join(tsv) + "\n").encode()
(dst / "positions.tsv").write_bytes(raw)
packed = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode()
print(f"\n== per position: reported mate, plays, line check, calls of the mate iteration ({len(tsv) - 1} rows)")
print("Restore: take the lines between the markers without the log time stamps, then base64 -d | gzip -d.")
print(f"BEGIN positions.tsv.gz.b64 sha256_of_tsv={hashlib.sha256(raw).hexdigest()}")
for at in range(0, len(packed), 120):
    print(packed[at:at + 120])
print("END positions.tsv.gz.b64")
sys.exit(0 if complete else 1)
