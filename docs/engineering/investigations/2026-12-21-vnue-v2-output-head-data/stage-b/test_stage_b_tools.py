#!/usr/bin/env python3
"""Tests for convert_vnue_v2.py, v1_to_v2.py and the reference in parity_v2.py.

Run: python -m unittest test_stage_b_tools   (numpy required, nothing else)
"""
import struct
import unittest

import numpy as np

import convert_vnue_v2 as conv
import parity_v2 as ref
import v1_to_v2


def make_quantised(H, buckets, ft=None, bias=None, out=None, out_bias=None):
    """A quantised.bin image with bullet's filler. Defaults give distinct values everywhere."""
    ft = np.arange(768 * H, dtype=np.int64) % 21 - 10 if ft is None else ft
    bias = np.arange(H) + 1 if bias is None else bias
    out = np.arange(1, buckets * 2 * H + 1) if out is None else out
    out_bias = 1000 + 10 * np.arange(buckets) if out_bias is None else out_bias
    body = np.concatenate([np.ravel(a) for a in (ft, bias, out, out_bias)]).astype("<i2").tobytes()
    pad = (len(body) + 63) // 64 * 64 - len(body)
    return body + (b"bullet" * 11)[:pad]


def read_utf(data, pos):
    n, = struct.unpack_from(">H", data, pos)
    return data[pos + 2: pos + 2 + n].decode("ascii"), pos + 2 + n


def parse_v2(data):
    """Independent reader of the version 2 layout in the plan, section 3. Rejects trailing bytes."""
    assert data[:4] == b"VNUE"
    keys = ("version", "arch", "featureSet", "H", "quantVersion", "qa", "qb", "scale", "activation", "buckets")
    f = dict(zip(keys, struct.unpack_from(">10i", data, 4)))
    pos = 44
    f["name"], pos = read_utf(data, pos)
    f["commit"], pos = read_utf(data, pos)
    f["created"], = struct.unpack_from(">q", data, pos)
    pos += 8
    H, nb = f["H"], f["buckets"]

    def take(count, dt):
        nonlocal pos
        a = np.frombuffer(data, dtype=dt, count=count, offset=pos).astype(np.int64)
        pos += count * np.dtype(dt).itemsize
        return a

    f["ft"] = take(768 * H, ">i2").reshape(768, H)
    f["bias"] = take(H, ">i2")
    f["out"] = take(nb * 2 * H, ">i2").reshape(nb, 2 * H)
    f["out_bias"] = take(nb, ">i4")
    assert pos == len(data), "trailing bytes"
    return f


