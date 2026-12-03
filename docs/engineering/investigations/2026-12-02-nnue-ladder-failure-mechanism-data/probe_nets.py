"""Read-only probes of the stored ladder checkpoints. Run from trainer/ on one thread at low priority:

    nice -n 19 .venv/bin/python ../docs/engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism-data/probe_nets.py OUT.json

The holdout here is rows 100,000 to 150,000 of the ladder CSV, without the 24 rows `common_holdout` drops, so the
headline correlations differ from the arm records in the fourth decimal.

No training, no engine, no match. Everything is derived from checkpoint.pt files and dataset CSVs.
"""
import csv
import json
import math
import sys

import numpy as np
import torch

torch.set_num_threads(1)

from trainer.dataset.stockfish_provider import StockfishLabeledProvider
from trainer.export.canonical import checkpoint_to_canonical
from trainer.model.batching import encode_fens
from trainer.model.network import NnueNet
from trainer.quantization.inference import eval_float_canonical, eval_quantized_fens
from trainer.quantization.quantizer import quantize
from trainer.reproducibility.seeding import seed_everything

LADDER = "outputs/ladder-2026-12-02"
NETS = {
    "control": f"{LADDER}/control-e3-repaired/checkpoint.pt",
    "100k-k62": f"{LADDER}/arm-100000-k62/checkpoint.pt",
    "100k-k400": f"{LADDER}/arm-100000-k400/checkpoint.pt",
    "1M-k62": f"{LADDER}/arm-1000000-k62/checkpoint.pt",
    "1M-k400": f"{LADDER}/arm-1000000-k400/checkpoint.pt",
}
VALUE = {"p": 100, "n": 320, "b": 330, "r": 500, "q": 900, "k": 0}
MATE_CP = 3000.0
OUT = {}


def read_csv(path, start, stop, step=1):
    rows = []
    with open(path, newline="") as f:
        for i, row in enumerate(csv.reader(f)):
            if i < start:
                continue
            if i >= stop:
                break
            if (i - start) % step:
                continue
            if row[0] == "fen":
                continue
            cp = float(row[1]) if row[1] != "" else None
            mate = int(row[2]) if len(row) > 2 and row[2] != "" else None
            rows.append((row[0], cp, mate))
    return rows


def board(fen):
    return fen.split(" ")[0]


def pieces(fen):
    return sum(1 for c in board(fen) if c.isalpha())


def material(fen):
    """Mover-relative material in the usual 100/320/330/500/900 units."""
    parts = fen.split(" ")
    white = sum(VALUE[c.lower()] * (1 if c.isupper() else -1) for c in parts[0] if c.isalpha())
    return white if parts[1] == "w" else -white


def target(cp, mate):
    return (MATE_CP if mate > 0 else -MATE_CP) if mate is not None else cp


