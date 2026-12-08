"""Deterministic tests of the #412 ablation summarizer (ablation_summarize.py) on hand made records. No engine is started."""
import sys
import unittest
import unittest.mock
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "docs/engineering/investigations/2026-12-07-horizon-ablation-arms-data"
sys.path.insert(0, str(DATA))

import ablation_probe  # noqa: E402
import ablation_summarize as S  # noqa: E402

JAR = "ab" * 32
POS = ["p1", "p2", "p3", "p4"]
REF = {"p1": "e2e4", "p2": "d2d4", "p3": "g1f3", "p4": "c2c4"}


def rec(arm, pid, nodes, move="e2e4", status="complete", depth=16, nodes12=1000, final_depth=None, cap_reason=None):
    its = [{"depth": 12, "nodes": nodes12, "time": 10, "score_kind": "cp", "score": 5, "pv": move},
           {"depth": depth, "nodes": nodes, "time": 1000, "score_kind": "cp", "score": 0, "pv": move}]
    return {"key": f"{arm}|{pid}|depth {depth}", "kind": "search", "jar_sha256": JAR, "arm": arm, "pos": pid, "depth": depth,
            "status": status, "cap_reason": cap_reason, "final_depth": depth if final_depth is None else final_depth,
            "nodes": nodes, "bestmove": move, "iterations": its, "score": 0, "wall_s": 1.0}


def table(*records):
    return {r["key"]: r for r in records}


def default_arm(moves=("e2e4", "a2a3", "b2b3", "c2c4")):
    return [rec("default", p, 10000, m) for p, m in zip(POS, moves)]


class Summarize(unittest.TestCase):
    def test_capped_and_not_run_are_never_complete_or_included(self):
        arm = [rec("lmr", "p1", 40000), rec("lmr", "p2", 90000, status="capped", cap_reason="nodes"),
               {"key": "lmr|p3|depth 16", "kind": "search", "jar_sha256": JAR, "arm": "lmr", "pos": "p3", "depth": 16,
                "status": "not_run", "not_run_reason": "arm_budget"}]
        s = S.summarize(table(*default_arm(), *arm), POS, REF)["arms"]["lmr"]
        self.assertEqual(s["coverage"], {"complete": 1, "capped": 1, "not_run": 2, "error": 0})  # p3 not run, p4 missing
        self.assertEqual(s["included"], 1)
        self.assertAlmostEqual(s["node_ratio_geomean"], 4.0)
        self.assertEqual(s["capped_or_not_run_ids"], ["p2", "p3", "p4"])

    def test_stopped_search_that_reached_the_depth_line_is_not_complete(self):
        capped = rec("nmp", "p1", 300000, status="capped", cap_reason="wall")
        self.assertFalse(S.is_complete(capped))
        self.assertFalse(S.is_complete(rec("nmp", "p1", 10, final_depth=14)))

    def test_ratios_classes_and_tier_c(self):
        arm = [rec("rfp", p, 30000 + 1000 * i, m) for i, (p, m) in enumerate(zip(POS, ("e2e4", "d2d4", "g1f3", "a2a3")))]
        recs = table(*default_arm(), *arm,
                     {"key": "rfp|bench", "kind": "bench", "arm": "rfp", "evaluated_total": 1300, "jar_sha256": JAR},
                     {"key": "default|bench", "kind": "bench", "arm": "default", "evaluated_total": 1000, "jar_sha256": JAR})
        s = S.summarize(recs, POS, REF)["arms"]["rfp"]
        self.assertEqual(s["included"], 4)
        self.assertEqual(s["positions_above_1"], 4)
        self.assertEqual(s["bench_evaluated_ratio"], 1.3)
        self.assertEqual(s["tiers"]["C"], "yes")
        # default leaders a2a3 (p2), b2b3 (p3) differ from the reference d2d4, g1f3: the arm moves to both (toward)
        self.assertEqual(s["classes"], {"toward": 2, "away": 1, "lateral": 0, "none": 1})
        self.assertEqual(s["tiers"]["D"], "not applied (placebo gate unassessed)")

    def test_tier_c_unassessed_without_bench_and_dead_arm(self):
        big = table(*default_arm(), *[rec("lmr", p, 50000) for p in POS])
        self.assertEqual(S.summarize(big, POS, REF)["arms"]["lmr"]["tiers"]["C"], "unassessed")
        same = table(*default_arm(), *[rec("futility", p, 10000) for p in POS])
        self.assertTrue(S.summarize(same, POS, REF)["arms"]["futility"]["tiers"]["dead"])

    def test_placebo_gate_and_tier_d(self):
        quiet = [rec(a, p, 10100, m) for a in S.PLACEBOS for p, m in zip(POS, ("e2e4", "a2a3", "b2b3", "c2c4"))]
        arm = [rec("nmp", p, 12000, m) for p, m in zip(POS, ("e2e4", "d2d4", "g1f3", "c2c4"))]
        s = S.summarize(table(*default_arm(), *quiet, *arm), POS, REF)
        self.assertEqual((s["placebo"]["P"], s["placebo"]["gate"]), (0, "holds"))
        self.assertEqual(s["arms"]["nmp"]["tiers"]["D"], "yes")  # two toward positions, none away, placebos never toward
        self.assertEqual(s["arms"]["tempo16"]["tiers"]["D"], "n/a")
        # a placebo that moves to the same reference move on the same position removes that toward position
        copy = [rec("tempo16", "p2", 10100, "d2d4")]
        s = S.summarize(table(*default_arm(), *quiet, *copy, *arm), POS, REF)
        self.assertEqual(s["arms"]["nmp"]["tiers"]["D"], "no")

    def test_fragile_placebo_blocks_decision_tiers(self):
        moves = ("x1x2", "x2x3", "x3x4", "x4x5")
        fragile = [rec(a, p, 10100, m) for a in S.PLACEBOS for p, m in zip(POS, moves)]
        recs = table(*default_arm(), *fragile, *[rec("nmp", p, 12000) for p in POS])
        s = S.summarize(recs, POS, REF)
        self.assertEqual((s["placebo"]["P"], s["placebo"]["gate"]), (4, "holds"))  # 4 is below the threshold of 8
        with unittest.mock.patch.object(S, "GATE_P", 3):
            s = S.summarize(recs, POS, REF)
        self.assertEqual(s["placebo"]["gate"], "fragile")
        self.assertEqual(s["arms"]["nmp"]["tiers"]["D"], "not applied (placebo gate fragile)")

    def test_markdown_lists_counts_for_a_capped_arm(self):
        arm = [rec("lmr", "p1", 40000), rec("lmr", "p2", 90000, status="capped", cap_reason="wall")]
        text = S.markdown(S.summarize(table(*default_arm(), *arm), POS, REF))
        self.assertIn("| `lmr` | 1 | 1 | 2 | 1 |", text)