class ConverterTest(unittest.TestCase):
    H = 8

    def test_round_trip_with_eight_distinct_buckets(self):
        H = self.H
        raw = make_quantised(H, 8)
        data, info = conv.convert(raw, "net-a", H, "screlu", 8, 450)
        f = parse_v2(data)
        self.assertEqual((f["version"], f["arch"], f["featureSet"], f["H"], f["quantVersion"], f["qa"], f["qb"]),
                         (2, 1, 1, H, 1, 255, 64))
        self.assertEqual((f["scale"], f["activation"], f["buckets"], f["name"], f["commit"], f["created"]),
                         (450, 1, 8, "net-a", "bullet-d8a6bee2", 0))
        n = 768 * H + H + 16 * H + 8
        v = np.frombuffer(raw, dtype="<i2", count=n).astype(np.int64)
        src_out = v[769 * H: 769 * H + 16 * H]
        self.assertEqual(len(set(f["out"].ravel().tolist())), 16 * H)
        np.testing.assert_array_equal(f["out"], src_out.reshape(8, 2 * H))
        np.testing.assert_array_equal(f["bias"], v[768 * H: 769 * H])
        np.testing.assert_array_equal(f["out_bias"], 1000 + 10 * np.arange(8))
        # rank flip: Vex row (piece block, rank r, file x) holds bullet row (block, rank 7 - r, file x)
        ft = v[: 768 * H].reshape(768, H)
        for i in (0, 1, 8, 63, 64, 100, 383, 384, 767):
            np.testing.assert_array_equal(f["ft"][i], ft[(i & ~63) | ((i & 63) ^ 56)])
        self.assertEqual(info["bytes"], len(data))

    def test_transposed_output_layout_is_detected(self):
        H = self.H
        data, _ = conv.convert(make_quantised(H, 8), "n", H, "crelu", 8, 450)
        got = parse_v2(data)["out"]
        n = 768 * H + H
        v = np.frombuffer(make_quantised(H, 8), dtype="<i2", count=n + 16 * H + 8).astype(np.int64)
        flat = v[n: n + 16 * H]
        self.assertTrue(np.array_equal(got, flat.reshape(8, 2 * H)))
        self.assertFalse(np.array_equal(got, flat.reshape(2 * H, 8).T))

    def test_one_bucket_and_crelu(self):
        data, _ = conv.convert(make_quantised(5, 1), "n", 5, "crelu", 1, 443)
        f = parse_v2(data)
        self.assertEqual((f["buckets"], f["activation"], f["out"].shape, f["out_bias"].tolist()), (1, 0, (1, 10), [1000]))

    def test_output_is_reproducible(self):
        raw = make_quantised(6, 8)
        self.assertEqual(conv.convert(raw, "n", 6, "crelu", 8, 450)[0], conv.convert(raw, "n", 6, "crelu", 8, 450)[0])

    def refused(self, raw, name="n", H=8, act="crelu", buckets=1, scale=443):
        with self.assertRaises(conv.Refused):
            conv.convert(raw, name, H, act, buckets, scale)

    def test_refusals(self):
        H = 8
        ok = make_quantised(H, 1)
        conv.convert(ok, "n", H, "crelu", 1, 443)
        self.refused(ok, scale=0)
        self.refused(ok, scale=10_001)
        self.refused(ok, H=0)
        self.refused(ok, H=4097)
        self.refused(ok, act="relu")
        self.refused(ok, buckets=2)
        for name in ("", "caf\u00e9", "a\x00b", "a\x80b"):
            self.refused(ok, name=name)
        self.refused(ok + b"\x00" * 64)  # one block too long
        self.refused(ok[:-64])  # one block too short
        bad_filler = bytearray(ok)
        bad_filler[-1] ^= 1
        self.refused(bytes(bad_filler))

    def test_accumulator_bounds_are_refused(self):
        H = 8
        ft = np.zeros((768, H), dtype=np.int64)
        ft[:33, 0] = 1000  # 32 largest sum to 32,000
        conv.convert(make_quantised(H, 1, ft=ft), "n", H, "crelu", 1, 443)  # 32,000 + bias 1 is fine
        ft[:33, 0] = 1024  # 32 x 1024 = 32,768 plus bias 1 = 32,769
        self.refused(make_quantised(H, 1, ft=ft))
        ft = np.zeros((768, H), dtype=np.int64)
        ft[:33, 1] = -1025  # 32 x -1025 = -32,800, bias 2 gives -32,798
        self.refused(make_quantised(H, 1, ft=ft))
        ft[:33, 1] = -1024  # -32,768 + 2 = -32,766 is fine
        conv.convert(make_quantised(H, 1, ft=ft), "n", H, "crelu", 1, 443)

    def test_half_sum_limits(self):
        # CReLU limit per half: 2,147,483,647 // 255 = 8,421,504 (not reachable with H <= 4096 in int16 units
        # unless H is large); SCReLU: 33,025.
        H = 300
        w = np.zeros((1, 2 * H), dtype=np.int64)
        w[0, :H] = 32767  # 300 x 32,767 = 9,830,100 > 8,421,504
        self.refused(make_quantised(H, 1, out=w), H=H, act="crelu")
        w[0, :H] = 28000  # 8,400,000 fits
        conv.convert(make_quantised(H, 1, out=w), "n", H, "crelu", 1, 443)
        H = 2
        w = np.zeros((1, 2 * H), dtype=np.int64)
        w[0, H:] = [16513, 16512]  # 33,025, the largest half that fits
        data, info = conv.convert(make_quantised(H, 1, out=w), "n", H, "screlu", 1, 447)
        self.assertEqual(info["largestHalfSum"], 33025)
        w[0, H:] = [16513, 16513]  # 33,026
        self.refused(make_quantised(H, 1, out=w), H=H, act="screlu")
        # the same weights are fine for CReLU, and a bad half in bucket 5 is found too
        conv.convert(make_quantised(H, 1, out=w), "n", H, "crelu", 1, 443)
        w8 = np.zeros((8, 2 * H), dtype=np.int64)
        w8[5, :2] = [16513, 16513]
        self.refused(make_quantised(H, 8, out=w8), H=H, act="screlu", buckets=8)


