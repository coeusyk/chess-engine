"""A0 label and adjudication audit of the TEMPO effect (Phase 23, 2026-12-06). Offline, standard library only, one core.

Question: is the TEMPO effect found by the scalar reversion triage produced by the resign adjudication rule, or does it persist
in early, balanced positions far from any adjudication point. The strata, the statistic and the decision rule are fixed in
docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment.md (section A0), written before this ran.

prep:    python a0_label_audit.py prep <corpus_dir> <fens_out>
analyze: python a0_label_audit.py analyze <corpus_dir> <evals_tsv> <report_json> [--pgn <source_relpath>=<pgn_file> ...]

The evals file has one row per FEN of `prep`, in the same order: the static evaluation (white point of view, cp) with TEMPO at
its production value and at 30. The corpus rows and the game clustered bootstrap follow triage.py, which this reuses in method.
"""
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

SPLITS = ("validation", "test")
BOOT = 2000
SEED = 22
EARLY_PLY = 59          # plies played before the position, move 30 or earlier
BALANCED_CP = 100       # |static eval| below this is balanced
FAR_FROM_END = 60       # plies to the end of the game
NEAR_ADJUDICATION_CP = 300
LATE_PLIES = 20
PERSIST_FRACTION = 0.25


def load_rows(corpus: Path):
    rows = []
    for split in SPLITS:
        with open(corpus / f"{split}.provenance.jsonl", encoding="ascii") as fh:
            for line in fh:
                r = json.loads(line)
                nat, adj, tot = r["natural_count"], r["adjudicated_count"], r["total"]
                kind = "natural" if nat == tot else "adjudicated" if adj == tot else "mixed"
                fen6 = r["representative_fen6"]
                parts = fen6.split()
                black = parts[1] == "b"
                ply = 2 * (int(parts[5]) - 1) + (1 if black else 0)
                uid = r["game_uids"][0]
                source, _, number = uid.rpartition("#game-")
                rows.append({"fen": fen6, "outcome": r["empirical_mean_outcome"], "kind": kind, "cluster": uid,
                             "source": source, "game": int(number), "ply": ply})
    return rows


