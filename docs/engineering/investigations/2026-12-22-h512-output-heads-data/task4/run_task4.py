#!/usr/bin/env python3
"""The WSL part of Task 4, with the tools of stage B and #562. At most 6 engine processes at a time.

  convert      the three network files, each made twice
  correctness  parity (vector and scalar), accumulators, benches
  count        networkScore calls in the depth 13 bench of s512_base, for the cost of the head
  searches     mates and endgames for both candidates and s512_base
  judge        the gates of qual_gates.py, and the tables by mate length and endgame class

usage: run_task4.py STEP --work DIR     Results go to results/task4/ beside this folder, engine files to WORK/h512-heads/task4/
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
DATA, INV = HERE.parent, HERE.parents[1]
STAGE_B, QUAL = INV / "2026-12-21-vnue-v2-output-head-data/stage-b", INV / "2026-12-21-empyrean-candidate-qualification-data"
sys.path.insert(0, str(STAGE_B))
import run_gates as g  # noqa: E402

OUT = DATA / "results/task4"
CANDIDATES = {"h512_s8_a": ("screlu", 8, 451), "h512_s1_a": ("screlu", 1, 452)}
BASE, BASE_V2, BASE_NODES = "s512_base", "s512_base-v2-ob8", 4_931_216
PINS = {"engine-under-test.jar": "4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda", "s512_base.nnue": "177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07"}
STOCKFISH = "65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5"


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def quantised(work, net):
    path, want = work / f"h512-heads/runs/{net}/{net}-40/quantised.bin", json.loads((DATA / "results/final.json").read_text())["networks"][net]
    assert sha(path) == want["quantised_sha256"] and want["scale"] == CANDIDATES[net][2], net
    return path


def convert(work, nets):
    for name in PINS:
        shutil.copy(work / "vnue-v2/stage-b" / name, nets / name)
    made = {}
    for turn in ("", ".second"):
        for net, (act, ob, scale) in CANDIDATES.items():
            subprocess.run([sys.executable, str(STAGE_B / "convert_vnue_v2.py"), str(quantised(work, net)), str(nets / f"{net}.nnue{turn}"), net, "512", act, str(ob), str(scale)], check=True)
        subprocess.run([sys.executable, str(STAGE_B / "v1_to_v2.py"), str(nets / f"{BASE}.nnue"), str(nets / f"{BASE_V2}.nnue{turn}"), "8"], check=True)
    for net in (*CANDIDATES, BASE_V2):
        second = nets / f"{net}.nnue.second"
        made[f"{net}.nnue"] = sha(nets / f"{net}.nnue")
        assert sha(second) == made[f"{net}.nnue"]
        second.unlink()
    (HERE / "networks.SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in {**made, **PINS}.items()))


def pinned(nets):
    for line in (HERE / "networks.SHA256SUMS").read_text().splitlines():
        want, name = line.split()
        assert sha(nets / name) == want, name


def correctness(work, nets):
    jar, tmp = str(nets / "engine-under-test.jar"), nets / "parts"
    fens = STAGE_B / "sets/parity-positions.txt"
    g.run_all([([sys.executable, str(STAGE_B / "parity_v2.py"), jar, str(nets / f"{net}.nnue"), str(quantised(work, net)), "512", act, str(ob), str(scale), str(fens), *extra],
                OUT / f"parity-{net}-{path}.txt") for net, (act, ob, scale) in CANDIDATES.items() for path, extra in (("vector", []), ("scalar", ["--scalar"]))])
    bench = {f"bench-{net}-{i}": net for net in CANDIDATES for i in (1, 2)} | {f"bench-{BASE}": BASE, f"bench-{BASE_V2}": BASE_V2}
    g.run_all([(g.JAVA + [jar, "--bench", "13", "--eval-type", "NNUE", "--eval-file", str(nets / f"{net}.nnue")], OUT / f"{name}.txt") for name, net in bench.items()])
    nodes = {name: int(re.search(r"Nodes searched:\s*(\d+)", (OUT / f"{name}.txt").read_text())[1]) for name in bench}
    result = {"bench_nodes": nodes, "parity": {}, "accumulators": {}}
    for net in CANDIDATES:
        subprocess.run([sys.executable, str(STAGE_B / "accumulator_depths.py"), jar, str(nets / f"{net}.nnue"), str(OUT / f"accumulator-depths-{net}.json")], check=True)
        a = json.loads((OUT / f"accumulator-depths-{net}.json").read_text())
        result["accumulators"][net] = {k: a[k] for k in ("searches", "completed_depth_11", "nodes", "desync_reports")}
        for path in ("vector", "scalar"):
            p = json.loads((OUT / f"parity-{net}-{path}.txt").read_text().splitlines()[0])
            result["parity"][f"{net} {path}"] = {k: p[k] for k in ("path", "positions", "exact", "negative_inexact_division", "limited_scores", "min_score", "max_score", "failures")}
    result["gates"] = {net: {"parity": all(result["parity"][f"{net} {p}"][k] == 200 for p in ("vector", "scalar") for k in ("positions", "exact")) and not any(result["parity"][f"{net} {p}"]["failures"] for p in ("vector", "scalar")),
                             "accumulators": tuple(result["accumulators"][net][k] for k in ("searches", "completed_depth_11", "desync_reports")) == (100, 100, 0),
                             "bench": nodes[f"bench-{net}-1"] == nodes[f"bench-{net}-2"] and nodes[f"bench-{BASE}"] == nodes[f"bench-{BASE_V2}"] == BASE_NODES} for net in CANDIDATES}
    (OUT / "correctness.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    assert all(all(x.values()) for x in result["gates"].values())
    tmp.mkdir(exist_ok=True)


def count(work, nets):
    """The patch of stage B, applied to the class source of the qualified commit. Only this class is compiled, and it is put in front of the jar."""
    src, commit = nets / "count", "1a8822d6e7df6214b23e0f97ce9983d50db48d9c"
    (src / "classes").mkdir(parents=True, exist_ok=True)
    path = "engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/NnueEvaluator.java"
    (src / "NnueEvaluator.java").write_bytes(subprocess.run(["git", "-C", str(HERE), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout)
    subprocess.run(["patch", "-s", str(src / "NnueEvaluator.java"), str(STAGE_B / "count-network-evaluations.patch")], check=True)
    jar = str(nets / "engine-under-test.jar")
    subprocess.run(["javac", "--add-modules", "jdk.incubator.vector", "-nowarn", "-cp", jar, "-d", str(src / "classes"), str(src / "NnueEvaluator.java")], check=True, capture_output=True)
    main_class = re.search(r"Main-Class: (\S+)", subprocess.run(["unzip", "-p", jar, "META-INF/MANIFEST.MF"], check=True, capture_output=True, text=True).stdout)[1]
    text = subprocess.run(["java", "--add-modules", "jdk.incubator.vector", "-cp", f"{src / 'classes'}:{jar}", main_class, "--bench", "13", "--eval-type", "NNUE", "--eval-file", str(nets / f"{BASE}.nnue")],
                          check=True, capture_output=True, text=True).stdout
    assert int(re.search(r"Nodes searched:\s*(\d+)", text)[1]) == BASE_NODES
    (OUT / "count-network-evaluations.txt").write_text(text)
    print(text.splitlines()[-1])


def searches(work, nets):
    assert all(all(x.values()) for x in json.loads((OUT / "correctness.json").read_text())["gates"].values())
    jar, tmp, order = str(nets / "engine-under-test.jar"), nets / "parts", (BASE, *CANDIDATES)
    for kind, script, extra in (("mates", "mate_budgets.py", ["--budgets", "1000000"]), ("endgame", "outcome_moves.py", ["--nodes", "50000", "--syzygy", str(work / "successor/data/syzygy-345")])):
        assert not (OUT / f"{kind}-{BASE}.json").exists(), "the searches run once"
        source = DATA / f"sets/h512-{kind}.jsonl"
        assert f"{sha(source)}  {source.name}" in (DATA / "sets/SHA256SUMS").read_text()
        lines = source.read_text().splitlines()
        at, parts = {json.loads(x)["id"]: i for i, x in enumerate(lines)}, g.slices(lines, 2, tmp, kind)
        g.run_all([([sys.executable, str(g.VERIFICATION / script), "--jar", jar, "--network", str(nets / f"{net}.nnue"), "--set", str(parts[i]), "--out", str(tmp / f"{kind}-{net}.{i}.json"), *extra],
                    tmp / f"{kind}-{net}.{i}.log") for net in order for i in (0, 1)])
        for net in order:
            data = [json.loads((tmp / f"{kind}-{net}.{i}.json").read_text()) for i in (0, 1)]
            data = [d[0] for d in data] if kind == "mates" else data
            rows = sorted((r for d in data for r in d["rows"]), key=lambda r: at[r["id"]])
            assert kind == "endgame" or len(rows) == 1000
            (OUT / f"{kind}-{net}.json").write_text(json.dumps({**data[0], "rows": rows}))
            print(kind, net, len(rows), flush=True)
    (OUT / "mates-all.json").write_text(json.dumps([json.loads((OUT / f"mates-{net}.json").read_text()) for net in order]))


def judge(work, nets):
    exe = pathlib.Path(shutil.which("stockfish")).resolve()
    assert sha(exe) == STOCKFISH
    jar, files = str(nets / "engine-under-test.jar"), {net: str(nets / f"{net}.nnue") for net in (BASE, *CANDIDATES)}
    subprocess.run([sys.executable, str(QUAL / "qual_gates.py"), "check-mates", "--mates-json", str(OUT / "mates-all.json"), "--set", str(DATA / "sets/h512-mates.jsonl"), "--stockfish", str(exe), "--jar", jar,
                    "--baseline", f"{BASE}.nnue", "--networks", ",".join(f"{n}.nnue={p}" for n, p in files.items()), "--out", str(OUT / "gates-mates.json")], check=True)
    subprocess.run([sys.executable, str(QUAL / "qual_gates.py"), "check-endgame", "--empyrean", str(OUT / f"endgame-{BASE}.json"),
                    *(x for n in CANDIDATES for x in ("--candidate", f"{n}={OUT / f'endgame-{n}.json'}")), "--out", str(OUT / "gates-endgame.json")], check=True)
    tables = {"endgame_kept_by_class": {}, "endgame_positions_by_class": {}}
    for net in (BASE, *CANDIDATES):
        rows = json.loads((OUT / f"endgame-{net}.json").read_text())["rows"]
        tables["endgame_kept_by_class"][net] = dict(collections.Counter(r["cls"] for r in rows if r["ok"]))
        tables["endgame_positions_by_class"] = dict(collections.Counter(r["cls"] for r in rows))
    (OUT / "tables.json").write_text(json.dumps(tables, indent=1) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    steps = {"convert": convert, "correctness": correctness, "count": count, "searches": searches, "judge": judge}
    p.add_argument("step", choices=steps), p.add_argument("--work", type=pathlib.Path, required=True)
    a = p.parse_args()
    nets = a.work / "h512-heads/task4"
    nets.mkdir(parents=True, exist_ok=True), (nets / "parts").mkdir(exist_ok=True), OUT.mkdir(parents=True, exist_ok=True)
    if a.step != "convert":
        pinned(nets)
    steps[a.step](a.work, nets)


if __name__ == "__main__":
    main()
