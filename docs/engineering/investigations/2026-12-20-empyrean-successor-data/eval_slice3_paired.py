#!/usr/bin/env python3
"""Paired exact McNemar tests and paired bootstrap 95% CIs for Slice 3 arms.

Usage:
  eval_slice3_paired.py --reserved-dir DIR --eval-dir DIR --e1-quant PATH --runs-dir DIR --out-txt PATH
"""
import argparse
import json
import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import eval_slice3 as es


def mcnemar_exact(a_ok, b_ok):
    a_ok = np.asarray(a_ok, bool)
    b_ok = np.asarray(b_ok, bool)
    n01 = int((~a_ok & b_ok).sum())
    n10 = int((a_ok & ~b_ok).sum())
    n = n01 + n10
    if n == 0:
        return n10, n01, 1.0
    k = min(n01, n10)
    p = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n))
    return n10, n01, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reserved-dir", type=pathlib.Path, required=True)
    ap.add_argument("--eval-dir", type=pathlib.Path, required=True)
    ap.add_argument("--e1-quant", type=pathlib.Path, required=True)
    ap.add_argument("--runs-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out-txt", type=pathlib.Path, required=True)
    ap.add_argument("--bootstrap-reps", type=int, default=400)
    ap.add_argument("--seed", type=int, default=20261220)
    args = ap.parse_args()

    arms = ("e1", "c1", "c1b", "tm", "tu", "te")
    scales = {a: json.loads((args.eval_dir / f"{a}.json").read_text())["scale"] for a in arms}
    qpaths = {"e1": args.e1_quant}
    for a in arms[1:]:
        qpaths[a] = args.runs_dir / a / f"{a}-8" / "quantised.bin"

    def scores_for(fens):
        us, th = es.fens_to_indices(fens)
        return {a: es.int_cp(es.eval_outputs(es.load_quantised(qpaths[a]), us, th, 255, 1.0), scales[a]) for a in arms}

    lines = []
    eg = [json.loads(l) for l in (args.reserved_dir / "v-endgame.jsonl").read_text().splitlines() if l.strip()]
    eg_sc = scores_for([r["fen"] for r in eg])
    eg_w = np.array([1 if r["wdl"] == 2 else (-1 if r["wdl"] == -2 else 0) for r in eg])
    eg_cls = np.array([r["class"] for r in eg])
    eg_ok = {a: (np.where(eg_sc[a] > 100, 1, np.where(eg_sc[a] < -100, -1, 0)) == eg_w) for a in arms}

    lines.append("=== V-ENDGAME McNemar vs C1 (and E1 for TE) ===")
    for a in ("c1b", "tm", "tu", "te"):
        n10, n01, p = mcnemar_exact(eg_ok["c1"], eg_ok[a])
        lines.append(f"  {a:4s} vs c1 : c1_only={n10:4d} {a}_only={n01:4d} diff={n01-n10:+5d} ({100*(n01-n10)/len(eg):+.2f}pp) p={p:.3e}")
    n10, n01, p = mcnemar_exact(eg_ok["e1"], eg_ok["te"])
    lines.append(f"  te   vs e1 : e1_only={n10:4d} te_only={n01:4d} diff={n01-n10:+5d} ({100*(n01-n10)/len(eg):+.2f}pp) p={p:.3e}")

    lines.append("")
    lines.append("=== V-ENDGAME TE vs C1 PER-CLASS McNemar (only p<0.05 or |diff|>=5) ===")
    for cls in sorted(set(eg_cls)):
        m = (eg_cls == cls)
        n10, n01, p = mcnemar_exact(eg_ok["c1"][m], eg_ok["te"][m])
        if p < 0.05 or abs(n01 - n10) >= 5:
            lines.append(f"  {cls:7s} c1_only={n10:3d} te_only={n01:3d} diff={n01-n10:+4d} p={p:.3e}")

    rng = np.random.default_rng(args.seed)

    def auc_diff_boot(sc_a, sc_b, w, x, y):
        ix = np.where(w == x)[0]
        iy = np.where(w == y)[0]

        def calc(sa, sb, i1, i2):
            da = sa[i1, None] - sa[None, i2]
            db = sb[i1, None] - sb[None, i2]
            aa = (da > 0).mean() + 0.5 * (da == 0).mean()
            ab = (db > 0).mean() + 0.5 * (db == 0).mean()
            return ab - aa

        obs = calc(sc_a, sc_b, ix, iy)
        bs = [calc(sc_a, sc_b, rng.choice(ix, len(ix), True), rng.choice(iy, len(iy), True)) for _ in range(args.bootstrap_reps)]
        lo, hi = np.percentile(bs, [2.5, 97.5])
        return obs, lo, hi

    lines.append("")
    lines.append(f"=== V-ENDGAME PAIRED BOOTSTRAP 95% CI FOR TE - C1 AUC (B={args.bootstrap_reps}, seed={args.seed}) ===")
    for label, x, y in [("w>d", 1, 0), ("d>l", 0, -1), ("w>l", 1, -1)]:
        obs, lo, hi = auc_diff_boot(eg_sc["c1"], eg_sc["te"], eg_w, x, y)
        lines.append(f"  {label}: diff={obs:+.4f} 95% CI [{lo:+.4f}, {hi:+.4f}]")
        obs2, lo2, hi2 = auc_diff_boot(eg_sc["c1"], eg_sc["c1b"], eg_w, x, y)
        lines.append(f"  {label} (c1b-c1 noise): diff={obs2:+.4f} 95% CI [{lo2:+.4f}, {hi2:+.4f}]")

    vd = [json.loads(l) for l in (args.reserved_dir / "v-defence.jsonl").read_text().splitlines() if l.strip()]
    vd_sc = scores_for([r["fen"] for r in vd])
    tb_m = np.array([r["class"] != "tactical_refutation" for r in vd])
    tac_m = ~tb_m
    lines.append("")
    lines.append("=== V-DEFENCE McNemar vs C1 ===")
    for a in ("c1b", "tm", "tu", "te"):
        n10, n01, p = mcnemar_exact(np.abs(vd_sc["c1"][tb_m]) <= 100, np.abs(vd_sc[a][tb_m]) <= 100)
        lines.append(f"  tb<=100  {a:4s} vs c1: c1_only={n10:3d} {a}_only={n01:3d} diff={n01-n10:+4d} p={p:.3e}")
        n10t, n01t, pt = mcnemar_exact(vd_sc["c1"][tac_m] > 0, vd_sc[a][tac_m] > 0)
        lines.append(f"  tac>0    {a:4s} vs c1: c1_only={n10t:3d} {a}_only={n01t:3d} diff={n01t-n10t:+4d} p={pt:.3e}")
    diffs = np.abs(vd_sc["te"][tb_m]) - np.abs(vd_sc["c1"][tb_m])
    lines.append(
        f"  tb |cp| TE - C1: mean={diffs.mean():+.2f} cp (se={diffs.std()/math.sqrt(len(diffs)):.2f}, "
        f"95% CI [{diffs.mean()-1.96*diffs.std()/math.sqrt(len(diffs)):+.2f}, {diffs.mean()+1.96*diffs.std()/math.sqrt(len(diffs)):+.2f}])"
    )
    diffs_noise = np.abs(vd_sc["c1b"][tb_m]) - np.abs(vd_sc["c1"][tb_m])
    lines.append(f"  tb |cp| C1b - C1: mean={diffs_noise.mean():+.2f} cp (se={diffs_noise.std()/math.sqrt(len(diffs_noise)):.2f})")

    vm = [json.loads(l) for l in (args.reserved_dir / "v-mates.jsonl").read_text().splitlines() if l.strip()]
    vm_sc = scores_for([r["fen"] for r in vm])
    att_m = np.array([r["role"] == "attacker" for r in vm])
    def_m = ~att_m
    lines.append("")
    lines.append("=== V-MATES McNemar vs C1 ===")
    for a in ("c1b", "tm", "tu", "te"):
        n10, n01, p = mcnemar_exact(vm_sc["c1"][att_m] > 0, vm_sc[a][att_m] > 0)
        lines.append(f"  att>0 {a:4s} vs c1: c1_only={n10:3d} {a}_only={n01:3d} diff={n01-n10:+4d} p={p:.3e}")
        n10d, n01d, pd = mcnemar_exact(vm_sc["c1"][def_m] < 0, vm_sc[a][def_m] < 0)
        lines.append(f"  def<0 {a:4s} vs c1: c1_only={n10d:3d} {a}_only={n01d:3d} diff={n01d-n10d:+4d} p={pd:.3e}")

    text = "\n".join(lines) + "\n"
    args.out_txt.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
