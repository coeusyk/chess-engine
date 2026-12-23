#!/usr/bin/env python3
"""Exact integer reference for the VNUE v2 head, checked against the engine's own network score.

The reference reads bullet's quantised.bin (never the .nnue file), so a converter error shows up as a
difference. It parses FENs itself and divides once, truncating toward zero, in exact integers:
  CReLU:  score = (sum + bias[b])      * scale / (QA * QB)
  SCReLU: score = (sum + bias[b] * QA) * scale / (QA * QA * QB)
then limits it to +-30,000 (version 2 only). bucket = (pieces - 2) / 4 with 8 buckets, else 0.

Usage: parity_v2.py JAR NETWORK.nnue QUANTISED.bin HIDDEN ACTIVATION BUCKETS SCALE POSITIONS
                    [--scalar] [--no-score-limit] [--min-per-bucket N]
  --scalar          start Java without --add-modules jdk.incubator.vector (checks the scalar path)
  --no-score-limit  for a version 1 engine, which does not limit the score
Exit status is non-zero on any difference or on a failed coverage rule.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys

import numpy as np

QA, QB = 255, 64
SCORE_LIMIT = 30_000
PIECES = "pnbrqk"


def read_quantised(path, H, buckets):
    """(ft[768,H], bias[H], out[buckets,2H], out_bias[buckets]) as int64, size checked exactly."""
    raw = open(path, "rb").read()
    n = 768 * H + H + buckets * 2 * H + buckets
    padded = (2 * n + 63) // 64 * 64
    if len(raw) != padded:
        raise ValueError(f"{path}: size {len(raw)} != {padded} for H={H} buckets={buckets}")
    v = np.frombuffer(raw, dtype="<i2", count=n).astype(np.int64)
    return (v[: 768 * H].reshape(768, H), v[768 * H: 769 * H],
            v[769 * H: 769 * H + buckets * 2 * H].reshape(buckets, 2 * H), v[n - buckets: n])


def parse_fen(fen):
    """(list of (white?, piece type, square a1=0), white to move?)."""
    board, stm = fen.split()[:2]
    rows = board.split("/")
    assert len(rows) == 8, fen
    out = []
    for r, row in enumerate(rows):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
            else:
                out.append((c.isupper(), PIECES.index(c.lower()), (7 - r) * 8 + f))
                f += 1
        assert f == 8, fen
    assert stm in ("w", "b"), fen
    return out, stm == "w"


def bucket_of(pieces, buckets):
    return (pieces - 2) // 4 if buckets == 8 else 0


def accumulate(fen, ft, bias):
    """(white view, black view, white to move?). Own pieces first, a1=0, black view flips the rank."""
    pieces, white_to_move = parse_fen(fen)
    white, black = bias.copy(), bias.copy()
    for is_white, t, sq in pieces:
        white += ft[(0 if is_white else 384) + t * 64 + sq]
        black += ft[(384 if is_white else 0) + t * 64 + (sq ^ 56)]
    return white, black, white_to_move, len(pieces)


def trunc_div(num, den):
    q = abs(num) // den
    return -q if num < 0 else q


def head(us, them, net, activation, ob, scale, limit=True):
    """Output head on the two accumulators with output bucket ob: (score, negative inexact division?)."""
    ft, bias, out, out_bias = net
    H = ft.shape[1]
    a, c = np.clip(us, 0, QA), np.clip(them, 0, QA)
    if activation == "screlu":
        a, c = a * a, c * c
    total = int(a @ out[ob, :H]) + int(c @ out[ob, H:])
    if activation == "screlu":
        num, den = (total + int(out_bias[ob]) * QA) * scale, QA * QA * QB
    else:
        num, den = (total + int(out_bias[ob])) * scale, QA * QB
    s = trunc_div(num, den)
    if limit:
        s = max(-SCORE_LIMIT, min(SCORE_LIMIT, s))
    return s, num < 0 and num % den != 0


def score(fen, net, activation, buckets, scale, limit=True):
    """(score, material bucket, pieces, negative numerator with an inexact division?)."""
    white, black, white_to_move, n = accumulate(fen, net[0], net[1])
    us, them = (white, black) if white_to_move else (black, white)
    b = bucket_of(n, 8)  # coverage always groups by material bucket, even for a one-bucket network
    s, inexact = head(us, them, net, activation, bucket_of(n, buckets), scale, limit)
    return s, b, n, inexact


def read_positions(path):
    return [l.strip() for l in open(path) if l.strip() and not l.startswith("#")]


def engine_scores(jar, network, fens, scalar):
    inp = ("uci\nsetoption name EvalType value NNUE\n"
           f"setoption name EvalFile value {network}\nsetoption name StrictNnue value true\nisready\n")
    inp += "".join(f"position fen {f}\neval\n" for f in fens) + "quit\n"
    cmd = ["java"] + ([] if scalar else ["--add-modules", "jdk.incubator.vector"]) + ["-jar", jar]
    res = subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=900)
    if res.returncode != 0:
        sys.exit(f"engine exited {res.returncode}: {res.stderr[-500:]}")
    scores = [int(m.group(1)) for m in re.finditer(r"int16 score\s+([+-]?\d+)\s+cp", res.stdout)]
    m = re.search(r"NNUE network sha256 ([0-9a-f]{64})", res.stdout)
    return scores, (m.group(1) if m else None)


def main():
    ap = argparse.ArgumentParser()
    for a in ("jar", "network", "quantised"):
        ap.add_argument(a)
    ap.add_argument("hidden", type=int)
    ap.add_argument("activation", choices=("crelu", "screlu"))
    ap.add_argument("buckets", type=int, choices=(1, 8))
    ap.add_argument("scale", type=int)
    ap.add_argument("positions")
    ap.add_argument("--scalar", action="store_true")
    ap.add_argument("--no-score-limit", action="store_true")
    ap.add_argument("--min-per-bucket", type=int, default=25)
    a = ap.parse_args()

    net = read_quantised(a.quantised, a.hidden, a.buckets)
    fens = read_positions(a.positions)
    ref = [score(f, net, a.activation, a.buckets, a.scale, not a.no_score_limit) for f in fens]
    got, reported = engine_scores(a.jar, a.network, fens, a.scalar)
    sha = hashlib.sha256(open(a.network, "rb").read()).hexdigest()

    failures = []
    if len(got) != len(fens):
        failures.append(f"parsed {len(got)} scores for {len(fens)} positions")
    per = {b: {"positions": 0, "exact": 0} for b in range(8)}
    diffs, bad = [], []
    for f, (r, b, _, _), g in zip(fens, ref, got):
        per[b]["positions"] += 1
        per[b]["exact"] += r == g
        diffs.append(abs(r - g))
        if r != g and len(bad) < 10:
            bad.append({"fen": f, "reference": r, "engine": g})
    exact = sum(d == 0 for d in diffs)
    if exact != len(fens):
        failures.append(f"{len(fens) - exact} differences")
    for b, p in per.items():
        if p["positions"] < a.min_per_bucket:
            failures.append(f"bucket {b} has {p['positions']} positions, fewer than {a.min_per_bucket}")
    if reported != sha:
        failures.append(f"engine loaded sha256 {reported}, file is {sha}")

    neg_inexact = sum(r[3] for r in ref)
    res = {"jar": a.jar.rsplit("/", 1)[-1], "network": a.network.rsplit("/", 1)[-1], "network_sha256": sha,
           "engine_reported_sha256": reported, "path": "scalar" if a.scalar else "vector",
           "activation": a.activation, "buckets": a.buckets, "hidden": a.hidden, "scale": a.scale,
           "score_limit_applied": not a.no_score_limit, "positions": len(fens), "exact": exact,
           "max_abs_diff": max(diffs) if diffs else None,
           "negative_inexact_division": neg_inexact, "limited_scores": sum(abs(r[0]) == SCORE_LIMIT for r in ref),
           "min_score": min(r[0] for r in ref), "max_score": max(r[0] for r in ref),
           "per_bucket": per, "first_differences": bad, "failures": failures}
    print(json.dumps(res))
    print(f"parity_v2 {'FAIL' if failures else 'OK'}: {exact}/{len(fens)} exact, max diff {res['max_abs_diff']}, "
          f"{neg_inexact} negative inexact, {res['path']} path, {a.network.rsplit('/', 1)[-1]}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
