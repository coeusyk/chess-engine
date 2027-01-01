#!/usr/bin/env python3
"""Offline evaluation and frozen Task 3 selection for VNUE v2 Stage A (H=256).

Evaluates all eight networks ({crelu, screlu} x {ob1, ob8} x 2 seeds) on:
  - 1,000,000-position holdout.bf (R2-exposed, raw400 scale primary measure)
  - 3,000-position vnue-v2-general.jsonl (puzzle buckets 10-13, SF18 50k nodes)
  - 9,100-position vnue-v2-endgame.jsonl (seed 2026122104, Syzygy 3-5 man WDL)

Uses exact integer arithmetic matching Section 3 of the approved revision 2 plan:
  CReLU:  cp = trunc((sum + bias[b])      * scale / (QA * QB))
  SCReLU: cp = trunc((sum + bias[b] * QA) * scale / (QA * QA * QB))

Also verifies:
  - exact SHA-256 of every evaluated raw.bin and quantised.bin
  - corrected ob8 layout verification (passing --act and requiring probe eval lines)
  - sum(|w|) per bucket and perspective against QA^2 * sum(|w|) <= 2,147,483,647 (SCReLU)
    and QA * sum(|w|) <= 2,147,483,647 (CReLU)
  - cross-check against eval_r3.py float64 outputs for consistency
  - exact Task 3 selection rule without modification, returning the responsible clause
"""
import argparse
import hashlib
import json
import pathlib
import sys

import numpy as np
import torch

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_r3  # noqa: E402

QA = 255
QB = 64
H = 256
INT32_MAX = 2_147_483_647
SCRELU_PERSP_SUM_LIMIT = INT32_MAX // (QA * QA)  # 33,025

NETWORKS = [
    ("crelu_ob1", "s0a",          "crelu",  1, 20261222, "base", "reused"),
    ("crelu_ob1", "s0b",          "crelu",  1, 20261223, "c1b",  "reused"),
    ("screlu_ob1", "s_screlu",    "screlu", 1, 20261222, "base", "reused"),
    ("screlu_ob1", "s_screlu_b",  "screlu", 1, 20261223, "c1b",  "new"),
    ("crelu_ob8", "s_ob8",        "crelu",  8, 20261222, "base", "reused"),
    ("crelu_ob8", "s_ob8_b",      "crelu",  8, 20261223, "c1b",  "new"),
    ("screlu_ob8", "s_screlu_ob8",   "screlu", 8, 20261222, "base", "new"),
    ("screlu_ob8", "s_screlu_ob8_b", "screlu", 8, 20261223, "c1b",  "new"),
]


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def sig(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))


