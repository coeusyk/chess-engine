"""Variants and verdicts of stage 2 (native_session.sh), by the limits of the plan.

    python3 report_native.py variants SESSION_DIR     write the variant files of the session
    python3 report_native.py report SESSION_DIR       gates and measurements from the raw files, as JSON
    python3 report_native.py check                    known answers: the published figures of the Empyrean I session of 2026-12-19

Working sets and private bytes are MiB, and every figure is the median of its rounds. "Sustained" is the median working set from second 10 to second
30 of a 30-second search, as in the Empyrean I records. "Growth" is taken from a 120-second search: the highest working set of the last 30 seconds
minus the highest of the first 30. The garbage collector makes the working set fall and rise by some 30 MiB within seconds, so a rise inside a short
window is no sign of a leak. A leak shows when a later stretch goes above the early peak.
"""
import json
import re
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
NODES = {"classical": 4_393_349, "network": 4_664_323}
SPEED_MIN, STARTUP_MAX_MS, PEAK_MAX_MIB, SCALAR_REFERENCE, GROWTH_MAX_MIB = 0.80, 300, 30.52, 0.40, 5.0
NETWORK = ["setoption name StrictNnue value true", "setoption name EvalFile value h512_s8_a.nnue", "setoption name EvalType value NNUE"]
VECTOR, JAR = ["--add-modules", "jdk.incubator.vector"], ["-jar", "engine-under-test.jar"]
ROUNDS = {"startup": 10, "peak": 3, "series": 3, "long": 2}


def variants(out):
    plain, no_module, four = ("", VECTOR, []), ("-no-vector", [], []), ("-4-threads", VECTOR, ["setoption name Threads value 4"])
    for name, go, cases in (("startup", "go depth 1", [plain]), ("peak", "go depth 13", [plain, no_module]),
                            ("series", "go movetime 30000", [plain, four]), ("long", "go movetime 120000", [plain])):
        rows = [{"name": side + suffix, "jvm": jvm + JAR, "commands": commands + (NETWORK if side == "network" else []), "go": go}
                for suffix, jvm, commands in cases for side in ("classical", "network")]
        (out / f"{name}.json").write_text(json.dumps(rows, indent=1) + "\n")
    # Jar paths in this file are relative to the file itself. The engine runs in the run folder, so the network needs no folder.
    (out / "pairs.json").write_text(json.dumps([
        {"name": "classical", "jar": "../../engine-under-test.jar"},
        {"name": "network", "jar": "../../engine-under-test.jar", "appArgs": ["--eval-type", "NNUE", "--eval-file", "h512_s8_a.nnue"]}], indent=1) + "\n")


def runs(path):
    by = {}
    for r in json.loads(Path(path).read_text(encoding="utf-8-sig"))["records"]:
        by.setdefault(r["variant"], []).append(r)
    return by


def sampled(r, lo, hi, column=1):
    """One sampled column (1 working set, 2 private bytes) between two times in seconds, counted from the start of the process."""
    return [s[column] for s in r["samples"] if lo * 1000 <= s[0] <= hi * 1000]


def growth(r, window):
    end = r["samples"][-1][0] / 1000
    return max(sampled(r, end - window, end)) - max(sampled(r, 0, window))


def memory(rows):
    out = {"peak_working_set": median(r["peak_mib"] for r in rows), "private_at_end": median(r["private_end_mib"] for r in rows)}
    if rows[0]["ms"] > 25_000:
        out["sustained_working_set"] = median(median(sampled(r, 10, 30)) for r in rows)
        out["largest_private"] = median(max(sampled(r, 0, 1e6, 2)) for r in rows)
    if rows[0]["ms"] > 100_000:
        out["growth"] = median(growth(r, 30) for r in rows)
    return {k: round(v, 1) for k, v in out.items()}


def speed(summary, a="classical", b="network"):
    v = json.loads(Path(summary).read_text(encoding="utf-8-sig"))["variants"]
    return {"nodes": {a: v[a]["nodes"]["median"], b: v[b]["nodes"]["median"]}, "time_ms": {a: v[a]["time_ms"]["median"], b: v[b]["time_ms"]["median"]},
            "nps": {a: v[a]["nps"]["median"], b: v[b]["nps"]["median"]},
            "same_count_every_round": all(v[x]["nodes"]["stdev"] == 0 for x in (a, b)), "nps_ratio": round(v[b]["nps"]["median"] / v[a]["nps"]["median"], 4),
            "nps_ratio_by_pair": [round(y / x, 3) for x, y in zip(v[a]["nps"]["values"], v[b]["nps"]["values"])]}


