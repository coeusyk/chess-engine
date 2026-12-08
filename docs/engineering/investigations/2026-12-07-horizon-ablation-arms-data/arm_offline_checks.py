#!/usr/bin/env python3
"""Offline checks of the #412 ablation arms. Nothing here plays a game or runs Cute Chess.

Run from the project root. Every Java and Maven command goes through the shared host lock named by the VEX_LOCK
environment variable (flock), and every step has its own wall-clock budget that does not include the time spent
waiting for the lock. Results are appended to a JSONL file, one record per arm and step, so an interrupted run
resumes by skipping what is already recorded.

    VEX_LOCK=<lock file> python docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/arm_offline_checks.py run
        [--arms nmp,lmr] [--steps handshake,harness,bench,regression,tactical] [--out DIR]
    ... summarize [--out DIR]

Steps per arm (the default arm is always step-checked first):
  handshake   `uci` reply carries exactly the expected switch echo (and none for the default arm).
  harness     tools/ReleaseComparisonHarness.java, the 31 bench positions at depth 13, hash 16, one JVM with an untimed
              warm-up pass at depth 10: per position nodes, qnodes, tt hits, elapsed. For the default arm the
              signature (columns 1 to 7 and the pv) is compared with sig-v070.tsv.
  bench       `--bench` at its default depth 13: nodes, time, NPS, PV evals and Cut evals (the evaluated total).
  regression  mvn -Psearch-regression (SearchRegressionSuite): stability flips, WAC passed/total, test counts.
  tactical    mvn TacticalSuiteTest on tactical/mate_2_3_50.epd at depth 8 (pass count) plus PerftHarnessTest.
  control     once: a deliberately unknown key through Maven must fail, which shows the property reaches the test JVM.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

DATA = Path("docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data")
SIG = Path("docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/sig-v070.tsv")
CORPUS = DATA / "bench-corpus.txt"
ECHO = "info string search switches off: "
BUDGET = {"handshake": 120, "harness": 900, "bench": 600, "regression": 1500, "tactical": 1500, "control": 900}
JAVA = ["java", "--add-modules", "jdk.incubator.vector"]


class Lock:
    """The shared host lock (the same flock(2) lock as flock(1)), held for all steps of one arm, so a long queue behind
    a native session is waited out once per arm and not once per step. Step budgets start when the lock is held."""

    def __enter__(self):
        import fcntl
        path = os.environ.get("VEX_LOCK")
        if not path:
            sys.exit("VEX_LOCK must name the shared lock file")
        self.f = open(path, "a")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        self.f.close()


def run(cmd, budget, stdin=None):
    """Runs cmd with a wall-clock budget (seconds); the caller holds the Lock. Returns (rc, stdout, stderr)."""
    p = subprocess.run(["timeout", "-k", "10", str(budget)] + cmd, input=stdin, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def prop(keys):
    return [f"-Dvex.off={','.join(keys)}"] if keys else []


def echo_for(keys, order):
    ordered = [k for k in order if k in keys]
    return ECHO + ",".join(ordered) if ordered else None


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def step_handshake(jar, keys, order):
    rc, out, err = run(JAVA + prop(keys) + ["-jar", jar], BUDGET["handshake"], stdin="uci\nquit\n")
    lines = [l.strip() for l in out.splitlines()]
    echoes = [l for l in lines if l.startswith(ECHO)]
    want = echo_for(keys, order)
    ok = ("uciok" in lines) and (echoes == ([want] if want else []))
    return {"ok": ok, "rc": rc, "echo": echoes, "expected_echo": want}


def step_harness(jar, keys):
    t0 = time.time()
    rc, out, err = run(JAVA + prop(keys) + ["-cp", jar, "tools/ReleaseComparisonHarness.java", str(CORPUS), "13", "16", "10"],
                       BUDGET["harness"])
    rows = [l.split("\t") for l in out.splitlines()[1:] if l.strip()]
    if rc != 0 or len(rows) != 31:
        return {"ok": False, "rc": rc, "rows": len(rows), "stderr_tail": err.strip().splitlines()[-3:]}
    rec = {"ok": True, "wall_s": round(time.time() - t0, 1),
           "nodes": [int(r[4]) for r in rows], "qnodes": [int(r[5]) for r in rows], "tt_hits": [int(r[6]) for r in rows],
           "elapsed_ns": [int(r[7]) for r in rows], "move": [r[2] for r in rows], "score": [int(r[3]) for r in rows]}
    rec["sig"] = ["\t".join(r[:7] + [r[8]]) for r in rows]
    return rec


def step_bench(jar, keys, order):
    rc, out, err = run(JAVA + prop(keys) + ["-jar", jar, "--bench"], BUDGET["bench"])
    def num(pat):
        m = re.search(pat, out)
        return int(m.group(1)) if m else None
    first = out.splitlines()[0].strip() if out.strip() else ""
    want = echo_for(keys, order)
    echo_ok = (first == want) if want else (not first.startswith(ECHO))
    pv, cut = num(r"PV evals: (\d+)"), num(r"Cut evals: (\d+)")
    return {"ok": rc == 0 and num(r"Nodes searched: (\d+)") is not None and echo_ok, "rc": rc, "echo_ok": echo_ok,
            "nodes": num(r"Nodes searched: (\d+)"), "time_ms": num(r"Time\s*: (\d+) ms"), "nps": num(r"NPS\s*: (\d+)"),
            "pv_evals": pv, "cut_evals": cut, "evaluated": None if pv is None or cut is None else pv + cut}


def mvn(args, keys, budget):
    cmd = ["mvn", "-o", "-pl", "engine-core", "test"] + args + prop(keys)
    rc, out, err = run(cmd, budget)
    return rc, out + err


def tests_run(out):
    out = re.sub(r"\x1b\[[0-9;]*m", "", out)
    # the per class lines continue with ", Time elapsed"; the last line without it is the summary
    m = re.findall(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)(?!\d|, Time)", out)
    return None if not m else dict(zip(("run", "failures", "errors", "skipped"), map(int, m[-1])))


def step_regression(keys):
    rc, out = mvn(["-Psearch-regression"], keys, BUDGET["regression"])
    flips = re.search(r"\[stability\] flips=(\d+) evaluated=(\d+)", out)
    wac = re.search(r"\[wac\] passed=(\d+) total=(\d+)", out)
    return {"rc": rc, "ok": rc == 0, "tests": tests_run(out),
            "stability_flips": None if not flips else [int(flips.group(1)), int(flips.group(2))],
            "wac_passed": None if not wac else [int(wac.group(1)), int(wac.group(2))],
            "completed_without_error": tests_run(out) is not None and tests_run(out)["errors"] == 0}


def step_tactical(keys):
    rc, out = mvn(["-Dtest=TacticalSuiteTest", "-Dtactical.enabled=true", "-Dtactical.depth=8",
                   "-Dtactical.min.pass.rate=0"], keys, BUDGET["tactical"])
    solved = re.search(r"Tactical suite result: solved=(\d+) total=(\d+)", out)
    return {"rc": rc, "ok": rc == 0, "tests": tests_run(out),
            "mate_solved": None if not solved else [int(solved.group(1)), int(solved.group(2))]}


def step_perft(keys):
    # The switches are read only by Searcher, so perft cannot depend on them. One run per configuration shows it.
    rc, out = mvn(["-Dtest=PerftHarnessTest"], keys, BUDGET["tactical"])
    return {"rc": rc, "ok": rc == 0, "tests": tests_run(out)}


def step_control():
    rc, out = mvn(["-Dtest=TacticalSuiteTest", "-Dtactical.enabled=true", "-Dtactical.depth=4", "-Dtactical.min.pass.rate=0"],
                  ["bogus"], BUDGET["control"])
    named = "unknown key 'bogus'" in out
    return {"ok": rc != 0 and named, "rc": rc, "names_the_key": named}


def load(out):
    path = out / "offline-results.jsonl"
    return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []


def out_dir(a):
    """Results live in a folder named by the jar's SHA-256, so two jars can never mix in one table."""
    cfg = json.loads((DATA / "arms.json").read_text())
    declared = cfg["jar"]["path_relative_to_project_root"]
    sha = sha256(a.jar or declared)
    return Path(a.out) / sha[:12], declared, sha


