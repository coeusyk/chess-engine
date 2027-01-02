"""Memory diagnostics of one engine process per run, native Windows. Diagnostic only: no result of it is qualification evidence.

    python -I memdiag.py SPEC.json OUT_DIR [ROUNDS]

SPEC.json is a list of arms: {"name", "jvm": [...], "commands": [...], "go": [...]}. A fresh java process is started for every run, the commands are sent, and then
each entry of "go" in turn: a text starting with "go" waits for its bestmove, any other text is sent as it is, and a number waits that many seconds. The process is
sampled every 10 ms through GetProcessMemoryInfo, and its peaks are read from the same call, which are the high-water marks that Windows keeps (the peak working set
is the figure of the registered sessions). "affinity" is an optional mask of the logical processors that the engine may use, and "parallel" starts that many copies at the
same moment, each with its own record. {run} in a JVM argument becomes "<arm>-r<round>". The arms rotate their order every round.
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from pathlib import Path


class Counters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
        "PagefileUsage", "PeakPagefileUsage", "PrivateUsage")]


query = ctypes.WinDLL("kernel32", use_last_error=True).K32GetProcessMemoryInfo
query.argtypes, query.restype = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD], wintypes.BOOL


def memory(process):
    c = Counters()
    c.cb = ctypes.sizeof(c)
    if not query(int(process._handle), ctypes.byref(c), c.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return c


kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.GetCurrentProcess.restype, kernel.SetProcessAffinityMask.argtypes = wintypes.HANDLE, [wintypes.HANDLE, ctypes.c_size_t]


def run(arm, label, java):
    # A child inherits the mask, so the JVM sees it from its first instruction.
    assert kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), arm.get("affinity", 0xFFFF))
    command = [java] + [a.replace("{run}", label) for a in arm["jvm"]]
    start = time.perf_counter()
    p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    samples, done = [], threading.Event()

    def sample():
        while not done.wait(0.01):
            try:
                c = memory(p)
            except OSError:
                return
            samples.append((round((time.perf_counter() - start) * 1000), round(c.WorkingSetSize / 2**20, 1), round(c.PrivateUsage / 2**20, 1)))
    threading.Thread(target=sample, daemon=True).start()

    def send(text):
        p.stdin.write(text + "\n")
        p.stdin.flush()
    for text in arm["commands"]:
        send(text)
    marks, info, last = [], "", None
    for step in arm["go"]:
        if isinstance(step, (int, float)):
            time.sleep(step)
        else:
            send(step)
            if step.startswith("go"):
                while not (line := p.stdout.readline()).startswith("bestmove"):
                    assert line, f"{label}: the engine ended"
                    last = line if " nodes " in line else last
        c = memory(p)
        marks.append({"step": step, "ms": round((time.perf_counter() - start) * 1000), "ws": round(c.WorkingSetSize / 2**20, 1), "peak": round(c.PeakWorkingSetSize / 2**20, 1),
                      "private": round(c.PrivateUsage / 2**20, 1), "peak_private": round(c.PeakPagefileUsage / 2**20, 1), "cpu_ms": None, "info": (last or "").strip()[:160]})
    done.set()
    send("quit")
    p.stdout.read()
    assert p.wait(30) == 0, label
    return {"peak": marks[-1]["peak"], "ms": marks[-1]["ms"], "marks": marks, "samples": samples}


def main():
    arms, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
    rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    out.mkdir(parents=True, exist_ok=True)
    java = os.environ["VEX_JAVA"]
    with open(out / "runs.jsonl", "a", encoding="utf-8") as log:
        for r in range(1, rounds + 1):
            k = (r - 1) % len(arms)
            for arm in arms[k:] + arms[:k]:
                label = f"{arm['name'].replace(' ', '_')}-r{r}"
                labels = [label] if "parallel" not in arm else [f"{arm['name'].replace(' ', '_')}-r{r * 100 + k}" for k in range(arm["parallel"])]
                with ThreadPoolExecutor(len(labels)) as pool:
                    results = list(pool.map(lambda name: run(arm, name, arm.get("java", java)), labels))
                for name, result in zip(labels, results):
                    log.write(json.dumps({"arm": arm["name"], "round": int(name.rsplit("-r", 1)[1]), **result}) + "\n")
                log.flush()
    print("done")


if __name__ == "__main__":
    main()
