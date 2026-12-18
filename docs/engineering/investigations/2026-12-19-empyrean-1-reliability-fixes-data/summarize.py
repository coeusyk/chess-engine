"""Every number of 2026-12-19-empyrean-1-reliability-fixes.md, computed from the records in records.zip.

    python -I summarize.py records.zip > summary.json

The tactical statistics reuse found() of the qualification harness (step1.py), as the razoring ablation does.
"""
import importlib.util
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "step1", HERE.parent / "2026-12-18-empyrean-1-qualification-data" / "step1.py")
step1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step1)

Z = zipfile.ZipFile(sys.argv[1])
NAMES = set(Z.namelist())


def lines(name):
    return [json.loads(l) for l in io.TextIOWrapper(Z.open(name), encoding="utf-8") if l.strip()]


def simple(name):
    rows = lines(name)
    out = {}
    for ev in ("classical", "nnue"):
        fam = Counter(r["family"] for r in rows if r["eval"] == ev and r["result"] == "mate")
        fifty = Counter(r["family"] for r in rows if r["eval"] == ev and r["result"] == "fifty-move rule")
        out[ev] = {f: {"mate": fam[f], "fifty_move_rule": fifty[f],
                       "games": sum(r["eval"] == ev and r["family"] == f for r in rows)}
                   for f in ("KQK", "KRK", "KBBK", "KBNK")}
    cl = {r["id"]: r["moves"] for r in rows if r["eval"] == "classical"}
    nn = [r for r in rows if r["eval"] == "nnue"]
    out["network_games_identical_to_classical"] = sum(cl.get(r["id"]) == r["moves"] for r in nn)
    out["network_games"] = len(nn)
    return out


def kpk(name):
    rows = lines(name)
    return {"cases": len(rows), "pass": sum(r["pass"] for r in rows), "move_ok": sum(r["move_ok"] for r in rows),
            "score_ok": sum(r["score_ok"] for r in rows)}


def tactics(prefix):
    c = {r["id"]: r for r in lines("tactics/registered-classical.jsonl") if r.get("mate")}
    n = {r["id"]: r for r in lines(prefix + "/registered.jsonl") if r.get("mate")}
    res = {r["id"]: r for r in lines(prefix + "/research.jsonl")}
    ids = sorted(set(c) & set(n))
    found = step1.found
    a = [i for i in ids if found(c[i]) and not found(n[i])]
    b = [i for i in ids if found(n[i]) and not found(c[i])]
    p = sum(math.comb(len(a) + len(b), k) for k in range(len(a), len(a) + len(b) + 1)) / 2 ** (len(a) + len(b))
    still = [i for i in a if i in res and not found(res[i])]
    return {"known_mates": len(ids), "classical_found": sum(found(c[i]) for i in ids),
            "network_found": sum(found(n[i]) for i in ids), "classical_only": len(a), "network_only": len(b),
            "net_gap_percent": round(100 * (len(a) - len(b)) / len(ids), 2), "sign_test_p": round(p, 4),
            "researched": sum(i in res for i in a), "still_missed": len(still),
            "still_missed_mate_le3": [i for i in still if c[i]["mate"] <= 3],
            "errors": sum("error" in r for r in list(n.values()) + list(res.values())),
            "pv_wrong": sum(r.get("pv_check") == "wrong" for r in list(n.values()) + list(res.values()))}


def endgame(prefix):
    s = json.load(Z.open(prefix + "/summary.json"))
    keep = ("vex_sha256", "win", "draw", "first_move", "first_move_deep", "tablebase")
    out = {k: s[k] for k in keep}
    out["results"] = {r["id"]: r["game"]["result"] for r in lines(prefix + "/results.jsonl")}
    return out


def threads(name):
    rows = lines(name)
    depths = [r["depth"] for r in rows if r.get("depth") is not None]
    return {"searches": len(rows), "desync": sum(r.get("desync", 0) for r in rows),
            "illegal": sum(not r.get("legal", True) for r in rows), "errors": sum("error" in r for r in rows),
            "depth_min": min(depths), "depth_max": max(depths)}


def transitions():
    e2 = json.load(Z.open("transitions/summary-E2.json"))["classes"]
    pairs = lines("transitions/pairs-E2.jsonl")
    dev = [int(x) for x in io.TextIOWrapper(Z.open("transitions/develop-scores.txt"), encoding="ascii").read().split()]
    n = len(pairs)
    dev_inv = Counter()
    for i, p in enumerate(pairs):
        if p["ending"] == "KPK" and p["after_score"] <= 0:
            continue
        dev_inv[p["class"]] += (-dev[n + i]) < dev[i]
    return {"classes": {k: {"compared": v["compared"], "inversions": v["inversions"],
                            "inversions_network_only": dev_inv[k], "worst_gap": v["worst_gap"]} for k, v in e2.items()},
            "inversions": sum(v["inversions"] for v in e2.values()),
            "inversions_network_only": sum(dev_inv.values()),
            "compared": sum(v["compared"] for v in e2.values())}


