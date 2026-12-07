"""X1 diagnostic probes (Phase 23): fixed depth searches of the pinned Vex v0.7.0 jar and of the pinned Stockfish 19, and
static evaluation breakdowns, on the positions of x1-positions.tsv. One search per process, so no search state (transposition
table, history, killers) is shared between probes. Results are appended to a JSON lines file.

This does not play games and does not change any engine. It needs the host free: Cute Chess closed, and the headroom gate of
the WSL2 qualification (mean host CPU at most 15% over 30 s, host memory at least 8 GiB free, VM memory at least 10 GiB, no
swap). It stops at the first gate failure.

    python x1_probe.py --positions x1-positions.tsv --out x1-results.jsonl --vex-jar <jar> --java <java.exe>
        --stockfish <exe> [--only ID ...] [--vex-depths 12 16 20 24] [--sf-depth 24]

A fixed depth search of a deterministic one thread engine on an empty table starts with every iteration of a shallower one. So
when a depth does not finish inside the cap, the deeper depths are recorded as skipped and not run. Vex's own score for the move
Stockfish prefers is searched to the deepest fixed depth that finished, so the two scores are at the same depth.

Run from the repository root, with tools/external-engines.json present: the jar and the Stockfish binary are checked against
the SHA-256 pinned there. The results file records hashes and relative names, never a host path.
"""
import argparse
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

CONFIG = Path("tools/external-engines.json")
POWERSHELL = "powershell.exe"


class GateFailure(RuntimeError):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def winpath(path):
    return subprocess.run(["wslpath", "-w", str(path)], capture_output=True, text=True, check=True).stdout.strip()


# ---------------------------------------------------------------- host gate

def host_sample():
    """Free host memory in MiB and the mean host CPU over a short window, from Windows."""
    script = ("$m=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024;"
              "$c=(Get-Counter '\\Processor(_Total)\\% Processor Time' -SampleInterval 2 -MaxSamples {n}).CounterSamples"
              " | Measure-Object -Property CookedValue -Average;"
              "Write-Output ('{{0:N0}} {{1:N1}}' -f $m,$c.Average)")
    return script


def host_memory_and_cpu(seconds):
    n = max(1, seconds // 2)
    out = subprocess.run([POWERSHELL, "-NoProfile", "-Command", host_sample().format(n=n)],
                         capture_output=True, text=True, check=True).stdout.strip().split()
    return int(out[0].replace(",", "")), float(out[1])


def vm_memory_and_swap():
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, _, rest = line.partition(":")
        values[key] = int(rest.split()[0]) // 1024
    return values["MemAvailable"], values["SwapTotal"] - values["SwapFree"]


def cutechess_running():
    listing = subprocess.run(["tasklist.exe", "/FI", "IMAGENAME eq cutechess*", "/NH"], capture_output=True, text=True,
                             check=False).stdout.lower()
    return "cutechess" in listing


def engine_images_running(names):
    out = subprocess.run(["tasklist.exe", "/NH", "/FO", "CSV"], capture_output=True, text=True, check=False).stdout.lower()
    return sorted(n for n in names if f'"{n.lower()}"' in out)


def preflight(strict_cpu_seconds):
    if cutechess_running():
        raise GateFailure("Cute Chess is running. Close it first.")
    mem, cpu = host_memory_and_cpu(strict_cpu_seconds)
    vm, swap = vm_memory_and_swap()
    if mem < 8192:
        raise GateFailure(f"host free memory {mem} MiB is below 8192")
    if cpu > 15.0:
        raise GateFailure(f"mean host CPU {cpu:.1f}% over {strict_cpu_seconds} s is above 15%")
    if vm < 10240:
        raise GateFailure(f"VM available memory {vm} MiB is below 10240")
    if swap > 0:
        raise GateFailure(f"{swap} MiB of swap in use")
    return {"host_free_mib": mem, "host_cpu_mean_pct": cpu, "vm_available_mib": vm, "cpu_window_s": strict_cpu_seconds}


# ---------------------------------------------------------------- UCI process

class Uci:
    def __init__(self, argv, cwd=None):
        self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     cwd=cwd, text=True, bufsize=1)
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.options = set()

    def _read(self):
        for line in self.proc.stdout:
            self.lines.put(line.rstrip("\r\n"))
        self.lines.put(None)

    def send(self, text):
        self.proc.stdin.write(text + "\n")
        self.proc.stdin.flush()

    def read_until(self, predicate, timeout):
        """Lines up to and including the first that satisfies predicate. None as the last item means a timeout or EOF."""
        end = time.monotonic() + timeout
        out = []
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return out, None
            try:
                line = self.lines.get(timeout=left)
            except queue.Empty:
                return out, None
            if line is None:
                return out, None
            out.append(line)
            if predicate(line):
                return out, line

    def handshake(self, wanted):
        """Send only the options the engine lists. Returns {option: value sent}."""
        self.send("uci")
        lines, ok = self.read_until(lambda s: s == "uciok", 30)
        if ok is None:
            raise RuntimeError("no uciok")
        for line in lines:
            m = re.match(r"option name (.+?) type ", line)
            if m:
                self.options.add(m.group(1))
        sent = {}
        for name, value in wanted.items():
            if name in self.options:
                self.send(f"setoption name {name} value {value}")
                sent[name] = value
        self.send("isready")
        _, ready = self.read_until(lambda s: s == "readyok", 60)
        if ready is None:
            raise RuntimeError("no readyok")
        return sent

    def close(self):
        try:
            self.send("quit")
        except OSError:
            pass
        try:
            self.proc.wait(timeout=5)
            return True
        except subprocess.TimeoutExpired:
            self.proc.kill()
            return False


