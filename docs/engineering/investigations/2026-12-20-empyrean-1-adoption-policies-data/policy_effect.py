"""The effect of the tactical policy's part 2 (adoption policies of 2026-12-20) on candidate C's search, which V8 shares.

The searches reuse the registered harness unchanged: ablation.py's re-search shard over step1.py's Engine (go nodes N
movetime 120000, one fresh table per position, Hash 64, one thread, StrictNnue for the network). Only which positions
are searched is new.

    python -I policy_effect.py research-all ARM JAR NETWORK|- ROWS_1M.jsonl EXISTING.jsonl|- OUT.jsonl SHARDS
        re-searches at 10,000,000 nodes every mate in 3 or less that ROWS_1M misses, except those already in EXISTING
    python -I policy_effect.py effect NAME CL_1M C_1M CL_RES C_RES CLASSES.tsv|- STOCKFISH OUT.json
        2a, 2b and 2c on the category 2 positions (legal, reachable, not declared stress); CL_RES and C_RES may list
        several files separated by commas
"""
import collections
import importlib.util
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import chess

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ablation_path():
    """The registered harness, ablation.py of 2026-12-19-empyrean-1-razoring-ablation-data, named by ABLATION_PY."""
    value = os.environ.get("ABLATION_PY")
    if not value:
        raise SystemExit("set ABLATION_PY to the registered ablation.py")
    return value


def records(paths):
    out = {}
    for path in [p for p in paths.split(",") if p and p != "-"]:
        for line in open(path, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = r
    return out


def found(r):
    return r is not None and r.get("kind") == "mate" and (r.get("value") or 0) > 0


def squares(board):
    rank = 8
    for row in board.split("/"):
        file = 0
        for ch in row:
            if ch.isdigit():
                file += int(ch)
            else:
                yield ch, file, rank
                file += 1
        rank -= 1


def unreachable(fen):
    """classify.py's necessary conditions, copied unchanged: a pawn on the first or last rank, or pawns plus the
    promotions the material needs above 8 for a side."""
    sides = {"w": collections.Counter(), "b": collections.Counter()}
    back = False
    for ch, file, rank in squares(fen.split()[0]):
        side = "w" if ch.isupper() else "b"
        piece = ch.lower()
        if piece == "b":
            piece = "bl" if (file + rank) % 2 == 1 else "bd"
        if piece == "p" and rank in (1, 8):
            back = True
        sides[side][piece] += 1
    need = {s: max(0, c["q"] - 1) + max(0, c["r"] - 2) + max(0, c["n"] - 2) + max(0, c["bl"] - 1) + max(0, c["bd"] - 1)
            for s, c in sides.items()}
    return back or any(sides[s]["p"] + need[s] > 8 for s in sides)


def research_all(arm, jar, network, rows_1m, existing, out, shards):
    ab = load("ablation", ablation_path())
    done = records(existing)
    todo = [r for r in records(rows_1m).values() if r.get("mate") and r["mate"] <= 3 and not found(r) and r["id"] not in done]
    print(f"{arm}: {len(todo)} short misses to search again ({len(done)} already searched)")
    if todo:
        ab._parallel(ab._research_shard, arm, jar, None if network == "-" else network, todo, out, int(shards))
    else:
        open(out, "w").close()


def stockfish_after(exe, fen, move, nodes=10_000_000):
    board = chess.Board(fen)
    board.push(chess.Move.from_uci(move))
    if board.is_checkmate():
        return {"after": board.fen(), "result": "checkmate on the board"}
    if board.is_game_over():
        return {"after": board.fen(), "result": "game over without mate"}
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                         bufsize=1)
    assert p.stdin is not None and p.stdout is not None
    for line in ("uci", "setoption name Threads value 1", "setoption name Hash value 64", "isready", "ucinewgame",
                 f"position fen {board.fen()}", f"go nodes {nodes}"):
        p.stdin.write(line + "\n")
    p.stdin.flush()
    score, depth = None, None
    for line in p.stdout:
        parts = line.split()
        if line.startswith("info") and "score" in parts:
            i = parts.index("score")
            score = (parts[i + 1], int(parts[i + 2]))
            depth = int(parts[parts.index("depth") + 1]) if "depth" in parts else depth
        if line.startswith("bestmove"):
            break
    p.stdin.write("quit\n")
    p.stdin.flush()
    p.wait(20)
    return {"after": board.fen(), "score": score, "depth": depth}


