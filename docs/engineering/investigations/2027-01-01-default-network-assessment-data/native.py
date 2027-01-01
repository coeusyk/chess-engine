"""Variants and verdict of the native Windows session: cost of Empyrean I and h512_s8_a in the released jar.

    python3 native.py variants SESSION_DIR                      write the variant files of mem-series.ps1 and native-bench-pairs.ps1
    python -I native.py heap RUN_DIR OUT_DIR JDK_HOME CASE      growth of the retained heap with h512_s8_a, by heap_growth.py of 2026-12-31 (Windows Python)
    python3 native.py report SESSION_DIR                        limits, decisions of the owner and diagnostics, as JSON. Exit 1 when a limit is missed
    python3 native.py check                                     known answers, needs no engine

new.jar is v0.10.0 and old.jar is v0.9.0. Hash=64, PawnHashSize=1 and Threads=1 are the defaults and are not sent. All memory is the peak working set in MiB.

Three kinds of result, never mixed:
  limits       a network that misses one is not shipped, and h512_s8_a then plays no match. Peak with one thread at most Hash + 256 MiB in every round, also in a search of
               five minutes, 16 MiB more for each further thread, start-up at most 300 ms above Classical, retained heap at most 5 MiB larger after five minutes than after
               one, no kind of native memory that rises every minute and by more than 5 MiB, and the same number of moves searched with and without the vector module
  plain_limits the same ceilings and start-up for a start without the vector module. A network that misses one cannot be the default for a plain `java -jar`
  acceptance   the median peak against the anchor, in each of the four configurations (one and four threads, with and without the module), always against the anchor in the
               same configuration of the same session: at most 5 percent or 10 MiB above it, whichever is more. Above that only the owner can accept the figure
  default      the median peak of a network above Classical of the same jar, in the same four configurations. Every network has its own figure, and the owner accepts or
               refuses each by itself
  diagnostics  moves per second with and without the vector module. They decide nothing

The anchors are fixed: Classical of v0.9.0 for Classical, Empyrean I of v0.9.0 for Empyrean I and for h512_s8_a, which would take its place. An acceptance is for the figures
of one report. It moves no anchor, and the next build is measured against v0.9.0 again. The ceilings are approved for one and four threads and for no other number.
"""
import json
import re
import sys
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
NETWORKS = {"empyrean-1": "empyrean-1.nnue", "h512_s8_a": "h512_s8_a.nnue"}
VECTOR = ["--add-modules", "jdk.incubator.vector"]
CEILING_MIB, STARTUP_MAX_MS, GROWTH_MAX_MIB = {1: 320, 4: 368}, 300, 5.0  # Hash 64 + 256, and 16 more for each further thread
ANCHOR_SHARE, ANCHOR_MIB = 0.05, 10.0
ANCHORS = {"classical": "old classical", "empyrean-1": "old empyrean-1", "h512_s8_a": "old empyrean-1"}  # "old" is the jar of v0.9.0, by its SHA-256 in identities.SHA256SUMS
NEW, OLD = [("new", e) for e in ("classical", *NETWORKS)], [("old", e) for e in ("classical", "empyrean-1")]
# A rehearsal runs every part once. It measures nothing, and its folder has this file from prepare_run.sh.
REHEARSAL = Path("REHEARSAL").exists()
# name: rounds, go command, arms, threads, vector module
GROUPS = {"startup": (10, "go depth 1", NEW, 1, True), "peak": (7, "go depth 13", OLD + NEW, 1, True), "threads": (5, "go depth 13", OLD + NEW, 4, True),
          "plain-startup": (10, "go depth 1", NEW, 1, False), "plain-peak": (7, "go depth 13", OLD + NEW, 1, False), "plain-threads": (5, "go depth 13", OLD + NEW, 4, False)}
PAIRS, PLAIN_ROUNDS, HEAPS = 7, 3, 2
if REHEARSAL:
    GROUPS, PAIRS, PLAIN_ROUNDS, HEAPS = {name: (1, *g[1:]) for name, g in GROUPS.items()}, 1, 1, 1
MEMORY = ("peak", "threads", "plain-peak", "plain-threads")


def configuration(group):
    threads, vector = GROUPS[group][3:]
    return f"{threads} thread{'s' if threads > 1 else ''} {'with' if vector else 'without'} the vector module"


