#!/usr/bin/env python3
"""Slice 3 offline evaluation of networkScore (raw NNUE, never classicalOwns) across all arms.
Evaluates:
  - V-general (holdout.bf, 1,000,000 rows): float/int MSE loss, ECE, correlation
  - V-endgame (v-endgame.jsonl, 9,100 rows): WDL acc, ordering AUC, mean score by WDL,
    bare-king centre-distance Spearman rho; full + D8-clean + 1ply-clean subsets if mask JSON provided
  - V-mates (v-mates.jsonl): attacker (n=1000) and defender (n=1000) NEVER pooled;
    exact M2/M3/M4/M5 vs M6+ split
  - V-defence (v-defence.jsonl): tb_draw (720, KBPK wrong/right + KQKP 7th/2nd split) and
    tactical_refutation (600, check/capture split) NEVER pooled
  - H3 scale study: networkScore vs Classical ratio by advantage band on hold.tsv/hold-classical.all
  - Optional: redacted accuracy on local recovered_114 (never prints FENs)

Run with trainer/.venv/bin/python (has torch + numpy, GPU accelerated).
"""
import argparse
import json
import math
import pathlib
import sys

import numpy as np
import torch

H, N = 256, 768 * 256 + 256 + 512 + 1
DEV = "cuda" if torch.cuda.is_available() else "cpu"
PT_IDX = {"P": 0, "N": 1, "B": 2, "R": 3, "Q": 4, "K": 5}

def load_quantised(path: pathlib.Path) -> np.ndarray:
    return np.fromfile(path, dtype="<i2", count=N).astype(np.float64)

def load_raw(path: pathlib.Path) -> np.ndarray:
    return np.fromfile(path, dtype="<f4", count=N).astype(np.float64)

def fens_to_indices(fens):
    us = np.full((len(fens), 32), 768, dtype=np.int64)
    them = np.full((len(fens), 32), 768, dtype=np.int64)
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
                sq = (7 - r) * 8 + f  # a1 = 0
                t = PT_IDX[c.upper()]
                is_w = c.isupper()
                theirs_u = 0 if (is_w == stm_w) else 1
                sq_u = sq if stm_w else (sq ^ 56)
                sq_t = (sq ^ 56) if stm_w else sq
                us[i, k] = theirs_u * 384 + t * 64 + sq_u
                them[i, k] = (1 - theirs_u) * 384 + t * 64 + sq_t
                k += 1
                f += 1
    return torch.tensor(us), torch.tensor(them)

def bf_records(path: pathlib.Path, limit: int):
    r = np.fromfile(path, dtype=np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("result", "u1"), ("rest", "u1", 5)]), count=limit)
    bits = np.unpackbits(r["occ"].copy().view("u1").reshape(-1, 8), axis=1, bitorder="little").astype(bool)
    row, sq = np.nonzero(bits)
    nib = np.empty((len(r), 32), "u1")
    nib[:, 0::2], nib[:, 1::2] = r["pcs"] & 15, r["pcs"] >> 4
    k = np.arange(len(row)) - np.concatenate([[0], np.cumsum(bits.sum(1))[:-1]])[row]
    pc = nib[row, k].astype(np.int64)
    theirs, t = pc >> 3, pc & 7
    us = np.full((len(r), 32), 768, dtype=np.int64)
    them = us.copy()
    us[row, k] = theirs * 384 + t * 64 + sq
    them[row, k] = (1 - theirs) * 384 + t * 64 + (sq ^ 56)
    return torch.tensor(us), torch.tensor(them), r["score"].astype(np.float64)

def eval_outputs(v: np.ndarray, us: torch.Tensor, them: torch.Tensor, qa: int, unit: float) -> np.ndarray:
    vt = torch.tensor(v, dtype=torch.float64, device=DEV)
    ft = torch.cat([vt[: 768 * H].reshape(768, H), torch.zeros(1, H, dtype=vt.dtype, device=DEV)])
    b, o, ob = vt[768 * H: 769 * H], vt[769 * H: 771 * H], vt[771 * H]
    out = []
    for i in range(0, len(us), 16384):
        a = ft[us[i:i + 16384].to(DEV)].sum(1) + b
        c = ft[them[i:i + 16384].to(DEV)].sum(1) + b
        out.append(((a.clamp(0, qa) @ o[:H] + c.clamp(0, qa) @ o[H:]) + ob) / unit)
    return torch.cat(out).cpu().numpy()

