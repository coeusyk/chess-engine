#!/usr/bin/env python3
"""Error of parameter sets on the Classical corpus, stratified by game termination class, with game-clustered intervals (#481).

This is the label rule of #354: every error reported on the corpus is split into natural and adjudicated game results, with
intervals that resample whole games. The per-position scores come from CandidateEvalDump (production evaluator, one column per
parameter set); this script joins them to the corpus provenance and does the statistics. Standard library only.

    stratified_error_report.py counts  --provenance P.jsonl
    stratified_error_report.py fit-k   --provenance P.jsonl --evals E.tsv --column production
    stratified_error_report.py report  --provenance P.jsonl --evals E.tsv --baseline production --k 1.128359
                                       [--k-strata natural=K,adjudicated=K,mixed=K] [--boot 2000] [--seed 22] [--out report.json]

Class of a position (as in triage.py): natural when every game it occurs in ended naturally, adjudicated when every game was
adjudicated, mixed otherwise. Cluster of a position: its first game uid. The interval of a difference is the 2.5 and 97.5
percentiles of the paired difference of the clustered bootstrap (resampling the clusters of one stratum, the same resamples for
every column). K is fixed and never refit per candidate: --k is used for every stratum, and --k-strata (from fit-k on the
validation split at the production parameters) adds a second table with a K per stratum.
"""
import argparse
import json
import math
import random
import sys

STRATA = ("all", "natural", "adjudicated", "mixed")


def key_of(fen):
    """The tuner's position key (PositionLoader.positionKey): board, side, sorted castling, en passant."""
    p = fen.split(" ")
    return p[0] + " " + p[1] + " " + "".join(sorted(p[2])) + " " + p[3]


def load_provenance(path):
    rows = {}
    with open(path, encoding="ascii") as fh:
        for line in fh:
            r = json.loads(line)
            nat, adj, tot = r["natural_count"], r["adjudicated_count"], r["total"]
            kind = "natural" if nat == tot else "adjudicated" if adj == tot else "mixed"
            rows[key_of(r["fen4"])] = (kind, r["game_uids"][0], r["empirical_mean_outcome"])
    return rows


def load_evals(path):
    with open(path, encoding="ascii") as fh:
        header = fh.readline().rstrip("\n").split("\t")
        names = header[2:]
        data = []
        for line in fh:
            f = line.rstrip("\n").split("\t")
            data.append((f[0], float(f[1]), [int(x) for x in f[2:]]))
    return names, data


def sigmoid(e, k):
    return 1.0 / (1.0 + 10.0 ** (-k * e / 400.0))


def join(prov, data):
    """Rows of (kind, cluster, outcome, evals); a position without provenance is an error, not a silent drop."""
    out, missing, label_gap = [], 0, 0.0
    for key, outcome, evals in data:
        p = prov.get(key)
        if p is None:
            missing += 1
            continue
        label_gap = max(label_gap, abs(outcome - p[2]))
        out.append((p[0], p[1], outcome, evals))
    if missing:
        raise SystemExit("%d positions have no provenance row" % missing)
    return out, label_gap


def stratum_rows(rows, stratum):
    return rows if stratum == "all" else [r for r in rows if r[0] == stratum]


def mse(rows, col, k):
    return sum((r[2] - sigmoid(r[3][col], k)) ** 2 for r in rows) / len(rows)


def fit_k(rows, col):
    lo, hi, g = 0.05, 4.0, (5 ** 0.5 - 1) / 2
    f = lambda k: mse(rows, col, k)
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
    return (lo + hi) / 2


