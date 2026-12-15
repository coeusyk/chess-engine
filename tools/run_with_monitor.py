#!/usr/bin/env python3
"""Runs a command under the host preflight and the host pressure monitor used for qualified runs.

    run_with_monitor.py --out-dir DIR [--interval 30] [--preflight-samples 30] [--min-free-mib 4096]
                        [--process-top 0] [--process-interval 300] -- COMMAND [ARG ...]

Before the command starts, 30 one-second samples of the Windows host counters (through `typeperf.exe`, as on the qualified
WSL2 setup) are taken and the gate is checked: mean host CPU at most 15 percent and free host RAM never below 4,096 MiB
(`--min-free-mib`). If the gate fails, or the host counters cannot be read, nothing is started and the exit status is 97.
While the command runs, the host is sampled every 30 s (`--interval`): free host RAM, available VM memory, swap in use, load
and the swap-in and swap-out counters. The command's standard streams are not touched.

Written to DIR: `preflight.json` (the gate record), `pressure.jsonl` (one JSON line per sample) and `monitor-summary.json`
(the minimum free host RAM, the minimum available VM memory, the maximum swap in use, the swap counter deltas, the exit status).
The summary names the command by its program name only, so no path is written.

`--process-top N` (default 0, off) also records which Windows processes hold memory, to DIR/`processes.jsonl`: one sample right
after the command starts, one every `--process-interval` seconds (default 300) and one after it ends, taken by
`tasklist.exe /FO CSV /NH` (no window titles, no user names) in a thread of its own. Each line has the UTC time, the process count,
the summed working set in MiB and the N largest process names by summed working set, each with its count. A sample that cannot be
taken is a line with the exception type name only, and changes nothing else. The working set includes shared pages, so the sum over
processes is larger than the physical memory used. The record shows consumers and does not by itself prove a cause.
`processes.jsonl` names unrelated programs on the host, so it stays in the run folder and is not committed with evidence.

Exit status: the command's own status when it ran; 97 when the preflight failed; 96 when the wrapper itself could not run
(bad usage, command not found). The two wrapper codes are reserved: a command that exits with 96 or 97 is indistinguishable from
a wrapper failure, which `monitor-summary.json` (`started: true`) tells apart.

This is the generic form of the per-run monitors kept in the untracked output folders of earlier SPRTs (for example the #267
run). It adds nothing to them but the command after `--`.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import threading
from typing import Any, Dict, List, Optional, Sequence, Tuple

PREFLIGHT_CPU_MEAN_MAX = 15.0
PREFLIGHT_RAM_FREE_MIN_MIB = 4096.0
EXIT_WRAPPER = 96
EXIT_PREFLIGHT = 97
PROCESS_TIMEOUT_S = 60
_COUNTERS = [r"\Processor(_Total)\% Processor Time", r"\Memory\Available MBytes"]


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_host(count: int) -> List[Tuple[float, float]]:
    """`count` one-second samples of (host CPU percent, free host RAM in MiB). An unreadable host gives an empty list."""
    try:
        done = subprocess.run(["typeperf.exe", "-si", "1", "-sc", str(count), *_COUNTERS], capture_output=True, text=True,
                              timeout=count + 90)
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = [r.replace('"', "").split(",") for r in done.stdout.splitlines() if r.startswith('"') and "/" in r.split(",")[0]]
    out = []
    for row in rows:
        try:
            if len(row) == 3:
                out.append((float(row[1]), float(row[2])))
        except ValueError:
            continue
    return out


def read_vm() -> Dict[str, Any]:
    mem: Dict[str, int] = {}
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        mem[key] = int(value.strip().split()[0])
    vm: Dict[str, int] = {}
    for line in pathlib.Path("/proc/vmstat").read_text().splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] in ("pswpin", "pswpout"):
            vm[parts[0]] = int(parts[1])
    return {"vm_mem_available_mib": round(mem["MemAvailable"] / 1024.0, 1), "vm_swap_used_kb": mem["SwapTotal"] - mem["SwapFree"],
            "loadavg": pathlib.Path("/proc/loadavg").read_text().strip(), "pswpin": vm.get("pswpin"), "pswpout": vm.get("pswpout")}


def sample() -> Dict[str, Any]:
    window = read_host(2)
    return {"utc": utc_now(), "host_cpu_pct": round(statistics.mean(v[0] for v in window), 3) if window else None,
            "host_ram_free_mib": round(min(v[1] for v in window), 1) if window else None, **read_vm()}


def preflight(samples: int, min_free_mib: float) -> Dict[str, Any]:
    window = read_host(samples)
    record: Dict[str, Any] = {
        "utc": utc_now(), "window_samples": len(window),
        "host_cpu_mean_pct": round(statistics.mean(v[0] for v in window), 3) if window else None,
        "host_cpu_max_pct": max(v[0] for v in window) if window else None,
        "host_ram_free_min_mib": min(v[1] for v in window) if window else None,
        "thresholds": {"host_cpu_mean_pct_max": PREFLIGHT_CPU_MEAN_MAX, "host_ram_free_min_mib": min_free_mib}}
    record.update({k: v for k, v in read_vm().items() if k in ("vm_mem_available_mib", "vm_swap_used_kb")})
    record["passed"] = bool(window and record["host_cpu_mean_pct"] <= PREFLIGHT_CPU_MEAN_MAX
                            and record["host_ram_free_min_mib"] >= min_free_mib)
    return record


def monitor(stop: threading.Event, path: pathlib.Path, samples: List[Dict[str, Any]], interval: float) -> None:
    while not stop.is_set():
        record = sample()
        samples.append(record)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
        stop.wait(interval)


def process_sample(top: int) -> Dict[str, Any]:
    """One record of the `top` largest Windows process names by summed working set, or of why none could be taken."""
    try:
        # Bytes, not text: tasklist.exe writes in the OEM code page, where a non-breaking space separator is not valid UTF-8.
        # Only the ASCII digits of the memory column are used. No stdin, so the command's input is not consumed.
        done = subprocess.run(["tasklist.exe", "/FO", "CSV", "/NH"], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=PROCESS_TIMEOUT_S, check=True)
        names: Dict[str, List[int]] = {}  # name -> [count, KiB]
        for row in csv.reader(done.stdout.decode("utf-8", errors="replace").splitlines()):
            digits = re.sub(r"[^0-9]", "", row[4]) if len(row) == 5 else ""
            if digits:
                entry = names.setdefault(row[0], [0, 0])
                entry[0] += 1
                entry[1] += int(digits)
        if not names:
            raise ValueError("no process rows")
        largest = sorted(names.items(), key=lambda item: (-item[1][1], item[0]))[:top]
        return {"utc": utc_now(), "total_processes": sum(count for count, _ in names.values()),
                "total_working_set_mib": round(sum(kib for _, kib in names.values()) / 1024.0, 1),
                "top": [{"name": name, "count": count, "working_set_mib": round(kib / 1024.0, 1)} for name, (count, kib) in largest]}
    except Exception as error:  # whatever goes wrong here must not reach the command
        return {"utc": utc_now(), "error": type(error).__name__}


def monitor_processes(stop: threading.Event, path: pathlib.Path, top: int, interval: float) -> None:
    last = False
    while True:
        record = process_sample(top)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
        if last:
            return
        last = stop.wait(interval)  # true once the command has ended: one more sample, then done


def summarize(samples: Sequence[Dict[str, Any]], started: str, exit_code: Optional[int], program: str, ran: bool) -> Dict[str, Any]:
    cpus = [s["host_cpu_pct"] for s in samples if s["host_cpu_pct"] is not None]
    rams = [s["host_ram_free_mib"] for s in samples if s["host_ram_free_mib"] is not None]
    ins = [s["pswpin"] for s in samples if s["pswpin"] is not None]
    outs = [s["pswpout"] for s in samples if s["pswpout"] is not None]
    return {"command": program, "started": ran, "started_utc": started, "finished_utc": utc_now(), "exit_code": exit_code,
            "samples": len(samples), "host_cpu_mean_pct": round(statistics.mean(cpus), 3) if cpus else None,
            "host_cpu_max_pct": max(cpus) if cpus else None, "host_ram_free_min_mib": min(rams) if rams else None,
            "vm_mem_available_min_mib": min(s["vm_mem_available_mib"] for s in samples) if samples else None,
            "vm_swap_used_max_kb": max(s["vm_swap_used_kb"] for s in samples) if samples else None,
            "pswpin_delta": (ins[-1] - ins[0]) if len(ins) >= 2 else 0,
            "pswpout_delta": (outs[-1] - outs[0]) if len(outs) >= 2 else 0}


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # a usage error must not look like the command's own status 2
        print(f"run_with_monitor: {message}", file=sys.stderr)
        raise SystemExit(EXIT_WRAPPER)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _Parser(description=__doc__.split("\n")[0])
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--interval", type=float, default=30.0)
    parser.add_argument("--preflight-samples", type=int, default=30)
    parser.add_argument("--min-free-mib", type=float, default=PREFLIGHT_RAM_FREE_MIN_MIB)
    parser.add_argument("--process-top", type=int, default=0)
    parser.add_argument("--process-interval", type=float, default=300.0)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("no command: give it after --")
    if args.interval <= 0 or args.preflight_samples < 1:
        parser.error("--interval must be positive and --preflight-samples at least 1")
    if args.process_top < 0 or not args.process_interval > 0:  # "not >" also rejects nan
        parser.error("--process-top must not be negative and --process-interval must be positive")
    out = pathlib.Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    program = os.path.basename(command[0])

    gate = preflight(args.preflight_samples, args.min_free_mib)
    (out / "preflight.json").write_text(json.dumps(gate, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(gate, indent=2), file=sys.stderr)
    if not gate["passed"]:
        (out / "monitor-summary.json").write_text(json.dumps(summarize([], utc_now(), None, program, False), indent=2) + "\n", encoding="utf-8")
        print("run_with_monitor: the host preflight failed (or the host counters are unreadable); the command was not started", file=sys.stderr)
        return EXIT_PREFLIGHT

    pressure = out / "pressure.jsonl"
    samples: List[Dict[str, Any]] = []
    stop = threading.Event()
    started = utc_now()
    thread = threading.Thread(target=monitor, args=(stop, pressure, samples, args.interval), daemon=True)
    thread.start()
    code: Optional[int] = None
    ran = False
    processes: Optional[threading.Thread] = None
    try:
        try:
            child = subprocess.Popen(command)
            ran = True
            if args.process_top:  # after the start, so it cannot delay it
                processes = threading.Thread(target=monitor_processes, daemon=True,
                                             args=(stop, out / "processes.jsonl", args.process_top, args.process_interval))
                processes.start()
            code = child.wait()
        except OSError as error:
            print(f"run_with_monitor: cannot start the command: {type(error).__name__}", file=sys.stderr)
            code = EXIT_WRAPPER
        except KeyboardInterrupt:
            code = child.wait() if ran else EXIT_WRAPPER
    finally:
        stop.set()
        thread.join(timeout=25)
        if processes is not None:
            processes.join(timeout=2 * PROCESS_TIMEOUT_S + 5)  # a sample in flight and the last one
        (out / "monitor-summary.json").write_text(json.dumps(summarize(samples, started, code, program, ran), indent=2) + "\n", encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