def int_cp(raw_sum: np.ndarray, scale: int) -> np.ndarray:
    return np.trunc(raw_sum * scale / (255 * 64))

def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40, 40)))

def ece_10(probs, targets):
    bins = np.linspace(0, 1, 11)
    ece = 0.0
    n = len(probs)
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (probs >= lo) & (probs < hi if hi < 1.0 else probs <= hi)
        if m.any():
            ece += m.sum() / n * abs(probs[m].mean() - targets[m].mean())
    return float(ece)

def defender_king_center_dist(fen: str, stronger_is_stm: bool) -> int:
    board, stm = fen.split()[:2]
    # Locate both kings
    wk = bk = None
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit(): f += int(c)
            else:
                if c == "K": wk = (f, 7 - r)
                elif c == "k": bk = (f, 7 - r)
                f += 1
    # Determine stronger color by piece count excluding kings
    wc = sum(1 for c in board if c in "QRBNP")
    bc = sum(1 for c in board if c in "qrbnp")
    def_k = bk if wc > bc else wk
    f, r = def_k
    return int(round(max(3.5 - f, f - 3.5) + max(3.5 - r, r - 3.5)))  # Manhattan*2 approx, monotone with center dist

def spearman(x, y):
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    rx = np.argsort(np.argsort(x)).astype(np.float64)
    ry = np.argsort(np.argsort(y)).astype(np.float64)
    return float(np.corrcoef(rx, ry)[0, 1])

