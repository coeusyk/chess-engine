"""Does a match really run with, or without, the vector module? From the running Java processes, never from their arguments alone. Runs on the host of the match.

    python vector_check.py probe MANIFEST.json JDK_BIN with|without      before and after the match: each side started exactly as the match starts it, outside any game
    python vector_check.py live MATCH_DIR JDK_BIN with|without           during the match: looks at the engine processes that are playing, twice

Three signs, each read from the process:
  says      the engine's own line "NNUE runs without the vector module". It asks the module list of its running JVM. A Classical side is switched to the network after its
            search, in the probe only, because the line belongs to the network. The module list cannot change after the start of a JVM
  loaded    jcmd VM.class_hierarchy lists the class jdk.incubator.vector.Vector when the process has loaded it. The network's vector code cannot run without that class
  speed     nodes per second of the network in a search of 3 seconds, beside the same start with the module put in or taken out. Reported, and no rule

The probe also starts each side the other way round, so that every sign is seen in both states. A sign that cannot tell them apart fails the check.
Exit 0: as expected. 1: not. The last line starts with "vector check: PASS" or "vector check: FAIL".
"""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import evaluator_check as ec  # noqa: E402

MODULE = ["--add-modules", "jdk.incubator.vector"]
SAYS = "NNUE runs without the vector module"
CLASS = "jdk.incubator.vector.Vector"
ENGINES = 12  # processes of six games at once


def jcmd(jdk, pid):
    """{pid: has the process loaded the class?}. pid 0 asks every Java process of this user."""
    out = subprocess.run([str(Path(jdk) / "jcmd"), str(pid), "VM.class_hierarchy", CLASS], capture_output=True, text=True, timeout=120).stdout
    found, now = {}, None
    for line in out.splitlines():
        if line.rstrip(":").isdigit():
            now = int(line.rstrip(":"))
            found[now] = False
        elif now is not None and CLASS in line:
            found[now] = True
    return found


def look(block, options, network, jdk):
    """The three signs for one start."""
    p = ec.launch(block)
    end = threading.Timer(120, p.kill)  # an engine that stays silent ends here, and the check fails
    end.start()

    def until(prefix, sent):
        p.stdin.write(sent)
        p.stdin.flush()
        lines = []
        for line in p.stdout:
            lines.append(line.strip())
            if line.startswith(prefix):
                return lines
        raise RuntimeError(f"the engine ended before {prefix}")
    try:
        said = until("readyok", "uci\n" + "".join(f"setoption name {k} value {v}\n" for k, v in options.items()) + "isready\n")
        until("bestmove", "position startpos\ngo movetime 1000\n")
        own = jcmd(jdk, p.pid)[p.pid]  # before a Classical side is switched
        if ec.own_evaluator(options) != "nnue":
            said = until("readyok", f"setoption name StrictNnue value true\nsetoption name EvalFile value {network}\nsetoption name EvalType value NNUE\nisready\n")
        lines = until("bestmove", "ucinewgame\nposition startpos\ngo movetime 3000\n")
        nps = [int(x.split()[x.split().index("nps") + 1]) for x in lines if x.startswith("info") and " nps " in x]
        return {"evaluator": ec.own_evaluator(options), "says_without": any(SAYS in x for x in said), "network_loaded": any("NNUE network sha256" in x for x in said),
                "class_loaded_in_own_search": own, "class_loaded_with_network": jcmd(jdk, p.pid)[p.pid], "network_nps": nps[-1] if nps else None}
    finally:
        end.cancel()
        p.stdin.close()
        p.wait(30)


def verdict(ok, report):
    print(json.dumps(report, indent=1))
    print("vector check:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def expected(row, module):
    """A JVM with the module says nothing and loads the class with the network. One without it says so and never loads the class, whoever plays."""
    return row["network_loaded"] and row["says_without"] != module and row["class_loaded_with_network"] == module and not (row["class_loaded_in_own_search"] and not module)


def probe(manifest, jdk, module):
    blocks = ec.engines(json.loads(Path(manifest).read_text(encoding="utf-8-sig")))
    network = next(ec._get(b["options"], "EvalFile") for b in blocks.values() if ec.own_evaluator(b["options"]) == "nnue")
    report, ok = {}, True
    for name, block in blocks.items():
        for state in (True, False):
            bare = [x for x in block["args"] if x not in MODULE]
            args = MODULE + bare if state else bare
            row = report[f"{name}, {'with' if state else 'without'} the module"] = look({**block, "args": args}, block["options"], network, jdk)
            row["start_of_the_match"] = args == block["args"]
            ok &= expected(row, state) and row["start_of_the_match"] == (state == module)
    return verdict(ok, report)


def processes():
    """{pid: arguments} of the engines of Vex that are running, from Windows."""
    script = "Get-CimInstance Win32_Process | Where-Object Name -eq 'java.exe' | ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120).stdout
    return {int(x.split("\t")[0]): x.split("\t", 1)[1] for x in out.splitlines() if "\t" in x and "new.jar" in x}


def live(match, jdk, module):
    """NEW plays the network and OLD plays Classical, so with the module at least half of the processes have loaded the class, and without it none."""
    log, report, ok = Path(match) / "match.log", [], True
    for _ in range(300):
        if log.exists() and "Started game 6 " in log.read_text(encoding="utf-8", errors="replace"):
            break
        time.sleep(1)
    for wait in (10, 30):
        time.sleep(wait)
        running, loaded = processes(), jcmd(jdk, 0)
        asked = [pid for pid in running if pid in loaded]  # an engine that ends between the two lists answers in one only
        state = {"engines": len(asked), "module_in_arguments": sum(MODULE[1] in running[pid] for pid in asked), "class_loaded": sum(loaded[pid] for pid in asked)}
        report.append(state)
        ok &= state["engines"] >= ENGINES and state["module_in_arguments"] == (state["engines"] if module else 0)
        ok &= state["class_loaded"] >= ENGINES // 2 if module else state["class_loaded"] == 0
    return verdict(ok, report)


if __name__ == "__main__":
    what, target, jdk, state = sys.argv[1:]
    sys.exit({"probe": probe, "live": live}[what](target, jdk, {"with": True, "without": False}[state]))
