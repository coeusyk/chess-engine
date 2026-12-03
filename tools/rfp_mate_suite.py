"""Mate preservation check for reverse futility pruning (#351).

One jar, two configurations: RFP off (-Dvex.rfp=off) and RFP on (the default). Phase 1 scans a pool of
positions at a shallow depth with RFP off and keeps those where the engine reports a forced mate in
MIN_MATE..MAX_MATE moves for the side to move. Phase 2 searches every kept position to a fixed depth
with both configurations and compares the reported mate distance and the best move.

Without --bm this is a self-consistency check against the unpruned search of the same jar, not an
independent ground truth: a position only enters the suite if the unpruned search finds its mate.

With --bm the pools are matetrack style EPD files whose `bm #N` operation is the known mate distance
(from the matetrack collection, produced outside Vex). No scan is run, N is the truth,
and every STRIDEth position of each mate length N in MIN_MATE..MAX_MATE is searched with both
configurations, so on_found_expected / off_found_expected count how often each configuration reaches
the true distance.

    python tools/rfp_mate_suite.py JAR OUT_JSON POOL_EPD [POOL_EPD ...]
        [--scan-depth 10] [--depths 12,16] [--max-positions 3000] [--min-mate 3] [--max-mate 6]
        [--bm --stride 4]
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

INFO_SCORE = re.compile(r"\bscore (cp|mate) (-?\d+)")
INFO_DEPTH = re.compile(r"\bdepth (\d+)")
INFO_NODES = re.compile(r"\bnodes (\d+)")
INFO_PV = re.compile(r" pv (.*)$")


def valid_fen(fen):
    parts = fen.split()
    if len(parts) < 4:
        return False
    ranks = parts[0].split("/")
    if len(ranks) != 8:
        return False
    for rank in ranks:
        if sum(int(c) if c.isdigit() else 1 for c in rank) != 8:
            return False
    return parts[0].count("k") == 1 and parts[0].count("K") == 1


def read_pool(paths, limit):
    seen, out = set(), []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(";")[0].split(" c0 ")[0].split()
            if len(parts) < 4:
                continue
            fen = " ".join(parts[:4]) + (" " + " ".join(parts[4:6]) if len(parts) >= 6 and parts[4].isdigit() else " 0 1")
            if fen in seen or not valid_fen(fen):
                continue
            seen.add(fen)
            out.append(fen)
            if len(out) >= limit:
                return out
    return out


def read_bm_pool(paths, min_mate, max_mate, stride, offset=0):
    """Positions annotated `bm #N` (matetrack style) with N in range, every `stride`th one per N."""
    seen_per_n, out = {}, []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            m = re.search(r"\bbm #(\d+)", line)
            parts = line.split(";")[0].split()
            if not m or len(parts) < 4:
                continue
            n = int(m.group(1))
            if not min_mate <= n <= max_mate:
                continue
            fen = " ".join(parts[:4]) + " 0 1"
            if not valid_fen(fen):
                continue
            seen_per_n[n] = seen_per_n.get(n, 0) + 1
            if (seen_per_n[n] - 1) % stride == offset:
                out.append({"fen": fen, "scan_mate": n})
    return out


class Engine:
    def __init__(self, jar, rfp):
        cmd = ["java", "--add-modules", "jdk.incubator.vector", "-Dvex.rfp=" + ("on" if rfp else "off"), "-jar", jar]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci")
        self.wait("uciok")
        self.send("setoption name Hash value 16")
        self.send("isready")
        self.wait("readyok")

    def send(self, line):
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def wait(self, token):
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("engine closed")
            if line.startswith(token):
                return line

    def search(self, fen, depth, movetime_ms=0):
        self.send("ucinewgame")
        self.send("isready")
        self.wait("readyok")
        self.send("position fen " + fen)
        self.send("go movetime %d" % movetime_ms if movetime_ms else "go depth %d" % depth)
        last = None
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("engine closed")
            if line.startswith("info") and " score " in line and " pv " in line:
                last = line
            if line.startswith("bestmove"):
                best = line.split()[1]
                break
        result = {"bestmove": best, "kind": None, "value": None, "depth": None, "nodes": None}
        if last:
            m = INFO_SCORE.search(last)
            if m:
                result["kind"], result["value"] = m.group(1), int(m.group(2))
            d = INFO_DEPTH.search(last)
            n = INFO_NODES.search(last)
            result["depth"] = int(d.group(1)) if d else None
            result["nodes"] = int(n.group(1)) if n else None
        return result

    def close(self):
        try:
            self.send("quit")
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jar")
    ap.add_argument("out")
    ap.add_argument("pools", nargs="+")
    ap.add_argument("--scan-depth", type=int, default=10)
    ap.add_argument("--depths", default="12,16", help="comma separated comparison depths")
    ap.add_argument("--max-positions", type=int, default=3000)
    ap.add_argument("--min-mate", type=int, default=3)
    ap.add_argument("--max-mate", type=int, default=6)
    ap.add_argument("--bm", action="store_true", help="pools are matetrack style (bm #N): use N as the truth, skip the scan")
    ap.add_argument("--stride", type=int, default=1, help="with --bm, keep every Nth position of each mate length")
    ap.add_argument("--offset", type=int, default=0, help="with --bm, which of each STRIDE positions to keep (0 to STRIDE-1), for a holdout sample")
    ap.add_argument("--movetime", type=int, default=0,
                    help="search for this many ms instead of to a fixed depth (equal-time comparison; --depths is then only a label)")
    args = ap.parse_args()

    started = time.time()
    off = Engine(args.jar, rfp=False)
    kept = []
    if args.bm:
        kept = read_bm_pool(args.pools, args.min_mate, args.max_mate, args.stride, args.offset)
        pool = [k["fen"] for k in kept]
    else:
        pool = read_pool(args.pools, args.max_positions)
        for i, fen in enumerate(pool):
            r = off.search(fen, args.scan_depth)
            if r["kind"] == "mate" and r["value"] is not None and args.min_mate <= r["value"] <= args.max_mate:
                kept.append({"fen": fen, "scan_mate": r["value"]})
            if (i + 1) % 250 == 0:
                print("scanned %d/%d kept %d (%.0fs)" % (i + 1, len(pool), len(kept), time.time() - started), file=sys.stderr, flush=True)

    on = Engine(args.jar, rfp=True)
    depths = [int(d) for d in args.depths.split(",")]
    rows = []
    per_depth = {d: {"same_mate": 0, "shorter_mate_with_rfp": 0, "longer_mate_with_rfp": 0, "lost_mate_with_rfp": 0,
                     "same_bestmove": 0, "different_bestmove": 0, "nodes_off": 0, "nodes_on": 0,
                     "off_found_any_mate": 0, "on_found_any_mate": 0, "off_found_expected": 0, "on_found_expected": 0}
                 for d in depths}
    for done, entry in enumerate(kept):
        if args.bm and done % 5 == 0:
            print("compared %d/%d (%.0fs)" % (done, len(kept), time.time() - started), file=sys.stderr, flush=True)
        by_depth = {}
        for depth in depths:
            a = off.search(entry["fen"], depth, args.movetime)
            b = on.search(entry["fen"], depth, args.movetime)
            a_mate = a["value"] if a["kind"] == "mate" else None
            b_mate = b["value"] if b["kind"] == "mate" else None
            if a_mate is not None and b_mate is None:
                verdict = "lost_mate_with_rfp"
            elif a_mate is None:
                verdict = "same_mate" if b_mate is None else "shorter_mate_with_rfp"
            elif b_mate == a_mate:
                verdict = "same_mate"
            elif b_mate < a_mate:
                verdict = "shorter_mate_with_rfp"
            else:
                verdict = "longer_mate_with_rfp"
            tally = per_depth[depth]
            tally[verdict] += 1
            tally["off_found_any_mate"] += a_mate is not None and a_mate > 0
            tally["on_found_any_mate"] += b_mate is not None and b_mate > 0
            tally["off_found_expected"] += a_mate == entry["scan_mate"]
            tally["on_found_expected"] += b_mate == entry["scan_mate"]
            tally["same_bestmove" if a["bestmove"] == b["bestmove"] else "different_bestmove"] += 1
            tally["nodes_off"] += a["nodes"] or 0
            tally["nodes_on"] += b["nodes"] or 0
            by_depth[depth] = {"off": a, "on": b, "verdict": verdict}
        rows.append({**entry, "by_depth": by_depth})
    off.close()
    on.close()

    summary = {"jar": Path(args.jar).name, "pools": [Path(p).name for p in args.pools], "pool_size": len(pool),
               "scan_depth": args.scan_depth, "depths": depths, "mate_range": [args.min_mate, args.max_mate],
               "positions_with_mate": len(kept), "per_depth": per_depth, "elapsed_s": round(time.time() - started)}
    Path(args.out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
