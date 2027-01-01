#!/usr/bin/env python3
"""The three cost gates of protocol-task4.md from the files of one native session.

usage: report_native.py SESSION_DIR OUT.json     (E is read from results/task4/count-network-evaluations.txt)
"""
import json
import pathlib
import re
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "2026-12-21-vnue-v2-output-head-data/stage-b"))
import session_report as b  # noqa: E402

BASE, CANDIDATES = "s512_base", {"h512_s8_a": "cand-s8", "h512_s1_a": "cand-s1"}
FORMAT_MAX, HEAD_MAX, MEMORY_MAX = 1.03, 0.05, 16


def calls(session, cand, ref):
    data = b.load(session / f"score-{cand}-vs-{ref}.json")
    med = {n["name"]: n["medianNsPerCall"] for n in data["networks"]}
    return {"ns_per_call": med[cand], "ns_per_call_reference": med[ref], "ratio": med[cand] / med[ref], "vector": data["vector"],
            "round_range_ns": {n["name"]: [min(n["roundNsPerCall"]), max(n["roundNsPerCall"])] for n in data["networks"]}}


def main():
    session, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    evaluations = int(re.search(r"networkScore calls (\d+)", (HERE.parent / "results/task4/count-network-evaluations.txt").read_text())[1])
    rows = b.load(session / "pairs/runs.json")
    rows = rows["records"] if isinstance(rows, dict) else rows
    bench = {}
    for v in ("s512", "s512v2", *CANDIDATES.values()):
        t, n = [r["time_ms"] for r in rows if r["variant"] == v], {r["nodes"] for r in rows if r["variant"] == v}
        assert len(t) == 7 and len(n) == 1, v
        bench[v] = {"nodes": n.pop(), "time_ms_median": statistics.median(t), "time_ms_range": [min(t), max(t)]}
        bench[v]["us_per_node"] = 1000 * bench[v]["time_ms_median"] / bench[v]["nodes"]
    p = subprocess.run([sys.executable, str(b.BENCH_GATE), str(session / "pairs/runs.json"), "--reference", "s512", "--candidate", "s512v2"], capture_output=True, text=True)
    g = json.loads(p.stdout[p.stdout.index("{"):p.stdout.rindex("}") + 1])
    fmt = {"bench_gate": g, "limit": FORMAT_MAX, "pass": bench["s512"]["nodes"] == bench["s512v2"]["nodes"] == 4_931_216 and g["median_time_ratio"] <= FORMAT_MAX}

    memory, keys = b.load(session / "memory.json")["summary"], ("peak_working_set_mib_median", "private_mib_median")
    raw = (session / "pairs/raw-runs.txt").read_text(encoding="utf-8-sig", errors="replace")
    per = {v: b.position_nodes(raw, v) for v in ("s512", *CANDIDATES.values())}
    assert all(len(x) == 31 for x in per.values())
    result = {"E": evaluations, "T_ms": bench["s512"]["time_ms_median"], "bench": bench, "format": fmt, "candidates": {}}
    for net, v in CANDIDATES.items():
        head = calls(session, net, BASE)
        extra = (head["ns_per_call"] - head["ns_per_call_reference"]) * evaluations / 1e6
        head |= {"extra_ms_in_the_bench_of_s512_base": extra, "share": extra / result["T_ms"], "limit": HEAD_MAX}
        head["pass"] = head["share"] <= HEAD_MAX
        delta = {k: round(memory[net][k] - memory[BASE][k], 2) for k in keys}
        ratio = [x / y for x, y in zip(per[v], per["s512"])]
        result["candidates"][net] = {
            "head": head, "memory": {"above_s512_base_mib": delta, "limit": MEMORY_MAX, "pass": all(d <= MEMORY_MAX for d in delta.values())},
            "information_bench_against_s512_base": {"time_ratio": bench[v]["time_ms_median"] / bench["s512"]["time_ms_median"], "node_ratio": bench[v]["nodes"] / bench["s512"]["nodes"],
                                                    "time_per_node_ratio": bench[v]["us_per_node"] / bench["s512"]["us_per_node"], "node_ratio_per_position": {"median": statistics.median(ratio), "min": min(ratio), "max": max(ratio)}}}
    result["information_eight_outputs_against_one"] = calls(session, "h512_s8_a", "h512_s1_a")
    result["memory_summary"] = memory
    result["gates"] = {net: {"format": fmt["pass"], "head": c["head"]["pass"], "memory": c["memory"]["pass"]} for net, c in result["candidates"].items()}
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
