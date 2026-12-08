#!/usr/bin/env python3
"""Summarizer of the #412 fixed depth ablation (records of ablation_probe.py). No search, no engine.

    python docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/ablation_summarize.py --dir <results dir>
        [--positions PATH] [--reference PATH] [--manifest]

Reads <dir>/records.jsonl and writes <dir>/summary.json and <dir>/summary.md (and MANIFEST.md with --manifest).

Rules, taken from section 7 of the preparation note and applied to completed data only:

* A search counts only when its status is "complete" and its last finished iteration is the requested depth. A search that hit a
  cap ("capped"), was not run ("not_run") or failed ("error") is counted under that status and never as complete.
* A position is included for an arm when the default arm and the arm both completed it. Ratios are arm over default at the final
  iteration, from the UCI main search node count.
* Placebo gate: P is the larger leader change count of the two TEMPO arms over their included positions. P of 8 or more, or a
  placebo arm without any included position, means no decision tier is assigned (fail closed).
* Tier C: geometric mean node ratio of at least 1.25, a ratio above 1 on at least 75 percent of the included positions, and a
  bench evaluated total ratio of at least 1.10 (the third condition is "unassessed" when no bench record exists).
* Tier D: at least 2 toward positions that are not also toward positions (same position, same move) of a placebo arm, and more
  toward than away positions. Toward: the arm leader is the reference move and the default leader is not. Away: the reverse.
* Active: leader changes above P + 3 and toward not above away. Reported, not a tier.
* Dead: the arm has the node count of the default on every included position at depth 12 or more.
"""
import argparse
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

DEPTH = 16
PLACEBOS = ("tempo16", "tempo18")
GATE_P = 8
TIER_C_MEAN, TIER_C_SHARE, TIER_C_EVALUATED = 1.25, 0.75, 1.10
HERE = Path(__file__).resolve().parent
X1 = HERE.parent / "2026-12-06-v070-parameter-quality-assessment-data" / "x1"