def no_vector(path):
    side, found = "", {"classical": [], "network": []}
    for line in Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if m := re.match(r"=== ROUND=\d+ SIDE=(\w+)", line):
            side = m[1]
        elif m := re.search(r"Nodes searched:\s*(\d+)", line):
            assert int(m[1]) == NODES[side], (side, m[1])
        elif m := re.search(r"NPS\s*:\s*(\d+)", line):
            found[side].append(int(m[1]))
    assert all(len(v) == 3 for v in found.values()), found
    return found


def report(d):
    s, parts = speed(d / "pairs/summary.json"), {name: runs(d / f"{name}-results.json") for name in ROUNDS}
    assert s["nodes"] == NODES and s["same_count_every_round"], s
    assert all(len(rows) == ROUNDS[name] for name, part in parts.items() for rows in part.values())
    ms = {k: median(r["ms"] for r in v) for k, v in parts["startup"].items()}
    at_13, in_30, in_120 = ({k: memory(v) for k, v in parts[name].items()} for name in ("peak", "series", "long"))
    scalar = no_vector(d / "no-vector.txt")

    def over(x, key, suffix=""):
        return round(x["network" + suffix][key] - x["classical" + suffix][key], 1)

    extra, slow = over(at_13, "peak_working_set"), round(median(scalar["network"]) / median(scalar["classical"]), 4)
    gates = {"speed": {"nps_ratio": s["nps_ratio"], "limit": SPEED_MIN, "pass": s["nps_ratio"] >= SPEED_MIN},
             "start_up": {"extra_ms": ms["network"] - ms["classical"], "limit": STARTUP_MAX_MS, "pass": ms["network"] - ms["classical"] <= STARTUP_MAX_MS},
             "peak_memory": {"extra_mib": extra, "limit": PEAK_MAX_MIB, "pass": extra <= PEAK_MAX_MIB},
             "no_growth": {"mib": in_120["network"]["growth"], "limit": GROWTH_MAX_MIB, "pass": in_120["network"]["growth"] <= GROWTH_MAX_MIB}}
    return {"gates": gates, "speed": s, "start_up_ms": ms, "depth_13_mib": at_13, "thirty_seconds_mib": in_30, "two_minutes_mib": in_120,
            "extra_over_classical_mib": {"peak_depth_13": extra, "private_depth_13": over(at_13, "private_at_end"),
                                         "sustained": over(in_30, "sustained_working_set"), "private_30_s": over(in_30, "private_at_end"),
                                         "sustained_4_threads": over(in_30, "sustained_working_set", "-4-threads"),
                                         "peak_no_vector": over(at_13, "peak_working_set", "-no-vector")},
            "without_the_vector_module": {"nps": scalar, "nps_ratio": slow, "reference": SCALAR_REFERENCE, "reaches_reference": slow >= SCALAR_REFERENCE}}


def check():
    m3 = HERE.parent / "2026-12-19-empyrean-1-v8-full-engine-data" / "m3"
    s = speed(m3 / "nnue/summary.json", b="nnue")
    assert s["nodes"] == {"classical": 4_393_349, "nnue": 4_511_289} and round(s["nps_ratio"], 3) == 0.863, s
    raw = runs(m3 / "series.json")
    classical, network = memory(raw["v8-classical"]), memory(raw["v8-nnue"])
    assert abs(classical["sustained_working_set"] - 156.5) < 0.2 and abs(network["sustained_working_set"] - 212.2) < 0.2, (classical, network)
    assert abs(classical["private_at_end"] - 612) < 1.5 and abs(network["private_at_end"] - 617) < 1.5, (classical, network)
    assert all(growth(r, 10) <= 5 for r in raw["v8-nnue"]), "Empyrean I went above its early peak"
    leak = {"samples": [[t * 100, 100 + t * 0.05, 0] for t in range(1200)]}
    assert growth(leak, 30) > 40, "a steady rise of 0.5 MiB a second must show"
    print("known answers ok")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check()
    elif sys.argv[1] == "variants":
        variants(Path(sys.argv[2]))
    else:
        print(json.dumps(report(Path(sys.argv[2])), indent=1))
