"""Bounded #414 loss replay. Run under run_with_monitor.py and the host lock."""
import argparse
import csv
import datetime
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import zipfile

import external_match
from pgn_pipeline import archive

INV = Path(__file__).resolve().parents[1] / "docs/engineering/investigations"
DATA = INV / "2026-12-15-external-assessment-data"
SELECTED = DATA / "selected.json"
PIN = "866bb4cc58bc2aafdb042d0169ea289db058266caf8daf50f3879d18471b037e"
X1 = INV / "2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py"
spec = importlib.util.spec_from_file_location("x1", X1)
x1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(x1)


def selection():
    if x1.sha256(SELECTED) != PIN:
        raise ValueError("Selection changed")
    return json.loads(SELECTED.read_text(encoding="utf-8"))


def position(row, game):
    i = row["ply"] - 1
    if (row["start_fen"] != game.start_fen or row["moves"] != [p.uci for p in game.plies[:i]]
            or row["played"] != game.plies[i].uci or row["fen"] != game.plies[i].fen_before):
        raise ValueError(f"Decision mismatch: {row['opponent']} game {row['game']}")
    return "position fen " + game.start_fen + (" moves " + " ".join(row["moves"]) if i else "")


def verify(rows, jar, java, end):
    games = {}
    with tempfile.TemporaryDirectory() as tmp:
        for path in sorted(DATA.glob("stage*.zip")):
            with zipfile.ZipFile(path) as z:
                pgn = Path(tmp) / "match.pgn"
                pgn.write_bytes(z.read("match.pgn"))
            digest = x1.sha256(pgn)
            try:
                output = archive.run_pgn_replayer(pgn, jar, java, timeout=remaining(end, 60))
            except RuntimeError:
                remaining(end, 60)  # distinguish deadline expiry from a failed replay
                raise
            replayed, skipped = archive.parse_replayer_output(
                *output,
                source_relpath=path.name, source_sha256=digest, quarantined=False, quarantine_reasons=())
            if skipped or len(replayed) != 100:
                raise ValueError("Incomplete legal replay")
            games.update({(digest, g.game_index): g for g in replayed})
    return [position(row, games[row["source_sha256"], row["game"]]) for row in rows]


def remaining(end, cap):
    left = end - time.monotonic()
    if left <= 0:
        raise TimeoutError("Replay deadline reached")
    return min(left, cap)


class Engine(x1.Uci):
    def read_until(self, predicate, timeout):
        lines, last = super().read_until(predicate, remaining(self.end, timeout))
        if last is None:
            remaining(self.end, timeout)
        return lines, last


def finish(lines, best, depth):
    if best is None:
        return {"status": "capped"}
    infos = [v for v in map(x1.parse_info, lines) if v and "bound" not in v and v.get("pv")]
    if not infos or infos[-1]["depth"] != depth:
        return {"status": "incomplete"}
    info = infos[-1]
    move = best.split()[1]
    status = "ok" if info["score_kind"] == "cp" else "mate"
    if move != info["pv"][0]:
        status = "unstable"
    previous = next((i for i in reversed(infos) if i["depth"] == depth - 1), None)
    return dict(info, status=status, move=move, previous=previous)


def idle(end):
    tasks = subprocess.run(["tasklist.exe", "/NH", "/FO", "CSV"], capture_output=True,
                           check=True, timeout=remaining(end, 10)).stdout.decode("utf-8", "replace")
    names = {r[0].lower() for r in csv.reader(tasks.splitlines()) if len(r) == 5}
    if not names or any(n.startswith(("cutechess", "stockfish")) or n in ("java.exe", "javaw.exe") for n in names):
        raise x1.GateFailure("Cannot establish an idle host")
    if external_match.free_memory_mib() < 8192:
        raise x1.GateFailure("Insufficient host memory")


