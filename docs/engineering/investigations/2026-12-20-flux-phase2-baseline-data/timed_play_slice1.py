#!/usr/bin/env python3
"""Slice 1 timed-play overhead diagnostic for both Classical and Empyrean I (NNUE).

Measures cold first-iteration latency, warm per-go movetime overshoot/NPS, and long position-replay
overhead through real UCI sessions.
"""
import argparse
import csv
import statistics
import subprocess
import time
from pathlib import Path

CORPUS_FILES = ["opening.epd", "middlegame.epd", "tactical.epd", "endgame.epd", "quiet.epd"]

# Legal 40-ply game prefix to measure `position startpos moves ...` replay overhead
REPLAY_MOVES_40 = (
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6 f1e2 e7e5 d4b3 f8e7 "
    "e1g1 e8g8 c1e3 c8e6 f2f3 b8d7 a2a4 d8c7 d1d2 a8c8 f1d1 f8d8 a4a5 h7h6 "
    "d2e1 e7f8 e1f2 d8e8 d1d2 c7c6 a1d1 c8d8 g2g3 d7c5 b3c5 d6c5 d2d8 e8d8"
)


def load_positions(corpus_dir: Path, per_file: int):
    fens = []
    for name in CORPUS_FILES:
        taken = 0
        for line in (corpus_dir / name).read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if len(parts) >= 4:
                fens.append(" ".join(parts[:4]) + " 0 1")
                taken += 1
                if taken >= per_file:
                    break
    return fens


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--java", default="java")
    ap.add_argument("--jar", required=True)
    ap.add_argument("--eval-type", default="Classical", choices=["Classical", "NNUE"])
    ap.add_argument("--corpus-dir", default="bench/nnue-corpus")
    ap.add_argument("--movetime-ms", type=int, default=100)
    ap.add_argument("--per-file", type=int, default=6)
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    fens = load_positions(Path(args.corpus_dir), args.per_file)

    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [args.java, "--add-modules", "jdk.incubator.vector", "-jar", args.jar],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, bufsize=1,
    )

    def send(cmd):
        proc.stdin.write(cmd + "\n")
        proc.stdin.flush()

    def wait_prefix(prefix):
        last_info = ""
        for line in proc.stdout:
            if line.startswith("info "):
                last_info = line.strip()
            if line.startswith(prefix):
                return line.strip(), last_info
        raise RuntimeError(f"EOF waiting for {prefix}")

    send("uci")
    wait_prefix("uciok")
    if args.eval_type == "NNUE":
        send("setoption name EvalType value NNUE")
    send("setoption name Threads value 1")
    send("setoption name Hash value 64")
    send("isready")
    wait_prefix("readyok")
    startup_ms = (time.perf_counter() - t0) * 1000.0

    # Cold first go (depth 1 and depth 6, fresh JVM)
    send(f"position fen {fens[0]}")
    t_cold1 = time.perf_counter()
    send("go depth 1")
    _, info_c1 = wait_prefix("bestmove")
    cold_d1_ms = (time.perf_counter() - t_cold1) * 1000.0

    send("ucinewgame")
    send("isready")
    wait_prefix("readyok")
    send(f"position fen {fens[0]}")
    t_cold6 = time.perf_counter()
    send("go depth 6")
    _, info_c6 = wait_prefix("bestmove")
    cold_d6_ms = (time.perf_counter() - t_cold6) * 1000.0

    # Cold movetime=50ms check (like 5+0.05)
    send("ucinewgame")
    send("isready")
    wait_prefix("readyok")
    send(f"position fen {fens[1]}")
    t_cold50 = time.perf_counter()
    send("go movetime 50")
    _, info_c50 = wait_prefix("bestmove")
    cold_50_ms = (time.perf_counter() - t_cold50) * 1000.0

    # Warm movetime series + replay overhead
    rows = []
    for i, fen in enumerate(fens):
        send("ucinewgame")
        send("isready")
        wait_prefix("readyok")
        t_pos = time.perf_counter()
        send(f"position fen {fen}")
        send("isready")
        wait_prefix("readyok")
        pos_ms = (time.perf_counter() - t_pos) * 1000.0

        t_go = time.perf_counter()
        send(f"go movetime {args.movetime_ms}")
        bm, last_info = wait_prefix("bestmove")
        wall_ms = (time.perf_counter() - t_go) * 1000.0

        nodes = 0
        depth = 0
        parts = last_info.split()
        if "nodes" in parts:
            nodes = int(parts[parts.index("nodes") + 1])
        if "depth" in parts:
            depth = int(parts[parts.index("depth") + 1])
        if i >= args.warmup:
            rows.append({
                "idx": i, "fen": fen, "pos_ms": pos_ms, "wall_ms": wall_ms,
                "overshoot_ms": wall_ms - args.movetime_ms, "depth": depth, "nodes": nodes,
            })

    # 44-ply move replay cost (warm)
    replay_times = []
    for _ in range(10):
        send("ucinewgame")
        send("isready")
        wait_prefix("readyok")
        t_r = time.perf_counter()
        send(f"position startpos moves {REPLAY_MOVES_40}")
        send("isready")
        wait_prefix("readyok")
        replay_times.append((time.perf_counter() - t_r) * 1000.0)

    # First-iteration latency (warm `go depth 1`)
    warm_d1_times = []
    for fen in fens[:10]:
        send("ucinewgame")
        send("isready")
        wait_prefix("readyok")
        send(f"position fen {fen}")
        t_w1 = time.perf_counter()
        send("go depth 1")
        wait_prefix("bestmove")
        warm_d1_times.append((time.perf_counter() - t_w1) * 1000.0)

    send("quit")
    proc.wait(timeout=10)

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["idx", "fen", "pos_ms", "wall_ms", "overshoot_ms", "depth", "nodes"])
        w.writeheader()
        w.writerows(rows)

    over = [r["overshoot_ms"] for r in rows]
    depths = [r["depth"] for r in rows]
    nps = [r["nodes"] / (r["wall_ms"] / 1000.0) for r in rows if r["wall_ms"] > 0 and r["nodes"] > 0]
    print(f"eval={args.eval_type} startup_ms={startup_ms:.1f} cold_d1_ms={cold_d1_ms:.1f} cold_d6_ms={cold_d6_ms:.1f} cold_50ms_wall={cold_50_ms:.1f}")
    print(f"cold_d1_info={info_c1}")
    print(f"cold_d6_info={info_c6}")
    print(f"cold_50ms_info={info_c50}")
    print(f"warm_searches={len(rows)} movetime_ms={args.movetime_ms} overshoot_median_ms={statistics.median(over):.2f} overshoot_max_ms={max(over):.2f} depth_mean={statistics.fmean(depths):.2f} nps_mean={statistics.fmean(nps):.0f}")
    print(f"replay_44ply_median_ms={statistics.median(replay_times):.2f} warm_d1_median_ms={statistics.median(warm_d1_times):.2f} pos_fen_median_ms={statistics.median(r['pos_ms'] for r in rows):.2f}")


if __name__ == "__main__":
    main()