class Compare(unittest.TestCase):
    def test_equal_mismatch_and_unchecked(self):
        a = table(*default_arm())
        b = table(*default_arm())
        b["default|p2|depth 16"] = rec("default", "p2", 10001, "a2a3")
        b["default|p3|depth 16"] = rec("default", "p3", 10000, "b2b3", status="capped", cap_reason="wall")
        c = S.compare(a, b, POS)
        self.assertEqual(c["equal"], ["p1", "p4"])
        self.assertEqual(c["unchecked"], ["p3"])
        self.assertEqual([m["id"] for m in c["mismatch"]], ["p2"])
        self.assertEqual(c["iterations_compared"], 4)


class Probe(unittest.TestCase):
    def test_parse_info_keeps_bound_and_pv(self):
        i = ablation_probe.parse_info("info depth 9 seldepth 12 score cp -14 lowerbound nodes 1234 time 5 hashfull 3 pv e2e4 e7e5")
        self.assertEqual((i["depth"], i["score"], i["bound"], i["nodes"], i["hashfull"], i["pv"]),
                         (9, -14, "lowerbound", 1234, 3, ["e2e4", "e7e5"]))
        self.assertIsNone(ablation_probe.parse_info("info string search switches off: nmp"))

    def test_arm_definitions(self):
        arms, order = ablation_probe.arm_defs(DATA / "arms.json")
        self.assertEqual(arms["grp_rfp_nmp"]["jvm_args"], ["-Dvex.off=rfp,nmp"])
        self.assertEqual(arms["default"]["jvm_args"], [])
        self.assertEqual(arms["tempo16"]["keys"], [])
        self.assertEqual(arms["tempo16"]["program_args"][0], "--param-overrides")
        self.assertTrue(set(ablation_probe.ORDER) <= set(arms))


if __name__ == "__main__":
    unittest.main()