def ordering_stats(scores, wdl_arr):
    # wdl_arr: 2=win, 1/0/-1=draw (50-move), -2=loss
    s = np.asarray(scores, dtype=np.float64)
    w = np.asarray([1 if x == 2 else (-1 if x == -2 else 0) for x in wdl_arr])
    pred = np.where(s > 100, 1, np.where(s < -100, -1, 0))
    acc = float((pred == w).mean()) if len(w) else None
    sw, sd, sl = s[w == 1], s[w == 0], s[w == -1]
    def pair_ok(a, b):
        if len(a) == 0 or len(b) == 0: return None
        # exact fraction a > b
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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-name", required=True)
    ap.add_argument("--raw-bin", type=pathlib.Path)
    ap.add_argument("--quant-bin", type=pathlib.Path, required=True)
    ap.add_argument("--scale", type=int, required=True)
    ap.add_argument("--holdout-bf", type=pathlib.Path, required=True)
    ap.add_argument("--hold-classical", type=pathlib.Path, required=True)
    ap.add_argument("--reserved-dir", type=pathlib.Path, required=True)
    ap.add_argument("--sensitivity-json", type=pathlib.Path)
    ap.add_argument("--recovered-local-json", type=pathlib.Path)
    ap.add_argument("--out-json", type=pathlib.Path, required=True)
    args = ap.parse_args()

    q = load_quantised(args.quant_bin)
    res = {"arm": args.arm_name, "scale": args.scale, "quant_bin": str(args.quant_bin)}

    # 1. V-general (1,000,000 holdout.bf)
    us_h, th_h, sc_h = bf_records(args.holdout_bf, 1_000_000)
    t_h = sig(sc_h / 400.0)
    q_raw_h = eval_outputs(q, us_h, th_h, 255, 1.0)
    q_400_h = q_raw_h * 400.0 / (255 * 64)
    q_cal_h = int_cp(q_raw_h, args.scale)
    vg = {
        "n": int(len(t_h)),
        "int_loss_raw400": round(float(((sig(q_400_h / 400.0) - t_h) ** 2).mean()), 6),
        "int_loss_cal": round(float(((sig(q_cal_h / 400.0) - t_h) ** 2).mean()), 6),
        "ece10_raw400": round(ece_10(sig(q_400_h / 400.0), t_h), 6),
        "ece10_cal": round(ece_10(sig(q_cal_h / 400.0), t_h), 6),
        "corr_cal": round(float(np.corrcoef(q_cal_h, np.clip(sc_h, -1500, 1500))[0, 1]), 4),
    }
    if args.raw_bin and args.raw_bin.exists():
        f_out = eval_outputs(load_raw(args.raw_bin), us_h, th_h, 1, 1.0)
        vg["float_loss"] = round(float(((sig(f_out) - t_h) ** 2).mean()), 6)
        vg["float_int_cp_mae"] = round(float(np.abs(400.0 * f_out - q_400_h).mean()), 2)
    res["v_general"] = vg

    # 2. H3 scale study on first 200,000 holdout rows against Classical
    classical = np.full(200_000, np.nan)
    for line in args.hold_classical.read_text().splitlines():
        if not line.strip(): continue
        i, v = line.split("\t")
        classical[int(i)] = int(v)
    assert not np.isnan(classical).any()
    net_200 = q_cal_h[:200_000]
    bands = [(100, 300), (300, 600), (600, 1000), (1000, 2000), (2000, 4000), (4000, 100000)]
    h3 = {}
    for lo, hi in bands:
        m = (np.abs(classical) >= lo) & (np.abs(classical) < hi)
        if m.any():
            ratio = np.abs(net_200[m]) / np.abs(classical[m])
            h3[f"{lo}_{hi}"] = {
                "n": int(m.sum()),
                "median_abs_ratio": round(float(np.median(ratio)), 4),
                "mean_signed_diff": round(float(np.mean(net_200[m] * np.sign(classical[m]) - np.abs(classical[m]))), 1),
                "abs_err_median": round(float(np.median(np.abs(net_200[m] - classical[m]))), 1),
            }
    res["h3_scale_by_band"] = h3

    # 3. V-endgame
    eg_rows = [json.loads(l) for l in (args.reserved_dir / "v-endgame.jsonl").read_text().splitlines() if l.strip()]
    us_e, th_e = fens_to_indices([r["fen"] for r in eg_rows])
    s_e_raw = eval_outputs(q, us_e, th_e, 255, 1.0)
    s_e_cal = int_cp(s_e_raw, args.scale)
    s_e_400 = int_cp(s_e_raw, 400)
    sens = json.loads(args.sensitivity_json.read_text()) if args.sensitivity_json else {}
    eg_d8_dirty = set(sens.get("v_endgame_d8_dirty_ids", []))
    eg_1p_dirty = set(sens.get("v_endgame_1ply_dirty_ids", []))
    eg_out = {"overall_cal": ordering_stats(s_e_cal, [r["wdl"] for r in eg_rows]),
              "overall_raw400": ordering_stats(s_e_400, [r["wdl"] for r in eg_rows]),
              "by_class": {}}
    if eg_d8_dirty:
        idx = [i for i, r in enumerate(eg_rows) if r["id"] not in eg_d8_dirty]
        eg_out["d8_clean_cal"] = ordering_stats(s_e_cal[idx], [eg_rows[i]["wdl"] for i in idx])
    if eg_1p_dirty:
        idx = [i for i, r in enumerate(eg_rows) if r["id"] not in eg_1p_dirty]
        eg_out["clean_1ply_cal"] = ordering_stats(s_e_cal[idx], [eg_rows[i]["wdl"] for i in idx])
    for cls in sorted({r["class"] for r in eg_rows}):
        idx = [i for i, r in enumerate(eg_rows) if r["class"] == cls]
        eg_out["by_class"][cls] = ordering_stats(s_e_cal[idx], [eg_rows[i]["wdl"] for i in idx])
    # Bare-king edge-distance Spearman rho (attacker-to-move non-draw rows)
    bk_rho = {}
    for cls in ("KQK", "KRK", "KBBK", "KBNK"):
        idx = [i for i, r in enumerate(eg_rows) if r["class"] == cls and r["stronger_to_move"] and r["wdl"] == 2]
        if idx:
            dists = [defender_king_center_dist(eg_rows[i]["fen"], True) for i in idx]
            bk_rho[cls] = {"n": len(idx), "spearman_edge_rho": round(spearman(dists, s_e_cal[idx]), 4) if spearman(dists, s_e_cal[idx]) is not None else None}
    eg_out["bare_king_edge_rho"] = bk_rho
    res["v_endgame"] = eg_out

    # 4. V-mates (attacker & defender NEVER pooled; M5 vs M6+ disaggregated)
    vm_rows = [json.loads(l) for l in (args.reserved_dir / "v-mates.jsonl").read_text().splitlines() if l.strip()]
    us_m, th_m = fens_to_indices([r["fen"] for r in vm_rows])
    s_m_cal = int_cp(eval_outputs(q, us_m, th_m, 255, 1.0), args.scale)
    def mate_group(indices, sign):
        sc = s_m_cal[indices] * sign
        return {
            "n": int(len(sc)),
            "mean_signed_cp": round(float(sc.mean()), 1),
            "median_signed_cp": round(float(np.median(sc)), 1),
            "frac_gt_0": round(float((sc > 0).mean()), 4),
            "frac_gt_200": round(float((sc > 200).mean()), 4),
            "frac_gt_400": round(float((sc > 400).mean()), 4),
            "frac_gt_800": round(float((sc > 800).mean()), 4),
            "frac_gt_1600": round(float((sc > 1600).mean()), 4),
        }
    vm_out = {"attacker": {}, "defender": {}}
    for role, sign in (("attacker", 1), ("defender", -1)):
        r_idx = [i for i, r in enumerate(vm_rows) if r["role"] == role]
        vm_out[role]["all"] = mate_group(r_idx, sign)
        buckets = {}
        for i in r_idx:
            r = vm_rows[i]
            if role == "attacker":
                plies = len(r["solution_uci"])
                true_m = (plies + 1) // 2
                tag = f"M{true_m}" if true_m <= 5 else "M6plus"
            else:
                # Pair with same puzzle's attacker depth
                md = r["mate_in_against"] + 1
                tag = f"tag_mateIn{md}"
            buckets.setdefault(tag, []).append(i)
        for tag in sorted(buckets):
            vm_out[role][tag] = mate_group(buckets[tag], sign)
    res["v_mates"] = vm_out

    # 5. V-defence (tb_draw and tactical_refutation NEVER pooled; subgroups disaggregated)
    vd_rows = [json.loads(l) for l in (args.reserved_dir / "v-defence.jsonl").read_text().splitlines() if l.strip()]
    us_d, th_d = fens_to_indices([r["fen"] for r in vd_rows])
    s_d_cal = int_cp(eval_outputs(q, us_d, th_d, 255, 1.0), args.scale)
    tb_idx = [i for i, r in enumerate(vd_rows) if r["class"] != "tactical_refutation"]
    tac_idx = [i for i, r in enumerate(vd_rows) if r["class"] == "tactical_refutation"]
    def draw_stats(idxs):
        sc = np.abs(s_d_cal[idxs])
        return {
            "n": int(len(sc)),
            "mean_abs_cp": round(float(sc.mean()), 1),
            "median_abs_cp": round(float(np.median(sc)), 1),
            "frac_abs_le_100": round(float((sc <= 100).mean()), 4),
            "frac_abs_le_200": round(float((sc <= 200).mean()), 4),
            "frac_abs_ge_400": round(float((sc >= 400).mean()), 4),
        }
    def_out = {"tb_draw_all": draw_stats(tb_idx), "tb_draw_by_class": {}}
    vd_d8_dirty = set(sens.get("v_defence_d8_dirty_ids", []))
    if vd_d8_dirty:
        clean_tb = [i for i in tb_idx if vd_rows[i]["id"] not in vd_d8_dirty]
        def_out["tb_draw_d8_clean"] = draw_stats(clean_tb)
    for cls in sorted({vd_rows[i]["class"] for i in tb_idx}):
        cidx = [i for i in tb_idx if vd_rows[i]["class"] == cls]
        def_out["tb_draw_by_class"][cls] = draw_stats(cidx)
    # Subgroup disaggregation for KBPK_wrong_draw (wrong vs right bishop color) and KQKP_draw (7th vs 2nd rank)
    def kbpk_is_wrong(fen):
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
    def kqkp_is_7th(fen):
        board = fen.split()[0]
        for r, row in enumerate(board.split("/")):
            for c in row:
                if c == "P": return (7 - r) == 6
                if c == "p": return (7 - r) == 1
        return False
    kb_w = [i for i in tb_idx if vd_rows[i]["class"] == "KBPK_wrong_draw" and kbpk_is_wrong(vd_rows[i]["fen"])]
    kb_r = [i for i in tb_idx if vd_rows[i]["class"] == "KBPK_wrong_draw" and not kbpk_is_wrong(vd_rows[i]["fen"])]
    kq_7 = [i for i in tb_idx if vd_rows[i]["class"] == "KQKP_draw" and kqkp_is_7th(vd_rows[i]["fen"])]
    kq_2 = [i for i in tb_idx if vd_rows[i]["class"] == "KQKP_draw" and not kqkp_is_7th(vd_rows[i]["fen"])]
    def_out["subgroups"] = {
        "KBPK_wrong_color": draw_stats(kb_w),
        "KBPK_right_color": draw_stats(kb_r),
        "KQKP_7th_rank": draw_stats(kq_7),
        "KQKP_2nd_rank": draw_stats(kq_2),
    }
    def tac_stats(idxs):
        sc = s_d_cal[idxs]
        return {
            "n": int(len(sc)),
            "mean_cp": round(float(sc.mean()), 1),
            "median_cp": round(float(np.median(sc)), 1),
            "frac_gt_0": round(float((sc > 0).mean()), 4),
            "frac_gt_200": round(float((sc > 200).mean()), 4),
            "frac_gt_400": round(float((sc > 400).mean()), 4),
        }
    def_out["tactical_refutation"] = {
        "all": tac_stats(tac_idx),
        "blunder_was_check": tac_stats([i for i in tac_idx if vd_rows[i]["blunder_was_check"]]),
        "blunder_was_capture_only": tac_stats([i for i in tac_idx if vd_rows[i]["blunder_was_capture"] and not vd_rows[i]["blunder_was_check"]]),
    }
    res["v_defence"] = def_out

    # 6. Optional redacted summary on local recovered_114 (prints ZERO FENs)
    if args.recovered_local_json and args.recovered_local_json.exists():
        rec = json.loads(args.recovered_local_json.read_text())["entries"]
        syz_entries = [e for e in rec if e["proven_theoretical"]]
        us_r, th_r = fens_to_indices([e["fen_original"] for e in syz_entries])
        s_r = int_cp(eval_outputs(q, us_r, th_r, 255, 1.0), args.scale)
        res["recovered_114_syzygy49_diagnostic"] = ordering_stats(s_r, [e["wdl"] for e in syz_entries])

    args.out_json.write_text(json.dumps(res, indent=2) + "\n")
    print(f"[{args.arm_name}] scale={args.scale} V-gen(raw400={vg['int_loss_raw400']}, cal={vg['int_loss_cal']}) "
          f"V-eg(acc={eg_out['overall_cal']['acc_100cp']}, w>d={eg_out['overall_cal']['auc_w_gt_d']}, d>l={eg_out['overall_cal']['auc_d_gt_l']}) "
          f"V-mates(A>0={vm_out['attacker']['all']['frac_gt_0']}, D<0={vm_out['defender']['all']['frac_gt_0']}) "
          f"V-def(tb<=100={def_out['tb_draw_all']['frac_abs_le_100']}, tac>0={def_out['tactical_refutation']['all']['frac_gt_0']})")

if __name__ == "__main__":
    main()