def cmd_run(a):
    import shutil
    import tempfile
    out, declared, sha = out_dir(a)
    out.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((DATA / "arms.json").read_text())
    order = cfg["key_order_in_echo"]
    # Java steps run from an immutable copy, so a rebuild during the run cannot change what is measured.
    jar = str(Path(tempfile.mkdtemp()) / "vex.jar")
    shutil.copy(a.jar or declared, jar)
    assert sha256(jar) == sha
    arms = [cfg["default_arm"]] + [x for x in cfg["arms"] if not a.arms or x["name"] in a.arms.split(",")]
    steps = a.steps.split(",")
    done = {(r["arm"], r["step"]) for r in load(out)}
    (out / "jar.json").write_text(json.dumps({"jar": declared, "sha256": sha}, indent=1) + "\n")
    log = out / "offline-results.jsonl"
    once_only = [("default", "perft"), ("all_off", "perft"), ("-", "control")]
    if any(k not in done and k[1] in steps for k in once_only):
      with Lock():
        if "perft" in steps:
            for label, keys in (("default", []), ("all_off", cfg["key_order_in_echo"])):
                if (label, "perft") not in done:
                    rec = {"arm": label, "keys": keys, "step": "perft", "jar_sha256": sha, **step_perft(keys)}
                    with log.open("a") as f:
                        f.write(json.dumps(rec) + "\n")
                    print(label, "perft", "ok" if rec["ok"] else "NOT OK", flush=True)
        if "control" in steps and ("-", "control") not in done:
            with log.open("a") as f:
                f.write(json.dumps({"arm": "-", "step": "control", "jar_sha256": sha, **step_control()}) + "\n")
    for arm in arms:
        todo = [s for s in steps if s not in ("control", "perft") and (arm["name"], s) not in done]
        if todo:
            with Lock():
                run_arm(arm, todo, log, jar, sha, order)


