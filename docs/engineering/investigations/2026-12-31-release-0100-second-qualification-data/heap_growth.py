"""Does the engine keep more and more Java heap during a long search? The growth check of section 4 of docs/releases/v0.10.0-readiness-2.md.

    python heap_growth.py run RUN_DIR OUT_DIR JDK_HOME CASE [CASE ...]     needs Python 3.10, on Windows the Windows one
    python heap_growth.py report OUT_DIR [ROUNDS]                          verdict as JSON, exit 1 when it is not a pass
    python heap_growth.py check                                            known answers, needs no engine

RUN_DIR holds new.jar, old.jar and empyrean-1.nnue, and LeakControl.class for the controls. A CASE is BUILD-EVALUATOR-rROUND, for example
new-network-r1, with BUILD old or new and EVALUATOR classical or network, or a control as CONTROL_KIB-BUILD-EVALUATOR-rROUND.

Each case is a fresh process on the workload `position startpos`, `go infinite`, `stop` after 300 seconds. `go movetime` is not used, because
v0.9.0 may end it early. All cases have the same JVM arguments, one thread and the default Hash=64 and PawnHashSize=1, and no tables.

What is measured, once a minute from the first minute on (WARM_UP):
  retained   the bytes of all live objects, from `jcmd GC.class_histogram`, which runs a full collection first. This is the only figure with a limit:
             the last value may be at most 5 MiB above the first one. Filling the heap for the first time, enlarging it and garbage do not count.
  committed  the heap that Java has reserved from the system with memory behind it, before and after that collection (`jcmd GC.heap_info`)
  process    working set and private bytes, read before the collection. On Linux the resident set and its anonymous part
  native     what Java itself allocates outside the heap, by category (`jcmd VM.native_memory`), and the private bytes it does not account for
Native memory has no limit. When a category, or the private bytes that no category accounts for, rises in every interval and by more than 5 MiB in all,
the report names it under "to_explain". Categories are looked at one by one, because the memory of the compiler goes up and down by 20 MiB and would hide
a slow rise in a sum. The bytes not accounted for are judged on Windows only: on Linux committed memory that was never touched is not in the process.
"""
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

LIMIT_MIB, WARM_UP_S, STEP_S, LAST_S = 5.0, 60, 60, 300
JVM = ["--add-modules", "jdk.incubator.vector", "-XX:NativeMemoryTracking=summary"]
NETWORK = ["setoption name StrictNnue value true", "setoption name EvalFile value empyrean-1.nnue", "setoption name EvalType value NNUE"]
MIB = 1024 * 1024
CASE = re.compile(r"(?:(heap|garbage|direct)_(\d+)-)?(old|new)-(classical|network)-r(\d+)")