def read_ply_counts(pgn: Path):
    """PlyCount of each game, by 1 based game number in file order (None where a game has no tag)."""
    counts, current, seen = [], None, False
    with open(pgn, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("[Event "):
                if seen:
                    counts.append(current)
                current, seen = None, True
            elif line.startswith("[PlyCount "):
                m = re.search(r'"(\d+)"', line)
                current = int(m.group(1)) if m else None
    if seen:
        counts.append(current)
    return counts


def sigmoid(e, k):
    return 1.0 / (1.0 + math.pow(10.0, -k * e / 400.0))


def mse(es, ys, k):
    return sum((y - sigmoid(e, k)) ** 2 for e, y in zip(es, ys)) / len(es)


def refit_k(es, ys):
    lo, hi = 0.05, 4.0
    g = (5 ** 0.5 - 1) / 2
    a, b = hi - g * (hi - lo), lo + g * (hi - lo)
    fa, fb = mse(es, ys, a), mse(es, ys, b)
    for _ in range(40):
        if fa < fb:
            hi, b, fb = b, a, fa
            a = hi - g * (hi - lo)
            fa = mse(es, ys, a)
        else:
            lo, a, fa = a, b, fb
            b = lo + g * (hi - lo)
            fb = mse(es, ys, b)
    k = (lo + hi) / 2
    return k, mse(es, ys, k)


def delta_cell(rows, e17, e30, rng):
    """MSE(TEMPO 30) minus MSE(TEMPO 17) with K refit per variant, and a game clustered bootstrap interval."""
    ys = [r["outcome"] for r in rows]
    k17, m17 = refit_k(e17, ys)
    k30, m30 = refit_k(e30, ys)
    index, counts, s17, s30 = {}, [], [], []
    for r, a, b, y in zip(rows, e17, e30, ys):
        i = index.setdefault(r["cluster"], len(index))
        if i == len(counts):
            counts.append(0)
            s17.append(0.0)
            s30.append(0.0)
        counts[i] += 1
        s17[i] += (y - sigmoid(a, k17)) ** 2
        s30[i] += (y - sigmoid(b, k30)) ** 2
    n = len(counts)
    diffs = []
    population = range(n)
    for _ in range(BOOT):
        idx = rng.choices(population, k=n)
        den = sum(map(counts.__getitem__, idx))
        diffs.append((sum(map(s30.__getitem__, idx)) - sum(map(s17.__getitem__, idx))) / den)
    diffs.sort()
    return {"positions": len(rows), "clusters": n, "K17": round(k17, 4), "K30": round(k30, 4),
            "mse17": round(m17, 8), "mse30": round(m30, 8), "delta": round(m30 - m17, 8),
            "lo": round(diffs[int(0.025 * BOOT)], 8), "hi": round(diffs[int(0.975 * BOOT) - 1], 8)}


def classify(cell, d_all):
    """persists, absent or inconclusive, as fixed in the preregistration."""
    sign = 1 if d_all > 0 else -1
    lo, hi = cell["lo"], cell["hi"]
    excludes_zero_same_side = (lo > 0) if sign > 0 else (hi < 0)
    if excludes_zero_same_side:
        return "persists"
    includes_zero = lo <= 0 <= hi
    bound = hi if sign > 0 else -lo      # the end of the interval on the D_all side, in the D_all direction
    if includes_zero and bound <= PERSIST_FRACTION * abs(d_all):
        return "absent"
    return "inconclusive"


def analyze(corpus: Path, tsv: Path, report: Path, pgns):
    rows = load_rows(corpus)
    with open(tsv, encoding="ascii") as fh:
        fh.readline()
        evals = [tuple(int(x) for x in line.split("\t")) for line in fh]
    assert len(rows) == len(evals), (len(rows), len(evals))
    lengths, checked, consistent = {}, 0, 0
    for source, path in pgns:
        lengths[source] = read_ply_counts(path)
    for r, (e17, _) in zip(rows, evals):
        r["e17"] = e17
        counts = lengths.get(r["source"])
        r["to_end"] = None
        if counts is not None and 1 <= r["game"] <= len(counts) and counts[r["game"] - 1] is not None:
            checked += 1
            if r["ply"] <= counts[r["game"] - 1]:
                consistent += 1
                r["to_end"] = counts[r["game"] - 1] - r["ply"]
    strata = {
        "all": lambda r: True,
        "E1_early_balanced": lambda r: r["ply"] <= EARLY_PLY and abs(r["e17"]) < BALANCED_CP,
        "E2_far_from_end_balanced": lambda r: r["to_end"] is not None and r["to_end"] >= FAR_FROM_END and abs(r["e17"]) < BALANCED_CP,
        "L1_near_adjudication_score": lambda r: abs(r["e17"]) >= NEAR_ADJUDICATION_CP,
        "L2_late": lambda r: r["to_end"] is not None and r["to_end"] <= LATE_PLIES,
    }
    labels = {"both": lambda r: True, "natural": lambda r: r["kind"] == "natural", "adjudicated": lambda r: r["kind"] == "adjudicated"}
    rng = random.Random(SEED)
    out = {"positions": len(rows), "corpus_manifest_sha256": hashlib.sha256((corpus / "manifest.json").read_bytes()).hexdigest(),
           "evals_sha256": hashlib.sha256(tsv.read_bytes()).hexdigest(),
           "game_length_known_positions": checked, "game_length_consistent_positions": consistent,
           "parameters": {"boot": BOOT, "seed": SEED, "early_ply": EARLY_PLY, "balanced_cp": BALANCED_CP,
                          "far_from_end_plies": FAR_FROM_END, "near_adjudication_cp": NEAR_ADJUDICATION_CP,
                          "late_plies": LATE_PLIES, "persist_fraction": PERSIST_FRACTION},
           "cells": {}}
    for sname, sfn in strata.items():
        for lname, lfn in labels.items():
            sel = [i for i, r in enumerate(rows) if sfn(r) and lfn(r)]
            if len(sel) < 50:
                out["cells"][f"{sname}|{lname}"] = {"positions": len(sel), "note": "too few positions"}
                continue
            sub = [rows[i] for i in sel]
            cell = delta_cell(sub, [evals[i][0] for i in sel], [evals[i][1] for i in sel], rng)
            out["cells"][f"{sname}|{lname}"] = cell
            print(f"{sname:28s} {lname:11s} n={cell['positions']:6d} clusters={cell['clusters']:5d} "
                  f"delta={cell['delta']:+.8f} [{cell['lo']:+.8f}, {cell['hi']:+.8f}]", flush=True)
    d_all = out["cells"]["all|both"]["delta"]
    out["d_all"] = d_all
    for name in ("E1_early_balanced|adjudicated", "E2_far_from_end_balanced|adjudicated"):
        cell = out["cells"].get(name)
        if cell and "delta" in cell:
            cell["verdict"] = classify(cell, d_all)
            print(name, "->", cell["verdict"], flush=True)
    out["exploratory_post_hoc"] = explore(rows, evals, lengths, rng)
    report.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="ascii")


