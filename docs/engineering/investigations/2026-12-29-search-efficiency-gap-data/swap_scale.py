"""How far one factor describes the two evaluators' scales: python -I swap_scale.py > swap-scale.txt (corpus/calibration.tsv, not in check)"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
fen = dict(l.split("\t") for l in (HERE / "corpus/calibration.tsv").read_text().split("\n") if l)
rd = lambda f: {r["id"]: r["value"] for r in map(json.loads, (HERE / f).open())}
sf, emp, cla, c22 = rd("sf19/st-own.jsonl"), rd("sf19/st-emp.jsonl"), rd("vex/st-cla.jsonl"), rd("c22k/st-own.jsonl")
ids = [i for i in sf if sf[i] is not None]
S, E, C, K = (np.array([d[i] for i in ids], float) for d in (sf, emp, cla, c22))
n = np.array([sum(c.isalpha() for c in fen[i].split()[0]) for i in ids])
k = np.abs(S).mean() / np.abs(E).mean()
print(f"{len(ids)} positions. Factor used: {k:.4f} Stockfish units for one centipawn of Empyrean I. Range tried: {0.7 * k:.2f} to {1.4 * k:.2f}\n")
print("| Group | positions | ratio of mean absolute values | ratio of medians | least squares slope |\n|---|---|---|---|---|")
for name, m in (("all", n > 0), ("26 pieces and more", n >= 26), ("14 to 25", (n >= 14) & (n < 26)), ("13 and fewer", n < 14),
                ("both within 100 centipawns of zero", (np.abs(E) <= 100) & (np.abs(S) <= 100 * k)), ("Empyrean I beyond 300", np.abs(E) > 300)):
    s, e = S[m], E[m]
    print(f"| {name} | {m.sum()} | {np.abs(s).mean() / np.abs(e).mean():.2f} | {np.median(np.abs(s)) / np.median(np.abs(e)):.2f} | {(s * e).sum() / (e * e).sum():.2f} |")
print(f"\nCorrelation of Empyrean I with Stockfish's network {np.corrcoef(S, E)[0, 1]:.3f}, of Classical with it {np.corrcoef(S, C)[0, 1]:.3f}")
print(f"Mean absolute value: Empyrean I {np.abs(E).mean():.0f}, Classical {np.abs(C).mean():.0f}, chess22k's own {np.abs(K).mean():.0f}")
print(f"Opposite signs with both beyond 30 centipawns of Empyrean I's scale: {np.mean((S * E < 0) & (np.abs(E) > 30) & (np.abs(S) > 30 * k)):.1%}")
