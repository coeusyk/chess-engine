#!/usr/bin/env python3
"""Fixed depth driver of the #412 ablation (preparation note, section 5). One fresh JVM per search, one JVM at a time.

    VEX_LOCK=<lock file> python docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data/ablation_probe.py
        --jar <jar> [--depth 16] [--arms default,nmp,...] [--only ID ...] [--out-root DIR] [--no-bench]
        [--node-mult 25] [--wall-cap 120] [--arm-budget 1500] [--total-budget 14400] [--hash 64]

Results go to <out-root>/<first 12 hex digits of the jar SHA-256>/records.jsonl (default out-root: fixed-depth next to this file),
one JSON line per search, so records of two jars never mix. A killed run resumes and skips the searches already recorded.

Every search record carries the jar SHA-256, arm, keys, JVM and program arguments, position id, depth, node count, evaluated
total (null for a UCI search, which does not print it; the bench record of the arm carries it), best move, score and status:
  complete  the search ended by itself at the requested depth within both caps
  capped    a cap was hit (cap_reason "nodes" or "wall"); the search was stopped and is never counted as complete
  not_run   not started (not_run_reason: default_incomplete, arm_budget, total_budget)
  error     the engine failed the handshake or died (the handshake refuses a mismatch of the `uci` switch echo)
Caps: node cap = node-mult times the default arm's node count of the position, wall cap per search, a wall budget per arm and one
for the whole run. The node cap is checked on every `info` line (iteration and bound lines), the wall cap continuously.
The shared host lock (flock on VEX_LOCK) is held per arm, with a Linux host gate (free memory, mean CPU) at the start of each arm,
and released for --yield-s seconds (default 120) after each arm so that waiting jobs get their turn (flock is not fair).
"""
import argparse
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arm_offline_checks import ECHO, JAVA, Lock, echo_for, sha256, step_bench  # noqa: E402

HERE = Path(__file__).resolve().parent
X1 = HERE.parent / "2026-12-06-v070-parameter-quality-assessment-data" / "x1"
OPTIONS = {"Hash": None, "Threads": 1, "EvalType": "Classical", "OwnBook": "false", "SyzygyOnline": "false"}
REQUIRED_OPTIONS = ("Hash", "Threads", "EvalType")
# Measurement order of the task: default, then the arms of the largest expected effect, the placebos, then the rest.
ORDER = ["default", "nmp", "rfp", "lmr", "grp_rfp_nmp", "tempo16", "tempo18", "razoring", "futility", "lmp",
         "grp_razoring_futility", "grp_futility_lmp", "see_prune", "singular", "check_ext", "aspiration", "corr_hist",
         "quiet_hist", "q_delta", "q_see"]


class GateFailure(RuntimeError):
    pass


def linux_gate(window_s, min_mem_mib=4096, max_cpu=15.0):
    """Free memory and mean CPU of this VM over window_s seconds. The lock is held, so the CPU is the host of this work alone."""
    def cpu():
        f = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
        return sum(f), f[3] + f[4]
    t0, i0 = cpu()
    time.sleep(window_s)
    t1, i1 = cpu()
    busy = 100.0 * (1 - (i1 - i0) / max(1, t1 - t0))
    mem = next(int(l.split()[1]) // 1024 for l in Path("/proc/meminfo").read_text().splitlines() if l.startswith("MemAvailable"))
    if mem < min_mem_mib or busy > max_cpu:
        raise GateFailure(f"host gate failed: {mem} MiB available (floor {min_mem_mib}), CPU {busy:.1f}% (ceiling {max_cpu})")
    return {"available_mib": mem, "cpu_mean_pct": round(busy, 1), "window_s": window_s}


def parse_info(line):
    t = line.split()
    if not t or t[0] != "info" or "depth" not in t:
        return None
    info, i = {}, 1
    while i < len(t):
        k = t[i]
        if k in ("depth", "seldepth", "nodes", "nps", "time", "hashfull") and i + 1 < len(t):
            try:
                info[k] = int(t[i + 1])
            except ValueError:
                pass
            i += 2
        elif k == "score" and i + 2 < len(t):
            info["score_kind"], info["score"] = t[i + 1], int(t[i + 2])
            i += 3
            if i < len(t) and t[i] in ("lowerbound", "upperbound"):
                info["bound"] = t[i]
                i += 1
        elif k == "pv":
            info["pv"] = t[i + 1:]
            break
        else:
            i += 1
    return info if "score" in info and "depth" in info else None


class Engine:
    def __init__(self, argv):
        self.err = tempfile.TemporaryFile("w+")
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, text=True, bufsize=1)
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line.rstrip("\r\n"))
        self.lines.put(None)

    def send(self, text):
        try:
            self.proc.stdin.write(text + "\n")
            self.proc.stdin.flush()
        except OSError:
            pass

    def read(self, timeout):
        """The next line, "" on timeout, None on EOF."""
        try:
            return self.lines.get(timeout=max(0.0, timeout))
        except queue.Empty:
            return ""

    def until(self, pred, timeout):
        end, out = time.monotonic() + timeout, []
        while True:
            line = self.read(end - time.monotonic())
            if line is None or (line == "" and time.monotonic() >= end):
                return out, False
            if line == "":
                continue
            out.append(line)
            if pred(line):
                return out, True

    def stderr_tail(self):
        self.err.flush()
        self.err.seek(0)
        return self.err.read().strip().splitlines()[-3:]

    def close(self):
        self.send("quit")
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.err.close()


