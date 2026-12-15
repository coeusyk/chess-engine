#!/usr/bin/env python3
"""Native interruption drill of tools/segmented_sprt.py. Runs under WSL beside `code/` (the tools of the commit under test),
`monitor/` and `out/`. Session 1: graceful pause in segment 2. Session 2: the supervisor alone is ended in segment 4, a resume
is tried while the match is alive, and the match is left to finish. Session 3: the match of segment 5 is stopped. Session 4:
the rest. Every step waits for match progress. Anything unexpected ends the drill and leaves the evidence as it is."""
import hashlib, json, os, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
OUT, CODE = HERE / "out", HERE / "code" / "tools"
PY, PWSH = os.environ["DRILL_PY"], os.environ["DRILL_PWSH"]
JAR_WIN = os.environ["DRILL_JAR"]
TRIGGER = 20  # finished games of the segment before an interruption
DEADLINE = time.time() + 80 * 60  # of the whole drill: then the match in play is stopped with match_stop.py
win = lambda p: subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()


def note(event, **fields):
    record = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "t": round(time.time(), 2), "event": event, **fields}
    with (HERE / "drill-events.jsonl").open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    print(json.dumps(record), flush=True)


def fail(why):
    note("drill_failed", why=why)
    sys.exit(1)


def ledger():
    data = (OUT / "ledger.jsonl").read_bytes()
    return [json.loads(line) for line in data.splitlines() if line.strip()] if data.endswith(b"\n") else ledger_retry()


def ledger_retry():
    time.sleep(0.5)
    return ledger()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def supervisor(*words, files=True):
    args = ["--run-dir", win(OUT)]
    if files:
        args += ["--new", JAR_WIN, "--old", JAR_WIN, "--openings-file", win(CODE / "8moves_v3.epd")]
    return [PY, "-I", win(CODE / "segmented_sprt.py"), words[0], *args, *words[1:]]


def matches():
    out = subprocess.run(["tasklist.exe", "/FI", "IMAGENAME eq cutechess-cli.exe", "/NH", "/FO", "CSV"], capture_output=True, text=True).stdout
    return [line.split(",")[1].strip('"') for line in out.splitlines() if "cutechess-cli.exe" in line]


def python_pids(script):
    """Windows PIDs of the Python processes of this drill that run `script`."""
    query = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*%s*' -and "
             "$_.CommandLine -like '*%s*' } | ForEach-Object { $_.ProcessId }" % (script, HERE.name))
    return subprocess.run([PWSH, "-NoProfile", "-Command", query], capture_output=True, text=True).stdout.split()


def start(session, *words):
    """One supervisor session behind the host gate (mean CPU at most 15 percent, 8,192 MiB free). A failed gate is tried again."""
    for attempt in range(1, 9):
        out = HERE / "sessions" / f"s{session}-gate{attempt}"
        out.mkdir(parents=True)
        console = (out / "console.out").open("wb")
        command = [sys.executable, str(HERE / "monitor" / "run_with_monitor.py"), "--out-dir", str(out / "monitor"), "--min-free-mib", "8192",
                   "--process-top", "15", "--process-interval", "60", "--", *supervisor("run", *words)]
        process = subprocess.Popen(command, stdout=console, stderr=subprocess.STDOUT)
        gate = out / "monitor" / "preflight.json"
        while not gate.is_file() and process.poll() is None:
            time.sleep(1)
        time.sleep(1)
        if json.loads(gate.read_text())["passed"]:
            note("session", session=session, gate_attempt=attempt)
            return process
        process.wait()
        note("gate_failed", session=session, gate_attempt=attempt)
        time.sleep(60)
    fail("the host gate did not pass")


def folder(k, attempt=1):
    return OUT / "segments" / f"{k:04d}-attempt-{attempt}"


def finished(k, attempt=1):
    log = folder(k, attempt) / "match.log"
    return log.read_text(errors="replace").count("\nFinished game ") if log.is_file() else 0


def wait_for(what, test, process=None, limit=1500):
    end = time.time() + limit
    while not test():
        if process is not None and process.poll() is not None:
            fail(f"the session ended with {process.returncode} while waiting for {what}")
        if time.time() > min(end, DEADLINE):
            for path in (OUT / "segments").glob("*/match.log"):
                if matches() and "Finished match" not in path.read_text(errors="replace"):
                    subprocess.run([PY, "-I", win(CODE / "match_stop.py"), win(path)])
            fail(f"deadline while waiting for {what}")
        time.sleep(0.5)