def process_memory(pid):
    """(working set, private bytes) of a process in bytes."""
    if os.name != "nt":
        status = Path(f"/proc/{pid}/status").read_text()
        return tuple(int(re.search(rf"{key}:\s+(\d+)", status)[1]) * 1024 for key in ("VmRSS", "RssAnon"))
    size = ctypes.c_size_t

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [(name, size) for name in (
            "peak_ws", "ws", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile", "private")]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle, c = kernel.OpenProcess(0x0410, False, pid), Counters()
    c.cb = ctypes.sizeof(c)
    if not handle or not kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(c), c.cb):
        raise OSError(ctypes.get_last_error(), "the memory of the engine cannot be read")
    kernel.CloseHandle(handle)
    return c.ws, c.private


def histogram(text):
    """Live bytes in all and of the ten largest classes, from GC.class_histogram."""
    rows = {m[2]: int(m[1]) for m in re.finditer(r"^\s*\d+:\s+\d+\s+(\d+)\s+(\S+)", text, re.M)}
    return int(re.search(r"^Total\s+\d+\s+(\d+)", text, re.M)[1]), dict(sorted(rows.items(), key=lambda kv: -kv[1])[:10])


def heap_info(text):
    """(committed, used) of the garbage first heap in MiB, from GC.heap_info."""
    m = re.search(r"garbage-first heap\s+total (?:reserved \d+K, committed )?(\d+)K, used (\d+)K", text)
    return round(int(m[1]) / 1024, 1), round(int(m[2]) / 1024, 1)


def native(text):
    """Committed KiB of every category, from VM.native_memory summary."""
    return {m[1].strip(): int(m[2]) for m in re.finditer(r"^-\s+(.+?) \(reserved=\d+KB, committed=(\d+)KB", text, re.M)}


def run_case(run, out, jdk, case):
    control, amount, build, evaluator, _ = CASE.fullmatch(case).groups()
    exe = ".exe" if os.name == "nt" else ""
    java, jcmd = (str(Path(jdk) / "bin" / (name + exe)) for name in ("java", "jcmd"))
    start = ["-cp", os.pathsep.join([f"{build}.jar", "."]), "LeakControl", control, amount] if control else ["-jar", f"{build}.jar"]
    command = [java, *JVM, f"-Xlog:gc,gc+heap=debug:file={case}.gc.txt", *start]
    p = subprocess.Popen(command, cwd=run, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    lines, ended = [], threading.Event()

    def read():
        for line in p.stdout:
            lines.append(line.strip())
            if line.startswith("bestmove"):
                ended.set()
        ended.set()
    threading.Thread(target=read, daemon=True).start()

    def ask(*what):
        return subprocess.run([jcmd, str(p.pid), *what], capture_output=True, text=True, check=True, timeout=60).stdout
    try:
        for line in [*(NETWORK if evaluator == "network" else []), "position startpos", "go infinite"]:
            p.stdin.write(line + "\n")
        begin, samples = time.monotonic(), []
        for at in range(WARM_UP_S, LAST_S + 1, STEP_S):
            if ended.wait(max(0, begin + at - time.monotonic())):
                raise RuntimeError(f"{case}: the search ended before {at} s")
            memory, nmt, before = process_memory(p.pid), native(ask("VM.native_memory", "summary", "scale=KB")), heap_info(ask("GC.heap_info"))
            total, classes = histogram(ask("GC.class_histogram"))
            after = heap_info(ask("GC.heap_info"))
            samples.append({"at_s": round(time.monotonic() - begin, 1), "retained_bytes": total, "retained_mib": round(total / MIB, 3), "largest_classes": classes,
                            "heap_committed_mib": before[0], "heap_used_mib": before[1], "heap_committed_after_mib": after[0],
                            "working_set_mib": round(memory[0] / MIB, 1), "private_bytes": memory[1], "private_mib": round(memory[1] / MIB, 1), "native_kib": nmt})
            print(case, {k: v for k, v in samples[-1].items() if k.endswith("mib")}, flush=True)
        p.stdin.write("stop\nquit\n")
        if p.wait(30):
            raise RuntimeError(f"{case}: the engine exited with status {p.returncode}")
    finally:
        if p.poll() is None:
            p.kill()
    if evaluator == "network" and not any("NNUE network loaded" in x for x in lines):
        raise RuntimeError(f"{case}: the network was not loaded")
    (Path(run) / f"{case}.gc.txt").replace(Path(out) / f"{case}.gc.txt")
    (Path(out) / f"{case}.json").write_text(json.dumps({"case": case, "command": [Path(java).name, *command[1:]], "windows": os.name == "nt", "samples": samples}, indent=1) + "\n")


def outside_heap(sample):
    return sum(v for k, v in sample["native_kib"].items() if k != "Java Heap") / 1024


def read_case(case):
    samples = case["samples"]
    if [round(s["at_s"] / STEP_S) for s in samples] != [t // STEP_S for t in range(WARM_UP_S, LAST_S + 1, STEP_S)]:
        raise SystemExit("a case does not have its five samples")
    first, last = samples[0], samples[-1]
    # The limits are judged on bytes. The five method runs of 2026-12-30 were recorded in rounded MiB only.
    retained, private = ([s.get(f"{k}_bytes", s[f"{k}_mib"] * MIB) for s in samples] for k in ("retained", "private"))
    unaccounted = [p / MIB - sum(s["native_kib"].values()) / 1024 for p, s in zip(private, samples)]
    series = {"native_outside_heap": [round(outside_heap(s), 1) for s in samples],
              "private_not_accounted_for": [round(x, 1) for x in unaccounted]}
    growth = (retained[-1] - retained[0]) / MIB
    classes = {k: v - first["largest_classes"].get(k, 0) for k, v in last["largest_classes"].items()}
    watched = {name: [s["native_kib"].get(name, 0) / 1024 for s in samples] for name in last["native_kib"] if name != "Java Heap"}
    if case["windows"]:
        watched["private bytes not accounted for"] = unaccounted
    explain = {name: round(v[-1] - v[0], 1) for name, v in watched.items() if all(b > a for a, b in zip(v, v[1:])) and v[-1] - v[0] > LIMIT_MIB}
    return {"retained_growth_mib": round(growth, 6), "pass": growth <= LIMIT_MIB, "to_explain": explain,
            "retained_mib": [s["retained_mib"] for s in samples], "heap_committed_mib": [s["heap_committed_mib"] for s in samples],
            "working_set_mib": [s["working_set_mib"] for s in samples], "private_mib": [s["private_mib"] for s in samples], **series,
            "largest_class_growth_bytes": dict(sorted(classes.items(), key=lambda kv: -kv[1])[:3])}


def report(out, rounds):
    cases = {f.stem: read_case(json.loads(f.read_text())) for f in sorted(Path(out).glob("*-r*.json"))}
    wanted = {f"{b}-{e}-r{r}" for b in ("old", "new") for e in ("classical", "network") for r in range(1, rounds + 1)}
    if set(cases) != wanted:
        raise SystemExit(f"cases missing or unknown: {sorted(set(cases) ^ wanted)}")
    # The limit binds every run of new. A run of old above it says that the session or the method is wrong, so it is no pass either.
    return {"pass": all(c["pass"] for c in cases.values()), "limit_mib": LIMIT_MIB,
            "to_explain": {k: c["to_explain"] for k, c in cases.items() if c["to_explain"]}, "cases": cases}


def check():
    assert histogram(" num #instances #bytes class name\n---\n   1:  12  2048  [B (java.base@21)\n   2:  1  16  x.Y\nTotal  13  2064\n") == (2064, {"[B": 2048, "x.Y": 16})
    assert heap_info(" garbage-first heap   total 512000K, used 76800K [0x0, 0x1)\n") == (500.0, 75.0)
    assert native("Total: reserved=1KB, committed=1KB\n-                 Java Heap (reserved=8KB, committed=5KB)\n-   GC (reserved=9KB, committed=7KB)\n") == {"Java Heap": 5, "GC": 7}

    def case(retained, committed=lambda i: 500, other=lambda i: 80, compiler=lambda i: 0, private=lambda i: 620):
        return read_case({"windows": True, "samples": [
            {"at_s": 60 * (i + 1), "retained_bytes": int((75 + retained(i)) * MIB), "retained_mib": round(75 + retained(i), 3), "largest_classes": {}, "heap_committed_mib": committed(i), "working_set_mib": 200,
             "private_bytes": int(private(i) * MIB), "private_mib": private(i), "native_kib": {"Java Heap": 500 * 1024, "Other": other(i) * 1024, "Compiler": compiler(i) * 1024}} for i in range(5)]})
    assert case(lambda i: 1.25 * i)["pass"] and not case(lambda i: 1.25 * i + (i == 4) * 8 / MIB)["pass"]             # the limit itself, and one object above it
    assert case(lambda i: 0, committed=lambda i: 500 + 500 * i, private=lambda i: 620)["pass"]                        # a heap that is enlarged
    assert case(lambda i: 0, other=lambda i: 80 + 2 * i, compiler=lambda i: 20 * (i < 2))["to_explain"] == {"Other": 8.0}  # not hidden by the compiler
    assert case(lambda i: 0, private=lambda i: 620 + 2 * i)["to_explain"] == {"private bytes not accounted for": 8.0}
    assert case(lambda i: 0, compiler=lambda i: 20 * (i == 2))["to_explain"] == {}                                    # a bump is no trend
    assert CASE.fullmatch("heap_26-new-network-r1") and not CASE.fullmatch("new-network")
    print("known answers ok")


if __name__ == "__main__":
    what, *rest = sys.argv[1:] or [""]
    if what == "check":
        check()
    elif what == "run":
        run_dir, out_dir, jdk_home, *names = rest
        assert names and all(CASE.fullmatch(n) for n in names), names
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        for name in names:
            assert not (Path(out_dir) / f"{name}.json").exists(), f"{name} was run already"
            run_case(run_dir, out_dir, jdk_home, name)
    elif what == "report":
        result = report(rest[0], int(rest[1]) if len(rest) > 1 else 2)
        print(json.dumps(result, indent=1))
        sys.exit(0 if result["pass"] else 1)
    else:
        print(__doc__)
        sys.exit(2)