def effect(name, cl_1m, c_1m, cl_res, c_res, classes, exe, out):
    cl, c = records(cl_1m), records(c_1m)
    clr, cr = records(cl_res), records(c_res)
    kinds = {}
    if classes != "-":
        for line in list(open(classes, encoding="utf-8"))[1:]:
            f = line.rstrip("\n").split("\t")
            kinds[f[0]] = f[2]
    ids = sorted(set(cl) & set(c))
    cat2, cat3 = [], []
    for i in ids:
        fen = cl[i]["fen"]
        legal = chess.Board(fen).is_valid()
        bad = (kinds.get(i) == "unreachable") if kinds else unreachable(fen)
        (cat3 if (bad or not legal) else cat2).append(i)
    mates = [i for i in cat2 if cl[i].get("mate")]
    a = [i for i in mates if found(cl[i]) and not found(c[i])]
    b = [i for i in mates if found(c[i]) and not found(cl[i])]
    p = sum(math.comb(len(a) + len(b), k) for k in range(len(a), len(a) + len(b) + 1)) / 2 ** (len(a) + len(b)) if a or b else 1.0
    gap = 100 * (len(a) - len(b)) / len(mates) if mates else 0.0
    short = [i for i in mates if cl[i]["mate"] <= 3]
    after = lambda one, res, i: found(one[i]) or found(res.get(i))  # noqa: E731
    missing_research = {"classical": [i for i in short if not found(cl[i]) and i not in clr],
                        "candidate": [i for i in short if not found(c[i]) and i not in cr]}
    ref_only = [i for i in short if after(cl, clr, i) and not after(c, cr, i)]
    cand_only = [i for i in short if after(c, cr, i) and not after(cl, clr, i)]
    severity = {}
    for i in ref_only:
        rec = cr.get(i) or c[i]
        sf = stockfish_after(exe, c[i]["fen"], rec["bestmove"])
        s = sf.get("score")
        sf["severe"] = not (sf.get("result") == "checkmate on the board" or (s is not None and s[0] == "mate" and s[1] < 0))
        sf.update(candidate_move=rec["bestmove"], candidate_score=[rec.get("kind"), rec.get("value")], mate=c[i]["mate"])
        severity[i] = sf
    cat1 = {side: {"pv_wrong": [i for i in ids if d[i].get("pv_check") == "wrong"],
                   "illegal": [i for i in ids if d[i].get("legal") is False],
                   "errors": [i for i in ids if "error" in d[i]],
                   "desync": [i for i in ids if (d[i].get("desync") or 0) > 0]}
            for side, d in (("classical", cl), ("candidate", c))}
    cat1["research"] = {side: [i for i, r in d.items() if r.get("pv_check") == "wrong" or "error" in r or (r.get("desync") or 0) > 0]
                        for side, d in (("classical", clr), ("candidate", cr))}
    result = {
        "set": name, "positions": len(ids), "category2": len(cat2), "category3": cat3,
        "2a": {"known_mates": len(mates), "classical_found": sum(found(cl[i]) for i in mates),
               "candidate_found": sum(found(c[i]) for i in mates), "classical_only": len(a), "candidate_only": len(b),
               "net_gap_percent": round(gap, 2), "sign_test_p_candidate_worse": round(p, 4),
               "pass": gap <= 2.0 or p >= 0.05},
        "2b": {"short_mates": len(short), "classical_found_1m": sum(found(cl[i]) for i in short),
               "candidate_found_1m": sum(found(c[i]) for i in short),
               "classical_found_after": sum(after(cl, clr, i) for i in short),
               "candidate_found_after": sum(after(c, cr, i) for i in short),
               "reference_only": ref_only, "candidate_only": cand_only, "missing_research": missing_research,
               "pass": len(ref_only) <= len(cand_only)},
        "2c": {"checked": severity, "severe": [i for i, s in severity.items() if s["severe"]],
               "pass": not any(s["severe"] for s in severity.values())},
        "category1": cat1,
        "category3_results": {i: {"mate": cl[i].get("mate"), "classical": found(cl[i]) or found(clr.get(i)),
                                  "candidate": found(c[i]) or found(cr.get(i))} for i in cat3 if cl[i].get("mate")},
    }
    Path(out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "research-all":
        research_all(*args)
    elif cmd == "effect":
        effect(*args)
    else:
        raise SystemExit(__doc__)