def commands(evaluator):
    return [] if evaluator == "classical" else ["setoption name StrictNnue value true", f"setoption name EvalFile value {NETWORKS[evaluator]}", "setoption name EvalType value NNUE"]


def bench_arguments(evaluator):
    return [] if evaluator == "classical" else ["--eval-type", "NNUE", "--eval-file", NETWORKS[evaluator]]


def variants(out):
    for name, (_, go, arms, threads, vector) in GROUPS.items():
        more = [f"setoption name Threads value {threads}"] if threads > 1 else []
        rows = [{"name": f"{build} {e}", "jvm": (VECTOR if vector else []) + ["-jar", f"{build}.jar"], "commands": more + commands(e), "go": go} for build, e in arms]
        (out / f"{name}.json").write_text(json.dumps(rows, indent=1) + "\n")
    # Jar paths in this file are relative to the file. The engine runs in the run folder, so a network needs no folder.
    (out / "pairs.json").write_text(json.dumps([{"name": e, "jar": "../../new.jar", "appArgs": bench_arguments(e)} for _, e in NEW], indent=1) + "\n")
    print("\n".join(f"{name} {g[0]}" for name, g in GROUPS.items()))


def heap(run, out, jdk, case):
    import heap_growth
    assert re.fullmatch(r"new-network-r\d", case)
    heap_growth.NETWORK = commands("h512_s8_a")
    Path(out).mkdir(parents=True, exist_ok=True)
    assert not (Path(out) / f"{case}.json").exists(), f"{case} was run already"
    heap_growth.run_case(run, out, jdk, case)


def plain_bench(text):
    found, arm = {e: [] for _, e in NEW}, ""
    for line in text.splitlines():
        if m := re.match(r"=== ROUND=\d+ ARM=(\S+)", line):
            arm = m[1]
            found[arm].append({})
        elif m := re.search(r"Nodes searched:\s*(\d+)", line):
            found[arm][-1]["nodes"] = int(m[1])
        elif m := re.search(r"NPS\s*:\s*(\d+)", line):
            found[arm][-1]["nps"] = int(m[1])
    assert all(len(v) == PLAIN_ROUNDS and all(len(r) == 2 for r in v) for v in found.values()), found
    return found


