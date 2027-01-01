#!/usr/bin/env python3
"""Tests of the tools of this folder, run before the freeze. usage: uv run --offline --with chess --with numpy --with pyarrow python test_h512.py"""
import json
import math
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import time

import chess
import numpy as np

import cut_h512_sets as cut
import evaluate_h512 as e
import quiet_host as quiet

GOOD = {"mean": (-2.0, -3.0, -1.0), "a": (-2.0, -3.0, -1.0), "b": (-2.0, -3.0, -1.0)}
KEYS = [(h, b) for h in e.HEADS for b in e.BLOCKS]


def case(c8=(-1.5, -1.5), s1=(-2.5, -2.5), s8=(-4.0, -4.0)):
    d = {("c1", "a"): 0.0, ("c1", "b"): 0.0}
    for h, pair in (("c8", c8), ("s1", s1), ("s8", s8)):
        d[h, "a"], d[h, "b"] = pair
    return d, {h: {s: dict(GOOD) for s in e.CONFIRM} for h in e.NEW}, dict.fromkeys(KEYS, 0.0), dict.fromkeys(KEYS, True)


def test_nomination_order_and_ties():
    assert e.judge(*case())["nominated_networks"] == ["h512_s8_a", "h512_s1_a"]
    assert e.judge(*case(s1=(-3.7, -3.7)))["nominated_heads"] == ["s1", "s8"]  # exactly 0.3 apart is equal: the cheaper first
    assert e.judge(*case(s1=(-3.69, -3.69)))["nominated_heads"] == ["s8", "s1"]
    assert e.judge(*case(c8=(-3.9, -3.9), s1=(-3.95, -3.95)))["nominated_heads"] == ["c8", "s1"]
    assert e.judge(*case(c8=(-.5, -.5), s1=(-.5, -.5)))["nominated_heads"] == ["s8"]
    assert e.judge(*case(c8=(-.5, -.5), s1=(-.5, -.5), s8=(-.9, -.9)))["nominated_heads"] == []


def test_holdout_limits():
    failed = lambda **k: e.judge(*case(**k))["failed"]
    assert failed(c8=(-1.0, -1.0))["c8"] == [] and failed(c8=(-1.0, -0.99))["c8"] != []
    assert failed(c8=(-2.2, 0.0))["c8"] == ["holdout: not below the control in block b"]
    assert failed(c8=(0.1, -2.2))["c8"] == ["holdout: not below the control in block a"]


def test_block_a_limit():
    assert e.goes_on(case(c8=(-.7, 0), s1=(0, 0), s8=(0, 0))[0]) and not e.goes_on(case(c8=(-.6999, -9), s1=(0, -9), s8=(0, -9))[0])
    got = e.judge(*case(c8=(-.69, -4), s1=(-.69, -4), s8=(-.69, -4)))
    assert got["stopped"] == "block A stopped the experiment" and not got["nominated_heads"]


def test_noise_limit():
    # one head moves by x between the blocks and nothing else does: the residual sum is 3 x^2 / 8, so run_sd = x / sqrt(8)
    for x, stops in ((0.98, False), (1.0, True)):
        got = e.judge(*case(s8=(-4 - x / 2, -4 + x / 2)))
        assert abs(got["run_sd"] - x / math.sqrt(8)) < 1e-12 and bool(got["stopped"]) == stops and bool(got["nominated_heads"]) != stops


def test_confirmation_of_both_blocks_and_of_the_network_that_plays():
    for who in ("mean", "a"):
        parts = case()
        parts[1]["s8"]["h512-games"][who] = (0.5, 0.1, 0.9)  # beyond its interval on one set, although the mean of the sets is below 0
        got = e.judge(*parts)
        assert len(got["failed"]["s8"]) == 1 and "s8" not in got["nominated_heads"]
        parts = case()
        parts[1]["s8"]["h512-general"][who], parts[1]["s8"]["h512-games"][who] = (0.2, -0.5, 0.9), (-0.2, -0.9, 0.5)  # mean of the sets exactly 0
        assert len(e.judge(*parts)["failed"]["s8"]) == 1
        parts[1]["s8"]["h512-games"][who] = (-0.21, -0.9, 0.5)
        assert e.judge(*parts)["failed"]["s8"] == []
    parts = case()
    parts[1]["s8"]["h512-games"]["b"] = (9.0, 8.0, 10.0)  # a value of block B alone is reported and decides only through the mean
    assert e.judge(*parts)["failed"]["s8"] == []


