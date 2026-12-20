#!/usr/bin/env python3
"""Rebuild the reported statistics of the time-odds match from committed files only.

    python3 -B reproduce.py

1. Checks SHA256SUMS, the opening book and the two helper modules in tools/ against the hashes recorded for the run.
2. Runs the unchanged analyze.py (self-test, match, smoke pair) in a temporary folder and requires the same JSON as the
   committed results.
3. Runs the original parser on the smoke pair and requires the failed result that stopped the first attempt.
4. Prints the figures that analyze.py does not produce: the exclusion added after the match, the split by period, the
   growth of the search per ply and the share of the work in earlier iterations.
"""

import hashlib
import json
import math
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
BOOK = REPO / "tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/noob_3moves.epd"
PINNED = {BOOK: "2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347",
          REPO / "tools/release-sprt-analyze.py": "ecdaa7a74d6d1a6ca2ea2ff77b4bdd0fffc3dc86edfded7450a14672c897f584",
          REPO / "tools/match_validation.py": "4a2f370404cd396f052da68c928128b3b731dd82bd8ded7984bbdb36110bf3a3"}
OTHER_WORK = (datetime(2026, 12, 17, 5, 12), datetime(2026, 12, 17, 5, 37))  # UTC, the unplanned session


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyse(root, stage, pairs, script="analyze.py"):
    subprocess.run([sys.executable, "-B", str(root / "bin" / script), str(root / "out" / stage), "--pairs", str(pairs),
                    "--book", str(BOOK)], stdout=subprocess.DEVNULL)  # exit 1 means an invalid run, which the JSON states
    return json.loads((root / "out" / stage / "result.json").read_text())


def elo(score):
    return 400 * math.log10(score / (1 - score))


def paired(games):
    by_opening = defaultdict(list)
    for g in games:
        by_opening[g["fen"]].append(g["new"])
    pairs = [sum(v) / 2 for v in by_opening.values() if len(v) == 2]
    mean, half = statistics.mean(pairs), 1.959964 * statistics.stdev(pairs) / math.sqrt(len(pairs))
    return f"{len(pairs)} pairs, {elo(mean):.1f} ({elo(mean - half):.1f} to {elo(mean + half):.1f})"


def read_games(text):
    games = []
    for block in filter(str.strip, re.split(r"(?m)^(?=\[Event\s)", text)):
        head, body = block.split("\n\n", 1)
        t = dict(re.findall(r'(?m)^\[(\w+) "(.*)"\]', head))
        start, end = (datetime.fromisoformat(t[k][:19]) - timedelta(hours=5, minutes=30) for k in ("GameStartTime", "GameEndTime"))
        white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[t["Result"]]
        black_first = t["FEN"].split()[1] == "b"
        moves = {"NEW": [], "OLD": []}
        for i, (_, comment) in enumerate(re.findall(r"(?:\d+\.+\s+)?([^\s{}]+)(?:\s+\{([^}]*)\})?", body)):
            found = re.search(r"/(\d+) ([\d.]+)s", comment)
            if found and i < 60:
                moves[t["White"] if (i + black_first) % 2 == 0 else t["Black"]].append((int(found[1]), float(found[2])))
        games.append({"fen": t["FEN"], "new": white if t["White"] == "NEW" else 1 - white, "moves": moves,
                      "period": "before" if end < OTHER_WORK[0] else "after" if start >= OTHER_WORK[1] else "overlapping"})
    return games


def earlier_iterations(path):
    """Shares of nodes and time spent before the iteration that was running, or the last one completed, when a search ended."""
    nodes = time = earlier_nodes = earlier_time = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "TIMEDIAG" not in line:
            continue
        f = dict(re.findall(r"(\w+)=(\S+)", line))
        if f["depth_trace"] == "-":
            continue
        done = [(0, 0, 0)] + [tuple(map(int, x.split(":"))) for x in f["depth_trace"].split(",")]  # depth, ms, nodes so far
        aborted = int(f["aborted_nodes"])
        _, before_ms, before_nodes = done[-1] if aborted else done[-2]
        nodes, time = nodes + done[-1][2] + aborted, time + int(f["elapsed_ms"])
        earlier_nodes, earlier_time = earlier_nodes + before_nodes, earlier_time + before_ms
    return earlier_nodes / nodes, earlier_time / time


def main():
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        assert sha(HERE / name) == digest, f"{name} differs from SHA256SUMS"
    for path, digest in PINNED.items():
        assert sha(path) == digest, f"{path.name} is not the version used for the run"
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        with zipfile.ZipFile(HERE / "records.zip") as z:
            z.extractall(root / "out")
        (root / "bin").mkdir()
        for path in (HERE / "analyze.py", HERE / "analyze-original.py", *list(PINNED)[1:]):
            shutil.copy(path, root / "bin")
        (root / "out/match/monitor").mkdir()
        shutil.copy(HERE / "pressure.jsonl", root / "out/match/monitor")
        shutil.copy(HERE / "match.pgn", root / "out/match")
        shutil.copy(HERE / "smoke.pgn", root / "out/smoke/match.pgn")
        shutil.copytree(root / "out/smoke", root / "preserved-smoke-20261217/out-smoke")  # the self-test fixture
        subprocess.run([sys.executable, "-B", str(root / "bin/analyze.py"), "--self-test"], check=True)
        assert analyse(root, "match", 200) == json.loads((HERE / "result.json").read_text()), "match result differs"
        print("match: same result as result.json")
        for script, name in (("analyze.py", "smoke-result-corrected.json"), ("analyze-original.py", "smoke-result-original.json")):
            assert analyse(root, "smoke", 1, script) == json.loads((HERE / name).read_text()), f"{name} differs"
            print(f"smoke pair with {script}: same result as {name}")
        for side, clock in (("new", "short"), ("old", "long")):
            by_nodes, by_time = earlier_iterations(root / f"out/match/{side}.stderr.txt")
            print(f"earlier iterations, {clock} side: {by_nodes:.1%} of reported nodes, {by_time:.1%} of time,",
                  f"reuse ceiling {1 / (1 - by_nodes):.2f}x by nodes and {1 / (1 - by_time):.2f}x by time")
    games = read_games((HERE / "match.pgn").read_text(encoding="utf-8"))
    print("all games:", paired(games))
    print("without games overlapping the other session (added after the match):", paired([g for g in games if g["period"] != "overlapping"]))
    pooled = {side: [m for g in games for m in g["moves"][side]] for side in ("NEW", "OLD")}
    for period in ("before", "overlapping", "after"):
        chosen = [g for g in games if g["period"] == period]
        cells = [[m for g in chosen for m in g["moves"][side]] for side in ("NEW", "OLD")]
        print(f"{period}: {len(chosen)} games, first 60 plies, short / long:",
              " / ".join(f"depth {statistics.mean(d for d, _ in c):.2f} in {statistics.mean(s for _, s in c):.3f} s" for c in cells))
    depth, time = ([statistics.mean(m[i] for m in pooled[side]) for side in ("NEW", "OLD")] for i in (0, 1))
    print(f"growth per ply, first 60 plies: {(time[1] / time[0]) ** (1 / (depth[1] - depth[0])):.2f}")


if __name__ == "__main__":
    main()
