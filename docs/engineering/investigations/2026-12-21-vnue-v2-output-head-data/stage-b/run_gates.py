#!/usr/bin/env python3
"""Run the WSL checks of the stage B protocol, in parallel pieces with at most 6 engine processes.

  correctness  accumulators of the candidate (section 4, item 2) and the benches of items 3 to 5
  searches     the mate and endgame searches of section 6 for the candidate and the opponent

The searches are those of `mate_budgets.py` and `outcome_moves.py`, started on three slices of a set per network and
joined again in set order. Every search starts from an empty table (`ucinewgame`), so a slice changes no result. The
judgement is left to `qual_gates.py` of #562.

Run under the shared host lock: uv run --offline --with chess python run_gates.py correctness|searches --jar JAR --nets DIR --out DIR
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
INV = HERE.parents[1]
VERIFICATION = INV / "2026-12-21-empyrean-direction-study-verification-data"
ACCUMULATORS = INV / "2026-12-17-first-own-network-data" / "accumulators.sh"
CANDIDATE, OPPONENT = "s_screlu_ob8", "s512_base"
JAVA = ["java", "--add-modules", "jdk.incubator.vector", "-jar"]


def run_all(jobs):
    """Start every (command, output file) at once, wait for all of them, and fail when one failed."""
    procs = [(cmd, out, subprocess.Popen(cmd, stdout=open(out, "w"), stderr=subprocess.STDOUT)) for cmd, out in jobs]
    failed = [f"{out}: exit {p.returncode}" for _, out, p in procs if p.wait() != 0]
    assert not failed, failed


def slices(lines, n, folder, name):
    paths = []
    for i in range(n):
        path = folder / f"{name}.{i}"
        path.write_text("".join(line + "\n" for line in lines[i::n]), encoding="utf-8")
        paths.append(path)
    return paths


def correctness(a, tmp):
    nnue = lambda net: ["--eval-type", "NNUE", "--eval-file", str(a.nets / f"{net}.nnue")]
    benches = {f"bench-{CANDIDATE}-1": nnue(CANDIDATE), f"bench-{CANDIDATE}-2": nnue(CANDIDATE),
               f"bench-{OPPONENT}": nnue(OPPONENT), "bench-empyrean-1": nnue("empyrean-1"),
               "bench-empyrean-1-v2-ob8": nnue("empyrean-1-v2-ob8"), "bench-classical": ["--eval-type", "Classical"]}
    run_all([(JAVA + [str(a.jar), "--bench", "13"] + args, a.out / f"{name}.txt") for name, args in benches.items()])
    nodes = {name: int(re.search(r"Nodes searched:\s*(\d+)", (a.out / f"{name}.txt").read_text())[1]) for name in benches}

    fens = (HERE / "sets" / "parity-positions.txt").read_text(encoding="utf-8").split("\n")
    fens = [f for f in fens if f][::2]
    assert len(fens) == 100
    parts = slices(fens, 4, tmp, "accumulator-fens")
    run_all([(["bash", str(ACCUMULATORS), str(a.jar), str(a.nets / f"{CANDIDATE}.nnue"), str(p), "25"],
              tmp / f"accumulators.{i}") for i, p in enumerate(parts)])
    lines = [(tmp / f"accumulators.{i}").read_text().strip() for i in range(4)]
    found = [re.fullmatch(r"searches (\d+) of (\d+)  nodes (\d+)  desync reports (\d+)", line) for line in lines]
    totals = [sum(int(m[k]) for m in found) for k in (1, 2, 3, 4)]
    result = {"bench_nodes": nodes, "accumulators": dict(zip(("searches", "requested", "nodes", "desync_reports"), totals))}
    (a.out / "correctness.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


def searches(a, tmp):
    sets = {k: (HERE / "sets" / f"stage-b-{k}.jsonl").read_text(encoding="utf-8").splitlines() for k in ("mates", "endgame")}
    order = {k: {json.loads(line)["id"]: i for i, line in enumerate(rows)} for k, rows in sets.items()}
    parts = {k: slices(rows, 3, tmp, k) for k, rows in sets.items()}

    def cmd(kind, net, part, out):
        script = {"mates": "mate_budgets.py", "endgame": "outcome_moves.py"}[kind]
        extra = {"mates": ["--budgets", "1000000"], "endgame": ["--nodes", "50000", "--syzygy", str(a.syzygy)]}[kind]
        return [sys.executable, str(VERIFICATION / script), "--jar", str(a.jar), "--network", str(a.nets / f"{net}.nnue"),
                "--set", str(part), "--out", str(out)] + extra

    for kind in ("mates", "endgame"):
        names = [(net, i) for net in (OPPONENT, CANDIDATE) for i in range(3)]
        run_all([(cmd(kind, net, parts[kind][i], tmp / f"{kind}-{net}.{i}.json"), tmp / f"{kind}-{net}.{i}.log")
                 for net, i in names])
        merged = {}
        for net in (OPPONENT, CANDIDATE):
            data = [json.loads((tmp / f"{kind}-{net}.{i}.json").read_text()) for i in range(3)]
            data = [d[0] for d in data] if kind == "mates" else data
            rows = sorted((r for d in data for r in d["rows"]), key=lambda r: order[kind][r["id"]])
            merged[net] = {**data[0], "rows": rows}
        if kind == "mates":
            assert all(len(m["rows"]) == 1000 for m in merged.values())
            (a.out / "mates-all.json").write_text(json.dumps(list(merged.values())), encoding="utf-8")
        else:
            for net, m in merged.items():
                (a.out / f"endgame-{net}.json").write_text(json.dumps(m), encoding="utf-8")
        print(kind, {net: len(m["rows"]) for net, m in merged.items()}, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("step", choices=("correctness", "searches"))
    p.add_argument("--jar", type=pathlib.Path, required=True)
    p.add_argument("--nets", type=pathlib.Path, required=True, help="folder with the .nnue files")
    p.add_argument("--syzygy", type=pathlib.Path)
    p.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args()
    tmp = a.out / "parts"
    tmp.mkdir(parents=True, exist_ok=True)
    {"correctness": correctness, "searches": searches}[a.step](a, tmp)


if __name__ == "__main__":
    main()
