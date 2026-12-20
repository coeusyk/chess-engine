"""Pre-match handshake. Usage: handshake.py ARGUMENTS.json. Searches only, no games.

Starts every engine of a prepared Cute Chess argument manifest exactly as the match will (command, arguments, folder and
options from the manifest, through evaluator_check.engines), and requires uciok, readyok and a bestmove from a depth 8
search of the start position within fixed time limits. A Vex side asked for EvalType NNUE must also print Empyrean I's
SHA-256 in its "NNUE network sha256" line. Exit status 0 when every engine passes, 1 otherwise.
"""
import importlib.util
import json
import pathlib
import queue
import subprocess
import sys
import threading
import time

EMPYREAN_1 = "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748"
spec = importlib.util.spec_from_file_location("evaluator_check", pathlib.Path(__file__).with_name("evaluator_check.py"))
assert spec is not None and spec.loader is not None
ec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ec)


def handshake(block):
    p = subprocess.Popen([block["cmd"], *block["args"]], cwd=block["dir"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, bufsize=1)
    assert p.stdin is not None and p.stdout is not None
    stdin, stdout = p.stdin, p.stdout
    lines = queue.Queue()
    threading.Thread(target=lambda: [lines.put(line.rstrip()) for line in stdout], daemon=True).start()
    seen = []

    def send(command):
        stdin.write(command + "\n")
        stdin.flush()

    def wait(prefix, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                line = lines.get(timeout=max(0.01, end - time.time()))
            except queue.Empty:
                break
            seen.append(line)
            if line.startswith(prefix):
                return
        raise TimeoutError(f"no '{prefix}' within {seconds} s (exit status {p.poll()})")

    try:
        send("uci"); wait("uciok", 30)
        for name, value in block["options"].items():
            send(f"setoption name {name} value {value}")
        send("isready"); wait("readyok", 60)
        send("ucinewgame"); send("position startpos"); send("go depth 8"); wait("bestmove", 60)
        error = None
    except (TimeoutError, OSError) as failure:
        error = str(failure)
    try:
        send("quit"); p.wait(10)
    except (OSError, subprocess.TimeoutExpired):
        p.kill()
    return error, seen


def main():
    manifest = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    vex = ec.vex_sides(manifest)
    ok = True
    for name, block in ec.engines(manifest).items():
        error, seen = handshake(block)
        ids = [line for line in seen if line.startswith("id name")]
        sha = [line for line in seen if "NNUE network sha256" in line or "NNUE network loaded" in line]
        wants_network = name in vex and vex[name].get("EvalType", "").casefold() == "nnue"
        if error is None and wants_network and not any(EMPYREAN_1 in line for line in sha):
            error = "the Vex side asked for NNUE did not print Empyrean I's SHA-256"
        ok &= error is None
        print(json.dumps({"engine": name, "vex_side": name in vex, "pass": error is None, "error": error, "id": ids,
                          "network_lines": sha, "bestmove": [line for line in seen if line.startswith("bestmove")]}))
    print("handshake:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