def pearson(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def spearman(a, b):
    ra = np.argsort(np.argsort(a, kind="stable"), kind="stable")
    rb = np.argsort(np.argsort(b, kind="stable"), kind="stable")
    return pearson(ra, rb)


def load(path):
    ckpt = torch.load(path, weights_only=False)
    model = NnueNet(256, 127, 64, 400)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    return model, ckpt


def ev(model, fens):
    out = []
    for i in range(0, len(fens), 8192):
        b = encode_fens(fens[i:i + 8192])
        with torch.no_grad():
            out.append(model(b.us_indices, b.us_offsets, b.them_indices, b.them_offsets).numpy())
    return np.concatenate(out) if out else np.zeros(0)


def expand(fen_board):
    cells = []
    for c in fen_board:
        if c == "/":
            continue
        if c.isdigit():
            cells.extend([""] * int(c))
        else:
            cells.append(c)
    return cells


def collapse(cells):
    rows = []
    for r in range(8):
        s, run = "", 0
        for c in cells[r * 8:(r + 1) * 8]:
            if c == "":
                run += 1
            else:
                if run:
                    s += str(run)
                    run = 0
                s += c
        if run:
            s += str(run)
        rows.append(s)
    return "/".join(rows)


def remove_piece(fen, letter):
    """The FEN with the first `letter` piece removed, or None. Only the board changes."""
    parts = fen.split(" ")
    cells = expand(parts[0])
    if letter not in cells:
        return None
    cells[cells.index(letter)] = ""
    return " ".join([collapse(cells)] + parts[1:])


def flip_side(fen):
    parts = fen.split(" ")
    parts[1] = "b" if parts[1] == "w" else "w"
    if len(parts) > 3:
        parts[3] = "-"
    return " ".join(parts)


def describe(rows):
    n = len(rows)
    pc = np.array([pieces(f) for f, _, _ in rows])
    mates = sum(1 for _, _, m in rows if m is not None)
    cps = np.array([abs(c) for _, c, m in rows if m is None and c is not None])
    mat = np.array([abs(material(f)) for f, _, _ in rows])
    near = 0
    for (a, _, _), (b, _, _) in zip(rows, rows[1:]):
        ca, cb = expand(board(a)), expand(board(b))
        if sum(1 for x, y in zip(ca, cb) if x != y) <= 4:
            near += 1
    return {
        "rows": n, "mean_pieces": round(float(pc.mean()), 2),
        "share_28_plus_pieces": round(float((pc >= 28).mean()), 4),
        "share_20_27": round(float(((pc >= 20) & (pc < 28)).mean()), 4),
        "share_12_19": round(float(((pc >= 12) & (pc < 20)).mean()), 4),
        "share_11_or_fewer": round(float((pc <= 11).mean()), 4),
        "share_mate_label": round(mates / n, 4),
        "share_nonmate_abs_cp_600_plus": round(float((cps >= 600).mean()), 4),
        "median_abs_cp_nonmate": float(np.median(cps)),
        "share_material_imbalance_300_plus": round(float((mat >= 300).mean()), 4),
        "share_consecutive_rows_within_4_squares": round(near / max(1, n - 1), 4),
    }


def main():
    ladder_csv = "outputs/datasets/stage1-lichess-ladder-1p3m/stage1.csv"
    holdout = read_csv(ladder_csv, 100_000, 150_000)
    train_sample = read_csv(ladder_csv, 150_000, 1_150_000, step=10)
    train_100k = read_csv(ladder_csv, 150_000, 250_000)
    control_s1 = read_csv("outputs/datasets/stage1-lichess-mover-relative-v2/stage1.csv", 0, 10**9)
    provider = StockfishLabeledProvider(directory=__import__("pathlib").Path("outputs/datasets/stage2-quiet-sf-v1"),
                                        identifier="stage2", source_ref="stage2")
    control_s2 = [(r.fen, r.label.eval_cp, r.label.eval_mate) for s in provider.shards() for r in provider.positions(s)]
    OUT["datasets"] = {
        "ladder_holdout_block": describe(holdout), "ladder_train_first_100k": describe(train_100k),
        "ladder_train_1M_every_10th": describe(train_sample), "control_stage1_lichess_20k": describe(control_s1),
        "control_stage2_quiet_sf_20k": describe(control_s2),
    }

    fens = [f for f, _, _ in holdout]
    lab = np.array([target(c, m) for _, c, m in holdout], float)
    is_mate = np.array([m is not None for _, _, m in holdout])
    mat = np.array([material(f) for f in fens], float)
    pc = np.array([pieces(f) for f in fens])
    nonmate_1000 = (~is_mate) & (np.abs(lab) <= 1000)
    decisive = (~is_mate) & (np.abs(lab) >= 100) & (np.abs(lab) <= 1000)
    balanced = nonmate_1000 & (mat == 0)
    quiet_equal = (~is_mate) & (np.abs(lab) <= 30) & (mat == 0)

    models = {name: load(path) for name, path in NETS.items()}
    preds = {name: ev(m, fens) for name, (m, _) in models.items()}
    preds["material-only"] = mat

    fit = {}
    for name, p in preds.items():
        row = {
            "pearson_all_rows_mate_3000": round(pearson(p, lab), 4),
            "pearson_nonmate_abs_label_le_1000": round(pearson(p[nonmate_1000], lab[nonmate_1000]), 4),
            "spearman_nonmate_abs_label_le_1000": round(spearman(p[nonmate_1000], lab[nonmate_1000]), 4),
            "sign_agreement_abs_label_100_to_1000": round(float((np.sign(p[decisive]) == np.sign(lab[decisive])).mean()), 4),
            "pearson_material_balanced_rows": round(pearson(p[balanced], lab[balanced]), 4),
            "sign_agreement_material_balanced_abs_label_100_plus": round(float(
                (np.sign(p[balanced & decisive]) == np.sign(lab[balanced & decisive])).mean()), 4),
        }
        if name != "material-only":
            x = mat[nonmate_1000]
            res_p = p[nonmate_1000] - np.polyval(np.polyfit(x, p[nonmate_1000], 1), x)
            res_l = lab[nonmate_1000] - np.polyval(np.polyfit(x, lab[nonmate_1000], 1), x)
            row["partial_pearson_beyond_material"] = round(pearson(res_p, res_l), 4)
            row["pearson_with_material"] = round(pearson(p[nonmate_1000], x), 4)
            row["slope_cp_per_material_cp"] = round(float(np.polyfit(x, p[nonmate_1000], 1)[0]), 4)
            noise = {}
            for label, mask in (("28_plus", pc >= 28), ("20_27", (pc >= 20) & (pc < 28)), ("12_19", (pc >= 12) & (pc < 20)),
                                ("11_or_fewer", pc <= 11)):
                sel = quiet_equal & mask
                noise[label] = {"rows": int(sel.sum()), "mean": round(float(p[sel].mean()), 1), "sd": round(float(p[sel].std()), 1)}
            row["prediction_on_equal_material_abs_label_le_30"] = noise
        fit[name] = row
    fit["_rows"] = {"all": len(fens), "nonmate_abs_le_1000": int(nonmate_1000.sum()), "decisive": int(decisive.sum()),
                    "material_balanced": int(balanced.sum()), "balanced_decisive": int((balanced & decisive).sum()),
                    "quiet_equal": int(quiet_equal.sum())}
    OUT["holdout_fit"] = fit

    # Piece-removal probe on near-equal, non-mate middlegame-like rows (24 or more pieces), mover's own piece removed.
    probe_idx = [i for i in range(len(fens)) if not is_mate[i] and abs(lab[i]) <= 150 and pc[i] >= 24][:4000]
    probe_fens = [fens[i] for i in probe_idx]
    removal = {}
    quant_check = {}
    for name, (model, ckpt) in models.items():
        base = ev(model, probe_fens)
        per_piece = {}
        for letter in "pnbrq":
            own, own_base, opp, opp_base = [], [], [], []
            for f, b in zip(probe_fens, base):
                white = f.split(" ")[1] == "w"
                mine = remove_piece(f, letter.upper() if white else letter)
                theirs = remove_piece(f, letter if white else letter.upper())
                if mine:
                    own.append(mine)
                    own_base.append(b)
                if theirs:
                    opp.append(theirs)
                    opp_base.append(b)
            d_own = np.array(own_base) - ev(model, own)       # expected positive: losing my piece costs eval
            d_opp = ev(model, opp) - np.array(opp_base)       # expected positive: their loss is my gain
            per_piece[letter] = {
                "n_own": len(own), "own_mean": round(float(d_own.mean()), 1), "own_sd": round(float(d_own.std()), 1),
                "own_wrong_sign": round(float((d_own <= 0).mean()), 4),
                "n_opp": len(opp), "opp_mean": round(float(d_opp.mean()), 1), "opp_sd": round(float(d_opp.std()), 1),
                "opp_wrong_sign": round(float((d_opp <= 0).mean()), 4),
            }
        flipped = ev(model, [flip_side(f) for f in probe_fens])
        tempo_sum = base + flipped
        removal[name] = {
            "piece_removal": per_piece, "base_eval_mean": round(float(base.mean()), 1), "base_eval_sd": round(float(base.std()), 1),
            "label_sd_same_rows": round(float(lab[probe_idx].std()), 1),
            "tempo_sum_mean": round(float(tempo_sum.mean()), 1), "tempo_sum_sd": round(float(tempo_sum.std()), 1),
        }
        # Float against quantized on 1,500 of the probe rows and their knight-removal twins.
        canonical = checkpoint_to_canonical(ckpt)
        quantized = quantize(canonical)
        sample = probe_fens[:1500]
        qf, ff = eval_quantized_fens(quantized, sample).astype(float), eval_float_canonical(canonical, sample).astype(float)
        twins = [(f, remove_piece(f, "N" if f.split(" ")[1] == "w" else "n")) for f in sample]
        twins = [(a, b) for a, b in twins if b]
        qa_, qb_ = eval_quantized_fens(quantized, [a for a, _ in twins]).astype(float), eval_quantized_fens(quantized, [b for _, b in twins]).astype(float)
        fa_, fb_ = eval_float_canonical(canonical, [a for a, _ in twins]).astype(float), eval_float_canonical(canonical, [b for _, b in twins]).astype(float)
        quant_check[name] = {
            "rows": len(sample), "rmse_float_vs_quantized_cp": round(float(np.sqrt(((qf - ff) ** 2).mean())), 2),
            "pearson_float_vs_quantized": round(pearson(qf, ff), 5),
            "knight_delta_rmse_float_vs_quantized_cp": round(float(np.sqrt((((qa_ - qb_) - (fa_ - fb_)) ** 2).mean())), 2),
            "knight_delta_mean_float": round(float((fa_ - fb_).mean()), 1), "knight_delta_mean_quantized": round(float((qa_ - qb_).mean()), 1),
        }
    OUT["probe_rows"] = len(probe_fens)
    OUT["piece_removal_and_tempo"] = removal
    OUT["float_vs_quantized"] = quant_check

    # Fixed positions.
    start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
    fixed = {"startpos": start}
    for label, letter in (("white_queen", "Q"), ("white_rook", "R"), ("white_knight", "N"), ("white_pawn", "P"),
                          ("black_queen", "q"), ("black_knight", "n")):
        fixed["startpos_minus_" + label] = remove_piece(start, letter)
    OUT["fixed_positions"] = {name: {k: round(float(v), 1) for k, v in zip(fixed, ev(model, list(fixed.values())))}
                              for name, (model, _) in models.items()}

    # How far the weights moved from the shared seed-42 initialisation.
    seed_everything(42)
    init = NnueNet(256, 127, 64, 400)
    w0, o0 = init.ft.weight.detach().numpy().ravel(), init.output_layer.weight.detach().numpy().ravel()
    moved = {}
    for name, (model, _) in models.items():
        w, o = model.ft.weight.detach().numpy().ravel(), model.output_layer.weight.detach().numpy().ravel()
        moved[name] = {
            "ft_init_rms": round(float(np.sqrt((w0 ** 2).mean())), 3), "ft_final_rms": round(float(np.sqrt((w ** 2).mean())), 3),
            "ft_pearson_final_vs_init": round(pearson(w, w0), 4),
            "ft_rms_change_over_init_rms": round(float(np.sqrt(((w - w0) ** 2).mean()) / np.sqrt((w0 ** 2).mean())), 3),
            "output_init_rms": round(float(np.sqrt((o0 ** 2).mean())), 4), "output_final_rms": round(float(np.sqrt((o ** 2).mean())), 4),
            "output_pearson_final_vs_init": round(pearson(o, o0), 4),
        }
    OUT["distance_from_initialisation"] = moved

    text = json.dumps(OUT, indent=1)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="ascii") as f:
            f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