def search(argv, options, command, depth, move, cap, end):
    remaining(end, cap)
    idle(end)
    remaining(end, cap)
    engine = Engine(argv)
    engine.end = end
    try:
        if engine.handshake(options) != options:
            raise RuntimeError("Missing registered UCI option")
        engine.send("ucinewgame")
        engine.send(command)
        engine.send("isready")
        if engine.read_until(lambda line: line == "readyok", 30)[1] is None:
            raise RuntimeError("Position not acknowledged")
        go = f"go depth {depth}" + (f" searchmoves {move}" if move else "")
        remaining(end, cap)
        start = time.monotonic()
        engine.send(go)
        lines, best = engine.read_until(lambda s: s.startswith("bestmove "), remaining(start + cap, cap))
        elapsed = time.monotonic() - start
        if best is None or elapsed > cap or time.monotonic() >= end:
            if engine.proc.poll() is not None:
                raise RuntimeError("Engine exited during search")
            engine.proc.kill()
            engine.proc.wait()
            best = None
        result = finish(lines, best, depth)
        if move and result.get("move", move) != move:
            raise RuntimeError("Restricted search returned another move")
        return dict(result, go=go, seconds=round(elapsed, 3))
    finally:
        if engine.proc.poll() is None and time.monotonic() >= end:
            engine.proc.kill()
            engine.proc.wait()
        elif engine.proc.poll() is None and not engine.close():
            raise RuntimeError("Engine did not exit cleanly")


def assess(row, probe):
    best = probe("reference", 24, None)
    if best["status"] != "ok":
        return "reference_" + best["status"]
    if best["move"] == row["played"]:
        return "reference_agrees"
    played = probe("played", 24, row["played"])
    if played["status"] != "ok":
        return "played_" + played["status"]
    loss = best["score"] - played["score"]
    if loss < 0:
        return "reference_unstable"
    if loss < 50:
        return "below_threshold"
    shallow = probe("vex", row["vex_depth"], None)
    if shallow["status"] != "ok":
        return "vex_" + shallow["status"]
    deep = probe("vex_deep", row["vex_depth"] + 6, None)
    if deep["status"] != "ok":
        return "vex_deep_" + deep["status"]
    alternative = deep["move"]
    if alternative not in (best["move"], row["played"]):
        other = probe("alternative", 24, alternative)
        if other["status"] != "ok":
            return "alternative_" + other["status"]
        if other["score"] > best["score"]:
            return "reference_unstable"
    if shallow["move"] != row["played"]:
        return "non_reproducing"
    if alternative == row["played"]:
        return "persistent"
    if alternative == best["move"] or best["score"] - other["score"] < 50:
        return "depth_sensitive"
    return "changed_inferior"


def resume_index(rows, records):
    """A gate can stop between positions or between probes. Never revisit a started decision."""
    offset = 0
    for i, (row, result) in enumerate(zip(rows, records, strict=True)):
        if (result["index"] != i + 1 or any(row[k] != result[k] for k in ("game", "opponent", "ply"))):
            raise ValueError("Resume record does not match selection")
        if result["classification"] == "unvisited":
            if result["searches"] or result["stop"] != "Insufficient host memory":
                raise ValueError("Only untouched positions after a memory stop can resume")
        elif i != offset or not result["searches"]:
            raise ValueError("Non-contiguous replay")
        else:
            offset += 1
    if not 0 < offset < len(rows):
        raise ValueError("No resumable suffix")
    return offset