def judge(results, heaps, vector, plain):
    """results: {group: {arm: [record]}} of mem-series.ps1. heaps: {case: answer of heap_growth.read_case()}. vector: {evaluator: {"nodes", "nps"}}. plain: the same lists without the module."""
    for name, (rounds, _, arms, *_) in GROUPS.items():
        assert {k: len(v) for k, v in results[name].items()} == {f"{b} {e}": rounds for b, e in arms}, (name, "incomplete")
    assert len(heaps) == HEAPS
    mib = {g: {arm: [r["peak_bytes"] / 2**20 for r in rows] for arm, rows in results[g].items()} for g in MEMORY}
    ms = {g: {arm: median(r["ms"] for r in rows) for arm, rows in results[g].items()} for g in ("startup", "plain-startup")}
    limits, plain_limits, acceptance, default = {}, {}, {}, {}
    judged = lambda rows: {k: {"value": round(v, 2), "limit": limit, "pass": v <= limit} for k, (v, limit) in rows.items()}  # noqa: E731

    def cost(arm, *parts):  # the gates that hold with and without the module
        startup, *memory = parts
        return {**{f"peak_mib_{GROUPS[g][3]}_threads": (max(mib[g][arm]), CEILING_MIB[GROUPS[g][3]]) for g in memory},
                "start_up_ms_above_classical": (ms[startup][arm] - ms[startup]["new classical"], STARTUP_MAX_MS)}
    for e in NETWORKS:
        arm = f"new {e}"
        rows = cost(arm, "startup", "peak", "threads")
        if e == "h512_s8_a":  # Empyrean I in this jar was measured on 2026-12-31: less than 0.001 MiB
            rows["retained_heap_growth_mib"] = (max(h["retained_growth_mib"] for h in heaps.values()), GROWTH_MAX_MIB)
            rows["kinds_of_native_memory_that_rise"] = (len({k for h in heaps.values() for k in h["to_explain"]}), 0)
            rows["peak_five_minutes_mib"] = (max(x for h in heaps.values() for x in h["working_set_mib"]), CEILING_MIB[1])
        limits[e] = judged(rows)
        plain_limits[e] = judged(cost(arm, "plain-startup", "plain-peak", "plain-threads"))
        same = {r["nodes"] for r in plain[e]} == {vector[e]["nodes"]}
        limits[e]["same_moves_searched_without_the_vector_module"] = {"value": same, "pass": same}
    for e, anchor in ANCHORS.items():
        rows = {}
        for group in MEMORY:
            value, reference = median(mib[group][f"new {e}"]), median(mib[group][anchor])
            room = max(ANCHOR_SHARE * reference, ANCHOR_MIB)
            rows[configuration(group)] = {"anchor_mib": round(reference, 1), "mib": round(value, 1), "above_anchor_mib": round(value - reference, 1), "room_mib": round(room, 1), "above": value - reference > room}
        acceptance[e] = {"anchor": f"{anchor.replace('old', 'v0.9.0')}, fixed", "configurations": rows, "needs_acceptance": any(r["above"] for r in rows.values())}
    for e in NETWORKS:
        default[e] = {"above_classical_mib": {configuration(g): round(median(mib[g][f"new {e}"]) - median(mib[g]["new classical"]), 1) for g in MEMORY}}
    speed = {e: {"with_module": vector[e]["nps"], "without_module": median(r["nps"] for r in plain[e])} for _, e in NEW}
    share = {e: {k: round(v / speed["classical"][k], 3) for k, v in speed[e].items()} for e in NETWORKS}
    passed, passed_plain = ({e: all(r["pass"] for r in part[e].values()) for e in NETWORKS} for part in (limits, plain_limits))
    return {"pass": passed, "pass_plain": passed_plain, "limits": limits, "plain_limits": plain_limits, "acceptance": acceptance, "default": default,
            "diagnostics": {"moves_per_second": speed, "share_of_classical": share, "start_up_ms": ms,
                            "peak_mib": {g: {arm: {"median": round(median(v), 1), "min": round(min(v), 1), "max": round(max(v), 1)} for arm, v in arms.items()} for g, arms in mib.items()}}}


def report(out):
    sys.path[:0] = [str(HERE), *(str(HERE.parent / d) for d in ("2026-12-23-h512-s8a-production-qualification-data", "2026-12-31-release-0100-second-qualification-data"))]
    from heap_growth import read_case
    from report_native import runs
    heaps = {f.stem: read_case(json.loads(f.read_text())) for f in sorted((out / "heap").glob("new-network-r*.json"))}
    pairs = json.loads((out / "pairs" / "summary.json").read_text(encoding="utf-8-sig"))["variants"]
    assert all(v["nodes"]["stdev"] == 0 and v["nodes"]["n"] == PAIRS for v in pairs.values())
    vector = {e: {"nodes": v["nodes"]["median"], "nps": v["nps"]["median"]} for e, v in pairs.items()}
    return judge({g: runs(out / f"{g}-results.json") for g in GROUPS}, heaps, vector, plain_bench((out / "plain-bench.txt").read_text(encoding="utf-8-sig", errors="replace")))


