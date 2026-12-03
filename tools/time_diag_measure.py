"""No-game time-use measurement for #356.

    python tools/time_diag_measure.py JAR OUT.json [--positions data/wdl-selfplay.epd] [--count 300]
                                       [--time-ms 5000] [--inc-ms 50] [--warmup 20] [--jvm "-Dvex.x=y ..."]
                                       [--pgn GAMES.pgn [--replayer-jar JAR]]

With --pgn the positions and clocks come from played games instead of a fixed clock: the PGN is replayed with
PgnReplayer, each side's clock is rebuilt from the TimeControl tag and the per move times in the comments
(clock = clock - move time + increment), and an evenly spaced sample of the plies is searched with the rebuilt
wtime/btime. That gives the engine the clock distribution a real game produces (many moves with a healthy clock,
a tail of low clock moves) rather than one clock repeated. --jvm adds JVM options, for example -Dvex.partialroot=off.

Runs one JVM of the engine with -Dvex.time.diagnostics=true, sends `ucinewgame`, `position fen ...` and
`go wtime T btime T winc I binc I` for an evenly spaced sample of the position file, and collects the TIMEDIAG line
that the engine prints on stderr after each search. The first --warmup searches are discarded (JIT). Positions with a
malformed FEN are skipped and counted. Nothing here plays a game. Run it on an idle host, alone, because the numbers
are clock time: a loaded host moves the soft and hard limits relative to the work done.

The summary answers the question #356 asks before any change: how often does the hard limit cut an iteration, how
many nodes had that iteration spent, how many root moves had it finished, and how much do aspiration re-searches cost.
"""
import json
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

JAVA_ARGS = ["java", "--add-modules", "jdk.incubator.vector", "-Dvex.time.diagnostics=true", "-jar"]
BESTMOVE_TIMEOUT_S = 60.0
TIMEDIAG_WAIT_S = 3.0


def valid_fen(fen: str) -> bool:
    parts = fen.split()
    if len(parts) != 6:
        return False
    ranks = parts[0].split("/")
    if len(ranks) != 8:
        return False
    for rank in ranks:
        squares = sum(int(c) if c.isdigit() else 1 for c in rank)
        if squares != 8 or not re.fullmatch(r"[1-8pnbrqkPNBRQK]+", rank):
            return False
    return True