def step4():
    gate = json.load(Z.open("step4/gate-bench-gate.json"))
    nn = json.load(Z.open("step4/nnue-summary.json"))["variants"]
    sm = json.load(Z.open("step4/startup-memory.json"))["summary"]
    dev = json.load(Z.open("step4/attrib-4320584e-startup-memory.json"))["summary"]
    times = {"classical": [], "nnue": []}
    ev = None
    for line in io.TextIOWrapper(Z.open("step4/no-vector-times.txt"), encoding="utf-8"):
        if line.startswith("=="):
            ev = line.split()[2]
        elif line.startswith("Time  :"):
            times[ev].append(int(line.split()[2]))
    med = lambda xs: sorted(xs)[len(xs) // 2]
    return {
        "time_to_depth_gate": {k: gate[k] for k in ("median_time_ratio", "same_nodes", "nodes", "verdict")},
        "nnue_against_classical": {
            "nodes": {k: v["nodes"]["median"] for k, v in nn.items()},
            "time_ms_median": {k: v["time_ms"]["median"] for k, v in nn.items()},
            "nps_median": {k: v["nps"]["median"] for k, v in nn.items()},
            "nps_ratio": round(nn["nnue"]["nps"]["median"] / nn["classical"]["nps"]["median"], 4)},
        "startup_ms_median": {"classical": sm["startup_ms_median_classical"], "nnue": sm["startup_ms_median_nnue"],
                              "difference": round(sm["startup_ms_median_nnue"] - sm["startup_ms_median_classical"], 1)},
        "peak_mib_median": {"classical": sm["peak_mib_median_classical"], "nnue": sm["peak_mib_median_nnue"],
                            "difference": round(sm["peak_mib_median_nnue"] - sm["peak_mib_median_classical"], 1)},
        "peak_mib_median_develop_network_path_4320584e": {
            "classical": dev["peak_mib_median_classical"], "nnue": dev["peak_mib_median_nnue"],
            "difference": round(dev["peak_mib_median_nnue"] - dev["peak_mib_median_classical"], 1)},
        "no_vector_time_ms_median": {k: med(v) for k, v in times.items()},
    }


def vector_allocation():
    """JFR allocation samples of a depth 13 network search whose stack holds a jdk.incubator.vector frame."""
    text = io.TextIOWrapper(Z.open("diagnostics/memory/alloc.txt"), encoding="utf-8").read()
    unit = {"bytes": 1, "kB": 1e3, "MB": 1e6, "GB": 1e9}
    rows = []
    for e in text.split("jdk.ObjectAllocationSample {")[1:]:
        h, m, s = re.search(r"startTime = ([0-9:.]+)", e).group(1).split(":")
        w = re.search(r"weight = ([0-9.]+) (bytes|kB|MB|GB)", e)
        rows.append((int(h) * 3600 + int(m) * 60 + float(s), float(w.group(1)) * unit[w.group(2)],
                     "jdk.incubator.vector" in e))
    t0 = min(r[0] for r in rows)
    vec = [r for r in rows if r[2]]
    return {"samples": len(rows), "estimated_mb": round(sum(r[1] for r in rows) / 1e6, 1),
            "vector_samples": len(vec), "vector_estimated_mb": round(sum(r[1] for r in vec) / 1e6, 1),
            "vector_first_s": round(min(r[0] for r in vec) - t0, 2), "vector_last_s": round(max(r[0] for r in vec) - t0, 2),
            "last_sample_s": round(max(r[0] for r in rows) - t0, 2)}


summary = {
    "simple": {k: simple(f"simple/{k}.jsonl") for k in
               ("E1-registered", "E2-registered", "E2-fresh", "B-registered", "B-fresh", "C-registered", "C-fresh")
               if f"simple/{k}.jsonl" in NAMES},
    "kpk": {k: kpk(f"kpk/{k}.jsonl") for k in ("E1", "E2", "B", "C") if f"kpk/{k}.jsonl" in NAMES},
    "tactics": {k: tactics(f"tactics/{k}") for k in ("A", "B", "C") if f"tactics/{k}/registered.jsonl" in NAMES},
    "endgame": {k: endgame(f"endgame/{k}") for k in ("E1", "E2", "C") if f"endgame/{k}/summary.json" in NAMES},
    "threads": {k: threads(f"threads/{k}.jsonl") for k in ("A", "B", "C") if f"threads/{k}.jsonl" in NAMES},
    "transitions": transitions(),
    "step4": step4(),
    "vector_allocation": vector_allocation(),
    "wsl_peak_rss_kib_median": {
        v: sorted(int(next(l for l in io.TextIOWrapper(Z.open(f"diagnostics/memory/rss-{v}-{r}.txt"), encoding="utf-8")
                           if "Maximum resident" in l).split()[-1]) for r in (1, 2, 3))[1]
        for v in ("classical", "nnue-vector", "nnue-scalar")},
}
print(json.dumps(summary, indent=1))