def check():
    def case(ms=None, growth=0.0, plain_nodes=100, long=250, rising=(), arm="new h512_s8_a", rounds_changed=None, **changed):
        """changed: {group with _ for -: peak of `arm` in this group alone}, in every round or only in the first `rounds_changed`"""
        base = {"old classical": 172, "old empyrean-1": 233, "new classical": 179, "new empyrean-1": 248, "new h512_s8_a": 240}
        results, ms = {}, {"new h512_s8_a": ms} if ms else {}
        for name, (rounds, _, arms, _, _) in GROUPS.items():
            values = {**base, **({arm: changed[name.replace("-", "_")]} if name.replace("-", "_") in changed else {})}
            results[name] = {f"{b} {e}": [{"peak_bytes": (values if i < (rounds_changed or rounds) else base)[f"{b} {e}"] * 2**20, "ms": ms.get(f"{b} {e}", 400)} for i in range(rounds)] for b, e in arms}
        vector = {e: {"nodes": 100, "nps": 500} for _, e in NEW}
        heaps = {"r1": {"retained_growth_mib": 0.0, "to_explain": {}, "working_set_mib": [200]}, "r2": {"retained_growth_mib": growth, "to_explain": dict.fromkeys(rising, 9), "working_set_mib": [200, long]}}
        return judge(results, heaps, vector, {e: [{"nodes": plain_nodes if e == "h512_s8_a" else 100, "nps": 150}] * 3 for _, e in NEW})
    good = case()
    assert good["pass"] == {"empyrean-1": True, "h512_s8_a": True}
    # v0.10.0 as it was measured on 2026-12-31: Classical stays in the room of its anchor, Empyrean I does not.
    assert [good["acceptance"][e]["needs_acceptance"] for e in ANCHORS] == [False, True, False]
    assert [configuration(g) for g in MEMORY] == [f"{t} {w} the vector module" for w in ("with", "without") for t in ("1 thread", "4 threads")]
    for g in MEMORY:
        name, c = configuration(g), g.replace("-", "_")
        room = {e: good["acceptance"][e]["configurations"][name]["room_mib"] for e in ANCHORS}
        assert room == {"classical": 10, "empyrean-1": 11.7, "h512_s8_a": 11.7}
        # Every configuration is held against the anchor in the same configuration, and h512_s8_a against Empyrean I of v0.9.0.
        assert [e for e in ANCHORS if case(**{c: 245})["acceptance"][e]["configurations"][name]["above"]] == ["empyrean-1", "h512_s8_a"]
        assert [n for n, r in case(**{c: 245})["acceptance"]["h512_s8_a"]["configurations"].items() if r["above"]] == [name]
        moved = case(arm="old empyrean-1", **{c: 200})["acceptance"]
        assert [e for e in ANCHORS if moved[e]["configurations"][name]["anchor_mib"] == 200] == ["empyrean-1", "h512_s8_a"]
        limit, plain = CEILING_MIB[GROUPS[g][3]], g.startswith("plain")
        at, above = case(**{c: limit}), case(**{c: limit + 0.5})
        assert at["pass"]["h512_s8_a"] and at["pass_plain"]["h512_s8_a"] and at["acceptance"]["h512_s8_a"]["needs_acceptance"]
        assert (above["pass"]["h512_s8_a"], above["pass_plain"]["h512_s8_a"]) == (plain, not plain) and above["pass"]["empyrean-1"] and above["pass_plain"]["empyrean-1"]
        once = case(rounds_changed=1, **{c: limit + 0.5})                                                            # the ceiling holds in every round, the anchor for the median
        assert (once["pass"]["h512_s8_a"], once["pass_plain"]["h512_s8_a"]) == (plain, not plain) and not once["acceptance"]["h512_s8_a"]["needs_acceptance"]
        assert good["default"]["h512_s8_a"]["above_classical_mib"][name] == 61 and good["default"]["empyrean-1"]["above_classical_mib"][name] == 69
    assert CEILING_MIB == {n: 64 + 256 + 16 * (n - 1) for n in (1, 4)} and {g[3] for g in GROUPS.values()} == set(CEILING_MIB)
    assert all(anchor.startswith("old ") for anchor in ANCHORS.values()) and all(a.startswith("v0.9.0 ") for a in (x["anchor"] for x in good["acceptance"].values()))
    for bad in ({"ms": 701}, {"growth": 5.1}, {"plain_nodes": 101}, {"long": 321}, {"rising": ["Thread"]}):
        assert case(**bad)["pass"] == {"empyrean-1": True, "h512_s8_a": False}, bad
    text = "".join(f"=== ROUND={r} ARM={e}\nNodes searched: 7\nNPS : 9\n" for r in range(3) for _, e in NEW)
    assert plain_bench(text)["h512_s8_a"] == [{"nodes": 7, "nps": 9}] * 3
    print("known answers ok")


if __name__ == "__main__":
    what, *rest = sys.argv[1:] or [""]
    if what == "check":
        check()
    elif what == "variants":
        variants(Path(rest[0]))
    elif what == "heap":
        sys.path.insert(0, str(HERE))  # python -I leaves the script folder out. heap_growth.py lies beside this file in the run folder
        heap(*rest)
    elif what == "report":
        answer = report(Path(rest[0]))
        print(json.dumps(answer, indent=1))
        sys.exit(0 if all(answer["pass"].values()) else 1)
    else:
        raise SystemExit(__doc__)