def test_endgame_of_both_blocks_and_of_the_network_that_plays():
    for a, b, failures in ((-2.5, -2.5, 0), (-2.51, 9.0, 1), (0.0, -5.01, 1), (-2.51, -2.51, 2), (0.0, -5.0, 0)):
        parts = case()
        parts[2]["s8", "a"], parts[2]["s8", "b"] = a, b
        got = e.judge(*parts)
        assert len(got["failed"]["s8"]) == failures and ("s8" in got["nominated_heads"]) == (failures == 0), (a, b)
        assert got["nominated_networks"][0] == ("h512_s8_a" if failures == 0 else "h512_s1_a")  # another head, never the other seed


def test_integer_range():
    for block in e.BLOCKS:
        parts = case()
        parts[3]["s8", block] = False
        assert e.judge(*parts)["nominated_heads"] == ["s1", "c8"]
    q = np.zeros(769 * 4 + 2 * 4 * 8 + 8, "<i2")
    q[769 * 4 + 8:769 * 4 + 12] = (30_000, -3_025, 0, 0)  # 33,025 in one half of bucket 1
    net = {"H": 4, "ob": 8, "act": "screlu", "q": q}
    assert e.integer_range(net)["fits"] and e.integer_range(net)["largest_half_sum_of_weights"] == 33_025
    q[769 * 4 + 10] = 1
    assert not e.integer_range(net)["fits"] and e.integer_range({**net, "act": "crelu"})["fits"]


def test_noise_and_intervals_with_a_noisy_shared_control():
    """Against brute force: errors are drawn for all eight runs, the control too, and the known values must come back."""
    rng, sd, effect, sums = np.random.default_rng(1), 0.2, dict(zip(e.HEADS, (0, -1.8, -2.7, -4.1))), []
    for _ in range(20_000):
        block = rng.normal(0, 0.05, 2)
        d = e.d_table({(h, b): 0.0067 * (1 + effect[h] / 100) * math.exp(block[int(b == "b")] + rng.normal(0, sd / 100)) for h, b in KEYS})
        x = e.effects(d)
        sums.append((e.run_sd(d) ** 2, *(v for k in ("SCReLU, main effect", "interaction", "SCReLU, 8 outputs, against the control") for v in (x[k]["points"], x[k]["low"]))))
    sums = np.array(sums)
    assert abs(sums[:, 0].mean() ** .5 / sd - 1) < 0.03  # the zero row does not shrink it
    # d is a ratio, so the noise of a run enters it times (1 + effect / 100), and that of the control times the sum of the others. This makes the
    # true standard error up to 4 percent smaller than the one of effects(), which leaves it out. The intervals are a little wide for it.
    scale = {h: 1 + effect[h] / 100 for h in e.HEADS}
    for at, true, weights in ((1, -2.5, (-.5, -.5, .5, .5)), (3, 0.4, (1, -1, -1, 1)), (5, -4.1, (-1, 0, 0, 1))):
        by_run = [w * scale[h] for w, h in zip(weights, e.HEADS)][1:]
        exact, used = math.sqrt((sum(by_run) ** 2 + sum(w * w for w in by_run)) / 2), math.sqrt(sum(w * w for w in weights) / 2)
        assert abs(sums[:, at].std() / sd - exact) < 0.02 and 0.95 < exact / used < 1, (at, sums[:, at].std() / sd, exact, used)
        assert abs(((sums[:, at + 1] <= true) & (true <= 2 * sums[:, at] - sums[:, at + 1])).mean() - 0.955) < 0.01


