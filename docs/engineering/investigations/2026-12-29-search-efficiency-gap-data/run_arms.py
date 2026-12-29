"""Runs the arms of the study: python -I run_arms.py REPO SET THREADS [ARM ...]

SET is a key of SETS below. Each arm's jobs are cut into shards, one engine process per shard, and the
rows are joined into runs/SET/ARM.jsonl. An arm whose file exists is skipped.
"""
import concurrent.futures as cf
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO, SET, THREADS = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
ONLY = sys.argv[4:]
NET = str(REPO / "networks/empyrean-1/empyrean-1.nnue")
# Unit factors: mean absolute static value on corpus/calibration.tsv, 4,651 positions not in check
SF_PER_EMP, EMP_PER_SF, C22K_PER_EMP = 2.7034612913136296, 0.36989617835959226, 0.8447533701928541

EMP = ["--eval", "emp1", "--net", NET]


def vex(key, *a, off=None):
    return ([str(HERE / "vex/run.sh"), key], list(a), {"JOPTS": f"-Dvex.off={off}"} if off else {})


def sf(*a):
    return ([str(HERE / "sf19/src-lab/src/stockfish"), "lab"], list(a), {})


def c22k(*a):
    return ([str(HERE / "c22k/run.sh")], list(a), {})


def sf_emp(ko="", f=1.0):
    return sf(*EMP, "--eval-scale", str(SF_PER_EMP * f), "--cp", str(SF_PER_EMP * f), "--ko", ko)


def vex_sfnet(f=1.0):
    return vex("dev", "--eval", "sfnet", "--sfnet-lib", str(HERE / "sf19/libsfeval.so"), "--eval-scale", str(EMP_PER_SF * f))


NATURAL = {
    "sf19-own": sf(), "vex-dev-classical": vex("dev"), "vex-dev-emp1": vex("dev", *EMP), "vex-090-classical": vex("090"),
    "vex-090-emp1": vex("090", *EMP), "c22k-own": c22k(),
}
CROSS = {"sf19-emp1": sf_emp(), "c22k-emp1": c22k(*EMP, "--eval-scale", str(C22K_PER_EMP)), "vex-dev-sfnet": vex_sfnet()}
KOS = "qtt iir probcut nmpvex caplmr lmrgate lmrctx shallow singplain corr ttadj checkext hist qsel all".split()
SWITCHES = ("nmp rfp futility lmp lmr see_prune singular check_ext aspiration corr_hist quiet_hist cont_hist q_delta q_see "
            "late_quiet_static").split()

BUDGETS = ["budget", "--budgets", "10000,30000,100000,300000"]
HIGH = {a + "-1m": (NATURAL | CROSS)[a] for a in ("vex-dev-emp1", "vex-dev-classical", "c22k-own", "vex-dev-sfnet")}
SETS = {
    "high": (HIGH, "corpus/quality.tsv", ["budget", "--budgets", "1000000"]),
    "growth": (NATURAL | CROSS, "corpus/growth.tsv", ["growth", "--max-depth", "40", "--max-moves", "5000000"]),
    "quality": (NATURAL | CROSS, "corpus/quality.tsv", BUDGETS),
    "knock": ({"ko-" + k: sf_emp(k) for k in KOS}, "corpus/quality.tsv", ["budget", "--budgets", "100000,300000"]),
    "switch": ({"off-" + k: vex("dev", *EMP, off=k) for k in SWITCHES}, "corpus/quality.tsv",
               ["budget", "--budgets", "100000,300000"]),
    "sens": ({"sf19-emp1-x0.7": sf_emp("", 0.7), "sf19-emp1-x1.4": sf_emp("", 1.4), "vex-dev-sfnet-x0.7": vex_sfnet(0.7),
              "vex-dev-sfnet-x1.4": vex_sfnet(1.4)}, "corpus/quality.tsv", ["budget", "--budgets", "100000"]),
    # Addendum A4
    "kgrowth": ({"ko-" + k: sf_emp(k) for k in KOS} | {"but-" + k: sf_emp(",".join(x for x in KOS if x not in (k, "all"))) for k in KOS[:-1]},
                "corpus/growth.tsv", ["growth", "--max-depth", "40", "--max-moves", "5000000"]),
    "putback": ({"but-" + k: sf_emp(",".join(x for x in KOS if x not in (k, "all"))) for k in ("lmrctx", "shallow")}, "corpus/quality.tsv",
                ["budget", "--budgets", "100000,300000"]),
    "tb": (NATURAL | CROSS, "corpus/tb.tsv", ["budget", "--budgets", "10000,100000"]),
}

arms, jobs, mode = SETS[SET]
out = HERE / "runs" / SET
out.mkdir(parents=True, exist_ok=True)
lines = [l for l in (HERE / jobs).read_text().split("\n") if l.strip()]


def shard(name, i, n):
    cmd, args, env = arms[name]
    part = out / f"{name}.{i}.tsv"
    rows = out / f"{name}.{i}.part"
    part.write_text("\n".join(lines[i::n]) + "\n")
    r = subprocess.run([*cmd, mode[0], "--jobs", str(part), "--out", str(rows), "--hash", "64", *mode[1:], *args],
                       env={**os.environ, **env}, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode:
        raise RuntimeError(f"{name} shard {i}: {r.stderr[-600:]}")
    part.unlink()
    return rows


n = THREADS * 2
todo = [a for a in arms if (not ONLY or a in ONLY) and not (out / f"{a}.jsonl").exists()]
with cf.ThreadPoolExecutor(THREADS) as ex:
    for name, futures in [(a, [ex.submit(shard, a, i, n) for i in range(n)]) for a in todo]:
        t = time.monotonic()
        try:
            parts = [f.result() for f in futures]
        except RuntimeError as e:
            print("FAILED", e, flush=True)
            continue
        with open(out / f"{name}.tmp", "w") as fh:
            for p in parts:
                fh.write(p.read_text())
                p.unlink()
        (out / f"{name}.tmp").rename(out / f"{name}.jsonl")
        print(f"{SET} {name} done, {sum(1 for _ in open(out / f'{name}.jsonl'))} rows, {time.monotonic() - t:.0f} s", flush=True)
print("ALL DONE", SET, flush=True)
