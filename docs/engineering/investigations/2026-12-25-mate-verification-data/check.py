"""Recompute the numbers of ../2026-12-25-mate-verification.md from the files in this folder. No engine is needed.
The desktop part also uses tools/bench_gate.py and tools/match_validation.py of the repository."""
import csv
import math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rows(name):
    with open(HERE / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def expect(label, got, want):
    assert got == want, f"{label}: {got} is not {want}"
    print("ok", label, got)


# Production bench: sums, parity with the switch off, positions that change
for evaluator, sums, changed in (("classical", (4393349, 4393349, 4387839, 4668230, 4256298), (0, 0, 4, 31, 7)),
                                 ("empyrean-1", (4511289, 4511289, 4660948, 4865861, 4560488), (0, 0, 7, 31, 8))):
    bench = [[int(v) for k, v in r.items() if k not in ("hash MB", "evaluator", "position", "source on develop")]
             for r in rows("bench-nodes.tsv") if r["evaluator"] == evaluator and r["hash MB"] == "16"]
    expect(f"bench {evaluator} nodes", tuple(map(sum, zip(*bench))), sums)
    expect(f"bench {evaluator} positions changed", tuple(sum(p[0] != p[i] for p in bench) for i in range(5)), changed)

for r in rows("bench-nodes.tsv"):
    assert r["hash MB"] == "64" or r["develop"] == r["candidate"] or r["source on develop"] == "yes", r
print("ok only bench positions with a source on develop change")
for evaluator in ("classical", "empyrean-1"):
    large = [r for r in rows("bench-nodes.tsv") if r["evaluator"] == evaluator and r["hash MB"] == "64"]
    base = sum(int(r["develop"]) for r in large)
    print(f"   bench {evaluator} with 64 MB:", ", ".join(f"{k} {100 * sum(int(r[k]) for r in large) / base - 100:+.2f} %" for k in ("candidate", "conservative guard")))

# Diagnostic counters: nothing unproven is left
counters = {r["counter"]: r for r in rows("counters.tsv")}
expect("sources on develop", [counters["sources, claim"][f"develop mixed-200k {e}"] for e in ("classical", "empyrean-1")], ["89", "222"])
for name, r in counters.items():
    if ("unproven" in name or name == "sources, claim") and "without unproven" not in name or "TWICE" in name:
        assert all(v in ("0", "") for k, v in r.items() if k.startswith("candidate")), name
print("ok no unproven counter and no move searched twice with the correction")

# Cost of the second passes. The budget is searches times nodes per search.
for r in rows("verification-cost.tsv"):
    budget = int(r["searches"]) * (1_000_000 if "1m" in r["run"] else 200_000)
    print(f"   {r['run']} {r['evaluator']}: {r['passes']} passes, {r['cost total']} entries, "
          f"{100 * int(r['cost total']) / budget:.4f} % of the budget, largest {r['cost max']}, "
          f"worst search {100 * int(r['largest total of one search']) * int(r['searches']) / budget:.2f} %")
expect("passes in all runs", sum(int(r["passes"]) for r in rows("verification-cost.tsv")), 21983)
expect("nested passes", sum(int(r["nested"]) for r in rows("verification-cost.tsv")), 33)

# Verdicts of the solver in the tree and at the root
claims = Counter()
for r in rows("claims-proved.tsv"):
    claims[r["claims"].split(",")[0], r["evaluator"], r["verdict"]] += int(r["distinct claims"])
expect("claims of the correction", {k[1:]: v for k, v in claims.items() if k[0] == "correction"}, {("classical", "TRUE"): 4296763, ("empyrean-1", "TRUE"): 4501664})
expect("unsupported claims of develop", {k[1:]: v for k, v in claims.items() if k[0] == "develop"},
       {("classical", "FALSE"): 49, ("classical", "TRUE"): 21, ("empyrean-1", "FALSE"): 127, ("empyrean-1", "TRUE"): 46})
expect("root claims", dict(Counter(r["verdict"] for r in rows("root-claims.tsv"))), {"TRUE": 802, "UNCHECKED": 28})


# Known mates
def sign(a, b):
    return 1.0 if a + b == 0 else min(1.0, 2 * sum(math.comb(a + b, k) for k in range(min(a, b) + 1)) / 2 ** (a + b))


def found(score):
    kind, value = score.split()
    return kind == "mate" and int(value) > 0


for evaluator, want in (("classical", {"develop": 730, "candidate": 729, "guard": 734}), ("empyrean-1", {"develop": 771, "candidate": 769, "guard": 769})):
    mates = [r for r in rows("tactical-1m.tsv") if r["evaluator"] == evaluator and r["known mate"] != "-"]
    expect(f"known mates {evaluator}", {a: sum(found(r[f"{a} score"]) for r in mates) for a in want}, want)
    for arm in ("candidate", "guard"):
        lost = [r["id"] for r in mates if found(r["develop score"]) and not found(r[f"{arm} score"])]
        gained = [r["id"] for r in mates if not found(r["develop score"]) and found(r[f"{arm} score"])]
        print(f"   {arm}: lost {len(lost)}, gained {len(gained)}, sign test p = {sign(len(lost), len(gained)):.2f}", lost if arm == "candidate" else "")
deep = rows("tactical-10m.tsv")
expect("searched again at 10,000,000 nodes", dict(Counter(r["evaluator"] for r in deep)), {"classical": 33, "empyrean-1": 29})
expect("mates in 3 or less found by one side only", [r["id"] for r in deep if int(r["known mate"]) <= 3 and found(r["develop score"]) != found(r["candidate score"])], [])

# Depth 10 on the late positions
for evaluator in ("classical", "empyrean-1"):
    late = [r for r in rows("fixed-depth-late-a.tsv") if r["evaluator"] == evaluator]
    for arm in ("candidate", "guard"):
        base, other = [int(r["develop nodes"]) for r in late], [int(r[f"{arm} nodes"]) for r in late]
        print(f"   depth 10 {evaluator} {arm}: nodes {sum(other) / sum(base):.4f}, same count {sum(a == b for a, b in zip(base, other))} of {len(late)}, "
              f"move differs {sum(r['develop move'] != r[f'{arm} move'] for r in late)}, score differs {sum(r['develop score'] != r[f'{arm} score'] for r in late)}")

# Qualification on the desktop. The files in desktop/run-* mirror the run folders, large ones gzipped.
import gzip
import hashlib
import json
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone

sys.path[:0] = [str(HERE.parents[3] / "tools"), str(HERE / "tools"), str(HERE.parent / "2026-12-22-h512-output-heads-data")]
import bench_gate  # noqa: E402
import pair_screen  # noqa: E402
import quiet_host  # noqa: E402

DESK = HERE / "desktop"
RUN = DESK / "run-classical"
# folder: (pairs, Elo, standard error, threshold, verdict)
SCREENS = {"run-classical": (500, -11.12, 8.27, -13.6, "PASS"), "run-empyrean": (1000, 5.73, 5.62, -9.25, "PASS")}


def read(path):
    packed = path.with_name(path.name + ".gz")
    return gzip.decompress(packed.read_bytes()) if packed.exists() else path.read_bytes()


def text(path):
    return read(path).decode("utf-8-sig")


def records(path):
    return [json.loads(s) for s in text(path).splitlines()]


# Byte identity with the run folders. arguments.json is the one copy that was changed, its machine paths are replaced.
for folder in SCREENS:
    listed = [s.split("  ", 1) for s in text(DESK / folder / "run.SHA256SUMS").splitlines()]
    same = [name for digest, name in listed if name != "arguments.json" and hashlib.sha256(read(DESK / folder / name)).hexdigest() == digest]
    expect(f"{folder} files equal to the run folder", len(same), len(listed) - 1)

# Time to depth gate, recomputed by the gate's own code and compared with what it printed on the desktop
for evaluator, cand, ratio, verdict in (("classical", "mate-verify", 1.0122, "PASS"), ("classical", "switch-off", 0.9947, "PASS"),
                                        ("empyrean", "mate-verify", 1.0609, "FAIL"), ("empyrean", "switch-off", 1.005, "PASS")):
    got = bench_gate.check(json.loads(text(RUN / f"bench-{evaluator}/runs.json")), "develop-722c336a", cand)
    expect(f"gate {evaluator} {cand}", (got["median_time_ratio"], got["verdict"]), (ratio, verdict))
    assert got == json.loads(text(RUN / f"gate-{evaluator}-{cand}.txt")), "not what the gate printed"

# Nodes per position on the desktop against the laptop counts with 16 MB
bench = rows("bench-nodes.tsv")
for short, evaluator in (("classical", "classical"), ("empyrean", "empyrean-1")):
    counts = {b: [int(n) for n in re.findall(r"^\s*\d+/31\s+nodes=(\d+)", text(RUN / f"accounting-{short}-{b}.txt"), re.M)]
              for b in ("develop", "switch-off", "mate-verify")}
    for build, column in (("develop", "develop"), ("switch-off", "candidate, switch off"), ("mate-verify", "candidate")):
        assert counts[build] == [int(r[column]) for r in bench if r["evaluator"] == evaluator and r["hash MB"] == "16"], (short, build)
    extra = [b - a for a, b in zip(counts["develop"], counts["mate-verify"])]
    print(f"ok desktop node counts {short}: total difference {sum(extra):+}, position 6 {extra[5]:+}, position 31 {extra[30]:+}")

# Diagnosis: time of all 31 positions, six rounds, in a fresh JVM (pass 0) and again in the same JVM (pass 1)
diagnosis = records(RUN / "diagnosis.jsonl")
for short in ("classical", "empyrean"):
    for warm in (0, 1):
        for skip in ((), (6,), (6, 31)):
            total = Counter()
            for r in diagnosis:
                if r["part"] == "bench" and r["ev"] == short and r["warm"] == warm and r["pos"] not in skip:
                    total[r["variant"], r["round"]] += r["ms"]
            print(f"   diagnosis {short} pass {warm}{f' without positions {skip}' if skip else ''}:",
                  ", ".join(f"{v} {statistics.median(total[v, k] / total['develop', k] for k in range(6)):.3f}" for v in ("mate-verify", "switch-off")))
    six = {(v, w): statistics.median(r["ms"] for r in diagnosis if r["part"] == "bench" and r["ev"] == short and r["warm"] == w and r["variant"] == v and r["pos"] == 6)
           for v in ("develop", "mate-verify") for w in (0, 1)}
    print(f"   diagnosis {short} position 6, ms develop/mate-verify: pass 0 {six['develop', 0]:.0f}/{six['mate-verify', 0]:.0f}, pass 1 {six['develop', 1]:.0f}/{six['mate-verify', 1]:.0f}")
    print(f"   diagnosis {short} peak working set MiB:", ", ".join(
        f"{v} {statistics.median(r['peak_working_set_mib'] for r in diagnosis if r['part'] == 'memory' and r['ev'] == short and r['variant'] == v):.0f}"
        for v in ("develop", "mate-verify", "switch-off")))

# Cross-engine benchmark, 64 MB. To depth 13 Vex repeats the 64 MB bench counts of the laptop.
cross = records(RUN / "cross-engine.jsonl")
for short, evaluator in (("classical", "classical"), ("empyrean", "empyrean-1")):
    for engine, column in (("vex", "develop"), ("584", "candidate")):
        got = [r["to_depth"]["13"][1] for r in cross if r["engine"] == f"{engine}-{short}" and r["part"] == "depth" and r["round"] == 0]
        assert got == [int(r[column]) for r in bench if r["evaluator"] == evaluator and r["hash MB"] == "64"], (engine, short)
    total = {(e, k): sum(r["to_depth"]["15"][0] for r in cross if r["engine"] == f"{e}-{short}" and r["part"] == "depth" and r["round"] == k)
             for e in ("vex", "584") for k in range(3)}
    nodes = {e: sum(r["nodes"] for r in cross if r["engine"] == f"{e}-{short}" and r["part"] == "depth" and r["round"] == 0) for e in ("vex", "584")}
    print(f"ok cross-engine {short}: 64 MB counts equal the laptop, depth 15 time {statistics.median(total['584', k] / total['vex', k] for k in range(3)):.3f}, "
          f"nodes {nodes['584'] / nodes['vex']:.3f}")
judged = {(r["pos"], r["move"]): r for r in records(RUN / "cross-engine-judged.jsonl")}


def centipawns(score):
    return score[1] if score[0] == "cp" else math.copysign(30000 - abs(score[1]), score[1])


for engine in sorted({r["engine"] for r in cross}):
    d15 = statistics.median(sum(r["to_depth"].get("15", [r["wall_ms"]])[0] for r in cross if r["engine"] == engine and r["part"] == "depth" and r["round"] == k)
                            for k in range(3))
    chosen = [judged[r["pos"], r["best"]] for r in cross if r["engine"] == engine and r["part"] == "time"]
    loss = [max(0, centipawns(judged[j["pos"], j["leader"]]["score"]) - centipawns(j["score"])) for j in chosen]
    print(f"   {engine}: depth 15 in {d15 / 1000:.1f} s, mean loss after 1 s {statistics.mean(loss):.1f} cp, judge's move {sum(j['move'] == j['leader'] for j in chosen)} of {len(chosen)}")

# Game positions of the first screen, 300,000 nodes each
exposure = list(csv.DictReader(text(RUN / "exposure.tsv").splitlines(), delimiter="\t"))
for short, want in (("classical", (4000, 190, 41, 14)), ("empyrean", (4000, 287, 70, 16))):
    sample = [r for r in exposure if r["evaluator"] == short]
    expect(f"exposure {short} (positions, any difference, score, move)",
           (len(sample), sum(any(r[f"develop {k}"] != r[f"candidate {k}"] for k in ("score", "nodes", "move")) for r in sample),
            *(sum(r[f"develop {k}"] != r[f"candidate {k}"] for r in sample) for k in ("score", "move"))), want)

# The screens
for folder, want in SCREENS.items():
    run = DESK / folder
    got = pair_screen.screen(text(run / "match.pgn"))
    expect(f"{folder} screen", (got["pairs"], round(got["elo"], 2), round(got["se"], 2), round(got["threshold"], 2), got["verdict"]), want)
    ends = Counter(re.findall(r"^Finished game \d+ \(.*?\): \S+ \{(.*?)\}", text(run / "match.log"), re.M))
    expect(f"{folder} finished games, time losses", (sum(ends.values()), sum(v for k, v in ends.items() if "loses on time" in k)), (2 * want[0], 0))
    expect(f"{folder} validator", json.loads(text(run / "match.postprocess/validation_report.json"))["source_reports"][0]["validation_state"], "COMPLETE_CAP")
    print(f"   95 percent interval {got['elo'] - 1.96 * got['se']:+.1f} to {got['elo'] + 1.96 * got['se']:+.1f}, ends: {dict(ends.most_common())}")
    faults = [k for k in ends if re.search("disconnect|stall|illegal|abandon", k, re.I)]
    quarantined = json.loads(text(run / "match.postprocess/validation_report.json"))["quarantined"]
    expect(f"{folder} disconnects, stalls, illegal moves, quarantined", (faults, quarantined), ([], []))
    opening = defaultdict(lambda: ([], []))
    for g in pair_screen.match_validation.parse_pgn(text(run / "match.pgn")):
        white = g.white == "NEW"
        opening[g.opening][0 if white else 1].append(pair_screen.POINTS[g.result] if white else 1 - pair_screen.POINTS[g.result])
    singles = [v for sides in opening.values() for side in sides for v in side]
    pairs = [a + b for x, y in opening.values() for a, b in zip(x, y)]
    played = json.loads(text(run / "provenance.json"))
    print(f"   wins, draws, losses {[singles.count(v) for v in (1.0, 0.5, 0.0)]}, pairs by points 0 to 2 {[pairs.count(k / 2) for k in range(5)]}, "
          f"score {got['score']:.5f}, {played['started_utc']} to {played['finished_utc']}")
    print(f"   a true loss of {1.645 * got['se'] - got['threshold']:.1f} Elo fails this screen 95 times in 100")
    free = [(int(n), datetime.fromisoformat(re.sub(r"\.\d+", "", t)).astimezone(timezone.utc))
            for t, n in (s.split() for s in text(run / "memory.txt").splitlines() if s.strip())]
    print(f"   host memory: {json.loads(text(run / 'monitor/preflight.json'))['host_ram_free_min_mib']:.0f} MiB free at the start check, "
          f"lowest {min(free)[0]} at {min(free)[1]:%H:%M:%SZ}, {sum(n < 8192 for n, _ in free)} of {len(free)} samples below 8,192 and {sum(n < 4096 for n, _ in free)} below 4,096")

# The two screens beside each other. Item 2 of the second launch note: a description, not a registered test.
a, b = (pair_screen.screen(text(DESK / folder / "match.pgn")) for folder in SCREENS)
weight = [1 / s["se"] ** 2 for s in (a, b)]
both = (a["elo"] * weight[0] + b["elo"] * weight[1]) / sum(weight)
both_se = sum(weight) ** -0.5
expect("two evaluators, not a registered test (inverse variance weights): Elo, standard error", (round(both, 1), round(both_se, 1)), (0.4, 4.6))
difference, difference_se = b["elo"] - a["elo"], math.hypot(a["se"], b["se"])
expect("difference of the screens: Elo, standard error, two-sided p", (round(difference, 1), round(difference_se, 1), round(math.erfc(difference / difference_se / math.sqrt(2)), 2)), (16.9, 10.0, 0.09))
print(f"   95 percent interval of the combined description {both - 1.96 * both_se:+.1f} to {both + 1.96 * both_se:+.1f}")

# The Empyrean I screen: the supplementary judgement of the monitor folder, and the three refused starts
run = DESK / "run-empyrean"
monitor = json.loads(text(run / "monitor/monitor-summary.json"))
verdict = quiet_host.judge(records(run / "monitor/pressure.jsonl"), monitor["started_utc"], monitor["finished_utc"])
busy = records(run / "starts/match-wsl-busy.jsonl")
print(f"   quiet_host judge: valid {verdict['valid']}, {verdict['disturbed']} of {verdict['expected_with_lost']} samples disturbed {verdict['by_reason']}, "
      f"WSL busy threads mean {sum(r['wsl_busy_threads'] * r['seconds'] for r in busy) / sum(r['seconds'] for r in busy):.3f}, largest {max(r['wsl_busy_threads'] for r in busy)}")
print(f"   WSL pages swapped in {monitor['pswpin_delta']}, out {monitor['pswpout_delta']}")
refused = [s for s in text(run / "starts/reservations.txt").splitlines() if "released" in s and not s.endswith("exit 0")]
quiet = [float(n) for i in (1, 2) for n in re.findall(r"\((\d+\.\d+), '", text(run / f"starts/match-quiet-refused-{i}.txt"))]
preflight = json.loads(text(run / "starts/monitor-refused-3/preflight.json"))
expect("refused starts", [s.split()[-1] for s in refused], ["4", "4", "97"])
print(f"   refused: {', '.join(s.split()[2] for s in refused)}; other processes used {min(quiet)} to {max(quiet)} s of processor time per minute; "
      f"preflight {preflight['host_ram_free_min_mib']:.0f} MiB free, {preflight['thresholds']['host_ram_free_min_mib']:.0f} required")

# Memory of the Empyrean I screen in more detail
pressure = records(run / "monitor/pressure.jsonl")
table = [int(s.split()[1]) for s in text(run / "memory.txt").splitlines() if s.strip()]
for label, values in (("memory.txt", table), ("pressure.jsonl", [r["host_ram_free_mib"] for r in pressure])):
    print(f"   {label}: median {statistics.median(values):.1f} MiB, {sum(v < 2048 for v in values)} of {len(values)} samples below 2,048; first two {values[:2]}")
swapped = max(zip((b["pswpin"] - a["pswpin"] for a, b in zip(pressure, pressure[1:])), (b["utc"] for b in pressure[1:])))
print(f"   WSL swap in use {preflight['vm_swap_used_kb']} KB at the refused preflight, {json.loads(text(run / 'monitor/preflight.json'))['vm_swap_used_kb']} KB at the accepted one; "
      f"most pages swapped in between two samples {swapped[0]} at {swapped[1]}; lowest in monitor-summary.json {monitor['host_ram_free_min_mib']:.0f} MiB")
first = json.loads(text(RUN / "monitor/monitor-summary.json"))
print(f"   first screen: WSL swap in use at most {first['vm_swap_used_max_kb']} KB, swapped in {first['pswpin_delta']}")

# The cost with Empyrean I where the node counts do not explain it
for label, part in (("64 MB, depth 15", None), ("16 MB, fresh JVM", 0), ("16 MB, compiled JVM", 1)):
    if part is None:
        sample = [(r["engine"] == "584-empyrean", r["round"], r["pos"], r["to_depth"]["15"][0], r["to_depth"]["15"][1])
                  for r in cross if r["engine"] in ("vex-empyrean", "584-empyrean") and r["part"] == "depth"]
    else:
        sample = [(r["variant"] == "mate-verify", r["round"], r["pos"], r["ms"], r["nodes"])
                  for r in diagnosis if r["part"] == "bench" and r["ev"] == "empyrean" and r["warm"] == part and r["variant"] != "switch-off"]
    ms = {(new, k, p): t for new, k, p, t, _ in sample}
    count = {(new, p): n for new, _, p, _, n in sample}
    rounds = sorted({k for _, k, _, _, _ in sample})
    same = [p for p in range(1, 32) if count[False, p] == count[True, p]]
    per_round = [sum(ms[True, k, p] for p in range(1, 32)) / sum(ms[False, k, p] for p in range(1, 32)) for k in rounds]
    nodes_ratio = sum(count[True, p] for p in range(1, 32)) / sum(count[False, p] for p in range(1, 32))
    unchanged = sum(statistics.median(ms[True, k, p] for k in rounds) for p in same) / sum(statistics.median(ms[False, k, p] for k in rounds) for p in same)
    six = [statistics.median(ms[new, k, 6] for k in rounds) / count[new, 6] for new in (False, True)]
    print(f"   Empyrean I, {label}: time {statistics.median(per_round):.3f} (rounds {', '.join(f'{x:.3f}' for x in per_round) if part is None else f'{min(per_round):.3f} to {max(per_round):.3f}'}), "
          f"nodes {nodes_ratio:.4f}, {len(same)} positions with equal nodes {unchanged:.3f}, position 6 time per node {six[1] / six[0]:.3f}")


# The games that ended in a mate on the board, and the searches of the five of the second screen
def mated(folder):
    games = re.split(r"\n(?=\[Event )", text(DESK / folder / "match.pgn"))
    ours = []
    for g in games:
        if "#" in re.sub(r"\{[^}]*\}", "", g):
            white = re.search(r'\[White "(.*?)"\]', g)[1] == "NEW"
            ours.append((re.search(r'\[Result "(.*?)"\]', g)[1] == "1-0") == white)
    return sum(ours), len(ours) - sum(ours)


expect("games ended by mate, won and lost by the correction, first screen then second", [mated(f) for f in SCREENS], [(7, 8), (0, 5)])
print(f"   two-sided exact p of 0 to 5: {sign(0, 5):.4f}")
found_rows = list(csv.DictReader(text(DESK / "mate-games/results.tsv").splitlines(), delimiter="\t"))


def value(score):
    kind, number = score.split()
    return int(number) if kind == "cp" else math.copysign(100_000 - abs(int(number)), int(number))


def candidate(r):
    c, d = r["correction score"], r["develop score"]
    return (c != "forced" and d != "forced" and not c.startswith("mate -") and (d.startswith("mate -") or value(c) - value(d) >= 100)
            and r["correction move"] == r["played"] and r["develop move"] != r["correction move"])


expect("searches of the mate games: rows, candidates by the rule, confirmed", (len(found_rows), sum(map(candidate, found_rows)), sum(r["confirmed"] == "yes" for r in found_rows)), (100, 0, 0))
for budget in ("300000", "1000000"):
    sample = [r for r in found_rows if r["nodes"] == budget]
    searched = [r for r in sample if r["correction score"] != "forced"]
    print(f"   {budget} nodes: {len(sample)} positions, {len(sample) - len(searched)} with one legal move, same move {sum(r['develop move'] == r['correction move'] for r in sample)}, "
          f"same score {sum(r['develop score'] == r['correction score'] for r in searched)} of {len(searched)}, "
          f"losing mate reported by the correction {sum(r['correction score'].startswith('mate -') for r in searched)}, by develop {sum(r['develop score'].startswith('mate -') for r in searched)}, "
          f"plays the game move {sum(r['correction move'] == r['played'] for r in sample)}, median nodes in the info line {statistics.median(int(r['correction nodes']) for r in searched):.0f}")
    for r in searched:
        assert r["develop score"].startswith("mate") == r["correction score"].startswith("mate") and (not r["develop score"].startswith("mate") or r["develop score"] == r["correction score"]), r
        if r["develop score"] != r["correction score"]:
            print(f"      game {r['game']} ply {r['ply']}: develop {r['develop score']}, correction {r['correction score']}, move {r['correction move']} from both")
print("ok every mate score is the same from both builds")
for number in sorted({r["game"] for r in found_rows}, key=int):
    game = [r for r in found_rows if r["game"] == number and r["nodes"] == "1000000"]
    print(f"   game {number}, the correction in the match over its last ten moves: {', '.join(r['game score'] for r in game)}")

# When each side first reported the mate, counted in its own moves from its last one. The match record gives mate distances in plies.
for number, g in enumerate(re.split(r"\n(?=\[Event )", text(DESK / "run-empyrean/match.pgn")), 1):
    if "#" not in re.sub(r"\{[^}]*\}", "", g):
        continue
    moves = []
    for token in re.findall(r"\{[^}]*\}|[^\s{}]+", g.split("\n\n", 1)[1]):
        if token.startswith("{"):
            moves[-1] = token[1:].split()[0]
        elif not re.fullmatch(r"\d+\.+|1-0|0-1|1/2-1/2", token):
            moves.append("forced")
    black_starts = re.search(r'\[FEN "(.*?)"\]', g)[1].split()[1] == "b"
    ours_black = re.search(r'\[White "(.*?)"\]', g)[1] != "NEW"
    ours = [s for i, s in enumerate(moves) if (i + black_starts) % 2 == ours_black]
    theirs = [s for i, s in enumerate(moves) if (i + black_starts) % 2 != ours_black]
    first_of = lambda side, sign_: next(f"{s} at {len(side) - i} from the end" for i, s in enumerate(side) if s.startswith(sign_ + "M"))
    print(f"   game {number}: the correction first reports {first_of(ours, '-')}, develop first reports {first_of(theirs, '+')}")
print(f"   prepared.json of the second screen: {json.loads(text(DESK / 'run-empyrean/prepared.json'))['started_utc']}")
print(f"   by the slope of 123 Elo per halving, 1.061 times the time is {123 * math.log2(1.061):.1f} Elo and 1.047 is {123 * math.log2(1.047):.1f}")

# Traps that discard the compiled alphaBeta during the bench, five fresh JVMs per build (tools/deopt.py, desktop/deopt.tsv)
traps = [r for r in rows("desktop/deopt.tsv") if r["action"] == "reinterpret"]
for method, bci, position in (("Searcher.mustSearchSkippedMoves", "26", "6"), ("Searcher.alphaBeta", "1521", "30")):
    runs = [len({r["run"] for r in traps if (r["build"], r["method"], r["bci"], r["position"]) == (b, method, bci, position)}) for b in ("correction", "develop")]
    expect(f"trap in {method} at bytecode {bci}, position {position}: runs of 5 with the correction and with develop", runs, [5, 0])
later = {b: {(r["method"], r["bci"]) for r in traps if r["build"] == b and int(r["position"]) > 2} for b in ("correction", "develop")}
expect("other discards after position 2 that only the correction shows",
       sorted(later["correction"] - later["develop"]), [("Searcher.alphaBeta", "1521"), ("Searcher.mustSearchSkippedMoves", "26")])
for warm in (0, 1):
    cost = {v: statistics.median(r["ms"] / r["nodes"] for r in diagnosis if r["part"] == "bench" and r["ev"] == "empyrean" and r["warm"] == warm and r["variant"] == v and r["pos"] == 30)
            for v in ("develop", "mate-verify")}
    print(f"   diagnosis pass {warm}, position 30, time per node against develop: {cost['mate-verify'] / cost['develop']:.3f}")
print("all checks passed")
