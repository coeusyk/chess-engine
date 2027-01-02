#!/usr/bin/env python3
"""Verdict on a native bench run: paired time to a fixed depth against a reference build.

    python tools/bench_gate.py RUNS_JSON --reference develop-7b6cb75 --candidate my-change

RUNS_JSON is the `runs.json` that `tools/native-bench-pairs.ps1` writes (one record per variant per round, the order of
the variants rotated every round) from production `--bench` runs: 31 positions, depth 13.

The enforced metric is the median over the rounds of candidate time / reference time. Above 1.05 is a FAIL, above 1.03
a WARN. These are empirical initial defaults, not a statistically established sensitivity: they were set from the 7
round native run of 2026-12-03, where builds with an identical search (the LMP jar with -Dvex.lmp=off, and the
stability jar, both 5,001,063 nodes like develop) had per-round ratios with a standard deviation of 1.5 to 1.9 percent
and a worst round of 2.7 percent. Needs at least 5 rounds. Time to depth is compared whether or not the two builds
visit the same nodes, because reaching the depth sooner or later is the quantity.

NPS is reported and never enforced. `nps_ratio` is the median NPS of the candidate over the reference, and
`same_nodes` says whether both builds searched the same node count. A claim about throughput (cost per node) is only
meaningful when `same_nodes` is true: with different trees, nodes per second mixes the cost of a node with which
nodes were skipped.

Exit status: 0 pass or warn, 1 fail, 2 the run is not valid evidence (too few rounds, a variant whose node count
changes between rounds, a missing variant, a duplicate (variant, pair) record, a non-positive or non-finite time,
node count or NPS, two different evaluators, or the same name for reference and candidate).
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

FAIL_RATIO = 1.05
WARN_RATIO = 1.03
MIN_ROUNDS = 5


def by_variant(records: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Dict[int, Dict[str, Any]]], List[str]]:
    """Group the records by variant and pair. Returns the groups and the reasons the records are not usable."""
    out: Dict[str, Dict[int, Dict[str, Any]]] = {}
    problems: List[str] = []
    for r in records:
        pair = int(r["pair"])
        if pair in out.setdefault(r["variant"], {}):
            problems.append(f"duplicate record for {r['variant']} round {pair}")
            continue
        out[r["variant"]][pair] = r
        for field in ("time_ms", "nodes", "nps"):
            v = r[field]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                problems.append(f"{r['variant']} round {pair} has {field} {v!r}, which is not a positive finite number")
    return out, problems


def check(records: Sequence[Dict[str, Any]], reference: str, candidate: str) -> Dict[str, Any]:
    if reference == candidate:
        return {"verdict": "INVALID", "reasons": ["the reference and the candidate are the same variant"]}
    runs, problems = by_variant(records)
    if problems:
        return {"verdict": "INVALID", "reasons": problems}
    missing = [n for n in (reference, candidate) if n not in runs]
    if missing:
        return {"verdict": "INVALID", "reasons": [f"no records for {', '.join(missing)}"]}
    reasons: List[str] = []
    nodes: Dict[str, int] = {}
    for name in (reference, candidate):
        counts = {r["nodes"] for r in runs[name].values()}
        if len(counts) != 1:
            reasons.append(f"{name} visited different node counts in different rounds: {sorted(counts)}")
        else:
            nodes[name] = next(iter(counts))
    evaluators = sorted({str(r.get("evaluator")) for name in (reference, candidate) for r in runs[name].values()})
    if len(evaluators) != 1:  # records from before 2027-01-02 name none
        reasons.append(f"different evaluators were measured: {', '.join(evaluators)}")
    common = sorted(set(runs[reference]) & set(runs[candidate]))
    if len(common) < MIN_ROUNDS:
        reasons.append(f"{len(common)} rounds with both builds, at least {MIN_ROUNDS} are needed")
    if reasons:
        return {"verdict": "INVALID", "reasons": reasons}
    ratios = [runs[candidate][p]["time_ms"] / runs[reference][p]["time_ms"] for p in common]
    median = statistics.median(ratios)
    result: Dict[str, Any] = {
        "rounds": len(common), "ratios": [round(x, 3) for x in ratios], "median_time_ratio": round(median, 4),
        "nodes": nodes, "same_nodes": nodes[reference] == nodes[candidate],
        "nps_ratio": round(statistics.median(runs[candidate][p]["nps"] for p in common)
                           / statistics.median(runs[reference][p]["nps"] for p in common), 4),
        "verdict": "FAIL" if median > FAIL_RATIO else "WARN" if median > WARN_RATIO else "PASS", "reasons": []}
    if result["verdict"] != "PASS":
        result["reasons"].append(f"median time to depth is {median:.3f} times the reference (warn above {WARN_RATIO}, fail above {FAIL_RATIO})")
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("runs_json")
    p.add_argument("--reference", required=True)
    p.add_argument("--candidate", required=True)
    args = p.parse_args(argv)
    data = json.loads(Path(args.runs_json).read_text(encoding="utf-8"))
    result = check(data if isinstance(data, list) else [data], args.reference, args.candidate)
    print(json.dumps(result, indent=2))
    return {"PASS": 0, "WARN": 0, "FAIL": 1, "INVALID": 2}[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