def percentile(sorted_values, q):
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def stratum_report(rows, k, names, baseline, boot, seed):
    """MSE per column, and the paired difference to the baseline column with its game-clustered interval."""
    clusters = {}
    for r in rows:
        clusters.setdefault(r[1], []).append(r)
    cl = list(clusters.values())
    counts = [len(c) for c in cl]
    sums = [[sum((r[2] - sigmoid(r[3][j], k)) ** 2 for r in c) for c in cl] for j in range(len(names))]
    rng = random.Random(seed)
    idx_all = range(len(cl))
    base = names.index(baseline)
    mse_boot = [[] for _ in names]
    diff_boot = [[] for _ in names]
    for _ in range(boot):
        pick = rng.choices(idx_all, k=len(cl))
        denom = sum(map(counts.__getitem__, pick))
        base_sum = sum(map(sums[base].__getitem__, pick))
        for j in range(len(names)):
            s = sum(map(sums[j].__getitem__, pick))
            mse_boot[j].append(s / denom)
            diff_boot[j].append((s - base_sum) / denom)
    out = {"positions": len(rows), "games": len(cl), "k": k, "columns": {}}
    n = len(rows)
    for j, name in enumerate(names):
        m = sum(sums[j]) / n
        d = sorted(diff_boot[j])
        b = sorted(mse_boot[j])
        out["columns"][name] = {
            "mse": m, "mse_lo": percentile(b, 0.025), "mse_hi": percentile(b, 0.975),
            "diff_to_baseline": m - sum(sums[base]) / n, "diff_lo": percentile(d, 0.025), "diff_hi": percentile(d, 0.975)}
    return out


def cmd_counts(a):
    prov = load_provenance(a.provenance)
    out: dict = {"positions": len(prov)}
    for s in STRATA:
        sel = [v for v in prov.values() if s == "all" or v[0] == s]
        out[s] = {"positions": len(sel), "games_by_first_uid": len({v[1] for v in sel})}
    print(json.dumps(out, indent=2))


def cmd_fit_k(a):
    names, data = load_evals(a.evals)
    rows, _ = join(load_provenance(a.provenance), data)
    col = names.index(a.column)
    ks = {s: round(fit_k(stratum_rows(rows, s), col), 6) for s in STRATA if stratum_rows(rows, s)}
    print(json.dumps(ks))


def cmd_report(a):
    names, data = load_evals(a.evals)
    rows, label_gap = join(load_provenance(a.provenance), data)
    schemes = {"frozen_k": {s: a.k for s in STRATA}}
    if a.k_strata:
        schemes["per_stratum_k"] = {"all": a.k}
        schemes["per_stratum_k"].update({kv.split("=")[0]: float(kv.split("=")[1]) for kv in a.k_strata.split(",")})
    out = {"positions": len(rows), "label_check_max_abs_diff": label_gap, "bootstrap_resamples": a.boot, "seed": a.seed,
           "baseline": a.baseline, "columns": names, "schemes": {}}
    for scheme, ks in schemes.items():
        out["schemes"][scheme] = {s: stratum_report(stratum_rows(rows, s), ks[s], names, a.baseline, a.boot, a.seed)
                                  for s in STRATA if stratum_rows(rows, s) and s in ks}
    if a.out:
        with open(a.out, "w", encoding="ascii") as fh:
            json.dump(out, fh, indent=2)
            fh.write("\n")
    print(to_markdown(out))


def to_markdown(rep):
    lines = []
    for scheme, strata in rep["schemes"].items():
        lines.append("scheme %s (baseline %s, %d resamples of whole games, seed %d)" % (scheme, rep["baseline"], rep["bootstrap_resamples"], rep["seed"]))
        lines.append("| stratum | positions | games | K | column | MSE | difference to baseline | 95 percent interval |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for s, st in strata.items():
            for name, c in st["columns"].items():
                lines.append("| %s | %d | %d | %.6f | %s | %.8f | %+.8f | %+.8f to %+.8f |" % (
                    s, st["positions"], st["games"], st["k"], name, c["mse"], c["diff_to_baseline"], c["diff_lo"], c["diff_hi"]))
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("counts")
    c.add_argument("--provenance", required=True)
    f = sub.add_parser("fit-k")
    f.add_argument("--provenance", required=True)
    f.add_argument("--evals", required=True)
    f.add_argument("--column", required=True)
    r = sub.add_parser("report")
    r.add_argument("--provenance", required=True)
    r.add_argument("--evals", required=True)
    r.add_argument("--baseline", required=True)
    r.add_argument("--k", type=float, required=True)
    r.add_argument("--k-strata")
    r.add_argument("--boot", type=int, default=2000)
    r.add_argument("--seed", type=int, default=22)
    r.add_argument("--out")
    a = ap.parse_args(argv)
    {"counts": cmd_counts, "fit-k": cmd_fit_k, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