def load(path):
    """Records by key. A later record of a key replaces an earlier one (a resumed run never duplicates a result)."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["key"]] = r
    return out


def is_complete(rec):
    return bool(rec) and rec.get("status") == "complete" and rec.get("final_depth") == rec.get("depth")


def leader(rec):
    its = rec.get("iterations") or []
    pv = its[-1].get("pv", "").split() if its else []
    return pv[0] if pv else rec.get("bestmove")


def nodes_at(rec, depth):
    for it in rec.get("iterations") or []:
        if it["depth"] == depth:
            return it["nodes"]
    return None


def time_ms(rec):
    its = rec.get("iterations") or []
    t = its[-1].get("time") if its else None
    return t if t else round(rec.get("wall_s", 0) * 1000)


def growth(rec):
    lo, hi = nodes_at(rec, 12), nodes_at(rec, rec["depth"])
    return (hi / lo) ** (1 / (rec["depth"] - 12)) if lo and hi else None


def zero_iterations(rec):
    return sum(1 for it in rec.get("iterations") or []
               if it["depth"] >= 10 and it.get("score_kind") == "cp" and it.get("score") == 0)


def iteration_leader_changes(rec):
    moves = [(it.get("pv", "").split() or [None])[0] for it in rec.get("iterations") or [] if 10 <= it["depth"] <= rec["depth"]]
    return sum(1 for a, b in zip(moves, moves[1:]) if a != b)


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else None


def reference_class(arm_move, default_move, ref):
    if arm_move == default_move:
        return "none"
    if arm_move == ref:
        return "toward"
    return "away" if default_move == ref else "lateral"


def arm_rows(records, arm, default, pos_ids, ref, depth):
    """One dict per position for one arm. `default` maps position id to its default record."""
    rows = []
    for pid in pos_ids:
        rec = records.get(f"{arm}|{pid}|depth {depth}")
        d = default.get(pid)
        row = {"id": pid, "status": (rec or {}).get("status", "not_run"),
               "reason": (rec or {}).get("cap_reason") or (rec or {}).get("not_run_reason") or ("missing" if rec is None else None)}
        row["complete"] = is_complete(rec)
        row["included"] = row["complete"] and is_complete(d)
        if row["included"]:
            row.update(nodes=rec["nodes"], default_nodes=d["nodes"], node_ratio=rec["nodes"] / d["nodes"],
                       time_ratio=time_ms(rec) / max(1, time_ms(d)), default_time_ms=time_ms(d),
                       leader=leader(rec), default_leader=leader(d), score=rec.get("score"), default_score=d.get("score"),
                       growth=growth(rec), default_growth=growth(d), zero_iterations=zero_iterations(rec),
                       default_zero_iterations=zero_iterations(d), iteration_leader_changes=iteration_leader_changes(rec),
                       hashfull=rec.get("hashfull"))
            row["leader_changed"] = row["leader"] != row["default_leader"]
            row["class"] = reference_class(row["leader"], row["default_leader"], ref.get(pid))
            row["same_nodes_at_12_plus"] = all(nodes_at(rec, k) == nodes_at(d, k) for k in range(12, depth + 1))
        rows.append(row)
    return rows


def coverage(rows):
    n = {"complete": 0, "capped": 0, "not_run": 0, "error": 0}
    for r in rows:
        n[r["status"] if r["status"] in n else "not_run"] += 0 if r["complete"] else 1
        n["complete"] += 1 if r["complete"] else 0
    return n


def summarize(records, pos_ids, ref, depth=DEPTH):
    runs = [r for r in records.values() if r.get("kind") == "search"]
    jars = sorted({r["jar_sha256"] for r in runs})
    if len(jars) > 1:
        raise SystemExit(f"records of more than one jar in one folder: {jars}")
    arms = []
    for r in runs:
        if r["arm"] not in arms:
            arms.append(r["arm"])
    if "default" not in arms:
        raise SystemExit("no default arm records")
    default = {pid: records.get(f"default|{pid}|depth {depth}") for pid in pos_ids}
    bench = {r["arm"]: r for r in records.values() if r.get("kind") == "bench"}
    out = {"schema": "horizon-ablation-summary/1", "jar_sha256": jars[0] if jars else None, "depth": depth,
           "positions": len(pos_ids), "default_complete": sum(is_complete(d) for d in default.values()), "arms": {}}
    rows_by_arm = {a: arm_rows(records, a, default, pos_ids, ref, depth) for a in arms if a != "default"}
    out["arms"]["default"] = {"coverage": coverage([{"status": (d or {}).get("status", "not_run"), "complete": is_complete(d)}
                                                    for d in default.values()]),
                              "bench_evaluated_total": (bench.get("default") or {}).get("evaluated_total")}
    toward_by_placebo = {}
    changes = {}
    for p in PLACEBOS:
        rows = [r for r in rows_by_arm.get(p, []) if r["included"]]
        changes[p] = sum(r["leader_changed"] for r in rows) if rows else None
        for r in rows:
            if r["class"] == "toward":
                toward_by_placebo.setdefault(r["id"], set()).add(r["leader"])
    known = [c for c in changes.values() if c is not None]
    placebo_p = max(known) if len(known) == len(PLACEBOS) else None
    gate = "unassessed" if placebo_p is None else ("fragile" if placebo_p >= GATE_P else "holds")
    out["placebo"] = {"leader_changes": changes, "P": placebo_p, "gate": gate, "threshold": GATE_P}
    for a, rows in rows_by_arm.items():
        inc = [r for r in rows if r["included"]]
        item = {"coverage": coverage(rows), "included": len(inc),
                "capped_or_not_run_ids": [r["id"] for r in rows if not r["complete"]]}
        if inc:
            ratios = [r["node_ratio"] for r in inc]
            tr = [r["time_ratio"] for r in inc]
            heavy = [r["time_ratio"] for r in inc if r["default_time_ms"] >= 5000]
            cls = {k: sum(r["class"] == k for r in inc) for k in ("toward", "away", "lateral", "none")}
            item.update(node_ratio_geomean=geomean(ratios), node_ratio_min=min(ratios), node_ratio_max=max(ratios),
                        positions_above_1=sum(x > 1 for x in ratios), share_above_1=sum(x > 1 for x in ratios) / len(inc),
                        time_ratio_geomean=geomean(tr), time_ratio_geomean_default_5s_plus=geomean(heavy),
                        growth_median=statistics.median(r["growth"] for r in inc if r["growth"]) if any(r["growth"] for r in inc) else None,
                        default_growth_median=statistics.median(r["default_growth"] for r in inc if r["default_growth"]) if any(r["default_growth"] for r in inc) else None,
                        leader_changes=sum(r["leader_changed"] for r in inc), classes=cls,
                        zero_iterations=sum(r["zero_iterations"] for r in inc),
                        default_zero_iterations=sum(r["default_zero_iterations"] for r in inc),
                        max_hashfull=max((r["hashfull"] or 0) for r in inc),
                        dead=all(r["same_nodes_at_12_plus"] for r in inc))
        b, bd = bench.get(a), bench.get("default")
        item["bench_evaluated_ratio"] = (b["evaluated_total"] / bd["evaluated_total"]
                                         if b and bd and b.get("evaluated_total") and bd.get("evaluated_total") else None)
        item["tiers"] = tiers(a, item, inc, placebo_p, gate, toward_by_placebo)
        item["rows"] = rows
        out["arms"][a] = item
    return out


def tiers(arm, item, inc, placebo_p, gate, toward_by_placebo):
    """Tier labels of one arm. Placebo arms get none. Everything is computed on included positions only."""
    t = {"C": "no", "D": "no", "active": False, "dead": False}
    if arm in PLACEBOS or not inc:
        return {"C": "n/a", "D": "n/a", "active": False, "dead": False}
    t["dead"] = item["dead"]
    if item["dead"]:
        return t
    ev = item["bench_evaluated_ratio"]
    base = item["node_ratio_geomean"] >= TIER_C_MEAN and item["share_above_1"] >= TIER_C_SHARE
    if base:
        t["C"] = "unassessed" if ev is None else ("yes" if ev >= TIER_C_EVALUATED else "no")
    if gate == "holds":
        toward = [r for r in inc if r["class"] == "toward" and r["leader"] not in toward_by_placebo.get(r["id"], set())]
        t["D"] = "yes" if len(toward) >= 2 and len(toward) > item["classes"]["away"] else "no"
        t["active"] = item["leader_changes"] > placebo_p + 3 and item["classes"]["toward"] <= item["classes"]["away"]
    else:
        t["D"] = "not applied (placebo gate " + gate + ")"
    return t


def compare(records_a, records_b, pos_ids, arm="default", depth=DEPTH):
    """Default equivalence (preparation note, section 4, check 4): every iteration of the same arm on two jars must have the
    same node count, score and first move. A position that is not complete in both is listed as unchecked, not as equal."""
    out = {"depth": depth, "arm": arm, "positions": len(pos_ids), "equal": [], "unchecked": [], "mismatch": []}
    for pid in pos_ids:
        a, b = records_a.get(f"{arm}|{pid}|depth {depth}"), records_b.get(f"{arm}|{pid}|depth {depth}")
        if not (is_complete(a) and is_complete(b)):
            out["unchecked"].append(pid)
            continue
        ia, ib = a["iterations"], b["iterations"]
        key = lambda it: (it["depth"], it["nodes"], it["score_kind"], it["score"], (it.get("pv", "").split() or [None])[0])  # noqa: E731
        diffs = [{"depth": x["depth"], "a": key(x), "b": key(y)} for x, y in zip(ia, ib) if key(x) != key(y)]
        if len(ia) != len(ib) or a["bestmove"] != b["bestmove"]:
            diffs.append({"depth": None, "a": [len(ia), a["bestmove"]], "b": [len(ib), b["bestmove"]]})
        (out["mismatch"] if diffs else out["equal"]).append({"id": pid, "diffs": diffs} if diffs else pid)
    out["iterations_compared"] = sum(len(records_a[f"{arm}|{p}|depth {depth}"]["iterations"]) for p in out["equal"])
    return out


def fmt(x, nd=3):
    return "-" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def markdown(s):
    cov = s["arms"]["default"]["coverage"]
    lines = [f"Jar SHA-256 `{s['jar_sha256']}`, depth {s['depth']}, {s['positions']} positions, default arm complete on "
             f"{s['default_complete']} (capped {cov['capped']}, not run {cov['not_run']}, error {cov['error']}).", "",
             f"Placebo: leader changes {s['placebo']['leader_changes']}, P = {s['placebo']['P']}, gate {s['placebo']['gate']} "
             f"(fragile at {s['placebo']['threshold']} or more).", "",
             "| Arm | Complete | Capped | Not run | Included | Node ratio geomean (min, max) | Above 1 | Time ratio geomean | "
             "Evaluated ratio (bench) | Leader changes | Toward / away / lateral | Tier C | Tier D | Active | Dead |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for a, it in s["arms"].items():
        if a == "default":
            continue
        c, t = it["coverage"], it["tiers"]
        if it["included"]:
            ratio = f"{fmt(it['node_ratio_geomean'])} ({fmt(it['node_ratio_min'], 2)}, {fmt(it['node_ratio_max'], 2)})"
            cl = it["classes"]
            rest = [f"{it['positions_above_1']}", fmt(it["time_ratio_geomean"]), fmt(it["bench_evaluated_ratio"]),
                    str(it["leader_changes"]), f"{cl['toward']} / {cl['away']} / {cl['lateral']}"]
        else:
            ratio, rest = "-", ["-", "-", fmt(it["bench_evaluated_ratio"]), "-", "-"]
        lines.append("| " + " | ".join([f"`{a}`", str(c["complete"]), str(c["capped"]), str(c["not_run"] + c["error"]),
                                        str(it["included"]), ratio] + rest +
                                       [t["C"], t["D"], "yes" if t["active"] else "no", "yes" if t["dead"] else "no"]) + " |")
    lines += ["", "Ratios are arm over default at depth " + str(s["depth"]) + " on the positions both completed. Capped and not run "
              "positions carry no ratio and are not counted as complete."]
    return "\n".join(lines) + "\n"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_manifest(folder, extra):
    names = sorted(p.name for p in folder.iterdir() if p.is_file() and p.name != "MANIFEST.md")
    rows = [(n, sha256(folder / n)) for n in names] + [(label, sha256(p)) for label, p in extra]
    text = ["# Manifest", "", "SHA-256 of every file of this folder and of the inputs the summary read.", "",
            "| File | SHA-256 |", "|---|---|"] + [f"| `{n}` | `{h}` |" for n, h in rows]
    (folder / "MANIFEST.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--positions", default=str(X1 / "x1-positions.tsv"))
    ap.add_argument("--reference", default=str(X1 / "x1-summary.json"))
    ap.add_argument("--manifest", action="store_true")
    ap.add_argument("--compare-with", help="other results folder: write the default equivalence comparison and stop")
    ap.add_argument("--compare-depth", type=int, default=DEPTH)
    args = ap.parse_args(argv)
    folder = Path(args.dir)
    lines = Path(args.positions).read_text(encoding="utf-8").splitlines()
    pos_ids = [l.split("\t")[0] for l in lines[1:] if l.strip()]
    if args.compare_with:
        other = Path(args.compare_with)
        c = compare(load(folder / "records.jsonl"), load(other / "records.jsonl"), pos_ids, depth=args.compare_depth)
        c["a"], c["b"] = folder.name, other.name
        (folder / f"equivalence-depth{args.compare_depth}-vs-{other.name}.json").write_text(
            json.dumps(c, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in c.items()}))
        return 1 if c["mismatch"] else 0
    ref = {p["id"]: p["sf"]["best"] for p in json.loads(Path(args.reference).read_text(encoding="utf-8"))}
    s = summarize(load(folder / "records.jsonl"), pos_ids, ref)
    (folder / "summary.json").write_text(json.dumps(s, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (folder / "summary.md").write_text(markdown(s), encoding="utf-8")
    if args.manifest:
        write_manifest(folder, [("x1-positions.tsv", args.positions), ("x1-summary.json", args.reference)])
    sys.stdout.write(markdown(s))


if __name__ == "__main__":
    main()
