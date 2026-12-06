"""Validation of the phase-specific SD that section 4 of the failure-mechanism write-up divides piece values by.

The write-up divides the knight and rook removal drop (measured on rows with 24 or more pieces) by the SD of the net's output on rows
with equal material and a label within 30 cp, bucketed 20 to 27 pieces. Those are different phases. This script recomputes that SD for
the buckets that match the removal probe (24 or more, and 24 to 27 and 28 or more separately) and reports the ratios on matched rows.

Run from trainer/ on one thread at low priority, after probe_nets.py has reproduced probe-nets.json:

    nice -n 19 .venv/bin/python ../docs/engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism-data/validate_phase_sd.py OUT.json
"""
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import probe_nets as P  # noqa: E402

holdout = P.read_csv("outputs/datasets/stage1-lichess-ladder-1p3m/stage1.csv", 100_000, 150_000)
fens = [f for f, _, _ in holdout]
lab = np.array([P.target(c, m) for _, c, m in holdout], float)
is_mate = np.array([m is not None for _, _, m in holdout])
mat = np.array([P.material(f) for f in fens], float)
pc = np.array([P.pieces(f) for f in fens])
equal = (~is_mate) & (np.abs(lab) <= 30) & (mat == 0)
buckets = {"20_27 (write-up)": (pc >= 20) & (pc < 28), "24_plus (removal probe phase)": pc >= 24,
           "24_27": (pc >= 24) & (pc < 28), "28_plus": pc >= 28}
stored = json.load(open(pathlib.Path(__file__).resolve().parent / "probe-nets.json"))["piece_removal_and_tempo"]
STORED_NAME = {"control": "control", "100k-k62": "100k-k62", "100k-k400": "100k-k400", "1M-k62": "1M-k62", "1M-k400": "1M-k400"}

report = {"rows_equal_material_abs_label_le_30": int(equal.sum()), "buckets": {k: int((equal & m).sum()) for k, m in buckets.items()}, "nets": {}}
for name, path in P.NETS.items():
    model, _ = P.load(path)
    pred = np.asarray(P.ev(model, fens), float)
    drops = {letter: stored[STORED_NAME[name]]["piece_removal"][letter]["own_mean"] for letter in "pnbrq"}
    entry = {"sd": {}, "knight_over_sd": {}, "rook_over_sd": {}, "pawn_over_sd": {}, "piece_drop_cp": drops}
    for label, mask in buckets.items():
        sel = equal & mask
        sd = float(pred[sel].std())
        entry["sd"][label] = round(sd, 1)
        entry["pawn_over_sd"][label] = round(drops["p"] / sd, 2)
        entry["knight_over_sd"][label] = round(drops["n"] / sd, 2)
        entry["rook_over_sd"][label] = round(drops["r"] / sd, 2)
    report["nets"][name] = entry

pathlib.Path(sys.argv[1]).write_text(json.dumps(report, indent=1) + "\n", encoding="ascii")
print(json.dumps({"rows": report["rows_equal_material_abs_label_le_30"], "buckets": report["buckets"]}))
for name, e in report["nets"].items():
    print(f"{name:10} sd " + "  ".join(f"{k.split(' ')[0]}={v}" for k, v in e["sd"].items()) + " | knight/SD " +
          "  ".join(f"{k.split(' ')[0]}={v}" for k, v in e["knight_over_sd"].items()))
