#!/usr/bin/env python3
"""Offline evaluation and the frozen selection rule of the H=512 output-head experiment.

  smoke    the layout of the smoke run's checkpoint against the trainer's own evaluations
  known    reproduce the recorded results of the eight stage A networks and of s512_base, or fail
  block-a  the four networks of block A on the holdout only, and the decision about block B
  final    all eight networks on every set, once, then the rule. Refuses to run twice or against the decision of block A

usage: evaluate_h512.py {smoke | known | block-a | final} --work DIR

Scores are exact integers with one truncating division, as in compare_vnue_v2.py (stage A). Units of the rule:
  d        100 * (error of a network / error of the CReLU, 1-output network of the same block - 1). Negative is better
  endgame  percentage points of classification (threshold 100 cp, fitted scale) against that same control
The control is 0 by construction in both, and its own seed noise is in all three other values of its block.
"""
import argparse
import hashlib
import json
import math
import pathlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
INV = HERE.parent
QA, QB, INT32 = 255, 64, 2**31 - 1
HEADS = {"c1": ("crelu", 1), "c8": ("crelu", 8), "s1": ("screlu", 1), "s8": ("screlu", 8)}
NEW, BLOCKS = ("c8", "s1", "s8"), ("a", "b")  # NEW is in the order of cost, cheapest first
SEEDS = {"a": 20261222, "b": 20261223}
TRAIN = {"a": "c4f3daf0ed21edbe16885c007539d4192e33cca8de12990ed631125be3a5435b", "b": "fa247e795c67c5830358ad6436253f2498b6fdbbf98aec877d2d4aa3185cbf54"}
CONFIRM = ("h512-general", "h512-games")

# The registered numbers.
CONTINUE_D, PASS_D, NOISE_MAX, TIE_D, ENDGAME_MAX_LOSS, MAX_NOMINATED = -0.7, -1.0, 0.35, 0.3, 2.5, 2
T3 = 3.182446  # two-sided 95 percent, 3 degrees of freedom


# ---------------------------------------------------------------- the rule

def d_table(error):
    """{(head, block): error} to {(head, block): d}. The control row is exactly 0."""
    return {(h, b): 100 * (error[h, b] / error["c1", b] - 1) for h, b in error}


def goes_on(d):
    return min(d[h, "a"] for h in NEW) <= CONTINUE_D


def run_sd(d):
    """Standard deviation of one training run, in points, from the 4 x 2 table of d with its zero row.

    d(h, b) = effect(h) + e(h, b) - e(c1, b): the noise of the control is a constant of its block, so removing block means removes it, in the
    zero row as well. The residuals are those of the e alone. 8 values, 4 heads and 1 block difference leave 3 degrees of freedom."""
    t = np.array([[d[h, b] for b in BLOCKS] for h in HEADS])
    r = t - t.mean(1, keepdims=True) - t.mean(0) + t.mean()
    return math.sqrt((r**2).sum() / 3)


def effects(d):
    """Exploratory. Variance of a contrast of the 8 runs: sd^2 * sum(c^2) / 2 blocks, with c the weights of the runs, control included."""
    m, sd = {h: (d[h, "a"] + d[h, "b"]) / 2 for h in HEADS}, run_sd(d)
    contrast = {"SCReLU, main effect": (-.5, -.5, .5, .5), "eight outputs, main effect": (-.5, .5, -.5, .5), "interaction": (1, -1, -1, 1),
                "CReLU, 8 outputs, against the control": (-1, 1, 0, 0), "SCReLU, 1 output, against the control": (-1, 0, 1, 0), "SCReLU, 8 outputs, against the control": (-1, 0, 0, 1)}
    out = {}
    for name, c in contrast.items():
        value, half = sum(w * m[h] for w, h in zip(c, HEADS)), T3 * sd * math.sqrt(sum(w * w for w in c) / 2)
        out[name] = {"points": value, "low": value - half, "high": value + half}
    return out