def handshake(eng, keys, order, hash_mb):
    """Sends uci, refuses a mismatch of the switch echo, then sets the options. Returns (ok, detail)."""
    eng.send("uci")
    lines, ok = eng.until(lambda s: s == "uciok", 30)
    if not ok:
        return False, {"reason": "no uciok", "stderr": eng.stderr_tail()}
    echoes = [l.strip() for l in lines if l.startswith(ECHO)]
    want = echo_for(keys, order)
    if echoes != ([want] if want else []):
        return False, {"reason": "echo mismatch", "echo": echoes, "expected_echo": want}
    listed = {m.group(1) for l in lines for m in [re.match(r"option name (.+?) type ", l)] if m}
    missing = [o for o in REQUIRED_OPTIONS if o not in listed]
    if missing:
        return False, {"reason": "options not offered: " + ",".join(missing)}
    for name, value in dict(OPTIONS, Hash=hash_mb).items():
        if name in listed:
            eng.send(f"setoption name {name} value {value}")
    eng.send("isready")
    _, ok = eng.until(lambda s: s == "readyok", 60)
    return ok, {"echo": echoes} if ok else {"reason": "no readyok", "stderr": eng.stderr_tail()}


def search(jar, arm, order, history, depth, hash_mb, node_cap, wall_cap):
    """One search in one fresh JVM. Returns the result part of a record."""
    argv = JAVA + arm["jvm_args"] + ["-jar", str(jar)] + arm["program_args"]
    t0 = time.monotonic()
    eng = Engine(argv)
    try:
        ok, detail = handshake(eng, arm["keys"], order, hash_mb)
        if not ok:
            return {"status": "error", "error": detail, "wall_s": round(time.monotonic() - t0, 3)}
        eng.send("ucinewgame")
        eng.send("isready")
        eng.until(lambda s: s == "readyok", 60)
        eng.send("position startpos" + (" moves " + history if history else ""))
        eng.send("isready")
        eng.until(lambda s: s == "readyok", 60)
        t_go = time.monotonic()
        eng.send(f"go depth {depth}")
        cap_reason, stopped, infos, best, grace_end = None, False, [], None, None
        while best is None:
            now = time.monotonic()
            if not stopped and now - t_go > wall_cap:
                cap_reason, stopped, grace_end = "wall", True, now + 15
                eng.send("stop")
            line = eng.read(0.25 if grace_end is None else grace_end - now)
            if line is None or (grace_end is not None and time.monotonic() >= grace_end):
                break
            if line.startswith("bestmove"):
                best = line.split()[1] if len(line.split()) > 1 else None
                break
            info = parse_info(line) if line else None
            if info:
                infos.append(info)
                if node_cap and info.get("nodes", 0) > node_cap and not stopped:
                    cap_reason, stopped, grace_end = "nodes", True, time.monotonic() + 15
                    eng.send("stop")
        wall = time.monotonic() - t_go
        if best is None and eng.proc.poll() is not None:
            return {"status": "error", "error": {"reason": "engine exited", "rc": eng.proc.returncode,
                                                 "stderr": eng.stderr_tail()}, "wall_s": round(time.monotonic() - t0, 3)}
        exact = [i for i in infos if "bound" not in i]
        if stopped:
            # The aborted iteration prints like a finished one, so the last line of a stopped search is not evidence.
            exact = exact[:-1]
        iters = [{k: i[k] for k in ("depth", "seldepth", "score_kind", "score", "nodes", "time", "hashfull") if k in i}
                 | {"pv": " ".join(i.get("pv", [])[:10])} for i in exact]
        last = iters[-1] if iters else {}
        if not stopped and last.get("nodes", 0) > node_cap > 0:
            cap_reason = "nodes"
        res = {"status": "capped" if cap_reason else "complete", "cap_reason": cap_reason, "bestmove": best,
               "wall_s": round(wall, 3), "launch_wall_s": round(time.monotonic() - t0, 3), "iterations": iters,
               "final_depth": last.get("depth"), "nodes": last.get("nodes"), "score_kind": last.get("score_kind"),
               "score": last.get("score"), "hashfull": last.get("hashfull"), "evaluated_total": None}
        return res
    finally:
        eng.close()