def explore(rows, evals, lengths, rng):
    """Cuts chosen after the preregistered cells were seen, to understand why E1 and E2 disagree. Not part of the decision."""
    early = lambda r: r["ply"] <= EARLY_PLY and abs(r["e17"]) < BALANCED_CP
    adj = lambda r: r["kind"] == "adjudicated"
    cuts = {
        "E1_adjudicated_known_length_sources": lambda r: early(r) and adj(r) and r["source"] in lengths,
        "E1_adjudicated_unknown_length_sources": lambda r: early(r) and adj(r) and r["source"] not in lengths,
        "E1_adjudicated_at_least_60_plies_to_end": lambda r: early(r) and adj(r) and r["to_end"] is not None and r["to_end"] >= FAR_FROM_END,
        "E1_adjudicated_under_60_plies_to_end": lambda r: early(r) and adj(r) and r["to_end"] is not None and r["to_end"] < FAR_FROM_END,
    }
    for source in sorted({r["source"] for r in rows}):
        cuts[f"E1_adjudicated_source_{source.split('/')[0]}"] = (lambda s: lambda r: early(r) and adj(r) and r["source"] == s)(source)
    result = {}
    for name, fn in cuts.items():
        sel = [i for i, r in enumerate(rows) if fn(r)]
        if len(sel) >= 50:
            result[name] = delta_cell([rows[i] for i in sel], [evals[i][0] for i in sel], [evals[i][1] for i in sel], rng)
            print("explore", name, result[name]["positions"], result[name]["delta"], result[name]["lo"], result[name]["hi"], flush=True)
        else:
            result[name] = {"positions": len(sel), "note": "too few positions"}
    # How often the side to move went on to score, per label class, in the primary strata (stm point of view).
    stm = {}
    for sname, sfn in (("E1_early_balanced", early),
                       ("E2_far_from_end_balanced", lambda r: r["to_end"] is not None and r["to_end"] >= FAR_FROM_END and abs(r["e17"]) < BALANCED_CP)):
        for lname in ("natural", "adjudicated"):
            vals = [(1.0 - r["outcome"]) if r["ply"] % 2 == 1 else r["outcome"] for r in rows if sfn(r) and r["kind"] == lname]
            stm[f"{sname}|{lname}"] = {"positions": len(vals), "mean_side_to_move_outcome": round(sum(vals) / len(vals), 4) if vals else None}
    result["side_to_move_mean_outcome"] = stm
    return result


def main():
    cmd, corpus = sys.argv[1], Path(sys.argv[2])
    if cmd == "prep":
        rows = load_rows(corpus)
        Path(sys.argv[3]).write_text("\n".join(r["fen"] for r in rows) + "\n", encoding="ascii")
        print(len(rows), "positions")
    else:
        pgns = []
        args = sys.argv[5:]
        for i, a in enumerate(args):
            if a == "--pgn":
                source, _, path = args[i + 1].partition("=")
                pgns.append((source, Path(path)))
        analyze(corpus, Path(sys.argv[3]), Path(sys.argv[4]), pgns)


if __name__ == "__main__":
    main()