def judge(d, confirm, endgame, int32_ok):
    """Everything after block B.  confirm[head][set][who] = (d, low, high) with who in mean, a, b.  endgame and int32_ok by (head, block)."""
    sd, failed = run_sd(d), {}
    for h in NEW:
        f = failed[h] = []
        if (d[h, "a"] + d[h, "b"]) / 2 > PASS_D:
            f.append("holdout: the mean of the blocks is above -1.0")
        f += [f"holdout: not below the control in block {b}" for b in BLOCKS if d[h, b] >= 0]
        for who, label in (("mean", "both blocks"), ("a", "the network of block A")):  # the second line of each pair is about the network that would play
            c = [confirm[h][s][who] for s in CONFIRM]
            if (c[0][0] + c[1][0]) / 2 >= 0:
                f.append(f"confirmation, {label}: the mean of the two sets is not below 0")
            f += [f"confirmation, {label}: {s} is worse than the control beyond its interval" for s, x in zip(CONFIRM, c) if x[1] > 0]
        if (endgame[h, "a"] + endgame[h, "b"]) / 2 < -ENDGAME_MAX_LOSS:
            f.append("endgame, both blocks: more than 2.5 points below the control")
        if endgame[h, "a"] < -ENDGAME_MAX_LOSS:
            f.append("endgame, the network of block A: more than 2.5 points below s512_base")
        f += [f"integer range: the network of block {b} can leave 32 bits" for b in BLOCKS if not int32_ok[h, b]]
    stop = None if goes_on(d) else "block A stopped the experiment"
    stop = stop or (f"noise check: {sd:.3f} points is above {NOISE_MAX}" if sd > NOISE_MAX else None)
    left, order = [h for h in NEW if not failed[h]], []
    while left and not stop and len(order) < MAX_NOMINATED:
        mean = {h: (d[h, "a"] + d[h, "b"]) / 2 for h in left}
        order.append(next(h for h in NEW if h in left and mean[h] <= min(mean.values()) + TIE_D))  # the cheapest of those that count as equal
        left.remove(order[-1])
    return {"run_sd": sd, "stopped": stop, "failed": failed, "nominated_heads": order, "nominated_networks": [run_name(h, "a") for h in order]}


# ---------------------------------------------------------------- networks and scores

def run_name(head, block):
    return "s512_base" if (head, block) == ("c1", "a") else f"h512_{head}_{block}"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()


def load(folder, name, hidden, act, ob, seed=None, train=None, superbatches=40, batches=6104):
    """Weights of the last checkpoint, after its hashes and the identity of the run have been compared with the records of run_r3.py."""
    parts = sorted((json.loads(p.read_text()) for p in folder.glob("accepted-*.json")), key=lambda r: r["start_sb"])
    last = parts[-1]
    raw, quant = folder / f"{name}-{superbatches}/raw.bin", folder / f"{name}-{superbatches}/quantised.bin"
    assert (sha(raw), sha(quant)) == (last["raw_sha256"], last["quantised_sha256"]), f"{name}: checkpoint is not the recorded one"
    assert [n for r in parts for n in range(r["start_sb"], r["end_sb"] + 1)] == list(range(1, superbatches + 1)), f"{name}: superbatches"
    for r in parts:
        got = (r["name"], r["hidden"], r["act"], r["ob"], r["loss"], r["batches"], r["seed"], r["train_sha256"])
        assert got == (name, hidden, act, ob, "mse", batches, seed or r["seed"], train or r["train_sha256"]), f"{name}: {got}"
    n = 769 * hidden + 2 * hidden * ob + ob
    net = {"name": name, "H": hidden, "act": act, "ob": ob, "seconds": sum(r["seconds"] for r in parts), "raw_sha256": last["raw_sha256"], "quantised_sha256": last["quantised_sha256"],
           "seed": last["seed"], "train_sha256": last["train_sha256"], "q": np.fromfile(quant, "<i2", n), "f": np.fromfile(raw, "<f4", n)}
    # the order of the output weights in raw.bin is taken from the trainer's own evaluations, and the quantised file must be the rounded one
    probes = [(line[5:].split(" cp ")[1].split(" | ")[0], float(line[5:].split(" cp ")[0])) for r in parts[-1:] for line in r["probe_evals"]]
    x = features([p[0] for p in probes])
    net["layout_error_cp"] = float(np.abs(400 * floats(net, x) - [p[1] for p in probes]).max())
    assert probes and net["layout_error_cp"] < 0.05, f"{name}: {net['layout_error_cp']} cp from the trainer's own evaluations"
    out = net["f"][769 * hidden:-ob].reshape(2 * hidden, ob).T if ob > 1 else net["f"][769 * hidden:-1].reshape(1, -1)
    assert np.abs(out * QB - net["q"][769 * hidden:-ob].reshape(ob, -1)).max() <= 0.5001, f"{name}: quantised output weights"
    return net