def load_positions(path: Path, count: int):
    fens, skipped = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        fen = line.split(" c0 ")[0].split(";")[0].strip()
        if valid_fen(fen):
            fens.append(fen)
        else:
            skipped += 1
    stride = max(1, len(fens) // count)
    return fens[::stride][:count], skipped


def parse_time_control(tag: str):
    """'5+0.05' -> (5000, 50) in ms; a tag without an increment gives 0."""
    base, _, inc = tag.partition("+")
    return int(round(float(base) * 1000)), int(round(float(inc or 0) * 1000))


def load_pgn_positions(pgn: Path, replayer_jar: str, count: int):
    """(fen, wtime, btime, ply) for an evenly spaced sample of the plies of every game, clocks rebuilt from move times."""
    replay = subprocess.run(["java", "-cp", replayer_jar, "coeusyk.game.chess.core.tools.PgnReplayer", str(pgn)],
                            capture_output=True, text=True, check=True)
    plies, base_ms, inc_ms, clocks, skipped = [], 0, 0, {"w": 0, "b": 0}, 0
    for line in replay.stdout.splitlines():
        cols = line.split("\t")
        if cols[0] == "GAME":
            base_ms, inc_ms = parse_time_control(json.loads(cols[7]).get("TimeControl", "0"))
            clocks = {"w": base_ms, "b": base_ms}
        elif cols[0] == "PLY":
            fen, side = cols[5], cols[5].split()[1]
            try:
                spent_ms = int(round(float(cols[16]) * 1000))
            except (ValueError, IndexError):
                skipped += 1
                continue
            if valid_fen(fen) and base_ms > 0:
                plies.append((fen, clocks["w"], clocks["b"], int(cols[2])))
            clocks[side] = max(1, clocks[side] - spent_ms + inc_ms)
    stride = max(1, len(plies) // count)
    return plies[::stride][:count], skipped, inc_ms


def parse_timediag(line: str) -> dict:
    out = {}
    for token in line.split()[1:]:
        key, _, value = token.partition("=")
        out[key] = value
    return out


def main(argv) -> int:
    args = list(argv)
    jar, out_path = args[0], Path(args[1])
    opts = {"--positions": "data/wdl-selfplay.epd", "--count": "300", "--time-ms": "5000", "--inc-ms": "50", "--warmup": "20",
            "--jvm": "", "--pgn": "", "--replayer-jar": jar}
    for i in range(2, len(args), 2):
        opts[args[i]] = args[i + 1]
    count, warmup = int(opts["--count"]), int(opts["--warmup"])
    time_ms, inc_ms = opts["--time-ms"], opts["--inc-ms"]
    if opts["--pgn"]:
        plies, skipped, pgn_inc = load_pgn_positions(Path(opts["--pgn"]), opts["--replayer-jar"], count + warmup)
        inc_ms = str(pgn_inc)
        positions = [p[0] for p in plies]
        clocks = [(p[1], p[2]) for p in plies]
        time_ms = "pgn"
    else:
        positions, skipped = load_positions(Path(opts["--positions"]), count + warmup)
        clocks = [(int(time_ms), int(time_ms))] * len(positions)

    jvm = opts["--jvm"].split()
    proc = subprocess.Popen(JAVA_ARGS[:-1] + jvm + JAVA_ARGS[-1:] + [jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, bufsize=1)
    out_q, err_q = queue.Queue(), queue.Queue()
    for stream, q in ((proc.stdout, out_q), (proc.stderr, err_q)):
        threading.Thread(target=lambda s=stream, qq=q: [qq.put(line.rstrip("\n")) for line in s], daemon=True).start()

    def send(text):
        proc.stdin.write(text + "\n")
        proc.stdin.flush()

    def wait_for(prefix, timeout):
        end = time.time() + timeout
        while time.time() < end:
            try:
                line = out_q.get(timeout=0.5)
            except queue.Empty:
                continue
            if line.startswith(prefix):
                return line
        raise TimeoutError(prefix)

    send("uci")
    wait_for("uciok", 20)
    send("setoption name Hash value 16")
    send("setoption name Threads value 1")
    send("isready")
    wait_for("readyok", 20)

    records = []
    for index, fen in enumerate(positions):
        send("ucinewgame")
        send("isready")
        wait_for("readyok", 20)
        send("position fen " + fen)
        wtime, btime = clocks[index]
        send(f"go wtime {wtime} btime {btime} winc {inc_ms} binc {inc_ms}")
        bestmove_line = wait_for("bestmove", BESTMOVE_TIMEOUT_S)
        diag, end = None, time.time() + TIMEDIAG_WAIT_S
        while diag is None and time.time() < end:
            try:
                line = err_q.get(timeout=0.2)
            except queue.Empty:
                continue
            if line.startswith("TIMEDIAG"):
                diag = parse_timediag(line)
        if index >= warmup and diag is not None:
            diag["fen"] = fen
            diag["clock_ms"] = wtime if fen.split()[1] == "w" else btime
            diag["bestmove"] = bestmove_line.split()[1] if len(bestmove_line.split()) > 1 else ""
            records.append(diag)
    send("quit")
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()

    def num(r, key):
        return float(r[key])

    n = len(records)
    aborted = [r for r in records if int(r["aborted_depth"]) > 0]
    summary = {
        "jar": Path(jar).name, "searches": n, "skipped_bad_fen": skipped, "time_ms": time_ms if time_ms == "pgn" else int(time_ms), "inc_ms": int(inc_ms), "jvm": opts["--jvm"],
        "mean_clock_ms": round(sum(r["clock_ms"] for r in records) / n, 1) if n else None,
        "share_iteration_skipped": round(sum(int(r.get("iterations_skipped", 0)) > 0 for r in records) / n, 4) if n else None,
        "share_last_iteration_cut": round(len(aborted) / n, 4) if n else None,
        "share_cut_in_research": round(sum(r["aborted_in_research"] == "true" for r in aborted) / len(aborted), 4) if aborted else None,
        "mean_elapsed_ms": round(sum(num(r, "elapsed_ms") for r in records) / n, 1) if n else None,
        "mean_tail_share_of_elapsed_all": round(sum(num(r, "tail_ms") / max(1.0, num(r, "elapsed_ms")) for r in records) / n, 4) if n else None,
        "mean_tail_share_of_elapsed_cut": round(sum(num(r, "tail_ms") / max(1.0, num(r, "elapsed_ms")) for r in aborted) / len(aborted), 4) if aborted else None,
        "mean_cut_root_moves_done_share": round(sum(int(r["aborted_root_moves"].split("/")[0]) / max(1, int(r["aborted_root_moves"].split("/")[1])) for r in aborted) / len(aborted), 4) if aborted else None,
        "share_cut_with_first_move_only_or_none": round(sum(int(r["aborted_root_moves"].split("/")[0]) <= 1 for r in aborted) / len(aborted), 4) if aborted else None,
        "share_with_any_aspiration_fail": round(sum(int(r["asp_fail_low"]) + int(r["asp_fail_high"]) > 0 for r in records) / n, 4) if n else None,
        "share_with_full_window_fallback": round(sum(int(r["asp_full_window"]) > 0 for r in records) / n, 4) if n else None,
        "mean_asp_wasted_nodes": round(sum(num(r, "asp_wasted_nodes") for r in records) / n, 1) if n else None,
        "mean_completed_depth": round(sum(num(r, "completed_depth") for r in records) / n, 2) if n else None,
        # Hard limit behavior and answer validity: how far past the hard limit the longest search ran, how many ran past it
        # by more than 15 ms, and how many searches answered with no move (a bestmove of 0000 or an empty move).
        "max_hard_overrun_ms": max((num(r, "elapsed_ms") - num(r, "hard_ms") for r in records), default=None),
        "searches_over_hard_by_15ms": sum(num(r, "elapsed_ms") - num(r, "hard_ms") > 15 for r in records),
        "searches_without_a_move": sum(r.get("bestmove", "") in ("", "0000", "(none)") for r in records),
        "share_partial_adopted": round(sum(r.get("partial_adopted") == "true" for r in records) / n, 4) if n else None,
        "share_partial_changed_move": round(sum(r.get("partial_changed_move") == "true" for r in records) / n, 4) if n else None,
        "share_scale_below_1": round(sum(float(r.get("scale_low", 1.0)) < 1.0 for r in records) / n, 4) if n else None,
        "mean_unused_soft_share": round(sum(max(0.0, 1.0 - num(r, "elapsed_ms") / max(1.0, num(r, "soft_ms"))) for r in records) / n, 4) if n else None,
    }
    out_path.write_text(json.dumps({"summary": summary, "records": records}, indent=1) + "\n", encoding="ascii")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1:]))