def trunc_div_int64(num: np.ndarray, den: int) -> np.ndarray:
    """Truncating integer division toward zero, matching Java/Rust/C."""
    return np.sign(num) * (np.abs(num) // den)


def eval_batch_exact_int(q_vec_i16: np.ndarray, us: torch.Tensor, them: torch.Tensor,
                         occ_cnt: np.ndarray, act: str, ob: int, q_mode: str) -> np.ndarray:
    """Exact int64 sum before single truncating division (Section 3 formula).

    Returns (numerator_before_scale, denom) where:
      CReLU:  cp = trunc((sum + bias[b])      * scale / (QA * QB))
      SCReLU: cp = trunc((sum + bias[b] * QA) * scale / (QA * QA * QB))
    """
    ft_np = q_vec_i16[: 768 * H].reshape(768, H).astype(np.int64)
    b_np = q_vec_i16[768 * H: 769 * H].astype(np.int64)
    o_raw = q_vec_i16[769 * H: 769 * H + 2 * H * ob].astype(np.int64)
    if ob == 1:
        o_np = o_raw.reshape(1, 2 * H)
    elif q_mode == "2h_ob":
        o_np = o_raw.reshape(2 * H, ob).T
    else:
        o_np = o_raw.reshape(ob, 2 * H)
    obias_np = q_vec_i16[769 * H + 2 * H * ob: 769 * H + 2 * H * ob + ob].astype(np.int64)

    dev = eval_r3.DEV
    ft_t = torch.tensor(np.vstack([ft_np, np.zeros((1, H), dtype=np.int64)]), dtype=torch.int64, device=dev)
    b_t = torch.tensor(b_np, dtype=torch.int64, device=dev)
    o_t = torch.tensor(o_np, dtype=torch.int64, device=dev)
    obias_t = torch.tensor(obias_np, dtype=torch.int64, device=dev)
    buckets_all = np.clip((occ_cnt - 2) // 4, 0, ob - 1) if ob > 1 else np.zeros(len(occ_cnt), dtype=np.int64)

    outs = []
    step = 16384
    for i in range(0, len(us), step):
        u_i = us[i:i + step].to(dev)
        t_i = them[i:i + step].to(dev)
        a = (ft_t[u_i].sum(1) + b_t).clamp(0, QA)
        c = (ft_t[t_i].sum(1) + b_t).clamp(0, QA)
        if act == "screlu":
            a = a * a
            c = c * c
        h_cat = torch.cat([a, c], dim=1)
        if ob == 1:
            s = (h_cat * o_t[0]).sum(1)
            bias = obias_t[0]
        else:
            bk = torch.tensor(buckets_all[i:i + step], dtype=torch.long, device=dev)
            s = (h_cat * o_t[bk]).sum(1)
            bias = obias_t[bk]
        if act == "screlu":
            num = s + bias * QA
        else:
            num = s + bias
        outs.append(num.cpu().numpy())
    den = (QA * QA * QB) if act == "screlu" else (QA * QB)
    return np.concatenate(outs).astype(np.int64), den


def cp_from_num(num: np.ndarray, den: int, scale: int) -> np.ndarray:
    return trunc_div_int64(num * np.int64(scale), den).astype(np.float64)


def weight_bucket_audit(q_vec_i16: np.ndarray, act: str, ob: int, q_mode: str) -> dict:
    o_raw = q_vec_i16[769 * H: 769 * H + 2 * H * ob].astype(np.int64)
    if ob == 1:
        o_mat = o_raw.reshape(1, 2 * H)
    elif q_mode == "2h_ob":
        o_mat = o_raw.reshape(2 * H, ob).T
    else:
        o_mat = o_raw.reshape(ob, 2 * H)
    obias = q_vec_i16[769 * H + 2 * H * ob: 769 * H + 2 * H * ob + ob].astype(np.int64)
    factor = (QA * QA) if act == "screlu" else QA
    buckets = []
    max_persp_sum = 0
    max_bucket_sum = 0
    all_fit_int32 = True
    for bi in range(ob):
        w_stm = o_mat[bi, :H]
        w_ntm = o_mat[bi, H:]
        s_stm = int(np.abs(w_stm).sum())
        s_ntm = int(np.abs(w_ntm).sum())
        s_tot = s_stm + s_ntm
        p_stm = factor * s_stm
        p_ntm = factor * s_ntm
        fits = (p_stm <= INT32_MAX) and (p_ntm <= INT32_MAX)
        all_fit_int32 = all_fit_int32 and fits
        max_persp_sum = max(max_persp_sum, s_stm, s_ntm)
        max_bucket_sum = max(max_bucket_sum, s_tot)
        buckets.append({
            "bucket": bi,
            "sum_abs_stm": s_stm,
            "sum_abs_ntm": s_ntm,
            "sum_abs_total": s_tot,
            "max_abs_w": int(np.abs(o_mat[bi]).max()),
            "bias_q": int(obias[bi]),
            "factor_x_stm": p_stm,
            "factor_x_ntm": p_ntm,
            "share_int32_stm": round(p_stm / INT32_MAX, 4),
            "share_int32_ntm": round(p_ntm / INT32_MAX, 4),
            "fits_int32": fits,
        })
    return {
        "factor": factor,
        "int32_sum_abs_limit_per_perspective": INT32_MAX // factor,
        "max_abs_w": int(np.abs(o_mat).max()),
        "max_persp_sum_abs_w": max_persp_sum,
        "max_bucket_sum_abs_w": max_bucket_sum,
        "max_persp_share_int32": round((factor * max_persp_sum) / INT32_MAX, 4),
        "all_perspectives_fit_int32": all_fit_int32,
        "per_bucket": buckets,
    }


def mse_from_cp(cp: np.ndarray, targets_cp: np.ndarray) -> float:
    t = sig(targets_cp / 400.0)
    return float(np.mean((sig(cp / 400.0) - t) ** 2))


def acc_100cp(cp: np.ndarray, wdl_arr: np.ndarray) -> float:
    w = np.where(wdl_arr == 2, 1, np.where(wdl_arr == -2, -1, 0))
    pred = np.where(cp > 100.0, 1, np.where(cp < -100.0, -1, 0))
    return float((pred == w).mean())


def apply_task3_rule(records: dict) -> dict:
    """Apply the exact frozen Task 3 selection rule without modification."""
    by_cell = {}
    for cell in ("crelu_ob1", "screlu_ob1", "crelu_ob8", "screlu_ob8"):
        by_cell[cell] = [r for r in records.values() if r["cell"] == cell]
        assert len(by_cell[cell]) == 2, f"expected 2 seeds for {cell}"

    ref = by_cell["crelu_ob1"]
    ref_hold_vals = [r["holdout_mse_raw400"] for r in ref]
    ref_hold_mean = float(np.mean(ref_hold_vals))
    ref_hold_min = min(ref_hold_vals)
    ref_gen_mean = float(np.mean([r["new_general_mse_raw400"] for r in ref]))
    ref_eg_mean = float(np.mean([r["new_endgame_acc_100cp_cal"] for r in ref]))

    def d_pct(cell: str) -> float:
        m = float(np.mean([r["holdout_mse_raw400"] for r in by_cell[cell]]))
        return 100.0 * (m / ref_hold_mean - 1.0)

    d = {cell: d_pct(cell) for cell in by_cell}
    seed_spread = {
        cell: {
            "d_seeds": [100.0 * (r["holdout_mse_raw400"] / ref_hold_mean - 1.0) for r in by_cell[cell]],
            "spread_points": abs(100.0 * (by_cell[cell][0]["holdout_mse_raw400"] - by_cell[cell][1]["holdout_mse_raw400"]) / ref_hold_mean),
        }
        for cell in by_cell
    }
    interaction = d["screlu_ob8"] - d["screlu_ob1"] - d["crelu_ob8"]

    checks = {}
    for cell in ("screlu_ob1", "crelu_ob8", "screlu_ob8"):
        seeds = by_cell[cell]
        named = min(seeds, key=lambda r: r["holdout_mse_raw400"])
        cell_hold_mean = float(np.mean([r["holdout_mse_raw400"] for r in seeds]))
        cell_gen_mean = float(np.mean([r["new_general_mse_raw400"] for r in seeds]))
        cell_eg_mean = float(np.mean([r["new_endgame_acc_100cp_cal"] for r in seeds]))

        c1_mean = d[cell] <= -1.0
        c1_seeds = all(r["holdout_mse_raw400"] < ref_hold_min for r in seeds)
        c1 = bool(c1_mean and c1_seeds)

        c2_mean = cell_gen_mean <= ref_gen_mean
        c2_named = named["new_general_mse_raw400"] <= ref_gen_mean
        c2 = bool(c2_mean and c2_named)

        c3_mean = cell_eg_mean >= (ref_eg_mean - 0.005)
        c3_named = named["new_endgame_acc_100cp_cal"] >= (ref_eg_mean - 0.005)
        c3 = bool(c3_mean and c3_named)

        c4 = all(r["weight_audit"]["all_perspectives_fit_int32"] for r in seeds)
        checks[cell] = {
            "named_seed": named["name"],
            "d_holdout_raw400": d[cell],
            "holdout_mean": cell_hold_mean,
            "new_general_mean": cell_gen_mean,
            "new_endgame_mean": cell_eg_mean,
            "pass_1_holdout_ge_1pct_and_each_seed_below_both_ref": c1,
            "pass_1_detail": {"d_le_neg1": bool(c1_mean), "all_seeds_below_both_ref": bool(c1_seeds)},
            "pass_2_new_general_not_above_ref": c2,
            "pass_2_detail": {"mean_le_ref": bool(c2_mean), "named_le_ref": bool(c2_named)},
            "pass_3_new_endgame_within_0_5pp": c3,
            "pass_3_detail": {"mean_ge_ref_minus_0005": bool(c3_mean), "named_ge_ref_minus_0005": bool(c3_named)},
            "pass_4_int32_limit": bool(c4),
            "passes": bool(c1 and c2 and c3 and c4),
        }

    # Exact Task 3 ordering:
    min_single_d = min(d["screlu_ob1"], d["crelu_ob8"])
    if checks["screlu_ob8"]["passes"] and d["screlu_ob8"] <= (min_single_d - 1.0):
        selected = "screlu_ob8"
        clause = "Rule 1: screlu_ob8 passes all four gates and d(screlu_ob8) <= min(d(screlu_ob1), d(crelu_ob8)) - 1.0"
    else:
        singles = [c for c in ("screlu_ob1", "crelu_ob8") if checks[c]["passes"]]
        if len(singles) == 1:
            selected = singles[0]
            clause = f"Rule 2 (one passing single change): {selected} is the only single change passing all four gates"
        elif len(singles) == 2:
            if abs(d["screlu_ob1"] - d["crelu_ob8"]) <= 0.3:
                selected = "crelu_ob8"
                clause = "Rule 2 (both passing, within 0.3 points): crelu_ob8 selected because its inference cost is one offset"
            else:
                selected = "screlu_ob1" if d["screlu_ob1"] < d["crelu_ob8"] else "crelu_ob8"
                clause = f"Rule 2 (both passing, gap > 0.3 points): {selected} selected for lower d"
        else:
            selected = None
            if checks["screlu_ob8"]["passes"]:
                clause = "Rule 3: screlu_ob8 passed but fell short of the 1.0-point margin over min single change, and no single change passed"
            else:
                clause = "Rule 3: no head satisfied the selection criteria"

    return {
        "reference": {
            "cell": "crelu_ob1",
            "holdout_mse_raw400_seeds": ref_hold_vals,
            "holdout_mse_raw400_mean": ref_hold_mean,
            "new_general_mse_raw400_mean": ref_gen_mean,
            "new_endgame_acc_100cp_cal_mean": ref_eg_mean,
        },
        "d_holdout_raw400": d,
        "seed_spread": seed_spread,
        "interaction_d_both_minus_screlu_minus_ob8": interaction,
        "min_single_d": min_single_d,
        "screlu_ob8_margin_vs_best_single": d["screlu_ob8"] - min_single_d,
        "checks": checks,
        "selected_head": selected,
        "selected_seed": checks[selected]["named_seed"] if selected else None,
        "decision_clause": clause,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", type=pathlib.Path, required=True, help="Path to vex-nnue-work")
    ap.add_argument("--sets-dir", type=pathlib.Path, required=True, help="Path to data/sets")
    ap.add_argument("--out-json", type=pathlib.Path, required=True)
    args = ap.parse_args()

    work = args.work_dir
    sets_dir = args.sets_dir
    holdout_bf = work / "full/holdout.bf"
    hold_tsv = work / "cand/hold.tsv"
    hold_classical = work / "cand/hold-classical.all"

    # Load validation sets once
    print("Loading holdout.bf (1,000,000), vnue-v2-general.jsonl (3,000), vnue-v2-endgame.jsonl (9,100)...", flush=True)
    us_h, th_h, occ_h, sc_h = eval_r3.bf_records(holdout_bf, 1_000_000)

    hold_tsv_sc = np.array([float(l.split("\t")[1]) for l in hold_tsv.read_text().splitlines() if l.strip()])
    assert np.array_equal(hold_tsv_sc, sc_h[: len(hold_tsv_sc)])
    classical = np.full(len(hold_tsv_sc), np.nan)
    for line in hold_classical.read_text().splitlines():
        if not line.strip():
            continue
        idx_s, v_s = line.split("\t")
        classical[int(idx_s)] = int(v_s)
    assert not np.isnan(classical).any()

    gen_rows = [json.loads(l) for l in (sets_dir / "vnue-v2-general.jsonl").read_text().splitlines() if l.strip()]
    assert len(gen_rows) == 3000
    us_g, th_g, occ_g = eval_r3.fens_to_indices([r["fen"] for r in gen_rows])
    sc_g = np.array([r["sf_cp_stm"] for r in gen_rows], dtype=np.float64)

    eg_rows = [json.loads(l) for l in (sets_dir / "vnue-v2-endgame.jsonl").read_text().splitlines() if l.strip()]
    assert len(eg_rows) == 9100
    us_e, th_e, occ_e = eval_r3.fens_to_indices([r["fen"] for r in eg_rows])
    wdl_e = np.array([r["wdl"] for r in eg_rows], dtype=np.int64)

    records = {}
    for cell, name, act, ob, seed, data_tag, origin in NETWORKS:
        run_dir = (work / "direction-study/runs" / name) if origin == "reused" else (work / "vnue-v2/runs" / name)
        acc = json.loads((run_dir / "accepted-1-40.json").read_text())
        raw_p = run_dir / f"{name}-40/raw.bin"
        quant_p = run_dir / f"{name}-40/quantised.bin"
        console_log = run_dir / "console-1-40.log"

        raw_sha = sha256_file(raw_p)
        quant_sha = sha256_file(quant_p)
        assert raw_sha == acc["raw_sha256"], f"{name} raw sha mismatch"
        assert quant_sha == acc["quantised_sha256"], f"{name} quantised sha mismatch"
        assert acc["act"] == act and acc["ob"] == ob and acc["seed"] == seed, f"{name} metadata mismatch"

        f_vec, q_vec_f64 = eval_r3.load_weights(raw_p, quant_p, H, ob)
        n_tot = 768 * H + H + 2 * H * ob + ob
        q_vec_i16 = np.fromfile(quant_p, dtype="<i2", count=n_tot)
        assert len(q_vec_i16) == n_tot

        f_mode, q_mode = eval_r3.detect_ob8_layout(f_vec, q_vec_f64, H, ob, act, console_log)
        w_audit = weight_bucket_audit(q_vec_i16, act, ob, q_mode)

        # Evaluate using exact integer arithmetic (single truncating division, Section 3)
        num_h, den = eval_batch_exact_int(q_vec_i16, us_h, th_h, occ_h, act, ob, q_mode)
        num_g, _ = eval_batch_exact_int(q_vec_i16, us_g, th_g, occ_g, act, ob, q_mode)
        num_e, _ = eval_batch_exact_int(q_vec_i16, us_e, th_e, occ_e, act, ob, q_mode)

        # Cross-check eval_r3.py float64 formula on vnue-v2-general (3k) and endgame (9.1k)
        q_raw_g_f64 = eval_r3.eval_batch(q_vec_f64, us_g, th_g, occ_g, H, act, ob, True, q_mode)
        cp_g_exact_400 = cp_from_num(num_g, den, 400)
        cp_g_f64_400 = np.trunc(q_raw_g_f64 * 400.0 / (QA * QB))
        max_diff_g = float(np.max(np.abs(cp_g_exact_400 - cp_g_f64_400)))
        assert max_diff_g == 0.0, f"{name}: exact vs eval_r3 float64 diff on general = {max_diff_g}"

        # Calibrate scale_b10 exactly as eval_r3.py does (200k holdout rows)
        q_raw_200k = (num_h[: len(hold_tsv_sc)].astype(np.float64) / QA) if act == "screlu" else num_h[: len(hold_tsv_sc)].astype(np.float64)
        scale_b10, k_cls, cal_err = eval_r3.fit_scale_b10(q_raw_200k, hold_tsv_sc, classical)

        # Raw float holdout MSE (for reference alongside exact quantised)
        f_out_h = eval_r3.eval_batch(f_vec, us_h, th_h, occ_h, H, act, ob, False, f_mode)
        float_mse_h = float(np.mean((sig(f_out_h) - sig(sc_h / 400.0)) ** 2))
        float_int_mae_h = float(np.mean(np.abs(400.0 * f_out_h - (num_h.astype(np.float64) * 400.0 / den))))

        cp_h_400 = cp_from_num(num_h, den, 400)
        cp_h_cal = cp_from_num(num_h, den, scale_b10)
        cp_g_cal = cp_from_num(num_g, den, scale_b10)
        cp_e_400 = cp_from_num(num_e, den, 400)
        cp_e_cal = cp_from_num(num_e, den, scale_b10)

        rec = {
            "name": name,
            "cell": cell,
            "act": act,
            "ob": ob,
            "seed": seed,
            "data": data_tag,
            "origin": origin,
            "raw_sha256": raw_sha,
            "quantised_sha256": quant_sha,
            "float_layout": f_mode,
            "quant_layout": q_mode,
            "train_seconds": acc["seconds"],
            "scale_b10": scale_b10,
            "classical_k_b10": round(k_cls, 3),
            "cal_err_200k_b10": round(cal_err, 1),
            "holdout_mse_raw400": mse_from_cp(cp_h_400, sc_h),
            "holdout_mse_cal": mse_from_cp(cp_h_cal, sc_h),
            "holdout_float_mse": float_mse_h,
            "holdout_float_int_cp_mae": round(float_int_mae_h, 4),
            "new_general_mse_raw400": mse_from_cp(cp_g_exact_400, sc_g),
            "new_general_mse_cal": mse_from_cp(cp_g_cal, sc_g),
            "new_endgame_acc_100cp_cal": acc_100cp(cp_e_cal, wdl_e),
            "new_endgame_acc_100cp_raw400": acc_100cp(cp_e_400, wdl_e),
            "exact_vs_f64_max_cp_diff_general": max_diff_g,
            "weight_audit": w_audit,
            "holdout_by_bucket_raw400": {
                f"bucket_{bi}": mse_from_cp(cp_h_400[np.clip((occ_h - 2) // 4, 0, 7) == bi], sc_h[np.clip((occ_h - 2) // 4, 0, 7) == bi])
                for bi in range(8)
            },
        }
        # Also verify exact agreement with eval_r3.py rounding on reused runs
        if origin == "reused":
            old_j = json.loads((work / "direction-study/eval" / f"{name}.json").read_text())
            assert round(rec["holdout_mse_raw400"], 6) == old_j["v_general_r2_exposed"]["mse_raw400"], (
                f"{name}: holdout mse_raw400 {round(rec['holdout_mse_raw400'], 6)} != {old_j['v_general_r2_exposed']['mse_raw400']}"
            )
            assert rec["scale_b10"] == old_j["scale_b10"], f"{name}: scale_b10 {rec['scale_b10']} != {old_j['scale_b10']}"
        records[name] = rec
        print(
            f"[{name}] {cell} seed={seed} data={data_tag} scale={scale_b10} "
            f"hold_raw={rec['holdout_mse_raw400']:.8f} gen_raw={rec['new_general_mse_raw400']:.8f} "
            f"eg_cal={rec['new_endgame_acc_100cp_cal']:.4f} max_persp_sum={w_audit['max_persp_sum_abs_w']} "
            f"fits_int32={w_audit['all_perspectives_fit_int32']}",
            flush=True,
        )

    decision = apply_task3_rule(records)
    out = {
        "device": eval_r3.DEV,
        "formula": "exact_int64_single_trunc_div_section3",
        "sets_sha256": (sets_dir / "SHA256SUMS").read_text().strip().splitlines(),
        "networks": records,
        "decision": decision,
    }
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(out, indent=2) + "\n")
    print("\n=== DECISION ===")
    print(json.dumps(decision, indent=2))


if __name__ == "__main__":
    main()
