"""Scalar-reversion triage on the Classical corpus holdouts (validation and test only; the confirmation set is not read).

prep:    python triage.py prep <corpus_dir> <fens_out>
analyze: python triage.py analyze <corpus_dir> <evals_tsv> <report_json>
"""
import json
import sys
from pathlib import Path

import numpy as np

SPLITS = ("validation", "test")
BOOT = 2000
SEED = 22


def load_rows(corpus: Path):
    rows = []
    for split in SPLITS:
        with open(corpus / f"{split}.provenance.jsonl", encoding="ascii") as fh:
            for line in fh:
                r = json.loads(line)
                nat, adj, tot = r["natural_count"], r["adjudicated_count"], r["total"]
                kind = "natural" if nat == tot else "adjudicated" if adj == tot else "mixed"
                rows.append({"fen": r["representative_fen6"], "outcome": r["empirical_mean_outcome"], "kind": kind,
                             "cluster": r["game_uids"][0], "multi": len(r["game_uids"]) > 1, "split": split})
    return rows


def sigmoid(e, k):
    return 1.0 / (1.0 + np.power(10.0, -k * e / 400.0))


def refit_k(e, y):
    lo, hi = 0.05, 4.0
    g = (5 ** 0.5 - 1) / 2
    f = lambda k: float(np.mean((y - sigmoid(e, k)) ** 2))
    a, b = hi - g * (hi - lo), lo + g * (hi - lo)
    fa, fb = f(a), f(b)
    for _ in range(60):
        if fa < fb:
            hi, b, fb = b, a, fa
            a = hi - g * (hi - lo)
            fa = f(a)
        else:
            lo, a, fa = a, b, fb
            b = lo + g * (hi - lo)
            fb = f(b)
    k = (lo + hi) / 2
    return k, f(k)


def read_tsv(path: Path):
    with open(path, encoding="ascii") as fh:
        header = fh.readline().rstrip("\n").split("\t")[1:]
        evals = np.array([[int(x) for x in line.rstrip("\n").split("\t")[1:]] for line in fh], dtype=float)
    return header, evals


def analyze(corpus: Path, tsv: Path, tsv_b: Path, report: Path):
    rows = load_rows(corpus)
    header, evals = read_tsv(tsv)
    # "A" in the D jar run means D with every overridable EvalParams scalar put back to A's value. The structural
    # scalars compiled into Evaluator (bishop pair, rook terms, material, isolated pawn) stay at D's values, so it is
    # not candidate B. B itself is the default column of the B jar run.
    header = ["D_revAllParams" if h == "A" else h for h in header]
    header_b, evals_b = read_tsv(tsv_b)
    header = header + ["B"]
    evals = np.hstack([evals, evals_b[:, [header_b.index("D")]]])
    assert len(rows) == len(evals), (len(rows), len(evals))
    y = np.array([r["outcome"] for r in rows])
    kinds = np.array([r["kind"] for r in rows])
    clusters = np.array([r["cluster"] for r in rows])
    multi = np.array([r["multi"] for r in rows])
    rng = np.random.default_rng(SEED)
    out = {"positions": len(rows), "multi_game_rows": int(multi.sum()), "variants": header,
           "kind_counts": {k: int((kinds == k).sum()) for k in ("natural", "adjudicated", "mixed")}, "subsets": {}}
    # sanity: white-pov eval should correlate positively with the white-pov outcome
    out["corr_D_vs_outcome"] = float(np.corrcoef(evals[:, header.index("D")], y)[0, 1])
    for name, mask in (("all", np.ones(len(rows), bool)), ("natural", kinds == "natural"),
                       ("adjudicated", kinds == "adjudicated")):
        e, yy, cl = evals[mask], y[mask], clusters[mask]
        uniq, inv = np.unique(cl, return_inverse=True)
        ncl = len(uniq)
        counts = np.bincount(inv, minlength=ncl).astype(float)
        per_variant = {}
        sums = {}
        for j, v in enumerate(header):
            k, mse = refit_k(e[:, j], yy)
            err2 = (yy - sigmoid(e[:, j], k)) ** 2
            per_variant[v] = {"K": round(k, 4), "mse": round(mse, 8)}
            sums[v] = np.bincount(inv, weights=err2, minlength=ncl)
        weights = rng.multinomial(ncl, np.full(ncl, 1.0 / ncl), size=BOOT).astype(float)
        denom = weights @ counts
        boot = {v: (weights @ sums[v]) / denom for v in header}

        def diff(a, b):
            d = boot[a] - boot[b]
            point = per_variant[a]["mse"] - per_variant[b]["mse"]
            return {"point": round(point, 8), "lo": round(float(np.percentile(d, 2.5)), 8),
                    "hi": round(float(np.percentile(d, 97.5)), 8)}

        gap = per_variant["D"]["mse"] - per_variant["B"]["mse"]
        rec = {"D_minus_B": diff("D", "B"), "D_minus_Drev3": diff("D", "D_rev3"),
               "D_minus_DrevAllParams": diff("D", "D_revAllParams")}
        g_boot = boot["D"] - boot["B"]
        for label, var in (("rev3", "D_rev3"), ("revAllParams", "D_revAllParams")):
            r_boot = (boot["D"] - boot[var]) / g_boot
            rec[f"recovery_of_D_minus_B_by_{label}"] = {
                "point": round((per_variant["D"]["mse"] - per_variant[var]["mse"]) / gap, 4) if gap else None,
                "lo": round(float(np.percentile(r_boot, 2.5)), 4), "hi": round(float(np.percentile(r_boot, 97.5)), 4)}
        singles = {}
        for v in header:
            if v.startswith("D_rev_"):
                singles[v[6:]] = {**diff("D", v), "share_of_gap": round((per_variant["D"]["mse"] - per_variant[v]["mse"]) / gap, 4) if gap else None}
        rec["single_reversion_D_minus_Drev"] = dict(sorted(singles.items(), key=lambda kv: -kv[1]["point"]))
        out["subsets"][name] = {"positions": int(mask.sum()), "clusters": int(ncl), "per_variant": per_variant, **rec}
    report.write_text(json.dumps(out, indent=2) + "\n", encoding="ascii")
    print(json.dumps(out, indent=2))


def main():
    cmd = sys.argv[1]
    corpus = Path(sys.argv[2])
    if cmd == "prep":
        rows = load_rows(corpus)
        Path(sys.argv[3]).write_text("\n".join(r["fen"] for r in rows) + "\n", encoding="ascii")
        print(len(rows), "rows;", sum(r["multi"] for r in rows), "multi-game rows")
    else:
        analyze(corpus, Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5]))


main()
