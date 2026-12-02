"""Calibration by score range of the five Stage 1 nets on the clean common holdout. Run from trainer/ with uv run --extra train.
Re-derives the holdout exactly as `ladder_corrected_labels.py eval` does (and checks its sha256), predicts with each stored checkpoint
(no per-position predictions were saved), and reports errors by label range. One thread only: the RFP SPRT is running."""
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, "scripts")
import ladder_corrected_labels as L  # noqa: E402
from trainer.model.batching import encode_batch  # noqa: E402
from trainer.model.train import NnueNet, target_cp, texel_sigmoid  # noqa: E402

torch.set_num_threads(1)
OUT = Path("outputs/ladder-2026-12-02")
NETS = {"control-e3-repaired": 2.773456, "arm-100000-k62": 2.773456, "arm-100000-k400": 1 / 2.302585092994046,
        "arm-1000000-k62": 2.773456, "arm-1000000-k400": 1 / 2.302585092994046}
EXPECT_SHA = "636c5cde988851095a2fae893aa5338c9c25ce1f974a6e63dfa5bae2b397711a"

rows = L.read_rows(Path("outputs/datasets/stage1-lichess-ladder-1p3m"), L.SKIP_ROWS + L.HOLDOUT_ROWS)
holdout, _ = L.common_holdout(rows, L.historical_keys(Path("outputs/datasets")))
sha = L.holdout_sha256(holdout)
assert sha == EXPECT_SHA, sha
batch = encode_batch(holdout)
is_mate = torch.tensor([r.label.eval_mate is not None for r in holdout])
label = torch.tensor([target_cp(r.label) for r in holdout], dtype=torch.float32)

EDGES = [-1e9, -1500, -600, -300, -100, 100, 300, 600, 1500, 1e9]
NAMES = ["<=-1500", "-1500..-600", "-600..-300", "-300..-100", "-100..100", "100..300", "300..600", "600..1500", ">1500"]


def stats(pred, lab, k):
    e = pred - lab
    return {"n": int(len(lab)), "mean_label": round(lab.mean().item(), 1), "mean_pred": round(pred.mean().item(), 1),
            "bias": round(e.mean().item(), 1), "mae": round(e.abs().mean().item(), 1), "rmse": round(e.pow(2).mean().sqrt().item(), 1),
            "win_prob_label": round(texel_sigmoid(lab, k).mean().item(), 4), "win_prob_pred": round(texel_sigmoid(pred, k).mean().item(), 4),
            "sign_agree": round(((pred > 0) == (lab > 0)).float().mean().item(), 4)}


report = {"holdout_sha256": sha, "holdout_rows": len(holdout), "mate_rows": int(is_mate.sum()), "nets": {}}
for net, k in NETS.items():
    model = NnueNet(L.HIDDEN_WIDTH, L.QA, L.QB, L.OUTPUT_SCALE)
    model.load_state_dict(torch.load(OUT / net / "checkpoint.pt", weights_only=False)["model_state_dict"])
    model.eval()
    with torch.no_grad():
        pred = model(batch.us_indices, batch.us_offsets, batch.them_indices, batch.them_offsets)
    nm = ~is_mate
    entry = {"k": k, "non_mate": stats(pred[nm], label[nm], k), "mate": stats(pred[is_mate], label[is_mate], k), "by_label_range_non_mate": {}}
    for name, lo, hi in zip(NAMES, EDGES[:-1], EDGES[1:]):
        m = nm & (label > lo) & (label <= hi)
        if m.any():
            entry["by_label_range_non_mate"][name] = stats(pred[m], label[m], k)
    report["nets"][net] = entry

Path(sys.argv[1]).write_text(json.dumps(report, indent=1) + "\n", encoding="ascii")
print("holdout", len(holdout), "mate rows", report["mate_rows"], "sha ok")
for net, e in report["nets"].items():
    print(f"\n{net}  non-mate n={e['non_mate']['n']} rmse={e['non_mate']['rmse']} mae={e['non_mate']['mae']} bias={e['non_mate']['bias']} sign_agree={e['non_mate']['sign_agree']} | mate n={e['mate']['n']} rmse={e['mate']['rmse']} bias={e['mate']['bias']}")
    print(f"  {'range':13} {'n':>6} {'label':>7} {'pred':>7} {'bias':>7} {'mae':>6} {'rmse':>6} {'p_lab':>6} {'p_prd':>6}")
    for name, s in e["by_label_range_non_mate"].items():
        print(f"  {name:13} {s['n']:>6} {s['mean_label']:>7} {s['mean_pred']:>7} {s['bias']:>7} {s['mae']:>6} {s['rmse']:>6} {s['win_prob_label']:>6} {s['win_prob_pred']:>6}")
