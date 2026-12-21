#!/usr/bin/env python3
"""Paired statistics (exact two-sided McNemar + paired bootstrap 95% CIs) and
deterministic evaluation of the pre-registered R3 triggers:
  - conditional S_tm11_soft (vs R2 TM and C1 on V3-defence / V3-mates)
  - S512_mix dataset selection (strictly among scratch H=256 arms!)
  - conditional S1024_base holdout loss trigger (paired with bench 13 timing check)

Run with ../chess-engine/trainer/.venv/bin/python
"""
import argparse
import json
import math
import pathlib

import numpy as np

QA, QB = 255, 64

def sig(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))

def exact_mcnemar(a_ok: np.ndarray, b_ok: np.ndarray):
    a_only = int((a_ok & ~b_ok).sum())
    b_only = int((~a_ok & b_ok).sum())
    n = a_only + b_only
    if n == 0:
        return a_only, b_only, 0, 1.0
    k = min(a_only, b_only)
    # exact binomial two-sided tail in log-space (avoids int->float overflow when n > 1024)
    log_half_n = (1 - n) * math.log(2.0)
    lg_n1 = math.lgamma(n + 1)
    p = sum(math.exp(lg_n1 - math.lgamma(i + 1) - math.lgamma(n - i + 1) + log_half_n) for i in range(k + 1))
    return a_only, b_only, b_only - a_only, min(1.0, p)

def paired_boot_ci(diff_vec: np.ndarray, B: int = 1000, seed: int = 20261221):
    rng = np.random.default_rng(seed)
    n = len(diff_vec)
    idx = rng.integers(0, n, size=(B, n))
    means = diff_vec[idx].mean(axis=1)
    return float(diff_vec.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))

def paired_auc_ci(s_a, s_b, y_pos, y_neg, B: int = 400, seed: int = 20261221):
    def auc(s):
        sp, sn = s[y_pos], s[y_neg]
        d = sp[:, None] - sn[None, :]
        return float((d > 0).mean() + 0.5 * (d == 0).mean())
    rng = np.random.default_rng(seed)
    n = len(s_a)
    point = auc(s_b) - auc(s_a)
    boots = []
    for _ in range(B):
        idx = rng.integers(0, n, size=n)
        yp, yn = y_pos[idx], y_neg[idx]
        if yp.sum() == 0 or yn.sum() == 0:
            continue
        sa, sb = s_a[idx], s_b[idx]
        da = sa[yp][:, None] - sa[yn][None, :]
        db = sb[yp][:, None] - sb[yn][None, :]
        boots.append(float((db > 0).mean() + 0.5 * (db == 0).mean()) - float((da > 0).mean() + 0.5 * (da == 0).mean()))
    return point, float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))

def load_arm(eval_dir: pathlib.Path, name: str):
    j = json.loads((eval_dir / f"{name}.json").read_text())
    z = np.load(eval_dir / f"{name}.npz")
    return j, z

def cp_arr(z, key, use_cal: bool):
    sc = int(z["scale"][0]) if use_cal else 400
    return np.trunc(z[key] * sc / (QA * QB))

