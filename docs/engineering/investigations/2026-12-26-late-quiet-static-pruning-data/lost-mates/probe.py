# The four known mates that late quiet pruning (#588) still misses at 10,000,000 calls, searched with 40 times that budget and in
# several table sizes, with develop, the rule and the rule switched off. Run from the root of the late quiet worktree under the shared lock:
#   flock -s ../vex-host.lock uv run --offline --no-project --with chess python ../vex-nnue-work/qualification-20261226/lost-mates/probe.py
# One row per search: every finished depth with score, first move and counted nodes, up to the first mate score.
import concurrent.futures, json, pathlib, re, subprocess, threading
E = pathlib.Path("../vex-nnue-work/qualification-20261226/lost-mates")
J = pathlib.Path("../vex-nnue-work/integration-20261226/588/final")
NET = "networks/empyrean-1/empyrean-1.nnue"
CASES = {
    "mates-493": ("classical", 5, "R4K1k/ppp3pp/3p4/2p2NP1/2b1rPN1/4P2R/PP1P2rP/8 w - - 0 1"),
    "mates-516": ("classical", 4, "8/2k5/3NQ3/8/5P2/2P5/P1P3P1/6K1 w - - 0 1"),
    "mates-750": ("classical", 5, "6k1/5pp1/2b5/8/2q5/5P2/6PK/8 b - - 0 1"),
    "mates-950": ("nnue", 6, "8/5p2/5Pp1/8/8/2p5/3k4/1K6 b - - 0 1"),
}
BUILDS = {"develop": ("develop-e97c10de.jar", []), "rule": ("late-quiet.jar", []), "rule-off": ("late-quiet.jar", ["-Dvex.off=late_quiet_static"])}
BUDGET = 400_000_000
out, lock = open(E / "probe.jsonl", "a"), threading.Lock()

def run(job):
    name, build, size = job
    ev, mate, fen = CASES[name]
    jar, flags = BUILDS[build]
    p = subprocess.Popen(["java", "-Xmx512m", "--add-modules", "jdk.incubator.vector", *flags, "-jar", str(J / jar)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    options = f"setoption name Hash value {size}\n" + (f"setoption name EvalFile value {NET}\nsetoption name EvalType value NNUE\n" if ev == "nnue" else "")
    p.stdin.write(f"uci\n{options}isready\nposition fen {fen}\ngo nodes {BUDGET}\n"); p.stdin.flush()
    depths, stopped, best = [], False, None
    guard = threading.Timer(420, p.kill); guard.start()
    for line in p.stdout:
        m = re.search(r"info depth (\d+).* score (cp|mate) (-?\d+)(?! *(?:upper|lower)bound).* nodes (\d+).* pv (.*)", line)
        if m and " lowerbound" not in line and " upperbound" not in line:
            depths.append([int(m[1]), m[2], int(m[3]), int(m[4]), m[5].split()[0]])
            if m[2] == "mate" and int(m[3]) > 0 and not stopped:
                stopped = True; line_pv = m[5]; p.stdin.write("stop\n"); p.stdin.flush()
        if line.startswith("bestmove"): best = line.split()[1]; break
    guard.cancel(); p.kill()
    row = dict(id=name, eval=ev, known=mate, build=build, hash=size, found=stopped, best=best, depths=depths, pv=line_pv if stopped else None)
    with lock: out.write(json.dumps(row) + "\n"); out.flush()
    d = depths[-1] if depths else None
    return f"{name} {build} hash {size}: {'mate' if stopped else 'NO mate'} last finished {d} best {best}"

jobs = [(n, b, s) for n in CASES for s in (16, 64, 128) for b in BUILDS]
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    for text in pool.map(run, jobs): print(text, flush=True)
