#!/usr/bin/env python3
"""Descriptive H_metric rank-correlation analysis across all evaluated VNUE v1 networks.
Computes exact average-rank Spearman rho (NO i.i.d. p-values, since networks share init/seed
and are clustered, review M6) between static validation metrics and actual search behavior.
"""
import argparse
import json
import pathlib

def avg_ranks(vals):
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and vals[order[j]] == vals[order[i]]:
            j += 1
        r = 0.5 * (i + j - 1)
        for k in range(i, j):
            ranks[order[k]] = r
        i = j
    return ranks

def spearman(x, y):
    rx, ry = avg_ranks(x), avg_ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    return None if dx == 0 or dy == 0 else round(num / (dx * dy), 4)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", type=pathlib.Path, required=True)
    ap.add_argument("--engine-dir", type=pathlib.Path, required=True)
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--out-json", type=pathlib.Path, required=True)
    args = ap.parse_args()

    rows = []
    for a in args.arms:
        ej = args.eval_dir / f"{a}.json"
        mj = args.engine_dir / f"mates-{a}.json"
        if not ej.exists() or not mj.exists():
            continue
        ev = json.loads(ej.read_text())
        mt = json.loads(mj.read_text())
        sj = args.engine_dir / f"simple-raw-{a}.json"
        sr = json.loads(sj.read_text()) if sj.exists() else None
        bj = args.engine_dir / f"bench-{a}.json"
        bn = json.loads(bj.read_text()) if bj.exists() else None
        rows.append({
            "arm": a,
            "hold_r2_mse_cal": ev["v_general_r2_exposed"]["mse_cal"],
            "v3_gen_mse_cal": ev["v3_general_untouched"]["all"]["mse_cal"],
            "v3_mates_att_gt0": ev["v3_mates_untouched"]["cal"]["attacker"]["all"]["gt_0"],
            "v3_mates_att_mean": ev["v3_mates_untouched"]["cal"]["attacker"]["all"]["mean"],
            "v3_mates_def_gt0": ev["v3_mates_untouched"]["cal"]["defender"]["all"]["gt_0"],
            "v3_eg_acc": ev["v3_endgame_untouched"]["overall_cal"]["acc_100cp"],
            "v3_eg_auc_wd": ev["v3_endgame_untouched"]["overall_cal"]["auc_w_gt_d"],
            "v3_def_tb_le100": ev["v3_defence_untouched"]["cal"]["tb_draw_all"]["le_100"],
            "v3_def_tac_gt0": ev["v3_defence_untouched"]["cal"]["tactical_refutation"]["gt_0"],
            "h3_1000_2000_cal": ev["h3_scale_by_band"]["cal"].get("1000_2000", {}).get("median_abs_ratio"),
            "search_mates_any_200": mt["mates"]["found_any_rate"],
            "search_mates_exact_200": mt["mates"]["found_exact_rate"],
            "raw_simple_mated_40": sr["simple_raw"]["mated"] if sr else None,
            "bench13_nodes": bn["runs"][0]["nodes"] if bn and bn.get("runs") else None,
            "bench13_median_ms": sorted(r["bench_ms"] for r in bn["runs"])[len(bn["runs"]) // 2] if bn and bn.get("runs") else None,
            "h5_mates60_cal": ev["h5_cut_nodes"].get("mates-60_after_c3c4", {}).get("cal"),
            "h5_src3_cal": ev["h5_cut_nodes"].get("src-3_after_d8b7", {}).get("cal"),
        })

    static_keys = [
        "hold_r2_mse_cal", "v3_gen_mse_cal", "v3_mates_att_gt0", "v3_mates_att_mean",
        "v3_mates_def_gt0", "v3_eg_acc", "v3_eg_auc_wd", "v3_def_tb_le100",
        "v3_def_tac_gt0", "h3_1000_2000_cal",
    ]
    corrs = {"vs_search_mates_any": {}, "vs_search_mates_exact": {}, "vs_raw_simple_mated": {}}
    for sk in static_keys:
        xs = [r[sk] for r in rows if r[sk] is not None]
        ys_a = [r["search_mates_any_200"] for r in rows if r[sk] is not None]
        ys_e = [r["search_mates_exact_200"] for r in rows if r[sk] is not None]
        corrs["vs_search_mates_any"][sk] = spearman(xs, ys_a)
        corrs["vs_search_mates_exact"][sk] = spearman(xs, ys_e)
        sub = [(r[sk], r["raw_simple_mated_40"]) for r in rows if r[sk] is not None and r["raw_simple_mated_40"] is not None]
        if len(sub) >= 4:
            corrs["vs_raw_simple_mated"][sk] = spearman([p[0] for p in sub], [p[1] for p in sub])

    out = {
        "note": "Descriptive Spearman rho only (no i.i.d. p-values; networks share init/seed).",
        "n_nets_mates": len(rows),
        "n_nets_simple_raw": sum(1 for r in rows if r["raw_simple_mated_40"] is not None),
        "rows": rows,
        "spearman_rho": corrs,
    }
    args.out_json.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(corrs, indent=2))

if __name__ == "__main__":
    main()