def read_positions(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, l.split("\t"))) for l in lines[1:] if l.strip()]


def x1_time(path):
    return {p["id"]: p["vex"]["16"].get("wall_s", 1e9) for p in json.loads(Path(path).read_text(encoding="utf-8"))}


def arm_defs(arms_json):
    meta = json.loads(Path(arms_json).read_text(encoding="utf-8"))
    arms = {"default": {"name": "default", "keys": [], "jvm_args": [], "program_args": []}}
    for a in meta["arms"]:
        arms[a["name"]] = {"name": a["name"], "keys": a["keys"], "jvm_args": ["-Dvex.off=" + ",".join(a["keys"])],
                           "program_args": []}
    for p in meta["placebos"]:
        arms[p["name"]] = {"name": p["name"], "keys": [], "jvm_args": [], "program_args": p["program_args"]}
    return arms, meta["key_order_in_echo"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--jar", required=True)
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--arms", default=",".join(ORDER))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--positions", default=str(X1 / "x1-positions.tsv"))
    ap.add_argument("--order-from", default=str(X1 / "x1-summary.json"), help="ascending X1 depth 16 time orders the positions")
    ap.add_argument("--arms-json", default=str(HERE / "arms.json"))
    ap.add_argument("--out-root", default=str(HERE / "fixed-depth"))
    ap.add_argument("--hash", type=int, default=64)
    ap.add_argument("--node-mult", type=int, default=25)
    ap.add_argument("--wall-cap", type=float, default=120)
    ap.add_argument("--arm-budget", type=float, default=1500)
    ap.add_argument("--total-budget", type=float, default=14400)
    ap.add_argument("--gate-window", type=int, default=10)
    ap.add_argument("--yield-s", type=float, default=120, help="sleep outside the lock after each arm")
    ap.add_argument("--no-bench", action="store_true")
    args = ap.parse_args(argv)

    jar = Path(args.jar)
    digest = sha256(jar)
    arms, order = arm_defs(args.arms_json)
    names = args.arms.split(",")
    unknown = [n for n in names if n not in arms]
    if unknown:
        raise SystemExit(f"unknown arms: {unknown}")
    pos = read_positions(args.positions)
    t16 = x1_time(args.order_from)
    pos.sort(key=lambda p: t16.get(p["id"], 1e9))
    if args.only:
        pos = [p for p in pos if p["id"] in args.only]
    out = Path(args.out_root) / digest[:12]
    out.mkdir(parents=True, exist_ok=True)
    path = out / "records.jsonl"
    known = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            known[r["key"]] = r

    def emit(rec):
        known[rec["key"]] = rec
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")

    def used_total():
        """Measurement time of the whole run so far: search and bench wall time of all records. Lock waits, gates and the
        yield gaps between arms are not counted."""
        return sum(r.get("launch_wall_s", r.get("wall_s", 0)) for r in known.values() if r.get("kind") == "search") + \
            sum((r.get("time_ms") or 0) / 1000 for r in known.values() if r.get("kind") == "bench")

    start = time.monotonic()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    try:
        rel = str(jar.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        rel = None
    emit({"key": f"run-start-{stamp}", "kind": "run-start", "jar_sha256": digest, "jar_path_relative": rel,
          "depth": args.depth, "hash_mb": args.hash, "node_mult": args.node_mult, "wall_cap_s": args.wall_cap,
          "arm_budget_s": args.arm_budget, "total_budget_s": args.total_budget, "arms": names, "positions": [p["id"] for p in pos]})
    status = 0
    try:
        for name in names:
            arm = arms[name]
            todo = [p for p in pos if f"{name}|{p['id']}|depth {args.depth}" not in known]
            bench_todo = not args.no_bench and name not in ("tempo16", "tempo18") and f"{name}|bench" not in known
            if not todo and not bench_todo:
                continue
            with Lock():
                try:
                    gate = linux_gate(args.gate_window)
                except GateFailure:
                    time.sleep(60)
                    gate = linux_gate(args.gate_window)  # second failure ends the run, resumable
                arm_used = sum(r.get("launch_wall_s", r.get("wall_s", 0)) for k, r in known.items()
                               if r.get("kind") == "search" and r["arm"] == name)
                for p in todo:
                    key = f"{name}|{p['id']}|depth {args.depth}"
                    base = {"key": key, "kind": "search", "schema": "horizon-ablation-record/1", "jar_sha256": digest,
                            "arm": name, "keys": arm["keys"], "jvm_args": arm["jvm_args"], "program_args": arm["program_args"],
                            "pos": p["id"], "depth": args.depth, "hash_mb": args.hash, "wall_cap_s": args.wall_cap}
                    d = known.get(f"default|{p['id']}|depth {args.depth}")
                    if name != "default" and not (d and d.get("status") == "complete" and d.get("final_depth") == args.depth):
                        emit(base | {"status": "not_run", "not_run_reason": "default_incomplete", "node_cap": None})
                        continue
                    if used_total() >= args.total_budget:
                        emit(base | {"status": "not_run", "not_run_reason": "total_budget", "node_cap": None})
                        continue
                    if arm_used >= args.arm_budget:
                        emit(base | {"status": "not_run", "not_run_reason": "arm_budget", "node_cap": None})
                        continue
                    cap = None if name == "default" else args.node_mult * d["nodes"]
                    res = search(jar, arm, order, p["uci_history"], args.depth, args.hash, cap or 0, args.wall_cap)
                    arm_used += res.get("launch_wall_s", res.get("wall_s", 0))
                    emit(base | {"node_cap": cap, "gate": gate} | res)
                    print(f"{name} {p['id']} {res['status']} {res.get('cap_reason') or ''} nodes={res.get('nodes')} "
                          f"wall={res.get('wall_s')}s arm_used={arm_used:.0f}s total={used_total():.0f}s", flush=True)
                if bench_todo and used_total() < args.total_budget:
                    b = step_bench(str(jar), arm["keys"], order)
                    emit({"key": f"{name}|bench", "kind": "bench", "jar_sha256": digest, "arm": name, "keys": arm["keys"],
                          "depth": 13, "ok": b["ok"], "nodes": b["nodes"], "evaluated_total": b["evaluated"],
                          "time_ms": b["time_ms"]})
                    print(f"{name} bench ok={b['ok']} nodes={b['nodes']} evaluated={b['evaluated']}", flush=True)
            if used_total() >= args.total_budget:
                print("total budget reached", flush=True)
            time.sleep(args.yield_s)  # outside the lock, so that other jobs waiting on it get their turn
    except GateFailure as e:
        print(str(e), file=sys.stderr)
        status = 3
    finally:
        emit({"key": f"run-end-{stamp}", "kind": "run-end", "elapsed_s": round(time.monotonic() - start, 1)})
    return status


if __name__ == "__main__":
    sys.exit(main())