def test_position_interval_against_a_bootstrap_of_openings():
    rng = np.random.default_rng(2)
    unit = np.repeat(np.arange(700), rng.integers(1, 5, 700))
    shared = rng.normal(0, .5, 700)[unit]  # games of one opening resemble each other
    control = [np.exp(rng.normal(-5, 1, len(unit)) + shared) for _ in "ab"]
    new = [c * np.exp(rng.normal(-.02, .3, len(unit)) + .2 * shared) for c in control]
    d, low, high = e.paired(new, control, unit)
    members, draws = [np.flatnonzero(unit == g) for g in range(700)], []
    for _ in range(3000):
        i = np.concatenate([members[g] for g in rng.integers(0, 700, 700)])
        draws.append(sum(100 * (n[i].mean() / c[i].mean() - 1) for n, c in zip(new, control)) / 2)
    assert abs((high - low) / (2 * 1.96) / np.std(draws) - 1) < 0.06 and abs(d - np.mean(draws)) < 0.3
    apart = e.paired(new, control, np.arange(len(unit)))
    assert apart[0] == d and high - low > 1.1 * (apart[2] - apart[1])  # treating the games as independent would be too narrow here


def test_scores_of_a_small_network_by_hand():
    rng = np.random.default_rng(3)
    for act, ob in e.HEADS.values():
        H = 8
        q = np.concatenate([rng.integers(-60, 60, 768 * H), rng.integers(-20, 80, H), rng.integers(-90, 90, 2 * H * ob), rng.integers(-900, 900, ob)]).astype("<i2")
        net = {"H": H, "ob": ob, "act": act, "q": q}
        fens = [chess.STARTING_FEN, "8/8/4k3/8/2P5/8/4K3/8 b - - 0 1", "r3k2r/pppq1ppp/2n2n2/3p4/3P4/2N2N2/PPPQ1PPP/R3K2R b KQkq - 0 9"]
        got = e.cp(net, e.numerators(net, e.features(fens)), 400)
        for fen, value in zip(fens, got):
            b, total = chess.Board(fen), 0
            bucket = (len(b.piece_map()) - 2) // 4 if ob == 8 else 0
            for side, us in enumerate((b.turn, not b.turn)):
                for n in range(H):
                    a = int(q[768 * H + n])
                    for sq, pc in b.piece_map().items():
                        a += int(q[((0 if pc.color == us else 384) + (pc.piece_type - 1) * 64 + (sq if us else sq ^ 56)) * H + n])
                    a = min(max(a, 0), 255)
                    total += (a * a if act == "screlu" else a) * int(q[769 * H + bucket * 2 * H + side * H + n])
            total += int(q[-ob:][bucket]) * (255 if act == "screlu" else 1)
            den = 255 * 64 * (255 if act == "screlu" else 1)
            assert value == int(math.copysign(abs(total) * 400 // den, total)), (act, ob, fen)


def test_set_tools():
    rng, boards = random.Random(4), []
    for _ in range(40):
        b = chess.Board()
        for _ in range(rng.randrange(4, 90)):
            if b.is_game_over():
                break
            b.push(rng.choice(list(b.legal_moves)))
        boards.append(b)
    kind = np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("rest", "u1", 8)])
    a = np.zeros(len(boards), kind)
    for r, b in zip(a, boards):  # the record of the trainer: squares and colours from the side to move
        pieces = sorted((sq if b.turn else sq ^ 56, (0 if p.color == b.turn else 8) | (p.piece_type - 1)) for sq, p in b.piece_map().items())
        r["occ"] = sum(1 << sq for sq, _ in pieces)
        for i, (_, p) in enumerate(pieces):
            r["pcs"][i // 2] |= p << (4 * (i % 2))
    with tempfile.TemporaryDirectory() as t:
        path = pathlib.Path(t) / "x.bf"
        a.tofile(path)
        assert [int(k) for k in cut.bf_keys(path, 99)] == [cut.v.canon_key(b) for b in boards]

    class Free(set):
        def take(self, b):
            k = cut.v.canon_key(b)
            return not (k in self or self.add(k))
    game, taken = ("m", 7, chess.STARTING_FEN, ("e4", "e5", "Nf3")), Free()
    got = [cut.from_game(game, rng, taken) for _ in range(4)]
    assert sorted(r["ply"] for r in got[:3]) == [1, 2, 3] and got[3] is None  # never the opening position itself, and no position twice
    mirrored = chess.Board("8/8/4k3/8/2P5/8/4K3/8 w - - 0 1").transform(chess.flip_horizontal)
    assert cut.v.canon_key(mirrored) == cut.v.canon_key(chess.Board("8/8/4k3/8/2P5/8/4K3/8 w - - 0 1"))


def test_quiet_host_rule():
    at = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(1_800_000_000 + s))
    row = lambda s, load=0.0, cpu=40.0: {"utc": at(s), "loadavg": f"{load:.2f} 0.10 0.10 1/300 1", "host_cpu_pct": cpu}
    calm = [row(2 + 32 * i) for i in range(40)]
    end = at(2 + 32 * 39 + 20)
    base = quiet.judge(calm, at(0), end)
    assert base["valid"] and (base["disturbed"], base["expected_with_lost"]) == (0, 40)
    swap = lambda *new: [dict(calm[i], **x) for i, x in new] + [c for i, c in enumerate(calm) if i not in {i for i, _ in new}]
    ordered = lambda x: sorted(x, key=lambda r: r["utc"])
    two = quiet.judge(ordered(swap((5, {"loadavg": "0.51 0 0 1/1 1"}), (6, {"host_cpu_pct": 70.1}))), at(0), end)
    assert two["valid"] and two["share"] == 0.05  # exactly 5 percent is disclosed, more is invalid
    three = quiet.judge(ordered(swap((0, {"host_cpu_pct": None}), (5, {"loadavg": "0.51 0 0 1/1 1", "host_cpu_pct": 99.0}), (39, {"host_cpu_pct": 71.0}))), at(0), end)
    assert not three["valid"] and three["disturbed"] == 3  # a missing reading, one sample with two reasons counted once, and the last sample
    assert quiet.judge(ordered(swap((5, {"loadavg": "0.50 0 0 1/1 1"}), (6, {"host_cpu_pct": 70.0}))), at(0), end)["disturbed"] == 0
    gap = quiet.judge(calm[:10] + calm[14:], at(0), end)
    assert gap["by_reason"]["lost"] == 4 and gap["expected_with_lost"] == 40 and not gap["valid"]
    assert quiet.judge(calm[3:], at(0), end)["by_reason"]["lost"] == 2 and quiet.judge(calm[:37], at(0), end)["by_reason"]["lost"] == 3  # start and end
    assert not quiet.judge([], at(0), end)["valid"] and not quiet.judge([], at(0), at(10))["valid"]


def test_quiet_host_sees_a_busy_process_and_not_its_own():
    with tempfile.TemporaryDirectory() as t:
        burn = subprocess.Popen([sys.executable, "-c", "while True: pass"], cwd=t)
        try:
            before = quiet.cpu_by_process()
            time.sleep(3)
            after = quiet.cpu_by_process()
            assert any(x[0] > 1.5 for x in quiet.others(before, after, ["/nowhere"])) and all(x[0] < 1.5 for x in quiet.others(before, after, [t]))
            out = pathlib.Path(t) / "r.jsonl"
            assert quiet.record(out, ["sleep", "4"], step=1.5) == 0
            rows = [json.loads(x) for x in out.read_text().splitlines()]
            assert len(rows) == 3 and all(0.8 < r["wsl_busy_threads"] < 6 for r in rows) and abs(sum(r["seconds"] for r in rows) - 4) < 0.5
        finally:
            burn.kill()
            burn.wait()


if __name__ == "__main__":
    os.chdir(pathlib.Path(__file__).resolve().parent)
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