def parse_info(line):
    tokens = line.split()
    if not tokens or tokens[0] != "info" or "depth" not in tokens:
        return None
    info = {}
    i = 1
    while i < len(tokens):
        t = tokens[i]
        if t in ("depth", "seldepth", "nodes", "nps", "time", "multipv", "hashfull", "tbhits") and i + 1 < len(tokens):
            try:
                info[t] = int(tokens[i + 1])
            except ValueError:
                pass
            i += 2
        elif t == "score" and i + 2 < len(tokens):
            info["score_kind"] = tokens[i + 1]
            info["score"] = int(tokens[i + 2])
            i += 3
            if i < len(tokens) and tokens[i] in ("lowerbound", "upperbound"):
                info["bound"] = tokens[i]
                i += 1
        elif t == "pv":
            info["pv"] = tokens[i + 1:]
            break
        else:
            i += 1
    return info if "score" in info and "depth" in info else None


def search(engine, history, go, cap_s):
    """One search on an engine that has just been started: fresh game, the full history, then go. Returns a record."""
    engine.send("ucinewgame")
    engine.send("isready")
    engine.read_until(lambda s: s == "readyok", 60)
    engine.send("position startpos" + (" moves " + history if history else ""))
    engine.send("isready")
    engine.read_until(lambda s: s == "readyok", 60)
    t0 = time.monotonic()
    engine.send(go)
    lines, best = engine.read_until(lambda s: s.startswith("bestmove"), cap_s)
    incomplete = False
    if best is None:
        incomplete = True
        engine.send("stop")
        more, best = engine.read_until(lambda s: s.startswith("bestmove"), 15)
        lines += more
    wall = time.monotonic() - t0
    infos = [i for i in map(parse_info, lines) if i]
    rec = {"go": go, "wall_s": round(wall, 3), "incomplete": incomplete, "bestmove": None, "ponder": None}
    if best:
        parts = best.split()
        rec["bestmove"] = parts[1] if len(parts) > 1 else None
        if len(parts) > 3 and parts[2] == "ponder":
            rec["ponder"] = parts[3]
    exact = [i for i in infos if "bound" not in i]
    rec["iterations"] = [{k: i[k] for k in ("depth", "seldepth", "score_kind", "score", "nodes", "time", "nps") if k in i}
                         | {"pv": " ".join(i.get("pv", [])[:10])} for i in exact]
    if exact:
        last = exact[-1]
        rec["last_exact"] = {k: last[k] for k in ("depth", "seldepth", "score_kind", "score", "nodes", "time", "nps") if k in last}
        rec["last_exact"]["pv"] = " ".join(last.get("pv", []))
    bounded = [i for i in infos if "bound" in i]
    rec["bounds_seen"] = [{k: i[k] for k in ("depth", "score_kind", "score", "bound") if k in i} for i in bounded][-5:]
    final = infos[-1] if infos else None
    if final:
        rec["final_info"] = {k: final[k] for k in ("depth", "seldepth", "score_kind", "score", "bound", "nodes", "nps", "time") if k in final}
    return rec