class ReferenceTest(unittest.TestCase):
    def test_bucket_table(self):
        table = {2: 0, 5: 0, 6: 1, 9: 1, 10: 2, 13: 2, 14: 3, 17: 3, 18: 4, 21: 4, 22: 5, 25: 5,
                 26: 6, 29: 6, 30: 7, 32: 7}
        for pieces, b in table.items():
            self.assertEqual(ref.bucket_of(pieces, 8), b, pieces)
            self.assertEqual(ref.bucket_of(pieces, 1), 0)

    def test_truncation_toward_zero(self):
        self.assertEqual(ref.trunc_div(-1, 16320), 0)  # floor would give -1
        self.assertEqual(ref.trunc_div(-16321, 16320), -1)  # floor would give -2
        self.assertEqual(ref.trunc_div(16321, 16320), 1)
        self.assertEqual(ref.trunc_div(-32640, 16320), -2)

    def test_negative_inexact_head(self):
        # accumulators 255 and 0 (clamped), weight -1 on the mover half: sum = -255, scale 443
        net = tiny_net(out_w=-1, out_bias=0)
        s, _, _, inexact = ref.score("4k3/8/8/8/8/8/8/4K3 w - - 0 1", net, "crelu", 1, 443)
        num = -255 * 443
        self.assertEqual(s, -(255 * 443 // (255 * 64)))  # -6, floor would give -7
        self.assertEqual(s, -6)
        self.assertTrue(inexact)
        self.assertEqual(num // (255 * 64), -7)

    def test_score_limit(self):
        net = tiny_net(out_w=32767, out_bias=32767)
        fen = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
        big = ref.score(fen, net, "crelu", 1, 10_000, limit=False)[0]
        self.assertGreater(big, 30_000)
        self.assertEqual(ref.score(fen, net, "crelu", 1, 10_000)[0], 30_000)
        neg = tiny_net(out_w=-32767, out_bias=-32767)
        self.assertEqual(ref.score(fen, neg, "crelu", 1, 10_000)[0], -30_000)
        self.assertLess(ref.score(fen, neg, "crelu", 1, 10_000, limit=False)[0], -30_000)

    def test_perspective_indices(self):
        # white king e1 (a1 = 0, square 4), black king d8 (square 59); one weight per feature, all distinct
        ft = np.zeros((768, 1), dtype=np.int64)
        ft[5 * 64 + 4] = 1  # white's view: own king e1
        ft[384 + 5 * 64 + 59] = 10  # white's view: opponent king d8, square unchanged
        ft[5 * 64 + (59 ^ 56)] = 100  # black's view: own king d8 flipped to d1 (3)
        ft[384 + 5 * 64 + (4 ^ 56)] = 1000  # black's view: opponent king e1 flipped to e8 (60)
        zero = np.zeros(1, dtype=np.int64)
        w, b, white_to_move, n = ref.accumulate("3k4/8/8/8/8/8/8/4K3 w - - 0 1", ft, zero)
        self.assertEqual((int(w[0]), int(b[0]), white_to_move, n), (11, 1100, True, 2))
        self.assertFalse(ref.accumulate("3k4/8/8/8/8/8/8/4K3 b - - 0 1", ft, zero)[2])


def tiny_net(out_w, out_bias):
    """H = 1: every accumulator is the bias 300 (clamps to 255), output weight on the mover half only."""
    ft = np.zeros((768, 1), dtype=np.int64)
    return (ft, np.array([300]), np.array([[out_w, 0]], dtype=np.int64), np.array([out_bias], dtype=np.int64))


class V1ToV2Test(unittest.TestCase):
    def v1_file(self, H, scale=443, name="old-net"):
        def utf(s):
            return struct.pack(">H", len(s)) + s.encode()
        ft = (np.arange(768 * H) % 13 - 6).astype(">i2")
        bias = (np.arange(H) + 3).astype(">i2")
        out = (np.arange(2 * H) * 7 - 40).astype(">i2")
        return (b"VNUE" + struct.pack(">8i", 1, 1, 1, H, 1, 255, 64, scale) + utf(name) + utf("abc123")
                + struct.pack(">q", 1_700_000_000) + ft.tobytes() + bias.tobytes() + out.tobytes()
                + struct.pack(">i", -1234)), ft, bias, out

    def test_every_field_is_kept(self):
        H = 8
        v1, ft, bias, out = self.v1_file(H)
        for buckets in (1, 8):
            f = parse_v2(v1_to_v2.convert(v1, buckets))
            self.assertEqual((f["version"], f["arch"], f["featureSet"], f["H"], f["quantVersion"], f["qa"], f["qb"],
                              f["scale"], f["activation"], f["buckets"]), (2, 1, 1, H, 1, 255, 64, 443, 0, buckets))
            self.assertEqual((f["name"], f["commit"], f["created"]), ("old-net", "abc123", 1_700_000_000))
            np.testing.assert_array_equal(f["ft"], ft.astype(np.int64).reshape(768, H))
            np.testing.assert_array_equal(f["bias"], bias)
            for b in range(buckets):
                np.testing.assert_array_equal(f["out"][b], out)
            self.assertEqual(f["out_bias"].tolist(), [-1234] * buckets)

    def test_refuses_bad_input(self):
        v1, *_ = self.v1_file(4)
        for bad in (v1 + b"\x00", v1[:-1], b"VNUF" + v1[4:], v1[:7] + b"\x02" + v1[8:]):
            with self.assertRaises(ValueError):
                v1_to_v2.convert(bad, 8)
        with self.assertRaises(ValueError):
            v1_to_v2.convert(v1, 2)


if __name__ == "__main__":
    unittest.main()
