"""Variants and verdict of the start-up and peak memory runs: the new jar against v0.9.0 (section 4 of v0.10.0-readiness-2.md). heap_growth.py has the growth.

    python3 memory_variants.py variants SESSION_DIR     write the variant files for mem-series.ps1
    python3 memory_variants.py report SESSION_DIR       limits and reported figures from the results, as JSON. Exit 1 when a limit is missed
    python3 memory_variants.py check                    known answers, needs no engine

The run folder holds new.jar, old.jar, empyrean-1.nnue and tables/. mem-series.ps1 starts the engine there, so no name has a folder.
Every file has two variants, because mem-series.ps1 rotates the order each round and two variants then alternate exactly.
old and new get the same evaluator, options and JVM arguments, and no tables. Hash=64, PawnHashSize=1 and Threads=1 are the defaults of both and
are not sent: a second setting of the hash allocates the table again and would change the peak. What tables cost is new with against new without.
The reading of the samples is that of report_native.py of 2026-12-23. MiB and ms are medians of the rounds.
"""
import json
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-23-h512-s8a-production-qualification-data"))
from report_native import memory, runs  # noqa: E402

STARTUP_MAX_MS, PEAK_MAX_MIB, MIB = 300, 10.0, 1024 * 1024
EVALUATORS = {"classical": [], "network": ["setoption name StrictNnue value true", "setoption name EvalFile value empyrean-1.nnue",
                                           "setoption name EvalType value NNUE"]}
THREADS, TABLES = ["setoption name Threads value 4"], ["setoption name SyzygyPath value tables"]
# name: rounds, go command, and the two variants as (name, jar, further commands)
PAIR = (("old", "old.jar", []), ("new", "new.jar", []))
GROUPS = {"startup": (10, "go depth 1", PAIR), "peak": (3, "go depth 13", PAIR),
          "threads": (3, "go depth 13", tuple((n, jar, THREADS) for n, jar, _ in PAIR)),
          "tables": (3, "go depth 13", (("without", "new.jar", []), ("with", "new.jar", TABLES)))}


def row(name, jar, commands, go):
    return {"name": name, "jvm": ["--add-modules", "jdk.incubator.vector", "-jar", jar], "commands": commands, "go": go}


def files():
    """Every variant file as (name, rounds, rows)."""
    for group, (rounds, go, cases) in GROUPS.items():
        for evaluator, options in EVALUATORS.items():
            yield f"{group}-{evaluator}", rounds, [row(name, jar, more + options, go) for name, jar, more in cases]


def variants(out):
    for name, rounds, rows in files():
        (out / f"{name}.json").write_text(json.dumps(rows, indent=1) + "\n")
        print(name, rounds)


def report(out):
    limits, figures, results = {}, {}, {}
    for name, rounds, rows in files():
        results[name] = runs(out / f"{name}-results.json")
        assert {k: len(v) for k, v in results[name].items()} == {r["name"]: rounds for r in rows}, (name, "incomplete")
    for evaluator in EVALUATORS:
        part = {group: results[f"{group}-{evaluator}"] for group in GROUPS}
        ms = {k: median(r["ms"] for r in v) for k, v in part["startup"].items()}
        peak = {k: median(r["peak_bytes"] for r in v) for k, v in part["peak"].items()}
        at_13, four, tables = ({k: memory(v) for k, v in part[g].items()} for g in ("peak", "threads", "tables"))
        for name, value, limit in (("start_up_ms_above_old", ms["new"] - ms["old"], STARTUP_MAX_MS),
                                   ("peak_mib_above_old", (peak["new"] - peak["old"]) / MIB, PEAK_MAX_MIB)):
            limits[f"{evaluator} {name}"] = {"value": round(value, 3), "limit": limit, "pass": value <= limit}
        figures[evaluator] = {"start_up_ms": ms, "depth_13_mib": at_13, "four_threads_mib": four, "tables_mib": tables,
                              "tables_cost_mib": round(tables["with"]["peak_working_set"] - tables["without"]["peak_working_set"], 1)}
    return {"pass": all(v["pass"] for v in limits.values()), "limits": limits, "reported_without_a_limit": figures}


def check():
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        for name, _, rows in files():
            text = json.dumps(rows)
            assert len(rows) == 2 and ("SyzygyPath" in text) == name.startswith("tables"), name
            assert ("old.jar" in text) == name.startswith(("startup", "peak", "threads")), name
            assert "old.jar" not in text or rows[0]["commands"] == rows[1]["commands"] and rows[0]["go"] == rows[1]["go"], name

        def results(extra_ms, extra_mib):
            for name, rounds, rows in files():
                records = []
                for r in rows:
                    new = r["name"] in ("new", "with")
                    records += [{"variant": r["name"], "ms": 400 + extra_ms * new, "peak_bytes": int((170 + extra_mib * new) * MIB), "peak_mib": round(170 + extra_mib * new, 1),
                                 "private_end_mib": 600, "samples": [[0, 170, 600]]}] * rounds
                (out / f"{name}-results.json").write_text(json.dumps({"records": records}))
            return report(out)
        good = results(300, 10)
        assert good["pass"] and len(good["limits"]) == 4 and good["reported_without_a_limit"]["network"]["tables_cost_mib"] == 10, good
        for bad in ((301, 0), (0, 10 + 1 / 256)):  # one page of 4 KiB above the limit
            assert sum(not v["pass"] for v in results(*bad)["limits"].values()) == 2, bad  # the same limit, for both evaluators
    print("known answers ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    elif sys.argv[1] == "variants":
        variants(Path(sys.argv[2]))
    else:
        result = report(Path(sys.argv[2]))
        print(json.dumps(result, indent=1))
        sys.exit(0 if result["pass"] else 1)