def load(path):
    records = {}
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        records[r["key"]] = r
    return records


def eval_breakdown(engine, history, moves):
    """The engine's static breakdown after history + moves. No search. Parsed to numbers."""
    engine.send("position startpos moves " + " ".join(m for m in (history + " " + moves).split()))
    engine.send("eval")
    engine.send("isready")
    lines, _ = engine.read_until(lambda s: s == "readyok", 30)
    out = {}
    for line in lines:
        if not line.startswith("info string"):
            continue
        text = line[len("info string"):].strip()
        m = re.match(r"totals\s+mg=\s*([+-]?\d+)\s+eg=\s*([+-]?\d+)\s+phase=(\d+)/24", text)
        if m:
            out["totals"] = [int(m.group(1)), int(m.group(2))]
            out["phase"] = int(m.group(3))
            continue
        m = re.match(r"([A-Za-z+/\- ]+?)\s+mg=\s*([+-]?\d+)\s+eg=\s*([+-]?\d+)", text)
        if m:
            out[m.group(1).strip()] = [int(m.group(2)), int(m.group(3))]
            continue
        m = re.match(r"([a-z\- ]+?)\s+([+-]\d+) cp", text)
        if m:
            out[m.group(1).strip()] = int(m.group(2))
    return out


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--vex-jar", required=True)
    ap.add_argument("--java", required=True)
    ap.add_argument("--stockfish", required=True)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--vex-depths", nargs="*", type=int, default=[12, 16, 20, 24])
    ap.add_argument("--sf-depth", type=int, default=24)
    ap.add_argument("--vex-cap", type=int, default=180)
    ap.add_argument("--sf-cap", type=int, default=60)
    ap.add_argument("--first-position-limit", type=int, default=600, help="Stop if the first position takes longer (s).")
    ap.add_argument("--skip-preflight", action="store_true")
    ap.add_argument("--cpu-window", type=int, default=30)
    args = ap.parse_args()

    config = json.loads(CONFIG.read_text(encoding="ascii"))
    pins = {"vex": config["vex"]["sha256"],
            "sf": next(e["sha256"] for e in config["engines"] if e["id"] == "stockfish-19")}
    vex_sha, sf_sha = sha256(args.vex_jar), sha256(args.stockfish)
    if vex_sha != pins["vex"] or sf_sha != pins["sf"]:
        raise SystemExit("A pinned artifact does not match its recorded SHA-256. Nothing was started.")
    never = set(config["never_send_options"])

    rows = [dict(zip(lines[0].split("\t"), l.split("\t"))) for lines in [Path(args.positions).read_text().splitlines()]
            for l in lines[1:] if l.strip()]
    if args.only:
        rows = [r for r in rows if r["id"] in args.only]

    out = Path(args.out)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add(r["key"])

    def emit(record):
        with open(out, "a", encoding="ascii") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")

    gate = None
    if not args.skip_preflight:
        gate = preflight(args.cpu_window)
        print("preflight", gate, flush=True)
    emit({"key": f"run-start-{int(time.time())}", "kind": "run", "gate": gate, "vex_jar_sha256": vex_sha,
          "stockfish_sha256": sf_sha, "vex_depths": args.vex_depths, "sf_depth": args.sf_depth,
          "caps_s": {"vex": args.vex_cap, "stockfish": args.sf_cap}, "positions": [r["id"] for r in rows],
          "driver": "WSL2 Python starting the Windows binaries; one process per search"})

    vex_wanted = {"Hash": 64, "Threads": 1, "EvalType": "Classical", "OwnBook": "false", "SyzygyOnline": "false"}
    sf_wanted = {"Hash": 64, "Threads": 1}
    assert not (set(vex_wanted) | set(sf_wanted)) & never
    java_argv = [args.java, "--add-modules", "jdk.incubator.vector", "-jar", winpath(args.vex_jar)]
    vex_image, sf_image = os.path.basename(args.java), os.path.basename(args.stockfish)
    foreign = engine_images_running([vex_image, sf_image])
    if foreign:
        raise GateFailure(f"{', '.join(foreign)} already running, which would make a leftover impossible to tell from mine.")

    def one(kind, key, engine_kind, history, go, cap):
        if key in done:
            return None
        if cutechess_running():
            raise GateFailure("Cute Chess started during the run")
        vm, swap = vm_memory_and_swap()
        if vm < 8192 or swap > 0:
            raise GateFailure(f"VM memory {vm} MiB or swap {swap} MiB failed the gate")
        engine = Uci(java_argv if engine_kind == "vex" else [args.stockfish],
                     cwd=None if engine_kind == "vex" else str(Path(args.stockfish).parent))
        try:
            sent = engine.handshake(vex_wanted if engine_kind == "vex" else sf_wanted)
            rec = search(engine, history, go, cap)
        finally:
            clean = engine.close()
        rec.update({"key": key, "kind": kind, "engine": engine_kind, "options_sent": sent, "clean_exit": clean})
        emit(rec)
        done.add(key)
        print(key, rec["go"], rec.get("last_exact", {}).get("depth"), rec["wall_s"], "s",
              "INCOMPLETE" if rec["incomplete"] else "", flush=True)
        if not clean:
            raise GateFailure(f"{key}: the engine did not exit on quit, check for a leftover process")
        return rec

    started = time.monotonic()
    for index, row in enumerate(rows):
        pid, history, played = row["id"], row["uci_history"], row["played_uci"]
        position_start = time.monotonic()
        # A deeper fixed depth search starts with every iteration of a shallower one, in the same order, on an empty table.
        # So once a depth did not finish inside the cap, a deeper one cannot, and it is recorded as skipped, not run.
        for depth in args.vex_depths:
            key = f"{pid}|vex|depth {depth}"
            lower_cut = next((d for d in args.vex_depths if d < depth and f"{pid}|vex|depth {d}" in done
                              and load(out).get(f"{pid}|vex|depth {d}", {}).get("incomplete")), None)
            if lower_cut is not None:
                if key not in done:
                    emit({"key": key, "kind": "vex_depth", "engine": "vex", "go": f"go depth {depth}", "skipped": True,
                          "reason": f"depth {lower_cut} did not finish inside the {args.vex_cap} s cap, so this cannot"})
                    done.add(key)
                continue
            one("vex_depth", key, "vex", history, f"go depth {depth}", args.vex_cap)
        one("sf_best", f"{pid}|sf|depth {args.sf_depth}", "sf", history, f"go depth {args.sf_depth}", args.sf_cap)
        # Reload the finished records when resuming, so the alternative probes below still know what to search.
        records = load(out)
        sf_rec = records.get(f"{pid}|sf|depth {args.sf_depth}")
        # Vex's choice is the move of the deepest fixed depth search that finished. An incomplete search is not depth evidence.
        finished = [d for d in args.vex_depths
                    if (r := records.get(f"{pid}|vex|depth {d}")) and not r.get("skipped") and not r["incomplete"]]
        vex_depth = max(finished) if finished else None
        vex_top = records.get(f"{pid}|vex|depth {vex_depth}") if vex_depth else None
        sf_best = sf_rec["bestmove"] if sf_rec else None
        vex_best = vex_top["bestmove"] if vex_top else None
        # The reference's score for the move Vex actually played, when it is not the reference's own choice.
        if sf_best and played and played != sf_best:
            one("sf_played", f"{pid}|sf|searchmoves {played}|depth {args.sf_depth}", "sf", history,
                f"go depth {args.sf_depth} searchmoves {played}", args.sf_cap)
        if sf_best and vex_best and vex_best not in (played, sf_best):
            one("sf_vexbest", f"{pid}|sf|searchmoves {vex_best}|depth {args.sf_depth}", "sf", history,
                f"go depth {args.sf_depth} searchmoves {vex_best}", args.sf_cap)
        # Vex's own score for the reference's move, at the same depth as the search that chose its own move.
        if sf_best and vex_best and sf_best != vex_best and vex_depth:
            one("vex_sfbest", f"{pid}|vex|searchmoves {sf_best}|depth {vex_depth}", "vex", history,
                f"go depth {vex_depth} searchmoves {sf_best}", args.vex_cap)
        elapsed = time.monotonic() - position_start
        print(f"position {pid} done in {elapsed:.1f} s", flush=True)
        if index == 0 and elapsed > args.first_position_limit:
            emit({"key": "stop-first-position", "kind": "stop", "elapsed_s": round(elapsed, 1)})
            raise SystemExit(f"The first position took {elapsed:.0f} s, over the {args.first_position_limit} s stop rule.")

    # Static breakdowns, no search: the position, after the played move and after each move the searches chose.
    for row in rows:
        pid, history, played = row["id"], row["uci_history"], row["played_uci"]
        key = f"{pid}|eval"
        if key in done:
            continue
        records = load(out)
        lines = {"position": ""}
        lines["after played " + played] = played
        # Lines to compare: Stockfish's choice, Vex's deepest finished iteration (an incomplete search still holds finished
        # iterations, and the depth reached is in the label), Stockfish on the played move, Vex on Stockfish's move.
        vex_probes = [r for k, r in records.items() if k.startswith(f"{pid}|vex|depth ") and r.get("last_exact")]
        vex_deepest = max(vex_probes, key=lambda r: r["last_exact"]["depth"], default=None)
        sources = [("sf", records.get(f"{pid}|sf|depth {args.sf_depth}"))]
        sources.append((f"vex(d{vex_deepest['last_exact']['depth']})" if vex_deepest else "vex", vex_deepest))
        sources += [("sf-played", r) for k, r in records.items() if k.startswith(f"{pid}|sf|searchmoves ") and r.get("go", "").endswith(played)]
        sources += [("vex-sfmove", r) for k, r in records.items() if k.startswith(f"{pid}|vex|searchmoves ") and r.get("last_exact") and not r["incomplete"]]
        for label, rec in sources:
            if rec and rec.get("last_exact"):
                pv = rec["last_exact"]["pv"].split()
                for n in range(1, min(len(pv), 6) + 1):
                    lines[f"{label} pv{n} {pv[n - 1]}"] = " ".join(pv[:n])
        engine = Uci(java_argv)
        try:
            engine.handshake(vex_wanted)
            breakdowns = {label: eval_breakdown(engine, history, moves) for label, moves in lines.items()}
        finally:
            engine.close()
        emit({"key": key, "kind": "eval", "id": pid, "breakdowns": breakdowns})
        done.add(key)
    emit({"key": f"run-end-{int(time.time())}", "kind": "run_end", "elapsed_s": round(time.monotonic() - started, 1)})
    print("done", round(time.monotonic() - started, 1), "s")


if __name__ == "__main__":
    try:
        main()
    except GateFailure as exc:
        sys.exit(f"STOPPED by the resource gate: {exc}")
