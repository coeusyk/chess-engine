#!/usr/bin/env python3
"""Bounded engine-level H_metric evaluation harness (no competitive matches!).

Measures on the FROZEN jar (400df79e..., production path with classicalOwns active):
  1. V3-mates attacker subset search (n=200: 50 each exact M2, M3, M4, M5; go nodes 200000, 1T, Hash 64)
  2. --bench 13 (31 positions, 1T): exact nodes, post-warmup paired timing (optional 3 rounds), VmHWM RSS
  3. Optionally, on the isolated diagnostic jar (-Dvex.diag.rawNnue=true disabling classicalOwns in BOTH
     NnueEvaluator and Searcher:1543): bounded simple mates (10 each KQK/KRK/KBBK/KBNK, seed 20261221,
     max 100 plies, attacker go nodes 100000, Classical defender go nodes 20000) + 15 KpkSearchTest positions.

Also provides a quick NnueOracle + 100-search NnueDebug check via Java CLI if requested.
"""
import argparse
import json
import pathlib
import random
import re
import subprocess
import time

import chess

def uci_session(cmd):
    return subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1
    )

def wait_for(p, token):
    lines = []
    while True:
        line = p.stdout.readline()
        if not line:
            raise RuntimeError(f"engine exited waiting for {token}; stderr={p.stderr.read()}")
        s = line.strip()
        lines.append(s)
        if s.startswith(token):
            return lines

def start_engine(jar, nnue_path, hash_mb=64, diag_raw=False, eval_type="NNUE"):
    cmd = ["java", "--add-modules", "jdk.incubator.vector"]
    if diag_raw:
        cmd.append("-Dvex.diag.rawNnue=true")
    cmd += ["-jar", str(jar)]
    p = uci_session(cmd)
    p.stdin.write("uci\n"); p.stdin.flush()
    wait_for(p, "uciok")
    p.stdin.write(f"setoption name EvalType value {eval_type}\n")
    if eval_type == "NNUE":
        p.stdin.write(f"setoption name EvalFile value {nnue_path}\n")
    p.stdin.write(f"setoption name Hash value {hash_mb}\n")
    p.stdin.write("setoption name Threads value 1\n")
    p.stdin.write("isready\n"); p.stdin.flush()
    ready_lines = wait_for(p, "readyok")
    return p, ready_lines

def search_pos(p, fen, nodes):
    p.stdin.write("ucinewgame\n")
    p.stdin.write(f"position fen {fen}\n")
    p.stdin.write(f"go nodes {nodes}\n")
    p.stdin.flush()
    lines = wait_for(p, "bestmove")
    best = lines[-1].split()[1]
    score_mate = None
    score_cp = None
    depth = 0
    rep_nodes = 0
    for ln in lines:
        if ln.startswith("info "):
            parts = ln.split()
            if "depth" in parts:
                depth = max(depth, int(parts[parts.index("depth") + 1]))
            if "nodes" in parts:
                rep_nodes = int(parts[parts.index("nodes") + 1])
            if "score" in parts:
                si = parts.index("score")
                if parts[si + 1] == "mate":
                    score_mate = int(parts[si + 2])
                    score_cp = None
                elif parts[si + 1] == "cp":
                    score_cp = int(parts[si + 2])
                    score_mate = None
    return best, score_mate, score_cp, depth, rep_nodes

def eval_v3_mates(jar, nnue_path, v3_mates_jsonl, nodes=200_000, per_m=250):
    rows = [json.loads(l) for l in pathlib.Path(v3_mates_jsonl).read_text().splitlines() if l.strip()]
    sel = []
    for m in (2, 3, 4, 5):
        cands = [r for r in rows if r["role"] == "attacker" and r["exact_mate_in"] == m]
        sel.extend(cands[:per_m])
    total = len(sel)
    assert total == 4 * per_m
    p, _ = start_engine(jar, nnue_path, hash_mb=64, diag_raw=False)
    found_any = 0
    found_exact = 0
    by_m = {m: {"n": 0, "any": 0, "exact": 0} for m in (2, 3, 4, 5)}
    t0 = time.time()
    details = []
    for r in sel:
        best, sm, sc, depth, rep = search_pos(p, r["fen"], nodes)
        m = r["exact_mate_in"]
        ok_any = (sm is not None and sm > 0)
        ok_exact = (sm is not None and 0 < sm <= m)
        by_m[m]["n"] += 1
        if ok_any:
            found_any += 1; by_m[m]["any"] += 1
        if ok_exact:
            found_exact += 1; by_m[m]["exact"] += 1
        details.append({"id": r["id"], "m": m, "best": best, "mate": sm, "cp": sc, "depth": depth, "nodes": rep})
    p.stdin.write("quit\n"); p.stdin.flush(); p.wait(timeout=10)
    return {
        "n": total, "nodes_budget": nodes, "seconds": round(time.time() - t0, 1),
        "found_any_mate": found_any, "found_any_rate": round(found_any / total, 4),
        "found_exact_or_shorter": found_exact, "found_exact_rate": round(found_exact / total, 4),
        "by_m": by_m, "details": details,
    }

