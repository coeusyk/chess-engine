#!/usr/bin/env python3
"""Unified R3 offline evaluator (networkScore only; zero classicalOwns).
Supports H=256/512/1024, act=crelu|screlu, ob=1|8, loss=mse|bce.
Reports BOTH raw400 AND calibrated scale across every validation set (review M5),
BOTH MSE and BCE on V-general (R2-exposed) and V3-general (untouched) (review M7),
exact average-rank Spearman tie handling, unpooled V3-mates & V3-defence strata,
H3 scale bands (plus per-bucket H3/MSE for ob8), weight/dead-neuron audits, and
symmetric D8 / 1-ply sensitivity masks across ALL actual training files (review B1).

Run with ../chess-engine/trainer/.venv/bin/python
"""
import argparse
import json
import pathlib

import numpy as np
import torch

DEV = "cuda" if torch.cuda.is_available() else "cpu"
PT_IDX = {"P": 0, "N": 1, "B": 2, "R": 3, "Q": 4, "K": 5}
QA, QB = 255, 64

H5_CUT_NODES = [
    ("mates-60_after_c3c4", "3R4/8/2K2k2/8/2P5/4b3/8/8 w - - 0 1", 194), # placeholder checked dynamically from JSON below
]

def avg_ranks(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x), dtype=np.float64)
    sx = x[order]
    i = 0
    n = len(x)
    while i < n:
        j = i + 1
        while j < n and sx[j] == sx[i]:
            j += 1
        r = 0.5 * (i + j - 1)
        ranks[order[i:j]] = r
        i = j
    return ranks

def spearman_exact(x, y):
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    rx, ry = avg_ranks(x), avg_ranks(y)
    return float(np.corrcoef(rx, ry)[0, 1])

def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))

def bce_loss(logits, targets):
    # Stable logit cross-entropy matching train_r3.rs: max(z,0) - z*t + log(1 + exp(-|z|))
    z = np.asarray(logits, dtype=np.float64)
    t = np.asarray(targets, dtype=np.float64)
    return float(np.mean(np.maximum(z, 0.0) - z * t + np.log1p(np.exp(-np.abs(z)))))

def ece_10(probs, targets):
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    n = len(probs)
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (probs >= lo) & (probs < hi if hi < 1.0 else probs <= hi)
        if m.any():
            ece += (m.sum() / n) * abs(probs[m].mean() - targets[m].mean())
    return float(ece)

def fens_to_indices(fens):
    us = np.full((len(fens), 32), 768, dtype=np.int64)
    them = np.full((len(fens), 32), 768, dtype=np.int64)
    occ_cnt = np.zeros(len(fens), dtype=np.int64)
    for i, fen in enumerate(fens):
        board, stm = fen.split()[:2]
        stm_w = (stm == "w")
        k = 0
        for r, row in enumerate(board.split("/")):
            f = 0
            for c in row:
                if c.isdigit():
                    f += int(c)
                    continue
                sq = (7 - r) * 8 + f
                t = PT_IDX[c.upper()]
                theirs_u = 0 if (c.isupper() == stm_w) else 1
                sq_u = sq if stm_w else (sq ^ 56)
                sq_t = (sq ^ 56) if stm_w else sq
                us[i, k] = theirs_u * 384 + t * 64 + sq_u
                them[i, k] = (1 - theirs_u) * 384 + t * 64 + sq_t
                k += 1
                f += 1
        occ_cnt[i] = k
    return torch.tensor(us), torch.tensor(them), occ_cnt

def bf_records(path: pathlib.Path, limit: int):
    r = np.fromfile(path, dtype=np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("result", "u1"), ("rest", "u1", 5)]), count=limit)
    bits = np.unpackbits(r["occ"].copy().view("u1").reshape(-1, 8), axis=1, bitorder="little").astype(bool)
    row, sq = np.nonzero(bits)
    nib = np.empty((len(r), 32), "u1")
    nib[:, 0::2], nib[:, 1::2] = r["pcs"] & 15, r["pcs"] >> 4
    occ_cnt = bits.sum(1).astype(np.int64)
    k = np.arange(len(row)) - np.concatenate([[0], np.cumsum(occ_cnt)[:-1]])[row]
    pc = nib[row, k].astype(np.int64)
    theirs, t = pc >> 3, pc & 7
    us = np.full((len(r), 32), 768, dtype=np.int64)
    them = us.copy()
    us[row, k] = theirs * 384 + t * 64 + sq
    them[row, k] = (1 - theirs) * 384 + t * 64 + (sq ^ 56)
    return torch.tensor(us), torch.tensor(them), occ_cnt, r["score"].astype(np.float64)