def ends(process, expected, what, limit=1800):
    wait_for(what, lambda: process.poll() is not None, None, limit)
    note("session_exit", what=what, status=process.returncode, expected=expected)
    if process.returncode != expected:
        fail(f"{what}: status {process.returncode}, expected {expected}")


def main():
    prepared = subprocess.run(supervisor("prepare", "--seed", "20261701", "--cap-games", "384", "--segment-pairs", "32", "--max-time-losses", "0",
                                         "--tc", "5+0.05", "--concurrency", "6", "--hash", "16", "--threads", "1", "--elo0", "0", "--elo1", "5"),
                              capture_output=True, text=True)
    note("prepare", status=prepared.returncode, output=prepared.stdout.strip())
    if prepared.returncode:
        fail(prepared.stderr.strip()[:300])

    # 1. Graceful pause.
    s = start(1)
    wait_for("segment 2 in play", lambda: finished(2) >= TRIGGER, s)
    played, asked = finished(2), time.time()
    if subprocess.run([sys.executable, str(CODE / "segmented_sprt.py"), "pause", "--run-dir", str(OUT)]).returncode:
        fail("pause was refused")
    note("pause_requested", segment=2, finished_games=played)
    wait_for("the end of segment 2", lambda: any(r["event"] == "segment_end" and r["k"] == 2 for r in ledger()), None)
    counted = time.time()
    ends(s, 2, "session 1 after the pause")
    note("pause_latency", seconds_to_count=round(counted - asked, 1), seconds_to_exit=round(time.time() - asked, 1), games_left=64 - played)
    if matches():
        fail("a match is alive after the pause")

    # 2. The supervisor alone is ended.
    time.sleep(15)
    s = start(2, "--resume")
    wait_for("segment 4 in play", lambda: finished(4) >= TRIGGER, s)
    pids = python_pids("segmented_sprt.py")
    if len(pids) != 1:
        fail(f"expected one supervisor process, found {len(pids)}")
    note("supervisor_kill", segment=4, finished_games=finished(4))
    if subprocess.run(["taskkill.exe", "/PID", pids[0], "/F"], stdout=subprocess.DEVNULL).returncode:
        fail("the supervisor could not be ended")
    s.wait()
    time.sleep(3)
    before, cutechess = digest(OUT / "ledger.jsonl"), matches()
    if len(cutechess) != 1:
        fail(f"{len(cutechess)} matches are alive after the supervisor ended, expected 1")
    tried = subprocess.run(supervisor("run", "--resume"), capture_output=True, text=True)
    note("resume_while_alive", status=tried.returncode, message=tried.stderr.strip()[:200], ledger_unchanged=digest(OUT / "ledger.jsonl") == before,
         same_match_alive=matches() == cutechess, finished_games=finished(4))
    if tried.returncode != 1 or digest(OUT / "ledger.jsonl") != before or matches() != cutechess:
        fail("the resume was not refused cleanly while the match was alive")
    wait_for("the orphaned match to finish", lambda: not matches())
    wait_for("the orphaned launcher to exit", lambda: not python_pids("fixed_count_match.py"))
    note("orphan_finished", finished_games=finished(4), ledger_unchanged=digest(OUT / "ledger.jsonl") == before)

    # 3. The match is stopped.
    time.sleep(15)
    s = start(3, "--resume")
    wait_for("segment 5 in play", lambda: finished(5) >= TRIGGER, s)
    played, asked = finished(5), time.time()
    subprocess.run([PY, "-I", win(CODE / "match_stop.py"), win(folder(5) / "match.log")], check=True)
    note("match_stop_requested", segment=5, finished_games=played)
    ends(s, 2, "session 3 after the match stop")
    note("match_stop_latency", seconds_to_exit=round(time.time() - asked, 1))
    if matches():
        fail("a match is alive after the stop")

    # 4. The rest.
    time.sleep(15)
    s = start(4, "--resume")
    ends(s, 0, "session 4 to the end")
    note("drill_finished")


if __name__ == "__main__":
    main()