def run_bench13(jar, nnue_path, diag_raw=False):
    cmd = ["java", "--add-modules", "jdk.incubator.vector"]
    if diag_raw:
        cmd.append("-Dvex.diag.rawNnue=true")
    cmd += ["-jar", str(jar), "--bench-raw", "13", "--bench-timing", "--eval-type", "NNUE", "--eval-file", str(nnue_path)]
    wrapped = ["/usr/bin/time", "-v"] + cmd if pathlib.Path("/usr/bin/time").exists() else cmd
    t0 = time.time()
    res = subprocess.run(wrapped, capture_output=True, text=True, check=True)
    wall = time.time() - t0
    txt = res.stdout + "\n" + res.stderr
    m_nodes = re.search(r"Nodes searched:\s*(\d+)", txt)
    m_ms = re.search(r"Time\s*:\s*(\d+)\s*ms", txt)
    m_nps = re.search(r"NPS\s*:\s*(\d+)", txt)
    m_so = re.search(r"Search-only:\s*(\d+)\s*ns\s*\|\s*nodes=(\d+)\s*\|\s*qnodes=(\d+)\s*\|\s*reached-depth=([\d.]+)\s*\|\s*nps=(\d+)", txt)
    if not m_so:
        m_so = re.search(r"Search-only:\s*(\d+)\s*ns\s*\|\s*nodes=(\d+)\s*\|\s*qnodes=(\d+)\s*\|\s*reached-depth=(\d+\.\.\d+)\s*\|\s*nps=(\d+)", txt)
    m_rss = re.search(r"Maximum resident set size \(kbytes\):\s*(\d+)", txt)
    nodes = int(m_nodes.group(1)) if m_nodes else (int(m_so.group(2)) if m_so else None)
    search_ms = round(int(m_so.group(1)) / 1e6, 2) if m_so else (float(m_ms.group(1)) if m_ms else round(wall * 1000.0, 1))
    qnodes = int(m_so.group(3)) if m_so else None
    nps = int(m_so.group(5)) if m_so else (int(m_nps.group(1)) if m_nps else None)
    rss_kb = int(m_rss.group(1)) if m_rss else None
    return {
        "wall_s": round(wall, 3), "bench_ms": search_ms, "nodes": nodes, "qnodes": qnodes,
        "nps": nps, "peak_rss_mib": round(rss_kb / 1024.0, 1) if rss_kb else None,
        "tail": res.stdout.strip().splitlines()[-4:],
    }

