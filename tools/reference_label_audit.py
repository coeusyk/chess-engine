#!/usr/bin/env python3
"""Reference-score audit of the TEMPO effect, tooling for #413 (Signal initiative #404). Standard library only.

The A0 audit (docs/engineering/investigations/2026-12-02-scalar-reversion-triage-data/a0_label_audit.py) found the TEMPO
effect (17 against 30) only in adjudicated game labels. This tool repeats the contrast on labels that do not depend on how
the game ended: a fixed depth reference score of the same positions. The plan, strata, statistic and decision rule are fixed
in docs/engineering/investigations/2026-12-07-adjudicated-label-audit-preregistration.md before any reference label exists.

  frame   corpus_dir evals.tsv frame.tsv [--pgn SOURCE=match.pgn ...]   sampling frame, one row per A0 position, with its cell
  select  frame.tsv sample.tsv (--probe N | --per-cell N)              seeded prefix of every cell's permutation, FENs for labelling
  label   sample.tsv labels.tsv --engine PATH --depth D [--hash MB] [--max-seconds S]   one thread, resumable, records the rate
  size    sample.tsv labels.tsv --seconds-per-position T --window-hours H   sample size from the pilot labels and the window
  analyze sample.tsv labels.tsv report.json                              weighted contrast, game clustered bootstrap, verdict

`evals.tsv` is the output of TempoEvalDump.java (static evaluation, white point of view, TEMPO production value and 30, one row
per A0 position in A0's order). Positions are never chosen by anything but a hash of the seed, the FEN and the game id, so the
sample is a deterministic prefix: a larger sample contains every smaller one, and the timing probe is part of the final sample.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parents[1]
A0_PATH = REPO / "docs/engineering/investigations/2026-12-02-scalar-reversion-triage-data/a0_label_audit.py"
A0_REPORT = A0_PATH.with_name("a0-report.json")
SEED = 22
MATE_CP = 3200                       # a mate score is read as this many centipawns for the target
TARGET_SCALE = 400.0                 # target = 1 / (1 + 10 ** (-cp / 400)), the scale of the Texel sigmoid at K = 1
ABSENT_FRACTION = 0.25               # the A0 rule: a quarter of the overall effect
BALANCED_CP, MODERATE_CP = 100, 300
EARLY_PLY = 59
MIN_CELL = 50
FRAME_COLUMNS = ("fen", "cluster", "kind", "ply", "to_end", "e17", "e30", "cell", "key", "pool")
LABEL_COLUMNS = ("fen", "depth", "cp", "mate", "nodes", "ms")


class AuditError(Exception):
    """An input is missing or inconsistent. Nothing is computed from it."""


def load_a0():
    spec = importlib.util.spec_from_file_location("a0_label_audit", A0_PATH)
    if spec is None or spec.loader is None:
        raise AuditError("the A0 audit script is missing from the investigation folder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------------------------------------------
# frame and sample
# ---------------------------------------------------------------------------------------------------------------

def to_end_bucket(to_end: Optional[int]) -> str:
    return "unknown" if to_end is None else "le20" if to_end <= 20 else "21to59" if to_end <= 59 else "ge60"


def balance_band(e17: int) -> str:
    return "balanced" if abs(e17) < BALANCED_CP else "moderate" if abs(e17) < MODERATE_CP else "large"


def cell_of(row: Dict[str, Any]) -> str:
    early = "early" if row["ply"] <= EARLY_PLY else "later"
    return "|".join((row["kind"], to_end_bucket(row["to_end"]), balance_band(row["e17"]), early))


def sample_key(fen: str, cluster: str, seed: int = SEED) -> str:
    return hashlib.sha256(f"{seed}:{fen}|{cluster}".encode("ascii")).hexdigest()


def read_evals(path: Path) -> List[Tuple[int, int]]:
    try:
        with open(path, encoding="ascii") as fh:
            fh.readline()
            return [tuple(int(x) for x in line.split("\t")) for line in fh if line.strip()]  # type: ignore[misc]
    except FileNotFoundError:
        raise AuditError(f"{path.name}: file not found")
    except ValueError as exc:
        raise AuditError(f"{path.name}: not two integers per row ({exc})")


def build_frame(a0, corpus: Path, evals_path: Path, pgns: Sequence[Tuple[str, Path]]) -> List[Dict[str, Any]]:
    """One row per A0 position (validation and test splits, A0's order) with the cell it belongs to. The game length logic
    is A0's: a position counts only when it does not come later than the game's PlyCount."""
    rows = a0.load_rows(corpus)
    evals = read_evals(evals_path)
    if len(rows) != len(evals):
        raise AuditError(f"{len(rows)} corpus positions but {len(evals)} evaluation rows")
    lengths = {source: a0.read_ply_counts(path) for source, path in pgns}
    for r, (e17, e30) in zip(rows, evals):
        r["e17"], r["e30"], r["to_end"] = e17, e30, None
        counts = lengths.get(r["source"])
        if counts is not None and 1 <= r["game"] <= len(counts) and counts[r["game"] - 1] is not None \
                and r["ply"] <= counts[r["game"] - 1]:
            r["to_end"] = counts[r["game"] - 1] - r["ply"]
        r["cell"] = cell_of(r)
        r["key"] = sample_key(r["fen"], r["cluster"])
    pool = collections.Counter(r["cell"] for r in rows)
    for r in rows:
        r["pool"] = pool[r["cell"]]
    return rows


def write_tsv(path: Path, columns: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="ascii", newline="\n") as fh:
        fh.write("\t".join(columns) + "\n")
        for r in rows:
            fh.write("\t".join("" if r.get(c) is None else str(r[c]) for c in columns) + "\n")


def read_tsv(path: Path, columns: Sequence[str]) -> List[Dict[str, str]]:
    try:
        with open(path, encoding="ascii") as fh:
            header = fh.readline().rstrip("\n").split("\t")
            if tuple(header[:len(columns)]) != tuple(columns):
                raise AuditError(f"{path.name}: header is not {columns}")
            out = []
            for n, line in enumerate(fh, 2):
                parts = line.rstrip("\n").split("\t")
                if len(parts) < len(columns):
                    raise AuditError(f"{path.name}:{n}: expected {len(columns)} columns, found {len(parts)}")
                out.append(dict(zip(header, parts)))
            return out
    except FileNotFoundError:
        raise AuditError(f"{path.name}: file not found")


def typed_frame(rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
    return [{**r, "ply": int(r["ply"]), "to_end": int(r["to_end"]) if r["to_end"] != "" else None, "e17": int(r["e17"]),
             "e30": int(r["e30"]), "pool": int(r["pool"])} for r in rows]


def select(frame: Sequence[Dict[str, Any]], per_cell: Optional[int] = None, probe: Optional[int] = None) -> List[Dict[str, Any]]:
    """The first `per_cell` positions of every cell in key order. With `probe`, per_cell is the smallest value that gives at
    least that many positions. Cells with fewer positions are taken whole. Rows come back interleaved by rank in the cells."""
    if (per_cell is None) == (probe is None):
        raise AuditError("give exactly one of per_cell and probe")
    cells: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for r in frame:
        cells[r["cell"]].append(r)
    for rows in cells.values():
        rows.sort(key=lambda r: r["key"])
    if probe is not None:
        per_cell = 1
        while sum(min(len(v), per_cell) for v in cells.values()) < probe and per_cell < max(len(v) for v in cells.values()):
            per_cell += 1
    # Interleaved by rank inside the cells (every cell's first position, then every cell's second, ...), so that a labelling run
    # stopped at its time limit has labelled a smaller per-cell prefix of the same sample and not a few whole cells.
    return [r for rank in range(per_cell) for name in sorted(cells) for r in cells[name][rank:rank + 1]]


# ---------------------------------------------------------------------------------------------------------------
# labelling
# ---------------------------------------------------------------------------------------------------------------

def label_positions(sample_path: Path, labels_path: Path, engine: Path, depth: int, hash_mb: int, max_seconds: Optional[float],
                    timeout: float = 600.0) -> Dict[str, Any]:
    """Reference scores from one single threaded UCI engine at a fixed depth, hash cleared before every position (ucinewgame),
    no tablebases (the option is never sent). Resumable: positions already in labels_path are skipped. Stops at max_seconds."""
    import uci_driver as ud
    fens = [r["fen"] for r in read_tsv(sample_path, ("fen",))]
    done = set()
    if labels_path.exists():
        done = {r["fen"] for r in read_tsv(labels_path, LABEL_COLUMNS)}
    todo = [f for f in fens if f not in done]
    cfg = ud.StockfishLabelConfig(engine_path=engine, depth=depth, timeout_seconds=timeout)
    started = time.monotonic()
    count = 0
    stopped_early = False
    new_file = not labels_path.exists()
    with ud.UciEngine(engine, options=(("Hash", str(hash_mb)),)) as eng:
        eng.start()
        with open(labels_path, "a", encoding="ascii", newline="\n") as out:
            if new_file:
                out.write("\t".join(LABEL_COLUMNS) + "\n")
            for fen in todo:
                if max_seconds is not None and time.monotonic() - started >= max_seconds:
                    stopped_early = True
                    break
                t0 = time.monotonic()
                res = eng.evaluate(fen, cfg, new_game=True)
                ms = int(round((time.monotonic() - t0) * 1000))
                out.write("\t".join(("" if v is None else str(v)) for v in (fen, res.search_depth, res.eval_cp, res.eval_mate,
                                                                            res.search_nodes, ms)) + "\n")
                out.flush()
                count += 1
        name, digest = eng.uci_id_name, eng.engine_binary_sha256
    seconds = time.monotonic() - started
    return {"engine_name": name, "engine_sha256": digest, "depth": depth, "hash_mb": hash_mb, "threads": 1,
            "tablebases": "none (SyzygyPath never sent)", "hash_cleared_between_positions": True,
            "positions_requested": len(fens), "positions_already_labelled": len(done), "positions_labelled_now": count,
            "stopped_at_max_seconds": stopped_early, "seconds": round(seconds, 3),
            "seconds_per_position": round(seconds / count, 4) if count else None}


def white_target(fen: str, cp: str, mate: str) -> float:
    """Target in [0, 1] from the labelled side's score. The engine reports from the side to move's point of view."""
    if cp == "" and mate == "":
        raise AuditError(f"no score for {fen}")
    value = (MATE_CP if int(mate) > 0 else -MATE_CP) if mate != "" else int(cp)
    if fen.split()[1] == "b":
        value = -value
    return 1.0 / (1.0 + math.pow(10.0, -value / TARGET_SCALE))


def read_labels(path: Path) -> Dict[str, Dict[str, str]]:
    return {r["fen"]: r for r in read_tsv(path, LABEL_COLUMNS)}


# ---------------------------------------------------------------------------------------------------------------
# statistic
# ---------------------------------------------------------------------------------------------------------------

def _mse_w(a0, es, ys, ws, k):
    return sum(w * (y - a0.sigmoid(e, k)) ** 2 for e, y, w in zip(es, ys, ws)) / sum(ws)


def refit_k_weighted(a0, es, ys, ws):
    """A0's golden section search on K in [0.05, 4], 40 steps, with a weight per position."""
    lo, hi = 0.05, 4.0
    g = (5 ** 0.5 - 1) / 2
    a, b = hi - g * (hi - lo), lo + g * (hi - lo)
    fa, fb = _mse_w(a0, es, ys, ws, a), _mse_w(a0, es, ys, ws, b)
    for _ in range(40):
        if fa < fb:
            hi, b, fb = b, a, fa
            a = hi - g * (hi - lo)
            fa = _mse_w(a0, es, ys, ws, a)
        else:
            lo, a, fa = a, b, fb
            b = lo + g * (hi - lo)
            fb = _mse_w(a0, es, ys, ws, b)
    k = (lo + hi) / 2
    return k, _mse_w(a0, es, ys, ws, k)


def delta_cell_weighted(a0, rows, ys, ws, rng) -> Dict[str, Any]:
    """MSE(TEMPO 30) minus MSE(TEMPO 17) against the targets `ys`, K refit per variant, weights `ws` per position, and a game
    clustered bootstrap interval. With every weight 1 it is A0's delta_cell."""
    e17, e30 = [r["e17"] for r in rows], [r["e30"] for r in rows]
    k17, m17 = refit_k_weighted(a0, e17, ys, ws)
    k30, m30 = refit_k_weighted(a0, e30, ys, ws)
    index: Dict[str, int] = {}
    wsum: List[float] = []
    s17: List[float] = []
    s30: List[float] = []
    for r, a, b, y, w in zip(rows, e17, e30, ys, ws):
        i = index.setdefault(r["cluster"], len(index))
        if i == len(wsum):
            wsum.append(0.0)
            s17.append(0.0)
            s30.append(0.0)
        wsum[i] += w
        s17[i] += w * (y - a0.sigmoid(a, k17)) ** 2
        s30[i] += w * (y - a0.sigmoid(b, k30)) ** 2
    n = len(wsum)
    diffs = []
    population = range(n)
    for _ in range(a0.BOOT):
        idx = rng.choices(population, k=n)
        den = sum(map(wsum.__getitem__, idx))
        diffs.append((sum(map(s30.__getitem__, idx)) - sum(map(s17.__getitem__, idx))) / den)
    diffs.sort()
    return {"positions": len(rows), "clusters": n, "K17": round(k17, 4), "K30": round(k30, 4), "mse17": round(m17, 8),
            "mse30": round(m30, 8), "delta": round(m30 - m17, 8),
            "lo": round(diffs[int(0.025 * a0.BOOT)], 8), "hi": round(diffs[int(0.975 * a0.BOOT) - 1], 8)}


def strata(a0) -> Dict[str, Any]:
    return {
        "all": lambda r: True,
        "E1_early_balanced": lambda r: r["ply"] <= a0.EARLY_PLY and abs(r["e17"]) < a0.BALANCED_CP,
        "E2_far_from_end_balanced": lambda r: r["to_end"] is not None and r["to_end"] >= a0.FAR_FROM_END and abs(r["e17"]) < a0.BALANCED_CP,
        "L1_near_adjudication_score": lambda r: abs(r["e17"]) >= a0.NEAR_ADJUDICATION_CP,
        "L2_late": lambda r: r["to_end"] is not None and r["to_end"] <= a0.LATE_PLIES,
    }


LABEL_CLASSES = {"both": lambda r: True, "natural": lambda r: r["kind"] == "natural", "adjudicated": lambda r: r["kind"] == "adjudicated"}
PRIMARY = ("E1_early_balanced|adjudicated", "E2_far_from_end_balanced|adjudicated")


def decide(a0, cells: Dict[str, Dict[str, Any]], a0_d_all: float) -> Dict[str, Any]:
    """The preregistered rule. The overall effect on the reference labels comes first. If its interval excludes zero, the A0
    rule (`classify`) is applied to the primary cells with that effect as D_all, provided it has the sign of A0's effect. An
    effect of the opposite sign is 'reversed' and classifies no cell. If the interval includes zero there is no effect to
    localise: the overall outcome is 'absent' when the interval excludes an effect of a quarter of A0's overall effect, and
    'inconclusive' otherwise, and no cell is classified."""
    overall = cells["all|both"]
    quarter = ABSENT_FRACTION * abs(a0_d_all)
    if overall["lo"] > 0 or overall["hi"] < 0:
        if (overall["delta"] > 0) != (a0_d_all > 0):
            # The reference prefers the other TEMPO value, so A0's game-label preference is not reproduced. It is 'reversed'
            # only when the whole interval lies beyond the quarter bound. A smaller effect of that sign is 'absent' or
            # 'inconclusive' by the same bound as an interval around zero.
            nearest = min(abs(overall["lo"]), abs(overall["hi"]))
            farthest = max(abs(overall["lo"]), abs(overall["hi"]))
            if nearest > quarter:
                outcome = "reversed"
            else:
                outcome = "absent" if farthest <= quarter else "inconclusive"
            return {"overall": outcome, "overall_sign": "positive" if overall["delta"] > 0 else "negative",
                    "quarter_of_a0_overall_effect": round(quarter, 8),
                    "cells": {name: "not classified, the overall effect does not have the sign of A0's" for name in PRIMARY}}
        out = {"overall": "present", "overall_sign": "positive" if overall["delta"] > 0 else "negative", "cells": {}}
        for name in PRIMARY:
            if name in cells and "delta" in cells[name]:
                out["cells"][name] = a0.classify(cells[name], overall["delta"])
            else:
                out["cells"][name] = "not computed (too few labelled positions)"
        return out
    excluded = max(abs(overall["lo"]), abs(overall["hi"])) <= quarter
    return {"overall": "absent" if excluded else "inconclusive", "quarter_of_a0_overall_effect": round(quarter, 8),
            "cells": {name: "not classified, no overall effect on the reference labels" for name in PRIMARY}}


def analyze(a0, sample_path: Path, labels_path: Path) -> Dict[str, Any]:
    sample = typed_frame(read_tsv(sample_path, FRAME_COLUMNS))
    labels = read_labels(labels_path)
    rows = [r for r in sample if r["fen"] in labels]
    if not rows:
        raise AuditError("no labelled position in the sample")
    counts = collections.Counter(r["cell"] for r in rows)
    unlabelled = sorted({r["cell"] for r in sample} - set(counts))
    if unlabelled:
        raise AuditError(f"{len(unlabelled)} sampling cells have no labelled position, so the labelled positions would describe "
                         f"another population than the sample: {unlabelled[:5]}")
    ys = [white_target(r["fen"], labels[r["fen"]]["cp"], labels[r["fen"]]["mate"]) for r in rows]
    ws = [r["pool"] / counts[r["cell"]] for r in rows]      # inverse sampling fraction of the cell, on the labelled positions
    a0_report = json.loads(A0_REPORT.read_text(encoding="ascii"))
    rng = random.Random(SEED)
    out: Dict[str, Any] = {"seed": SEED, "bootstrap": a0.BOOT, "target": f"1 / (1 + 10 ** (-cp_white / {TARGET_SCALE:g})), mate read as {MATE_CP} cp",
                           "positions_labelled": len(rows), "positions_in_sample": len(sample),
                           "labelled_by_cell": dict(sorted(counts.items())),
                           "depths_reached": dict(sorted(collections.Counter(labels[r["fen"]]["depth"] for r in rows).items())),
                           "a0_d_all": a0_report["d_all"], "cells": {}}
    for sname, sfn in strata(a0).items():
        for lname, lfn in LABEL_CLASSES.items():
            sel = [i for i, r in enumerate(rows) if sfn(r) and lfn(r)]
            key = f"{sname}|{lname}"
            if len(sel) < MIN_CELL:
                out["cells"][key] = {"positions": len(sel), "note": "too few positions"}
                continue
            cell = delta_cell_weighted(a0, [rows[i] for i in sel], [ys[i] for i in sel], [ws[i] for i in sel], rng)
            cell["population_represented"] = round(sum(ws[i] for i in sel))
            cell["a0_game_label_delta"] = a0_report["cells"].get(key, {}).get("delta")
            out["cells"][key] = cell
    out["decision"] = decide(a0, out["cells"], a0_report["d_all"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# sample size
# ---------------------------------------------------------------------------------------------------------------

def plan_size(a0, sample_path: Path, labels_path: Path, frame_path: Path, seconds_per_position: float, window_hours: float) -> Dict[str, Any]:
    """The sample size rule of the preregistration. The pilot labels give the spread of the per-position difference in squared
    error; the primary cells need enough positions that the interval can exclude a quarter of A0's overall effect when the
    true effect is zero, that is 1.96 * sd / sqrt(n) at most that quarter. The window caps what can be labelled."""
    sample = typed_frame(read_tsv(sample_path, FRAME_COLUMNS))
    labels = read_labels(labels_path)
    pilot = [r for r in sample if r["fen"] in labels]
    if len(pilot) < 2:
        raise AuditError("the pilot has fewer than two labelled positions")
    ys = [white_target(r["fen"], labels[r["fen"]]["cp"], labels[r["fen"]]["mate"]) for r in pilot]
    k17, _ = refit_k_weighted(a0, [r["e17"] for r in pilot], ys, [1.0] * len(pilot))
    k30, _ = refit_k_weighted(a0, [r["e30"] for r in pilot], ys, [1.0] * len(pilot))
    d = [(y - a0.sigmoid(r["e30"], k30)) ** 2 - (y - a0.sigmoid(r["e17"], k17)) ** 2 for r, y in zip(pilot, ys)]
    mean = sum(d) / len(d)
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (len(d) - 1))
    quarter = ABSENT_FRACTION * abs(json.loads(A0_REPORT.read_text(encoding="ascii"))["d_all"])
    needed = math.ceil((1.96 * sd / quarter) ** 2)
    frame = typed_frame(read_tsv(frame_path, FRAME_COLUMNS))
    pools = collections.Counter(r["cell"] for r in frame)
    # The sampling cells that make up each primary stratum: E1 is adjudicated, balanced and early; E2 is adjudicated, balanced and
    # at least 60 plies from the end. Each must reach the number on its own, and E2 (737 + 9,734 positions) is the one that binds.
    primary = {"E1": {c for c in pools if c.split("|")[0] == "adjudicated" and c.split("|")[2:] == ["balanced", "early"]},
               "E2": {c for c in pools if c.split("|")[:3] == ["adjudicated", "ge60", "balanced"]}}
    per_cell = 1
    while (any(sum(min(pools[c], per_cell) for c in cs) < needed for cs in primary.values())
           and per_cell < max(pools.values())):
        per_cell += 1
    reached = {name: sum(min(pools[c], per_cell) for c in cs) for name, cs in primary.items()}
    affordable = int(window_hours * 3600 / seconds_per_position)
    total_at = lambda k: sum(min(n, k) for n in pools.values())
    afford_cell = 1
    while total_at(afford_cell + 1) <= affordable and afford_cell < max(pools.values()):
        afford_cell += 1
    return {"pilot_positions": len(pilot), "pilot_mean_difference": mean, "pilot_sd_of_difference": sd,
            "excluded_effect": quarter, "primary_positions_needed_each": needed, "per_cell_needed": per_cell,
            "primary_positions_at_that_per_cell": reached,
            "positions_at_that_per_cell": total_at(per_cell), "positions_affordable_in_window": affordable,
            "per_cell_affordable": afford_cell, "chosen_per_cell": min(per_cell, afford_cell),
            "underpowered": per_cell > afford_cell or min(reached.values()) < needed,
            "note": "positions are taken as independent (design effect 1), the bootstrap clusters by game"}


# ---------------------------------------------------------------------------------------------------------------
# command line
# ---------------------------------------------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("frame")
    f.add_argument("corpus", type=Path); f.add_argument("evals", type=Path); f.add_argument("out", type=Path)
    f.add_argument("--pgn", action="append", default=[], metavar="SOURCE=PATH")
    s = sub.add_parser("select")
    s.add_argument("frame", type=Path); s.add_argument("out", type=Path)
    s.add_argument("--probe", type=int); s.add_argument("--per-cell", type=int)
    lab = sub.add_parser("label")
    lab.add_argument("sample", type=Path); lab.add_argument("out", type=Path)
    lab.add_argument("--engine", type=Path, required=True); lab.add_argument("--depth", type=int, required=True)
    lab.add_argument("--hash", type=int, default=64); lab.add_argument("--max-seconds", type=float)
    z = sub.add_parser("size")
    z.add_argument("sample", type=Path); z.add_argument("labels", type=Path); z.add_argument("frame", type=Path)
    z.add_argument("--seconds-per-position", type=float, required=True); z.add_argument("--window-hours", type=float, required=True)
    an = sub.add_parser("analyze")
    an.add_argument("sample", type=Path); an.add_argument("labels", type=Path); an.add_argument("report", type=Path)
    a = ap.parse_args(argv)
    try:
        a0 = load_a0()
        if a.cmd == "frame":
            pgns = []
            for item in a.pgn:
                source, sep, path = item.partition("=")
                if not sep:
                    raise AuditError(f"--pgn expects SOURCE=PATH, got {item!r}")
                pgns.append((source, Path(path)))
            rows = build_frame(a0, a.corpus, a.evals, pgns)
            rows.sort(key=lambda r: (r["cell"], r["key"]))
            write_tsv(a.out, FRAME_COLUMNS, rows)
            for cell, n in sorted(collections.Counter(r["cell"] for r in rows).items()):
                print(f"{cell:44s} {n}")
        elif a.cmd == "select":
            frame = typed_frame(read_tsv(a.frame, FRAME_COLUMNS))
            rows = select(frame, a.per_cell, a.probe)
            write_tsv(a.out, FRAME_COLUMNS, rows)
            print(f"{len(rows)} positions in {len({r['cell'] for r in rows})} cells")
        elif a.cmd == "label":
            record = label_positions(a.sample, a.out, a.engine, a.depth, a.hash, a.max_seconds)
            meta = a.out.with_suffix(".meta.json")
            runs = json.loads(meta.read_text(encoding="ascii")) if meta.exists() else []
            meta.write_text(json.dumps(runs + [record], indent=2) + "\n", encoding="ascii")
            print(json.dumps(record, indent=2))
        elif a.cmd == "size":
            print(json.dumps(plan_size(a0, a.sample, a.labels, a.frame, a.seconds_per_position, a.window_hours), indent=2))
        else:
            report = analyze(a0, a.sample, a.labels)
            a.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="ascii")
            print(json.dumps(report["decision"], indent=2))
    except AuditError as exc:
        print(f"reference label audit cannot run: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