def features(fens):
    us, them, men = np.full((len(fens), 32), 768, np.int16), np.full((len(fens), 32), 768, np.int16), np.zeros(len(fens), np.int64)
    for i, fen in enumerate(fens):
        board, stm = fen.split()[:2]
        n, white = 0, stm == "w"
        for r, rank in enumerate(board.split("/")):
            f = 0
            for ch in rank:
                if ch.isdigit():
                    f += int(ch)
                    continue
                sq, piece, mine = (7 - r) * 8 + f, "PNBRQK".index(ch.upper()) * 64, ch.isupper() == white
                us[i, n], them[i, n] = (0 if mine else 384) + piece + (sq if white else sq ^ 56), (384 if mine else 0) + piece + (sq ^ 56 if white else sq)
                n, f = n + 1, f + 1
        men[i] = n
    return us, them, men


def holdout(path):
    a = np.fromfile(path, np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("rest", "u1", 6)]))
    bits = np.unpackbits(np.ascontiguousarray(a["occ"]).view("u1").reshape(-1, 8), axis=1, bitorder="little").astype(bool)
    nib, men = np.stack([a["pcs"] & 15, a["pcs"] >> 4], axis=2).reshape(len(a), 32), bits.sum(1).astype(np.int64)
    us, them = np.full((len(a), 32), 768, np.int16), np.full((len(a), 32), 768, np.int16)
    row, sq = np.nonzero(bits)
    k = np.arange(len(row)) - np.r_[0, np.cumsum(men)[:-1]][row]
    p = nib[row, k].astype(int)
    us[row, k], them[row, k] = 384 * (p >> 3) + 64 * (p & 7) + sq, 384 * (1 - (p >> 3)) + 64 * (p & 7) + (sq ^ 56)
    return (us, them, men), a["score"].astype(float)


def half(ft, bias, idx):
    acc = np.repeat(bias[None], len(idx), 0)
    for k in range(32):
        acc += ft[idx[:, k]]
    return acc


def buckets(net, men):
    return (men - 2) // 4 if net["ob"] == 8 else np.zeros(len(men), int)


def numerators(net, x):
    """Exact integers N with score = trunc(N * scale / denominator). float64 holds them: every partial sum is far below 2^53."""
    H, ob, q, (us, them, men) = net["H"], net["ob"], net["q"], x
    ft = np.vstack([q[:768 * H].reshape(768, H), np.zeros((1, H), "<i2")]).astype(np.int32)
    b, o, ob_bias = q[768 * H:769 * H].astype(np.int32), q[769 * H:-ob].reshape(ob, 2 * H).astype(float), q[-ob:].astype(float)
    bk, out, squared = buckets(net, men), np.empty(len(us)), net["act"] == "screlu"
    for i in range(0, len(us), 1000):
        a = np.clip(np.concatenate([half(ft, b, us[i:i + 1000]), half(ft, b, them[i:i + 1000])], 1), 0, QA).astype(float)
        out[i:i + 1000] = np.einsum("ij,ij->i", a * a if squared else a, o[bk[i:i + 1000]]) + ob_bias[bk[i:i + 1000]] * (QA if squared else 1)
    return out.astype(np.int64)


def denominator(net):
    return QA * QB * (QA if net["act"] == "screlu" else 1)


