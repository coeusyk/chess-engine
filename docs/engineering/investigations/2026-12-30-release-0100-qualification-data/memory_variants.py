"""Variants and verdict of the start-up and memory session of the release: the new jar against v0.9.0 (section 4 of v0.10.0-readiness.md).

    python3 memory_variants.py variants SESSION_DIR     write the variant files for mem-series.ps1
    python3 memory_variants.py report SESSION_DIR       limits and reported figures from the results, as JSON. Exit 1 when a limit is missed
    python3 memory_variants.py check                    known answers, needs no engine

The run folder holds new.jar, old.jar, empyrean-1.nnue and tables/. mem-series.ps1 starts the engine there, so no name has a folder.
Every file has two variants. mem-series.ps1 rotates the order each round, so two variants alternate exactly, and it cannot read a file with one.
The growth of new has no partner, so its file holds new with both evaluators, which are not compared.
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

STARTUP_MAX_MS, PEAK_MAX_MIB, GROWTH_MAX_MIB = 300, 10.0, 5.0
EVALUATORS = {"classical": [], "network": ["setoption name StrictNnue value true", "setoption name EvalFile value empyrean-1.nnue",
                                           "setoption name EvalType value NNUE"]}
THREADS, TABLES = ["setoption name Threads value 4"], ["setoption name SyzygyPath value tables"]
# name: rounds, go command, and the two variants as (name, jar, further commands)
PAIR = (("old", "old.jar", []), ("new", "new.jar", []))
GROUPS = {"startup": (10, "go depth 1", PAIR), "peak": (3, "go depth 13", PAIR),
          "threads": (3, "go depth 13", tuple((n, jar, THREADS) for n, jar, _ in PAIR)),
          "tables": (3, "go depth 13", (("without", "new.jar", []), ("with", "new.jar", TABLES)))}
GROWTH = (2, "go movetime 120000")


def row(name, jar, commands, go):
    return {"name": name, "jvm": ["--add-modules", "jdk.incubator.vector", "-jar", jar], "commands": commands, "go": go}


def files():
    """Every variant file as (name, rounds, rows)."""
    for group, (rounds, go, cases) in GROUPS.items():
        for evaluator, options in EVALUATORS.items():
            yield f"{group}-{evaluator}", rounds, [row(name, jar, more + options, go) for name, jar, more in cases]
    yield "growth-new", GROWTH[0], [row(evaluator, "new.jar", options, GROWTH[1]) for evaluator, options in EVALUATORS.items()]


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
        at_13, four, tables = ({k: memory(v) for k, v in part[g].items()} for g in ("peak", "threads", "tables"))
        long = memory(results["growth-new"][evaluator])
        for name, value, limit in (("start_up_ms_above_old", ms["new"] - ms["old"], STARTUP_MAX_MS),
                                   ("peak_mib_above_old", at_13["new"]["peak_working_set"] - at_13["old"]["peak_working_set"], PEAK_MAX_MIB),
                                   ("growth_mib_of_new", long["growth"], GROWTH_MAX_MIB)):
            limits[f"{evaluator} {name}"] = {"value": round(value, 1), "limit": limit, "pass": round(value, 1) <= limit}
        figures[evaluator] = {"start_up_ms": ms, "depth_13_mib": at_13, "four_threads_mib": four, "two_minutes_mib": long, "tables_mib": tables,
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

        def results(extra_ms, extra_mib, rise):
            for name, rounds, rows in files():
                records, long = [], name == "growth-new"
                for r in rows:
                    new = r["name"] in ("new", "with")
                    samples = [[t * 1000, 170 + (rise if t > 90 else 0), 600] for t in range(121 if long else 2)]
                    records += [{"variant": r["name"], "ms": (120_000 if long else 400) + extra_ms * new, "peak_mib": 170 + extra_mib * new,
                                 "private_end_mib": 600, "samples": samples}] * rounds
                (out / f"{name}-results.json").write_text(json.dumps({"records": records}))
            return report(out)
        good = results(300, 10, 5)
        assert good["pass"] and len(good["limits"]) == 6 and good["reported_without_a_limit"]["network"]["tables_cost_mib"] == 10, good
        for bad in ((301, 0, 0), (0, 10.1, 0), (0, 0, 5.1)):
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
