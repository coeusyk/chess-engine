#!/usr/bin/env python3
"""The five cost gates of the stage B protocol (section 5) from the files of one native session.

usage: session_report.py SESSION_DIR E OUT.json     (E: networkScore calls in the depth 13 bench of Empyrean I)
"""
import json
import pathlib
import re
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
BENCH_GATE = HERE.parents[4] / "tools" / "bench_gate.py"
EMPYREAN, CANDIDATE, OPPONENT = "empyrean-1", "s_screlu_ob8", "s512_base"


def load(path):
    text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    return json.loads(text[min(i for i in (text.find("{"), text.find("[")) if i >= 0):])


def position_nodes(raw, variant):
    """Nodes per bench position of the first run of a variant, from the console output that the bench script keeps."""
    block = raw.split(f"VARIANT={variant} ", 1)[1].split("\n=== PAIR=", 1)[0]
    return [int(n) for n in re.findall(r"^\s*\[?\s*\d+\s*/\s*\d+\]?.*?nodes\s*[:=]?\s*(\d+)", block, re.M | re.I)]


def main():
    session, evaluations, out = pathlib.Path(sys.argv[1]), int(sys.argv[2]), pathlib.Path(sys.argv[3])
    runs = session / "pairs" / "runs.json"
    rows = load(runs)
    rows = rows["records"] if isinstance(rows, dict) else rows
    times, nodes = {}, {}
    for r in rows:
        times.setdefault(r["variant"], []).append(r["time_ms"])
        nodes.setdefault(r["variant"], set()).add(r["nodes"])
    result = {"bench": {v: {"nodes": sorted(nodes[v]), "time_ms_median": statistics.median(t), "time_ms_range": [min(t), max(t)]}
                        for v, t in times.items()}}

    gates = {}
    for name, ref, cand in (("1 Empyrean I, new against develop", "dev-e1", "new-e1"),
                            ("2 Empyrean I, version 2 against version 1", "new-e1", "new-e1v2"),
                            ("3 Classical, new against develop", "dev-classical", "new-classical")):
        p = subprocess.run([sys.executable, str(BENCH_GATE), str(runs), "--reference", ref, "--candidate", cand],
                           capture_output=True, text=True)
        g = json.loads(p.stdout[p.stdout.index("{"):p.stdout.rindex("}") + 1])
        same = nodes[ref] == nodes[cand] and len(nodes[ref]) == 1
        gates[name] = {"bench_gate": g, "same_nodes": same, "limit": 1.03,
                       "pass": bool(same and g["median_time_ratio"] <= 1.03)}

    score = {}
    for net in (CANDIDATE, OPPONENT):
        data = load(session / f"score-{net}.json")
        med = {n["name"]: n["medianNsPerCall"] for n in data["networks"]}
        extra_ms = (med[net] - med[EMPYREAN]) * evaluations / 1e6
        score[net] = {"ns_per_call": med[net], "ns_per_call_empyrean_1": med[EMPYREAN], "ratio": med[net] / med[EMPYREAN],
                      "projected_extra_ms": extra_ms, "projected_share": extra_ms / result["bench"]["new-e1"]["time_ms_median"],
                      "round_range_ns": {n["name"]: [min(n["roundNsPerCall"]), max(n["roundNsPerCall"])] for n in data["networks"]},
                      "vector": data["vector"]}
    result["time_per_evaluation"] = {"E": evaluations, "T_ms": result["bench"]["new-e1"]["time_ms_median"], **score}
    gates["4 SCReLU, projected share of the bench"] = {"value": score[CANDIDATE]["projected_share"], "limit": 0.10,
                                                      "pass": score[CANDIDATE]["projected_share"] <= 0.10}

    memory = load(session / "memory.json")
    summary, keys = memory["summary"], ("peak_working_set_mib_median", "private_mib_median")
    delta = {k: round(summary[CANDIDATE][k] - summary[EMPYREAN][k], 2) for k in keys}
    result["memory"] = {"summary": summary, "candidate_minus_empyrean_1": delta}
    gates["5 memory, difference of medians in MiB"] = {"value": delta, "limit": 16, "pass": all(abs(d) <= 16 for d in delta.values())}

    raw = (session / "pairs" / "raw-runs.txt").read_text(encoding="utf-8-sig", errors="replace")
    per = {v: position_nodes(raw, v) for v in ("new-e1", "new-cand", "new-s512")}
    if all(len(p) == 31 for p in per.values()):
        ratio = lambda a, b: [x / y for x, y in zip(per[a], per[b])]
        result["node_ratios_information"] = {
            f"{a} / {b}": {"total": sum(per[a]) / sum(per[b]), "median": statistics.median(ratio(a, b)),
                           "geometric_mean": statistics.geometric_mean(ratio(a, b)), "min": min(ratio(a, b)), "max": max(ratio(a, b))}
            for a, b in (("new-cand", "new-e1"), ("new-cand", "new-s512"), ("new-s512", "new-e1"))}
    result["gates"] = gates
    result["all_pass"] = all(g["pass"] for g in gates.values())
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