def run_arm(arm, steps, log, jar, sha, order):
    for step in steps:
        keys = arm["keys"]
        t0 = time.time()
        if step == "handshake":
            rec = step_handshake(jar, keys, order)
        elif step == "harness":
            rec = step_harness(jar, keys)
        elif step == "bench":
            rec = step_bench(jar, keys, order)
        elif step == "regression":
            rec = step_regression(keys)
        elif step == "tactical":
            rec = step_tactical(keys)
        else:
            sys.exit(f"unknown step {step}")
        rec = {"arm": arm["name"], "keys": keys, "step": step, "jar_sha256": sha,
               "step_wall_s": round(time.time() - t0, 1), **rec}
        with log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(arm["name"], step, "ok" if rec.get("ok") else "NOT OK", flush=True)
        if step == "handshake" and not rec["ok"]:
            break  # do not measure an arm whose switch echo is wrong


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def cmd_summarize(a):
    out, _, sha = out_dir(a)
    recs = [r for r in load(out) if r.get("jar_sha256") == sha]
    by = {(r["arm"], r["step"]): r for r in recs}
    cfg = json.loads((DATA / "arms.json").read_text())
    names = ["default"] + [x["name"] for x in cfg["arms"]]
    base = by.get(("default", "harness"))
    bbench = by.get(("default", "bench"))
    sig_ok = None
    if base and base.get("ok"):
        ref = [l.rstrip("\r").rstrip() for l in SIG.read_text().splitlines()[1:] if l.strip()]
        sig_ok = base["sig"] == ref
    lines = []
    if sig_ok is not None:
        lines.append(f"default signature equals sig-v070.tsv on all 31 rows: {sig_ok}; total nodes {sum(base['nodes'])}")
        lines.append("")
    hdr = ("| arm | echo | nodes total | node ratio (total) | node ratio geomean (min, max, n>1) | qnodes ratio | "
           "evaluated ratio (bench) | time ratio (harness) | bench nodes | bench ms | WAC passed | stability flips | "
           "mate solved | suites without error | dead (equal to default) |")
    lines += [hdr, "|" + "---|" * (hdr.count("|") - 1)]
    ratios = {}
    for n in names:
        h, b, hs = by.get((n, "harness")), by.get((n, "bench")), by.get((n, "handshake"))
        g, t = by.get((n, "regression")), by.get((n, "tactical"))
        cells = [n, "ok" if hs and hs["ok"] else ("-" if not hs else "FAIL")]
        if h and h.get("ok") and base and base.get("ok"):
            r = [x / y for x, y in zip(h["nodes"], base["nodes"])]
            ratios[n] = r
            dead = h["nodes"] == base["nodes"]
            cells += [str(sum(h["nodes"])), f"{sum(h['nodes']) / sum(base['nodes']):.3f}",
                      f"{geomean(r):.3f} ({min(r):.2f}, {max(r):.2f}, {sum(1 for x in r if x > 1)})",
                      f"{sum(h['qnodes']) / sum(base['qnodes']):.3f}"]
        else:
            dead = None
            cells += ["-"] * 4
        cells.append(f"{b['evaluated'] / bbench['evaluated']:.3f}" if b and b.get("ok") and bbench and bbench.get("evaluated") else "-")
        cells.append(f"{sum(h['elapsed_ns']) / sum(base['elapsed_ns']):.3f}" if h and h.get("ok") and base and base.get("ok") else "-")
        cells += [str(b["nodes"]) if b and b.get("nodes") else "-", str(b["time_ms"]) if b and b.get("time_ms") else "-"]
        cells.append("/".join(map(str, g["wac_passed"])) if g and g.get("wac_passed") else "-")
        cells.append("/".join(map(str, g["stability_flips"])) if g and g.get("stability_flips") else "-")
        cells.append("/".join(map(str, t["mate_solved"])) if t and t.get("mate_solved") else "-")
        cells.append(("yes" if (g and g.get("completed_without_error")) else "no" if g else "-") + " / " +
                     ("yes" if (t and t.get("tests") and t["tests"]["errors"] == 0) else "no" if t else "-"))
        cells.append("-" if dead is None else ("DEAD" if dead and n != "default" else "no"))
        lines.append("| " + " | ".join(cells) + " |")
    (out / "offline-results.md").write_text("\n".join(lines) + "\n")
    tsv = ["position\t" + "\t".join(n for n in names if n in ratios)]
    for i in range(31):
        tsv.append(str(i) + "\t" + "\t".join(f"{ratios[n][i]:.4f}" for n in names if n in ratios))
    (out / "node-ratios.tsv").write_text("\n".join(tsv) + "\n")
    print("\n".join(lines))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("run", "summarize"))
    p.add_argument("--arms", default="")
    p.add_argument("--steps", default="control,perft,handshake,harness,bench,regression,tactical")
    p.add_argument("--jar", default="", help="Jar to measure, relative to the project root. Default: the jar named in arms.json.")
    p.add_argument("--out", default=str(DATA / "offline"))
    a = p.parse_args()
    cmd_run(a) if a.mode == "run" else cmd_summarize(a)


if __name__ == "__main__":
    main()