def load_weights(raw_path, quant_path, H, ob, ob8_transposed=False):
    n_tot = 768 * H + H + 2 * H * ob + ob
    q = np.fromfile(quant_path, dtype="<i2", count=n_tot).astype(np.float64)
    assert len(q) == n_tot, (len(q), n_tot)
    f = np.fromfile(raw_path, dtype="<f4", count=n_tot).astype(np.float64) if raw_path and raw_path.exists() else None
    if f is not None:
        assert len(f) == n_tot
    return f, q

def unpack_params(v: np.ndarray, H: int, ob: int, is_quant_ob8_transposed: bool):
    ft = v[: 768 * H].reshape(768, H)
    b = v[768 * H: 769 * H]
    o_flat = v[769 * H: 769 * H + 2 * H * ob]
    if ob == 1:
        o = o_flat.reshape(1, 2 * H)  # [ob, 2*H]
    elif is_quant_ob8_transposed:
        # quantised.bin with .transpose() written as [2*H, ob]
        o = o_flat.reshape(2 * H, ob).T
    else:
        # raw.bin stored in Bullet column-major/affine order: [ob, 2*H] OR [2*H, ob] -> verify via probe FENs!
        o = o_flat.reshape(ob, 2 * H)
    obias = v[769 * H + 2 * H * ob: 769 * H + 2 * H * ob + ob]
    return ft, b, o, obias