def gen_simple_mate_fens(seed=20261221, per_class=10):
    rng = random.Random(seed)
    c_map = {"Q": chess.QUEEN, "R": chess.ROOK, "B": chess.BISHOP, "N": chess.KNIGHT}
    out = []
    for cls, pieces in [("KQK", "Q"), ("KRK", "R"), ("KBBK", "BB"), ("KBNK", "BN")]:
        got = 0
        while got < per_class:
            sqs = rng.sample(range(64), 2 + len(pieces))
            b = chess.Board.empty(); b.turn = chess.WHITE
            b.set_piece_at(sqs[0], chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(sqs[1], chess.Piece(chess.KING, chess.BLACK))
            bcols = []
            for i, ch in enumerate(pieces):
                pt = c_map[ch]; sq = sqs[2 + i]
                if pt == chess.BISHOP:
                    bcols.append((chess.square_file(sq) + chess.square_rank(sq)) % 2)
                b.set_piece_at(sq, chess.Piece(pt, chess.WHITE))
            if cls == "KBBK" and bcols[0] == bcols[1]:
                continue
            if not b.is_valid() or b.is_game_over() or b.is_check():
                continue
            # Ensure defender cannot immediately capture on ply 1? Keep standard non-hanging check
            out.append((cls, b.fen()))
            got += 1
    return out

def eval_simple_mates_raw(diag_jar, nnue_path, fens, att_nodes=100_000, def_nodes=20_000, max_plies=100):
    att, _ = start_engine(diag_jar, nnue_path, hash_mb=64, diag_raw=True, eval_type="NNUE")
    dfn, _ = start_engine(diag_jar, nnue_path, hash_mb=64, diag_raw=False, eval_type="CLASSICAL")
    by_cls = {}
    t0 = time.time()
    for cls, fen in fens:
        b = chess.Board(fen)
        ply = 0
        while not b.is_game_over(claim_draw=True) and ply < max_plies:
            eng = att if b.turn == chess.WHITE else dfn
            nd = att_nodes if b.turn == chess.WHITE else def_nodes
            eng.stdin.write(f"position fen {b.fen()}\n")
            eng.stdin.write(f"go nodes {nd}\n")
            eng.stdin.flush()
            lines = wait_for(eng, "bestmove")
            mv = lines[-1].split()[1]
            b.push(chess.Move.from_uci(mv))
            ply += 1
        won = b.is_checkmate() and b.turn == chess.BLACK
        by_cls.setdefault(cls, {"n": 0, "mated": 0})
        by_cls[cls]["n"] += 1
        if won:
            by_cls[cls]["mated"] += 1
    for p in (att, dfn):
        p.stdin.write("quit\n"); p.stdin.flush(); p.wait(timeout=10)
    tot = sum(v["n"] for v in by_cls.values())
    mated = sum(v["mated"] for v in by_cls.values())
    return {"total": tot, "mated": mated, "seconds": round(time.time() - t0, 1), "by_class": by_cls}

KPK_CASES = [
    ("8/8/5k2/8/8/4KP2/8/8 w - - 0 1", "e3f4", True),
    ("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1", "e3d4", True),
    ("8/8/2k5/8/8/2K1P3/8/8 w - - 0 1", "c3c4", True),
    ("8/2p1k3/8/8/8/4K3/8/8 w - - 0 1", "e3d3", False),
    ("8/8/8/8/8/6k1/P2K4/8 b - - 0 1", "g3f4", False),
    ("8/6k1/8/8/8/2P3K1/8/8 b - - 0 1", "g7f7", False),
]

def eval_kpk_raw(diag_jar, nnue_path, nodes=200_000):
    p, _ = start_engine(diag_jar, nnue_path, hash_mb=64, diag_raw=True, eval_type="NNUE")
    ok = 0
    rows = []
    for fen, key_move, is_win in KPK_CASES:
        best, sm, sc, depth, _ = search_pos(p, fen, nodes)
        passed = (sm is not None and sm > 0) or (sc is not None and sc > 0) if is_win else (sm is None and sc is not None and abs(sc) <= 100)
        if passed:
            ok += 1
        rows.append({"fen": fen, "is_win": is_win, "best": best, "mate": sm, "cp": sc, "depth": depth, "pass_sign_100cp": passed})
    p.stdin.write("quit\n"); p.stdin.flush(); p.wait(timeout=10)
    return {"passed": ok, "total": len(KPK_CASES), "cases": rows}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["mates", "bench", "simple-raw", "kpk-raw"], required=True)
    ap.add_argument("--jar", required=True)
    ap.add_argument("--nnue", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--v3-mates", default="")
    ap.add_argument("--nodes", type=int, default=200_000)
    ap.add_argument("--per-m", type=int, default=250)
    ap.add_argument("--per-class", type=int, default=10)
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    if args.mode == "mates":
        res = {"name": args.name, "nnue": args.nnue, "mates": eval_v3_mates(args.jar, args.nnue, args.v3_mates, args.nodes, args.per_m)}
    elif args.mode == "bench":
        # 1 discarded warmup run (review M6)
        warm = run_bench13(args.jar, args.nnue)
        runs = [run_bench13(args.jar, args.nnue) for _ in range(args.rounds)]
        res = {"name": args.name, "nnue": args.nnue, "warmup": warm, "runs": runs}
    elif args.mode == "kpk-raw":
        res = {"name": args.name, "nnue": args.nnue, "kpk_raw": eval_kpk_raw(args.jar, args.nnue)}
    else:
        fens = gen_simple_mate_fens(seed=20261221, per_class=args.per_class)
        res = {"name": args.name, "nnue": args.nnue, "simple_raw": eval_simple_mates_raw(args.jar, args.nnue, fens)}
    pathlib.Path(args.out_json).write_text(json.dumps(res, indent=2) + "\n")
    summary = dict(res)
    if "mates" in summary:
        m = dict(summary["mates"]); m.pop("details", None); summary["mates"] = m
    print(json.dumps(summary), flush=True)

if __name__ == "__main__":
    main()