def cp(net, num, scale):
    return (np.sign(num) * (np.abs(num) * scale // denominator(net))).astype(float)


def floats(net, x):
    H, ob, f, (us, them, men) = net["H"], net["ob"], net["f"], x
    ft, b = np.vstack([f[:768 * H].reshape(768, H), np.zeros((1, H), "<f4")]).astype(float), f[768 * H:769 * H].astype(float)
    o = f[769 * H:-ob].reshape(2 * H, ob).T.astype(float) if ob > 1 else f[769 * H:-1].reshape(1, -1).astype(float)
    bk, out = buckets(net, men), np.empty(len(us))
    for i in range(0, len(us), 1000):
        a = np.clip(np.concatenate([half(ft, b, us[i:i + 1000]), half(ft, b, them[i:i + 1000])], 1), 0, 1)
        out[i:i + 1000] = np.einsum("ij,ij->i", a * a if net["act"] == "screlu" else a, o[bk[i:i + 1000]]) + f[-ob:][bk[i:i + 1000]]
    return out


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def errors(score, target):
    return (sigmoid(score / 400) - sigmoid(target / 400)) ** 2


def fitted_scale(num, net, work):
    """The base-10 calibration of eval_r3.py: K fitted to Classical on 200,000 holdout positions, then the scale with the smallest error."""
    target = np.array([float(x.split("\t")[1]) for x in (work / "cand/hold.tsv").read_text().splitlines()])
    classical = np.empty(len(target))
    for x in (work / "cand/hold-classical.all").read_text().splitlines():
        i, value = x.split("\t")
        classical[int(i)] = int(value)
    p = 1 / (1 + 10 ** (-np.clip(target, -3200, 3200) / 400))
    err = lambda s, k: np.mean((1 / (1 + 10 ** (-k * np.clip(s, -3200, 3200) / 400)) - p) ** 2)
    k = min(np.arange(0.2, 3.0, 0.001), key=lambda kk: err(classical, kk))
    raw = num[:len(target)] / (QA if net["act"] == "screlu" else 1)
    best = min(range(300, 701), key=lambda s: err(np.trunc(raw * s / (QA * QB)), k))
    assert 300 < best < 700, f"fitted scale {best} is at the edge of the search"
    return best


def right(score, wdl):
    """1 where the class at 100 cp is the class of the tables. A cursed win or a blessed loss is a draw, as in stage A."""
    return (np.where(score > 100, 1, np.where(score < -100, -1, 0)) == np.where(wdl == 2, 1, np.where(wdl == -2, -1, 0))).astype(float)


def integer_range(net):
    w = np.abs(net["q"][769 * net["H"]:-net["ob"]].astype(np.int64)).reshape(net["ob"], 2, net["H"]).sum(2)
    most = int(w.max()) * (QA * QA if net["act"] == "screlu" else QA)
    return {"largest_half_sum_of_weights": int(w.max()), "share_of_int32": most / INT32, "fits": most <= INT32}


def paired(new, control, unit):
    """d of the mean errors and its 95 percent interval from the positions, for one or more blocks whose d are averaged. new and control are
    lists with one array per block. Each block is divided by its own control (delta method), and all rows of a unit (an opening) are added
    up before squaring. The interval knows nothing about seeds."""
    d = sum(100 * (n.mean() / c.mean() - 1) for n, c in zip(new, control)) / len(new)
    z = sum(100 * (n - n.mean() / c.mean() * c) / c.mean() for n, c in zip(new, control)) / len(new)
    _, group = np.unique(unit, return_inverse=True)
    sums = np.bincount(group, z)
    se = math.sqrt(len(sums) / (len(sums) - 1) * (sums**2).sum()) / len(z)
    return d, d - 1.959964 * se, d + 1.959964 * se


# ---------------------------------------------------------------- commands

SETS = {}  # filled before the workers are forked, so that they share it


def measure(job):
    net, names = job
    out = {k: net[k] for k in ("name", "H", "act", "ob", "seed", "seconds", "raw_sha256", "quantised_sha256", "train_sha256", "layout_error_cp")}
    num = {s: numerators(net, SETS[s][0]) for s in names}
    out["scale"] = fitted_scale(num["holdout"], net, SETS["work"])
    out["int32"] = integer_range(net)
    x, target = SETS["holdout"]
    h400, men = cp(net, num["holdout"], 400), (x[2] - 2) // 4
    e = errors(h400, target)
    out["holdout_error"], out["holdout_error_fitted_scale"] = float(e.mean()), float(errors(cp(net, num["holdout"], out["scale"]), target).mean())
    out["holdout_error_by_bucket"] = [float(e[men == b].mean()) for b in range(8)]
    out["largest_score_on_holdout_cp"] = float(np.abs(cp(net, num["holdout"], out["scale"])).max())
    head = tuple(a[:100_000] for a in x)
    f = 400 * floats(net, head)
    out["quantisation"] = {"mean_abs_cp": float(np.abs(f - h400[:100_000]).mean()), "error_float_100k": float(errors(f, target[:100_000]).mean()), "error_integer_100k": float(e[:100_000].mean())}
    arrays = {}
    for s in names[1:]:
        t = SETS[s][1]
        arrays[s] = right(cp(net, num[s], out["scale"]), t) if "endgame" in s else errors(cp(net, num[s], 400), t)
    return out, arrays


def run(nets, names, workers=6):
    with ProcessPoolExecutor(workers) as pool:
        return {r[0]["name"]: r for r in pool.map(measure, [(n, names) for n in nets])}


def read_set(path, key):
    items = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    return features([r["fen"] for r in items]), np.array([r[key] for r in items], float), items


def ours(work, blocks):
    return [load(work / ("direction-study/runs" if (h, b) == ("c1", "a") else "h512-heads/runs") / run_name(h, b), run_name(h, b), 512, *HEADS[h], SEEDS[b], TRAIN[b]) for b in blocks for h in HEADS]


def known(work):
    stage_a = INV / "2026-12-21-vnue-v2-output-head-data"
    want = json.loads((stage_a / "results/comparison.json").read_text())["networks"]
    want = {r["name"]: r for r in (want.values() if isinstance(want, dict) else want)}
    nets = [load(next(p for p in (work / "vnue-v2/runs" / n, work / "direction-study/runs" / n) if p.exists()), n, 256, r["act"], r["ob"], r["seed"]) for n, r in want.items()]
    nets.append(load(work / "direction-study/runs/s512_base", "s512_base", 512, "crelu", 1, SEEDS["a"], TRAIN["a"]))
    for s, key in (("general", "sf_cp_stm"), ("endgame", "wdl")):
        SETS[s] = read_set(stage_a / f"sets/vnue-v2-{s}.jsonl", key)
    got = run(nets, ["holdout", "general", "endgame"])
    worst = 0
    for n, r in want.items():
        g, a = got[n]
        pairs = [(g["holdout_error"], r["holdout_mse_raw400"]), (a["general"].mean(), r["new_general_mse_raw400"]), (a["endgame"].mean(), r["new_endgame_acc_100cp_cal"]), (g["scale"], r["scale_b10"])]
        worst = max(worst, *(abs(x / y - 1) for x, y in pairs))
        assert g["int32"]["largest_half_sum_of_weights"] == r["weight_audit"]["max_persp_sum_abs_w"], n
    g = got["s512_base"][0]
    assert worst < 1e-12 and (round(g["holdout_error"], 6), g["scale"]) == (0.006738, 448), (worst, g)
    print(f"known answers reproduced: 8 networks of stage A (4 values each, largest relative difference {worst:.1e}) and s512_base ({g['holdout_error']:.9f}, scale {g['scale']})")
    return {n: r[0] for n, r in got.items()}


def smoke(work):
    net = load(work / "h512-heads/runs/smoke", "smoke", 512, "screlu", 8, SEEDS["a"], TRAIN["a"], 1, 200)
    return {k: net[k] for k in ("name", "H", "act", "ob", "seconds", "raw_sha256", "quantised_sha256", "layout_error_cp")}


def block_a(work):
    got = run(ours(work, "a"), ["holdout"], 4)
    d = d_table({(h, "a"): got[run_name(h, "a")][0]["holdout_error"] for h in HEADS})
    return {"networks": {n: r[0] for n, r in got.items()}, "d": {h: d[h, "a"] for h in HEADS}, "limit": CONTINUE_D, "train_block_b": goes_on(d)}


def final(work):
    assert json.loads((HERE / "results/block-a.json").read_text())["train_block_b"], "block A stopped the experiment"
    large, unit = work / "h512-heads/sets", {}
    sums = dict(reversed(x.split()) for x in (HERE / "sets/SHA256SUMS").read_text().splitlines())
    for name, folder, key in (("h512-general", large, "sf_cp_stm"), ("h512-games", large, "sf_cp_stm"), ("h512-endgame-static", HERE / "sets", "wdl")):
        assert sha(folder / f"{name}.jsonl") == sums[f"{name}.jsonl"], f"{name} is not the frozen set"
        SETS[name] = read_set(folder / f"{name}.jsonl", key)
        unit[name] = np.array([r.get("opening", r["id"]) for r in SETS[name][2]])
    nets, eg = ours(work, "ab"), "h512-endgame-static"
    got = run(nets, ["holdout", *CONFIRM, eg])
    arr = lambda h, b, s: got[run_name(h, b)][1][s]
    d = d_table({(h, b): got[run_name(h, b)][0]["holdout_error"] for h in HEADS for b in BLOCKS})
    confirm = {h: {s: {who: paired([arr(h, b, s) for b in bs], [arr("c1", b, s) for b in bs], unit[s]) for who, bs in (("mean", "ab"), ("a", "a"), ("b", "b"))} for s in CONFIRM} for h in NEW}
    endgame = {(h, b): 100 * float((arr(h, b, eg) - arr("c1", b, eg)).mean()) for h in HEADS for b in BLOCKS}
    fits = {(h, b): got[run_name(h, b)][0]["int32"]["fits"] for h in HEADS for b in BLOCKS}
    classes, quiet = np.array([r["class"] for r in SETS[eg][2]]), {s: np.array([r["move_class"] == "quiet" for r in SETS[s][2]]) for s in CONFIRM}
    plain = lambda t: {f"{h}_{b}": x for (h, b), x in t.items()}
    return {"networks": {n: r[0] for n, r in got.items()}, "d_holdout": plain(d), "effects_exploratory": effects(d), "confirmation": confirm,
            "confirmation_errors": {s: {n: float(r[1][s].mean()) for n, r in got.items()} for s in CONFIRM},
            "confirmation_quiet_positions_only": {h: {s: {b: paired([arr(h, b, s)[quiet[s]]], [arr("c1", b, s)[quiet[s]]], unit[s][quiet[s]]) for b in BLOCKS} for s in CONFIRM} for h in NEW},
            "endgame_points_against_control": plain(endgame), "endgame_percent": {n: 100 * float(r[1][eg].mean()) for n, r in got.items()},
            "endgame_percent_by_class": {str(c): {n: 100 * float(r[1][eg][classes == c].mean()) for n, r in got.items()} for c in dict.fromkeys(classes)},
            "rule": judge(d, confirm, endgame, fits)}


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("command", choices=["smoke", "known", "block-a", "final"]), p.add_argument("--work", type=pathlib.Path, required=True)
    a = p.parse_args()
    out = HERE / f"results/{a.command}.json"
    assert not out.exists(), f"{out.name} exists. Every set is evaluated once"
    out.parent.mkdir(exist_ok=True)
    assert sha(a.work / "full/holdout.bf") == "10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a"
    if a.command != "smoke":
        SETS.update(work=a.work, holdout=holdout(a.work / "full/holdout.bf"))
    result = {"smoke": smoke, "known": known, "block-a": block_a, "final": final}[a.command](a.work)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k in ("d", "train_block_b", "d_holdout", "rule")}, indent=1))


if __name__ == "__main__":
    main()