def eval_batch(v: np.ndarray, us: torch.Tensor, them: torch.Tensor, occ_cnt: np.ndarray,
               H: int, act: str, ob: int, is_quant: bool, ob8_layout_mode: str = "ob_2h",
               audit_act: bool = False):
    """Returns float64 raw output in bullet-logit units (for float) or int_sum units (for quant).
    For screlu quant: a_q^2 / QA then @ l1w + l1b * QA? In bullet SaveFormat: l0=QA, l1w=QB, l1b=QA*QB.
    Wait: screlu(a_f)^2 * l1w_f + l1b_f ~= (a_q^2 / QA^2) * (l1w_q / QB) + (l1b_q / (QA * QB))
    = (a_q^2 @ l1w_q / QA + l1b_q) / (QA * QB).
    So in both crelu and screlu, unit = QA * QB returns logit * 1.0 when divided by (QA * QB).
    """
    ft_np, b_np, o_flat_shape = v[: 768 * H].reshape(768, H), v[768 * H: 769 * H], None
    o_raw = v[769 * H: 769 * H + 2 * H * ob]
    if ob == 1:
        o_np = o_raw.reshape(1, 2 * H)
    elif ob8_layout_mode == "2h_ob":
        o_np = o_raw.reshape(2 * H, ob).T
    else:
        o_np = o_raw.reshape(ob, 2 * H)
    obias_np = v[769 * H + 2 * H * ob: 769 * H + 2 * H * ob + ob]

    ft = torch.tensor(np.vstack([ft_np, np.zeros((1, H))]), dtype=torch.float64, device=DEV)
    b = torch.tensor(b_np, dtype=torch.float64, device=DEV)
    o = torch.tensor(o_np, dtype=torch.float64, device=DEV)  # [ob, 2*H]
    obias = torch.tensor(obias_np, dtype=torch.float64, device=DEV)
    qa = QA if is_quant else 1.0
    qb = QB if is_quant else 1.0
    buckets_all = np.clip((occ_cnt - 2) // 4, 0, ob - 1) if ob > 1 else np.zeros(len(occ_cnt), dtype=np.int64)

    outs = []
    act_zero = 0
    act_sat = 0
    act_tot = 0
    for i in range(0, len(us), 16384):
        u_i = us[i:i + 16384].to(DEV)
        t_i = them[i:i + 16384].to(DEV)
        a = ft[u_i].sum(1) + b
        c = ft[t_i].sum(1) + b
        if audit_act:
            act_zero += int((a <= 0).sum().item() + (c <= 0).sum().item())
            act_sat += int((a >= qa).sum().item() + (c >= qa).sum().item())
            act_tot += 2 * a.numel()
        a_cl = a.clamp(0.0, qa)
        c_cl = c.clamp(0.0, qa)
        if act == "screlu":
            a_act = (a_cl * a_cl) / qa
            c_act = (c_cl * c_cl) / qa
        else:
            a_act = a_cl
            c_act = c_cl
        h_cat = torch.cat([a_act, c_act], dim=1)  # [B, 2*H]
        if ob == 1:
            res = h_cat @ o[0] + obias[0]
        else:
            bk = torch.tensor(buckets_all[i:i + 16384], dtype=torch.long, device=DEV)
            # o[bk] is [B, 2*H]
            res = (h_cat * o[bk]).sum(1) + obias[bk]
        outs.append(res)
    arr = torch.cat(outs).cpu().numpy()
    if audit_act:
        return arr, {"frac_le_0": round(act_zero / act_tot, 4), "frac_ge_qa": round(act_sat / act_tot, 4)}
    return arr

def detect_ob8_layout(f_vec, q_vec, H, ob, act: str, console_log: pathlib.Path | None):
    if ob == 1:
        return "ob_2h", "ob_2h"
    if console_log is None or not console_log.exists():
        raise ValueError(f"ob=8 requires an existing --console-log with probe eval lines (got {console_log!r})")
    if f_vec is None:
        raise ValueError("ob=8 layout verification requires --raw-bin")
    probes = []
    for line in console_log.read_text().splitlines():
        if line.startswith("eval "):
            # eval 12.3456 cp <fen> | 0 | 0.5
            rest = line[5:]
            val_s, fen_part = rest.split(" cp ", 1)
            fen = fen_part.split(" | ")[0]
            probes.append((fen, float(val_s)))
    if not probes:
        raise ValueError(f"ob=8 console log {console_log} contains no probe eval lines")
    us_p, th_p, occ_p = fens_to_indices([x[0] for x in probes])
    target_cp = np.array([x[1] for x in probes])
    best_f = min(("ob_2h", "2h_ob"), key=lambda m: float(np.max(np.abs(400.0 * eval_batch(f_vec, us_p, th_p, occ_p, H, act, ob, False, m) - target_cp))))
    err_f = float(np.max(np.abs(400.0 * eval_batch(f_vec, us_p, th_p, occ_p, H, act, ob, False, best_f) - target_cp)))
    best_q = min(("ob_2h", "2h_ob"), key=lambda m: float(np.max(np.abs(400.0 * eval_batch(q_vec, us_p, th_p, occ_p, H, act, ob, True, m) / (QA * QB) - target_cp))))
    err_q = float(np.max(np.abs(400.0 * eval_batch(q_vec, us_p, th_p, occ_p, H, act, ob, True, best_q) / (QA * QB) - target_cp)))
    assert err_f < 0.05, f"ob8 float layout mismatch: err_f={err_f} best_f={best_f}"
    print(f"  [ob8 layout verified] float={best_f} (max_err={err_f:.4f} cp) quant={best_q} (max_err={err_q:.2f} cp)")
    return best_f, best_q

def fit_scale_b10(q_raw_200k, hold_tsv_scores, hold_classical):
    # Match calibrate.py exactly (base-10 logistic, K fitted to Classical)
    t = 1.0 / (1.0 + 10.0 ** (-np.clip(hold_tsv_scores, -3200, 3200) / 400.0))
    err = lambda a, k: np.mean((1.0 / (1.0 + 10.0 ** (-k * np.clip(a, -3200, 3200) / 400.0)) - t) ** 2)
    k = min(np.arange(0.2, 3.0, 0.001), key=lambda kk: err(hold_classical, kk))
    scale = min(range(50, 2001), key=lambda s: err(np.trunc(q_raw_200k * s / (QA * QB)), k))
    cal_err = 1e6 * err(np.trunc(q_raw_200k * scale / (QA * QB)), k)
    return int(scale), float(k), float(cal_err)

def to_cp(raw_sum, scale: int, is_crelu_ob1: bool):
    if is_crelu_ob1:
        return np.trunc(raw_sum * scale / (QA * QB))
    return np.trunc(raw_sum * scale / (QA * QB))

def ordering_stats(scores, wdl_arr):
    s = np.asarray(scores, dtype=np.float64)
    w = np.asarray([1 if x == 2 else (-1 if x == -2 else 0) for x in wdl_arr])
    pred = np.where(s > 100, 1, np.where(s < -100, -1, 0))
    acc = float((pred == w).mean()) if len(w) else None
    sw, sd, sl = s[w == 1], s[w == 0], s[w == -1]
    def pair_ok(a, b):
        if len(a) == 0 or len(b) == 0:
            return None
        diff = a[:, None] - b[None, :]
        return float((diff > 0).mean() + 0.5 * (diff == 0).mean())
    return {
        "n": int(len(w)),
        "acc_100cp": round(acc, 4) if acc is not None else None,
        "mean_win": round(float(sw.mean()), 1) if len(sw) else None,
        "mean_draw": round(float(sd.mean()), 1) if len(sd) else None,
        "mean_loss": round(float(sl.mean()), 1) if len(sl) else None,
        "auc_w_gt_d": round(pair_ok(sw, sd), 4) if pair_ok(sw, sd) is not None else None,
        "auc_d_gt_l": round(pair_ok(sd, sl), 4) if pair_ok(sd, sl) is not None else None,
        "auc_w_gt_l": round(pair_ok(sw, sl), 4) if pair_ok(sw, sl) is not None else None,
    }

def defender_king_center_dist(fen: str) -> int:
    board = fen.split()[0]
    wk = bk = None
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
            else:
                if c == "K": wk = (f, 7 - r)
                elif c == "k": bk = (f, 7 - r)
                f += 1
    wc = sum(1 for c in board if c in "QRBNP")
    bc = sum(1 for c in board if c in "qrbnp")
    f, r = bk if wc > bc else wk
    return int(round(max(3.5 - f, f - 3.5) + max(3.5 - r, r - 3.5)))

def kbpk_is_wrong(fen: str) -> bool:
    board = fen.split()[0]
    bsq = psq = None; is_wp = True
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit(): f += int(c)
            else:
                if c in "Bb": bsq = (f, 7 - r)
                elif c in "Pp": psq = (f, 7 - r); is_wp = c.isupper()
                f += 1
    promo_r = 7 if is_wp else 0
    return ((bsq[0] + bsq[1]) % 2) != ((psq[0] + promo_r) % 2)

def kqkp_is_7th(fen: str) -> bool:
    board = fen.split()[0]
    for r, row in enumerate(board.split("/")):
        for c in row:
            if c == "P": return (7 - r) == 6
            if c == "p": return (7 - r) == 1
    return False

def general_metrics(q_raw, f_out, sc_target, scale: int, act_info=None):
    t = sig(sc_target / 400.0)
    cp_400 = np.trunc(q_raw * 400.0 / (QA * QB))
    cp_cal = np.trunc(q_raw * scale / (QA * QB))
    z_400 = cp_400 / 400.0
    z_cal = cp_cal / 400.0
    out = {
        "n": int(len(t)),
        "mse_raw400": round(float(np.mean((sig(z_400) - t) ** 2)), 6),
        "mse_cal": round(float(np.mean((sig(z_cal) - t) ** 2)), 6),
        "bce_raw400": round(bce_loss(z_400, t), 6),
        "bce_cal": round(bce_loss(z_cal, t), 6),
        "ece10_raw400": round(ece_10(sig(z_400), t), 6),
        "ece10_cal": round(ece_10(sig(z_cal), t), 6),
        "corr_raw400": round(float(np.corrcoef(cp_400, np.clip(sc_target, -1500, 1500))[0, 1]), 4),
        "corr_cal": round(float(np.corrcoef(cp_cal, np.clip(sc_target, -1500, 1500))[0, 1]), 4),
    }
    if f_out is not None:
        out["float_mse"] = round(float(np.mean((sig(f_out) - t) ** 2)), 6)
        out["float_bce"] = round(bce_loss(f_out, t), 6)
        out["float_int_cp_mae"] = round(float(np.mean(np.abs(400.0 * f_out - q_raw * 400.0 / (QA * QB)))), 2)
    if act_info is not None:
        out["act_audit_50k"] = act_info
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-name", required=True)
    ap.add_argument("--hidden", type=int, default=256)
    ap.add_argument("--act", choices=["crelu", "screlu"], default="crelu")
    ap.add_argument("--ob", type=int, choices=[1, 8], default=1)
    ap.add_argument("--loss", choices=["mse", "bce"], default="mse")
    ap.add_argument("--raw-bin", type=pathlib.Path)
    ap.add_argument("--quant-bin", type=pathlib.Path, required=True)
    ap.add_argument("--console-log", type=pathlib.Path)
    ap.add_argument("--fixed-scale", type=int, default=0)
    ap.add_argument("--holdout-bf", type=pathlib.Path)
    ap.add_argument("--hold-tsv", type=pathlib.Path)
    ap.add_argument("--hold-classical", type=pathlib.Path)
    ap.add_argument("--v3-dir", type=pathlib.Path)
    ap.add_argument("--h5-json", type=pathlib.Path)
    ap.add_argument("--sensitivity-json", type=pathlib.Path)
    ap.add_argument("--out-json", type=pathlib.Path)
    ap.add_argument("--out-npz", type=pathlib.Path)
    ap.add_argument("--layout-check-only", action="store_true")
    args = ap.parse_args()

    f_vec, q_vec = load_weights(args.raw_bin, args.quant_bin, args.hidden, args.ob)
    f_mode, q_mode = detect_ob8_layout(f_vec, q_vec, args.hidden, args.ob, args.act, args.console_log)
    if args.layout_check_only:
        return
    for req in ("holdout_bf", "hold_tsv", "hold_classical", "v3_dir", "out_json", "out_npz"):
        if getattr(args, req) is None:
            ap.error(f"--{req.replace('_', '-')} is required unless --layout-check-only is set")

    # Weight audit
    H, ob = args.hidden, args.ob
    ft_q = q_vec[:768 * H].reshape(768, H)
    b_q = q_vec[768 * H:769 * H]
    o_q = q_vec[769 * H:769 * H + 2 * H * ob]
    ob_q = q_vec[769 * H + 2 * H * ob:]
    w_audit = {
        "l0_q_max": int(np.max(np.abs(ft_q))),
        "l0b_q_range": [int(b_q.min()), int(b_q.max())],
        "l1_q_range": [int(o_q.min()), int(o_q.max())],
        "ob_q": [int(x) for x in ob_q],
        "qa_sum_abs_l1_max_bucket": int(QA * (np.abs(o_q.reshape(ob, 2 * H) if q_mode == "ob_2h" else o_q.reshape(2 * H, ob).T).sum(1).max())),
        "dead_l1_neurons": int((np.abs(o_q.reshape(ob, 2 * H) if q_mode == "ob_2h" else o_q.reshape(2 * H, ob).T).max(0).reshape(2, H) == 0).all(0).sum()),
    }
    if f_vec is not None:
        ft_r = f_vec[:768 * H]
        o_r = f_vec[769 * H:769 * H + 2 * H * ob]
        w_audit["l0_r_clip_198"] = int((np.abs(ft_r) >= 1.979).sum())
        w_audit["l1_r_clip_198"] = int((np.abs(o_r) >= 1.979).sum())

    # 1. V-general (R2-exposed holdout.bf, n=1,000,000)
    us_h, th_h, occ_h, sc_h = bf_records(args.holdout_bf, 1_000_000)
    q_raw_h = eval_batch(q_vec, us_h, th_h, occ_h, H, args.act, ob, True, q_mode)
    # Activation audit on first 50k holdout rows
    _, act_info = eval_batch(q_vec, us_h[:50_000], th_h[:50_000], occ_h[:50_000], H, args.act, ob, True, q_mode, audit_act=True)
    f_out_h = eval_batch(f_vec, us_h, th_h, occ_h, H, args.act, ob, False, f_mode) if f_vec is not None else None

    # Calibration on exact same 200,000 rows as calibrate.py
    hold_tsv_sc = np.array([float(l.split("\t")[1]) for l in args.hold_tsv.read_text().splitlines() if l.strip()])
    assert np.array_equal(hold_tsv_sc, sc_h[: len(hold_tsv_sc)])
    classical = np.full(len(hold_tsv_sc), np.nan)
    for line in args.hold_classical.read_text().splitlines():
        if not line.strip(): continue
        idx_s, v_s = line.split("\t")
        classical[int(idx_s)] = int(v_s)
    assert not np.isnan(classical).any()
    if args.fixed_scale > 0:
        scale = args.fixed_scale
        k_cls, cal_err = None, None
    else:
        scale, k_cls, cal_err = fit_scale_b10(q_raw_h[: len(hold_tsv_sc)], hold_tsv_sc, classical)
    w_audit["l1_abssum_x_scale"] = int(w_audit["qa_sum_abs_l1_max_bucket"] / QA * scale)

    vg_r2 = general_metrics(q_raw_h, f_out_h, sc_h, scale, act_info)

    # H3 scale study (BOTH raw400 AND cal, plus ob8 bucket-0 low-man check)
    bands = [(100, 300), (300, 600), (600, 1000), (1000, 2000), (2000, 4000), (4000, 100000)]
    h3 = {"raw400": {}, "cal": {}}
    for mode_k, sc_mult in (("raw400", 400), ("cal", scale)):
        net_200 = np.trunc(q_raw_h[:200_000] * sc_mult / (QA * QB))
        for lo, hi in bands:
            m = (np.abs(classical) >= lo) & (np.abs(classical) < hi)
            if m.any():
                h3[mode_k][f"{lo}_{hi}"] = {
                    "n": int(m.sum()),
                    "median_abs_ratio": round(float(np.median(np.abs(net_200[m]) / np.abs(classical[m]))), 4),
                    "mean_signed_diff": round(float(np.mean(net_200[m] * np.sign(classical[m]) - np.abs(classical[m]))), 1),
                }
    if ob == 8:
        bk_h = np.clip((occ_h - 2) // 4, 0, 7)
        ob_diag = {}
        t_h = sig(sc_h / 400.0)
        for bi in range(8):
            m = (bk_h == bi)
            if m.any():
                cp4 = np.trunc(q_raw_h[m] * 400 / (QA * QB))
                cpc = np.trunc(q_raw_h[m] * scale / (QA * QB))
                ob_diag[f"bucket_{bi}"] = {
                    "n": int(m.sum()),
                    "mse_raw400": round(float(np.mean((sig(cp4 / 400.0) - t_h[m]) ** 2)), 6),
                    "mse_cal": round(float(np.mean((sig(cpc / 400.0) - t_h[m]) ** 2)), 6),
                }
        h3["ob8_by_bucket"] = ob_diag

    # 2. V3-general (untouched, bucket 4 SF19 50k nodes, quiet/tactical/all)
    v3g_rows = [json.loads(l) for l in (args.v3_dir / "v3-general.jsonl").read_text().splitlines() if l.strip()]
    us_g, th_g, occ_g = fens_to_indices([r["fen"] for r in v3g_rows])
    sc_g = np.array([r["sf_cp_stm"] for r in v3g_rows], dtype=np.float64)
    q_raw_g = eval_batch(q_vec, us_g, th_g, occ_g, H, args.act, ob, True, q_mode)
    f_out_g = eval_batch(f_vec, us_g, th_g, occ_g, H, args.act, ob, False, f_mode) if f_vec is not None else None
    q_idx = np.array([i for i, r in enumerate(v3g_rows) if r["sf_move_class"] == "quiet"])
    t_idx = np.array([i for i, r in enumerate(v3g_rows) if r["sf_move_class"] != "quiet"])
    v3_gen = {
        "all": general_metrics(q_raw_g, f_out_g, sc_g, scale),
        "quiet": general_metrics(q_raw_g[q_idx], f_out_g[q_idx] if f_out_g is not None else None, sc_g[q_idx], scale),
        "tactical": general_metrics(q_raw_g[t_idx], f_out_g[t_idx] if f_out_g is not None else None, sc_g[t_idx], scale),
    }

    # Sensitivity masks (symmetric across ALL training files)
    sens = json.loads(args.sensitivity_json.read_text()) if args.sensitivity_json and args.sensitivity_json.exists() else {}

    # 3. V3-endgame (untouched, 9,100 rows, BOTH raw400 AND cal)
    eg_rows = [json.loads(l) for l in (args.v3_dir / "v3-endgame.jsonl").read_text().splitlines() if l.strip()]
    us_e, th_e, occ_e = fens_to_indices([r["fen"] for r in eg_rows])
    q_raw_e = eval_batch(q_vec, us_e, th_e, occ_e, H, args.act, ob, True, q_mode)
    cp_e_400 = np.trunc(q_raw_e * 400 / (QA * QB))
    cp_e_cal = np.trunc(q_raw_e * scale / (QA * QB))
    wdl_e = np.array([r["wdl"] for r in eg_rows], dtype=np.int64)
    eg_d8_dirty = set(sens.get("v3_endgame_d8_dirty_ids", []))
    eg_1p_dirty = set(sens.get("v3_endgame_1ply_dirty_ids", []))
    eg_out = {
        "overall_raw400": ordering_stats(cp_e_400, wdl_e),
        "overall_cal": ordering_stats(cp_e_cal, wdl_e),
        "by_class_cal": {},
        "bare_king_edge_rho_exact": {"raw400": {}, "cal": {}},
    }
    if eg_d8_dirty:
        idx = [i for i, r in enumerate(eg_rows) if r["id"] not in eg_d8_dirty]
        eg_out["d8_clean_cal"] = ordering_stats(cp_e_cal[idx], wdl_e[idx])
        eg_out["d8_clean_raw400"] = ordering_stats(cp_e_400[idx], wdl_e[idx])
    if eg_1p_dirty:
        idx = [i for i, r in enumerate(eg_rows) if r["id"] not in eg_1p_dirty]
        eg_out["clean_1ply_cal"] = ordering_stats(cp_e_cal[idx], wdl_e[idx])
    for cls in sorted({r["class"] for r in eg_rows}):
        idx = [i for i, r in enumerate(eg_rows) if r["class"] == cls]
        eg_out["by_class_cal"][cls] = ordering_stats(cp_e_cal[idx], wdl_e[idx])
    for cls in ("KQK", "KRK", "KBBK", "KBNK"):
        idx = [i for i, r in enumerate(eg_rows) if r["class"] == cls and r["stronger_to_move"] and r["wdl"] == 2]
        dists = [defender_king_center_dist(eg_rows[i]["fen"]) for i in idx]
        eg_out["bare_king_edge_rho_exact"]["raw400"][cls] = {"n": len(idx), "rho": round(spearman_exact(dists, cp_e_400[idx]), 4)}
        eg_out["bare_king_edge_rho_exact"]["cal"][cls] = {"n": len(idx), "rho": round(spearman_exact(dists, cp_e_cal[idx]), 4)}

    # 4. V3-mates (attacker & defender NEVER pooled; exact M2..M5 + move class split; BOTH raw400 AND cal)
    vm_rows = [json.loads(l) for l in (args.v3_dir / "v3-mates.jsonl").read_text().splitlines() if l.strip()]
    us_m, th_m, occ_m = fens_to_indices([r["fen"] for r in vm_rows])
    q_raw_m = eval_batch(q_vec, us_m, th_m, occ_m, H, args.act, ob, True, q_mode)
    cp_m_400 = np.trunc(q_raw_m * 400 / (QA * QB))
    cp_m_cal = np.trunc(q_raw_m * scale / (QA * QB))
    def mate_grp(arr, idxs, sign):
        sc = arr[idxs] * sign
        return {
            "n": int(len(sc)),
            "mean": round(float(sc.mean()), 1),
            "median": round(float(np.median(sc)), 1),
            "gt_0": round(float((sc > 0).mean()), 4),
            "gt_200": round(float((sc > 200).mean()), 4),
            "gt_400": round(float((sc > 400).mean()), 4),
        }
    vm_out = {}
    for mk, arr in (("raw400", cp_m_400), ("cal", cp_m_cal)):
        grp = {"attacker": {}, "defender": {}}
        for role, sign in (("attacker", 1), ("defender", -1)):
            r_idx = [i for i, r in enumerate(vm_rows) if r["role"] == role]
            grp[role]["all"] = mate_grp(arr, r_idx, sign)
            for m in (2, 3, 4, 5):
                m_idx = [i for i in r_idx if vm_rows[i]["exact_mate_in"] == m]
                grp[role][f"M{m}"] = mate_grp(arr, m_idx, sign)
            if role == "attacker":
                for mc in sorted({vm_rows[i]["att_move_class"] for i in r_idx}):
                    mc_idx = [i for i in r_idx if vm_rows[i]["att_move_class"] == mc]
                    grp[role][f"mc_{mc}"] = mate_grp(arr, mc_idx, sign)
        vm_out[mk] = grp

    # 5. V3-defence (tb_draw and tac_ref NEVER pooled; BOTH raw400 AND cal; subgroups)
    vd_rows = [json.loads(l) for l in (args.v3_dir / "v3-defence.jsonl").read_text().splitlines() if l.strip()]
    us_d, th_d, occ_d = fens_to_indices([r["fen"] for r in vd_rows])
    q_raw_d = eval_batch(q_vec, us_d, th_d, occ_d, H, args.act, ob, True, q_mode)
    cp_d_400 = np.trunc(q_raw_d * 400 / (QA * QB))
    cp_d_cal = np.trunc(q_raw_d * scale / (QA * QB))
    tb_idx = [i for i, r in enumerate(vd_rows) if r["class"] != "tactical_refutation"]
    tac_idx = [i for i, r in enumerate(vd_rows) if r["class"] == "tactical_refutation"]
    vd_d8_dirty = set(sens.get("v3_defence_d8_dirty_ids", []))
    def draw_st(arr, idxs):
        sc = np.abs(arr[idxs])
        return {
            "n": int(len(sc)),
            "mean_abs": round(float(sc.mean()), 1),
            "median_abs": round(float(np.median(sc)), 1),
            "le_100": round(float((sc <= 100).mean()), 4),
            "le_200": round(float((sc <= 200).mean()), 4),
            "ge_400": round(float((sc >= 400).mean()), 4),
        }
    def tac_st(arr, idxs):
        sc = arr[idxs]
        return {
            "n": int(len(sc)),
            "mean": round(float(sc.mean()), 1),
            "median": round(float(np.median(sc)), 1),
            "gt_0": round(float((sc > 0).mean()), 4),
            "gt_200": round(float((sc > 200).mean()), 4),
        }
    vd_out = {}
    for mk, arr in (("raw400", cp_d_400), ("cal", cp_d_cal)):
        o = {
            "tb_draw_all": draw_st(arr, tb_idx),
            "tb_draw_by_class": {c: draw_st(arr, [i for i in tb_idx if vd_rows[i]["class"] == c]) for c in sorted({vd_rows[i]["class"] for i in tb_idx})},
            "subgroups": {
                "KBPK_wrong_color": draw_st(arr, [i for i in tb_idx if vd_rows[i]["class"] == "KBPK_wrong_draw" and kbpk_is_wrong(vd_rows[i]["fen"])]),
                "KBPK_right_color": draw_st(arr, [i for i in tb_idx if vd_rows[i]["class"] == "KBPK_wrong_draw" and not kbpk_is_wrong(vd_rows[i]["fen"])]),
                "KQKP_7th_rank": draw_st(arr, [i for i in tb_idx if vd_rows[i]["class"] == "KQKP_draw" and kqkp_is_7th(vd_rows[i]["fen"])]),
                "KQKP_2nd_rank": draw_st(arr, [i for i in tb_idx if vd_rows[i]["class"] == "KQKP_draw" and not kqkp_is_7th(vd_rows[i]["fen"])]),
            },
            "tactical_refutation": tac_st(arr, tac_idx),
        }
        if vd_d8_dirty:
            o["tb_draw_d8_clean"] = draw_st(arr, [i for i in tb_idx if vd_rows[i]["id"] not in vd_d8_dirty])
        vd_out[mk] = o

    # 6. H5 diagnostic cut nodes (optional)
    h5_out = {}
    if args.h5_json and args.h5_json.exists():
        h5_rows = json.loads(args.h5_json.read_text())
        if isinstance(h5_rows, dict) and "nodes" in h5_rows:
            h5_rows = h5_rows["nodes"]
        us_5, th_5, occ_5 = fens_to_indices([r["fen"] for r in h5_rows])
        q_raw_5 = eval_batch(q_vec, us_5, th_5, occ_5, H, args.act, ob, True, q_mode)
        cp_5_cal = np.trunc(q_raw_5 * scale / (QA * QB))
        cp_5_400 = np.trunc(q_raw_5 * 400 / (QA * QB))
        for i, r in enumerate(h5_rows):
            key = r.get("id") or r.get("name")
            cref = r.get("classical_cp") if "classical_cp" in r else r.get("classical_ref")
            h5_out[key] = {"classical": cref, "cal": int(cp_5_cal[i]), "raw400": int(cp_5_400[i])}

    res = {
        "arm": args.arm_name,
        "hidden": H,
        "act": args.act,
        "ob": ob,
        "loss": args.loss,
        "scale_b10": scale,
        "classical_k_b10": round(k_cls, 3) if k_cls is not None else None,
        "cal_err_200k_b10": round(cal_err, 1) if cal_err is not None else None,
        "weight_audit": w_audit,
        "v_general_r2_exposed": vg_r2,
        "v3_general_untouched": v3_gen,
        "v3_endgame_untouched": eg_out,
        "v3_mates_untouched": vm_out,
        "v3_defence_untouched": vd_out,
        "h3_scale_by_band": h3,
        "h5_cut_nodes": h5_out,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(res, indent=2) + "\n")
    np.savez_compressed(
        args.out_npz,
        v3g_raw=q_raw_g, v3g_sc=sc_g,
        eg_raw=q_raw_e, eg_wdl=wdl_e,
        vm_raw=q_raw_m,
        vd_raw=q_raw_d,
        scale=np.array([scale]),
    )
    print(f"[{args.arm_name}] H={H} {args.act} ob={ob} {args.loss} scale={scale} "
          f"VgenR2(mse400={vg_r2['mse_raw400']}, cal={vg_r2['mse_cal']}, bce400={vg_r2['bce_raw400']}) "
          f"V3gen(mse400={v3_gen['all']['mse_raw400']}, cal={v3_gen['all']['mse_cal']}) "
          f"V3eg(acc={eg_out['overall_cal']['acc_100cp']}, w>d={eg_out['overall_cal']['auc_w_gt_d']}) "
          f"V3m(A>0={vm_out['cal']['attacker']['all']['gt_0']}, D<0={vm_out['cal']['defender']['all']['gt_0']}) "
          f"V3d(tb<=100={vd_out['cal']['tb_draw_all']['le_100']}, |cp|={vd_out['cal']['tb_draw_all']['mean_abs']}, tac>0={vd_out['cal']['tactical_refutation']['gt_0']})")

if __name__ == "__main__":
    main()
