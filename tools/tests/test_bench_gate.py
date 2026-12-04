"""Tests for tools/bench_gate.py. The identical-search rounds are the 2026-12-03 native run (develop 7b6cb75 against the
LMP jar with -Dvex.lmp=off, same 5,001,063 nodes), so the pass case is real noise, not a made-up one."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bench_gate  # noqa: E402

# time_ms per round, copied from runs.json of that run (bench-lmp-stab-2026-12-03)
DEVELOP = [26752, 26544, 27098, 26760, 26606, 26601, 26417]
LMP_OFF = [26301, 26844, 26605, 26359, 27234, 26264, 26955]


def records(candidate_times, candidate_nodes=5_001_063, develop_times=DEVELOP, nps=187_000):
    out = []
    for i, (d, c) in enumerate(zip(develop_times, candidate_times), start=1):
        out.append({"pair": i, "variant": "ref", "nodes": 5_001_063, "time_ms": d, "nps": nps})
        out.append({"pair": i, "variant": "cand", "nodes": candidate_nodes, "time_ms": c, "nps": nps})
    return out


class BenchGate(unittest.TestCase):
    def test_identical_search_noise_passes(self):
        r = bench_gate.check(records(LMP_OFF), "ref", "cand")
        self.assertEqual("PASS", r["verdict"], r)

    def test_a_four_percent_slowdown_warns_and_six_percent_fails(self):
        self.assertEqual("WARN", bench_gate.check(records([int(t * 1.04) for t in DEVELOP]), "ref", "cand")["verdict"])
        self.assertEqual("FAIL", bench_gate.check(records([int(t * 1.06) for t in DEVELOP]), "ref", "cand")["verdict"])

    def test_a_faster_search_with_fewer_nodes_passes(self):
        r = bench_gate.check(records([int(t * 0.66) for t in DEVELOP], candidate_nodes=4_269_228), "ref", "cand")
        self.assertEqual("PASS", r["verdict"])
        self.assertEqual(4_269_228, r["nodes"]["cand"])

    def test_too_few_rounds_or_a_changing_node_count_is_invalid(self):
        self.assertEqual("INVALID", bench_gate.check(records(LMP_OFF[:4], develop_times=DEVELOP[:4]), "ref", "cand")["verdict"])
        broken = records(LMP_OFF)
        broken[3]["nodes"] = 5_001_064
        self.assertEqual("INVALID", bench_gate.check(broken, "ref", "cand")["verdict"])
        self.assertEqual("INVALID", bench_gate.check(records(LMP_OFF), "ref", "nothing")["verdict"])

    def test_nps_is_reported_and_never_enforced(self):
        low = bench_gate.check(records(LMP_OFF, nps=100_000), "ref", "cand")
        self.assertEqual("PASS", low["verdict"], "a low NPS does not fail a gate that reads time to depth")
        self.assertTrue(low["same_nodes"])
        self.assertEqual(1.0, low["nps_ratio"])
        pruned = bench_gate.check(records([int(t * 0.66) for t in DEVELOP], candidate_nodes=4_269_228), "ref", "cand")
        self.assertFalse(pruned["same_nodes"], "different trees: the NPS figure is not a throughput claim")


if __name__ == "__main__":
    unittest.main()