def compare_pair(eval_dir, v3_dir, ref_name, cand_name, use_cal=True):
    jr, zr = load_arm(eval_dir, ref_name)
    jc, zc = load_arm(eval_dir, cand_name)
    vm_rows = [json.loads(l) for l in (v3_dir / "v3-mates.jsonl").read_text().splitlines() if l.strip()]
    vd_rows = [json.loads(l) for l in (v3_dir / "v3-defence.jsonl").read_text().splitlines() if l.strip()]
    att_idx = np.array([i for i, r in enumerate(vm_rows) if r["role"] == "attacker"])
    def_idx = np.array([i for i, r in enumerate(vm_rows) if r["role"] == "defender"])
    tb_idx = np.array([i for i, r in enumerate(vd_rows) if r["class"] != "tactical_refutation"])
    tac_idx = np.array([i for i, r in enumerate(vd_rows) if r["class"] == "tactical_refutation"])

    # V3-general MSE diff CI
    t_g = sig(zr["v3g_sc"] / 400.0)
    lr_g = (sig(cp_arr(zr, "v3g_raw", use_cal) / 400.0) - t_g) ** 2
    lc_g = (sig(cp_arr(zc, "v3g_raw", use_cal) / 400.0) - t_g) ** 2
    g_d, g_lo, g_hi = paired_boot_ci(lc_g - lr_g)
    g_rel = 100.0 * g_d / float(lr_g.mean())

    # V3-endgame acc McNemar + w>d AUC CI
    wdl = zr["eg_wdl"]
    w = np.where(wdl == 2, 1, np.where(wdl == -2, -1, 0))
    er, ec = cp_arr(zr, "eg_raw", use_cal), cp_arr(zc, "eg_raw", use_cal)
    pr = np.where(er > 100, 1, np.where(er < -100, -1, 0)) == w
    pc = np.where(ec > 100, 1, np.where(ec < -100, -1, 0)) == w
    eg_r, eg_c, eg_diff, eg_p = exact_mcnemar(pr, pc)
    wd_d, wd_lo, wd_hi = paired_auc_ci(er, ec, w == 1, w == 0)

    # V3-mates att>0 / def<0 McNemar
    mr, mc = cp_arr(zr, "vm_raw", use_cal), cp_arr(zc, "vm_raw", use_cal)
    ma_r, ma_c, ma_diff, ma_p = exact_mcnemar(mr[att_idx] > 0, mc[att_idx] > 0)
    md_r, md_c, md_diff, md_p = exact_mcnemar(mr[def_idx] < 0, mc[def_idx] < 0)

    # V3-defence tb<=100, tb mean|cp|, tac>0
    dr, dc = cp_arr(zr, "vd_raw", use_cal), cp_arr(zc, "vd_raw", use_cal)
    tb_r, tb_c, tb_diff, tb_p = exact_mcnemar(np.abs(dr[tb_idx]) <= 100, np.abs(dc[tb_idx]) <= 100)
    abs_d, abs_lo, abs_hi = paired_boot_ci(np.abs(dc[tb_idx]) - np.abs(dr[tb_idx]))
    tac_r, tac_c, tac_diff, tac_p = exact_mcnemar(dr[tac_idx] > 0, dc[tac_idx] > 0)

    return {
        "ref": ref_name, "cand": cand_name, "mode": "cal" if use_cal else "raw400",
        "v3_gen_rel_pct": round(g_rel, 2), "v3_gen_mse_diff": round(g_d, 6), "v3_gen_ci": [round(g_lo, 6), round(g_hi, 6)],
        "v3_eg_acc_pp": round(100.0 * eg_diff / len(w), 2), "v3_eg_acc_p": round(eg_p, 6),
        "v3_eg_auc_wd": round(wd_d, 4), "v3_eg_auc_wd_ci": [round(wd_lo, 4), round(wd_hi, 4)],
        "v3_mates_att_pp": round(100.0 * ma_diff / len(att_idx), 2), "v3_mates_att_p": round(ma_p, 6),
        "v3_mates_def_pp": round(100.0 * md_diff / len(def_idx), 2), "v3_mates_def_p": round(md_p, 6),
        "v3_def_tb100_pp": round(100.0 * tb_diff / len(tb_idx), 2), "v3_def_tb100_p": round(tb_p, 6),
        "v3_def_tb_abs_cp": round(abs_d, 2), "v3_def_tb_abs_ci": [round(abs_lo, 2), round(abs_hi, 2)],
        "v3_def_tac_pp": round(100.0 * tac_diff / len(tac_idx), 2), "v3_def_tac_p": round(tac_p, 6),
        "hold_r2_raw400_rel_pct": round(100.0 * (jc["v_general_r2_exposed"]["mse_raw400"] - jr["v_general_r2_exposed"]["mse_raw400"]) / jr["v_general_r2_exposed"]["mse_raw400"], 2),
        "hold_r2_cal_rel_pct": round(100.0 * (jc["v_general_r2_exposed"]["mse_cal"] - jr["v_general_r2_exposed"]["mse_cal"]) / jr["v_general_r2_exposed"]["mse_cal"], 2),
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", type=pathlib.Path, required=True)
    ap.add_argument("--v3-dir", type=pathlib.Path, required=True)
    ap.add_argument("--pairs", nargs="+", required=True, help="ref:cand pairs")
    ap.add_argument("--check-s512-select", nargs="*", default=[])
    ap.add_argument("--check-tm11-soft", action="store_true")
    ap.add_argument("--out-json", type=pathlib.Path)
    args = ap.parse_args()

    out = {"comparisons_cal": [], "comparisons_raw400": []}
    for spec in args.pairs:
        r, c = spec.split(":")
        res_c = compare_pair(args.eval_dir, args.v3_dir, r, c, True)
        res_r = compare_pair(args.eval_dir, args.v3_dir, r, c, False)
        out["comparisons_cal"].append(res_c)
        out["comparisons_raw400"].append(res_r)
        print(f"[cal] {c:13s} vs {r:6s} | H2R2={res_c['hold_r2_cal_rel_pct']:+5.2f}% V3g={res_c['v3_gen_rel_pct']:+5.2f}% "
              f"EG={res_c['v3_eg_acc_pp']:+5.2f}pp(w>d{res_c['v3_eg_auc_wd']:+.4f}) "
              f"M_A={res_c['v3_mates_att_pp']:+5.2f}pp M_D={res_c['v3_mates_def_pp']:+5.2f}pp "
              f"TB100={res_c['v3_def_tb100_pp']:+5.2f}pp(|cp|{res_c['v3_def_tb_abs_cp']:+5.1f}) TAC={res_c['v3_def_tac_pp']:+5.2f}pp")

    if args.check_tm11_soft:
        c1, _ = load_arm(args.eval_dir, "c1")
        tm, _ = load_arm(args.eval_dir, "tm")
        ts, _ = load_arm(args.eval_dir, "ft_tm11_soft")
        drop_tm = c1["v3_defence_untouched"]["cal"]["tb_draw_all"]["le_100"] - tm["v3_defence_untouched"]["cal"]["tb_draw_all"]["le_100"]
        recov = ts["v3_defence_untouched"]["cal"]["tb_draw_all"]["le_100"] - tm["v3_defence_untouched"]["cal"]["tb_draw_all"]["le_100"]
        recov_frac = recov / drop_tm if drop_tm > 0 else 0.0
        att_gain_pp = 100.0 * (ts["v3_mates_untouched"]["cal"]["attacker"]["all"]["gt_0"] - c1["v3_mates_untouched"]["cal"]["attacker"]["all"]["gt_0"])
        trigger = (recov_frac >= 0.50) and (att_gain_pp >= 5.0)
        out["cond_s_tm11_soft"] = {"tm_drop_tb100": round(drop_tm, 4), "recovered": round(recov, 4), "recov_frac": round(recov_frac, 4), "att_gain_pp": round(att_gain_pp, 2), "trigger": trigger}
        print(f"COND S_tm11_soft: recov_frac={recov_frac:.3f} (need>=0.50) att_gain={att_gain_pp:+.2f}pp (need>=+5.0) -> TRIGGER={trigger}")

    if args.check_s512_select:
        eligible = []
        fallback = []
        for cand in args.check_s512_select:
            comp = compare_pair(args.eval_dir, args.v3_dir, "s0a", cand, True)
            jc, _ = load_arm(args.eval_dir, cand)
            ok_gen = (comp["v3_gen_rel_pct"] <= 2.0 and comp["hold_r2_raw400_rel_pct"] <= 1.0 and comp["hold_r2_cal_rel_pct"] <= 1.0)
            ok_def = (comp["v3_def_tb100_pp"] >= -5.0 and comp["v3_def_tb_abs_cp"] <= 10.0)
            has_pos = (
                (comp["v3_eg_acc_pp"] > 0 and comp["v3_eg_acc_p"] < 0.05)
                or (comp["v3_eg_auc_wd_ci"][0] > 0)
                or (comp["v3_mates_att_pp"] > 0 and comp["v3_mates_att_p"] < 0.05)
                or (comp["v3_def_tb100_pp"] > 0 and comp["v3_def_tb100_p"] < 0.05)
            )
            score = comp["v3_eg_acc_pp"] + 0.5 * comp["v3_mates_att_pp"] + comp["v3_def_tb100_pp"]
            row = {"arm": cand, "ok_gen": ok_gen, "ok_def": ok_def, "has_pos": has_pos, "score": round(score, 3), "v3g_mse": jc["v3_general_untouched"]["all"]["mse_cal"], "hold_r2_raw400": jc["v_general_r2_exposed"]["mse_raw400"], "v3_gen_rel_pct": comp["v3_gen_rel_pct"]}
            if ok_gen and ok_def and has_pos:
                eligible.append(row)
            fallback.append(row)
        if eligible:
            eligible.sort(key=lambda x: (-x["score"], x["v3g_mse"], x["arm"]))
            choice = eligible[0]["arm"]
            reason = "eligible_max_score"
        else:
            fallback.sort(key=lambda x: (x["v3_gen_rel_pct"], x["hold_r2_raw400"], x["arm"]))
            choice = fallback[0]["arm"]
            reason = "fallback_min_v3_gen_increase"
        out["s512_mix_selection"] = {"candidates": fallback, "chosen_arm": choice, "chosen_dataset": choice.removeprefix("s_"), "reason": reason}
        print(f"S512_MIX SELECTION: chosen={choice} dataset={choice.removeprefix('s_')} reason={reason}")

    if args.out_json:
        args.out_json.write_text(json.dumps(out, indent=2) + "\n")

if __name__ == "__main__":
    main()