def run(rows, commands, engines, start, emit, offset=0):
    end = start + 7200
    stopped = None
    if commands is None:
        stopped = "global_limit" if offset else "first_position_limit"
        commands = [None] * len(rows)
    for index, (row, command) in enumerate(zip(rows, commands, strict=True)):
        if index < offset:
            continue
        searches = {}
        limit = min(end, start + 600) if index == 0 else end

        def probe(key, depth, move):
            argv, options, cap = engines["vex" if key.startswith("vex") else "sf"]
            searches[key] = search(argv, options, command, depth, move, cap, limit)
            return searches[key]

        label = "unvisited"
        if not stopped:
            try:
                label = assess(row, probe)
            except x1.GateFailure as exc:
                label = "interrupted" if searches else "unvisited"
                stopped = str(exc)
            except (TimeoutError, subprocess.TimeoutExpired):
                label = "deadline" if searches else "unvisited"
                stopped = "deadline"
            if time.monotonic() >= limit:
                stopped = "first_position_limit" if index == 0 else "global_limit"
        emit(dict(index=index + 1, opponent=row["opponent"], game=row["game"], ply=row["ply"],
                  elapsed_s=round(time.monotonic() - start, 3), classification=label, searches=searches, stop=stopped))


def fresh(stamp):
    # WSL can be slightly ahead of Windows. Never accept a future timestamp.
    age = time.time() - stamp
    if -2 <= age < 0:
        time.sleep(-age)
        age = time.time() - stamp
    return 0 <= age <= 60


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vex", type=Path, required=True)
    parser.add_argument("--stockfish", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resume", type=Path, help="Prior JSONL after a memory stop")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Run natively under the Windows host preflight")
    gate = json.loads((args.out / "preflight.json").read_text())
    stamp = datetime.datetime.fromisoformat(gate["utc"]).timestamp()
    if not (gate["passed"] and gate["window_samples"] == 30 and gate["host_cpu_mean_pct"] <= 15
            and gate["host_ram_free_min_mib"] >= 8192 and fresh(stamp)):
        parser.error("A fresh successful 30-second preflight is required")
    config = external_match.load_config()
    sf = external_match.find_engine(config, "stockfish-19")
    external_match.verify_pin("Stockfish 19", args.stockfish, sf["sha256"])
    external_match.verify_pin("Vex", args.vex, config["vex"]["sha256"])
    java = archive.resolve_java()
    engines = {"vex": ([java, "--add-modules", "jdk.incubator.vector", "-jar", str(args.vex)],
                       dict(Hash=64, Threads=1, EvalType="Classical", OwnBook="false", SyzygyOnline="false"), 180),
               "sf": ([str(args.stockfish)], dict(Hash=64, Threads=1), 60)}
    rows = selection()
    prior = []
    origin = gate["utc"]
    if args.resume:
        meta, *prior = map(json.loads, args.resume.read_text(encoding="utf-8").splitlines())
        if (meta["selected"], meta["vex"], meta["stockfish"]) != (PIN, config["vex"]["sha256"], sf["sha256"]):
            raise ValueError("Different workload or engine pins")
        origin = meta.get("origin", meta["preflight"]["utc"])
    offset = resume_index(rows, prior) if args.resume else 0
    elapsed = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(origin)).total_seconds()
    if not 0 <= elapsed < 7200:
        parser.error("Original window closed")
    start = time.monotonic() - elapsed
    setup_end = start + (7200 if offset else 600)
    try:
        idle(setup_end)
        commands = verify(rows, args.vex, java, setup_end)
    except (TimeoutError, subprocess.TimeoutExpired):
        commands = None
    with (args.out / "replay.jsonl").open("x", encoding="utf-8", newline="\n") as out:
        def emit(record):
            print(json.dumps(record, separators=(",", ":")), file=out, flush=True)
            if "index" in record:
                print(record["index"], record["classification"], record["elapsed_s"], flush=True)

        emit(dict(origin=origin, resumed_from=x1.sha256(args.resume) if args.resume else None,
                  selected=PIN, verified=len(commands) if commands else 0, x1=x1.sha256(X1), driver=x1.sha256(__file__),
                  vex=config["vex"]["sha256"], stockfish=sf["sha256"], preflight=gate,
                  options={name: opts for name, (_, opts, _) in engines.items()}))
        for record in prior[:offset]:
            emit(record)
        run(rows, commands, engines, start, emit, offset)


if __name__ == "__main__":
    main()
