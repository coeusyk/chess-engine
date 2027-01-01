#!/usr/bin/env python3
"""Unit tests for the frozen Task 3 selection rule in compare_vnue_v2.py."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import compare_vnue_v2 as cmp_v2  # noqa: E402


def make_records(holdout, gen, eg, fits=None):
    """Build synthetic 8-network records mapping name -> value."""
    fits = fits or {}
    out = {}
    for cell, name, act, ob, seed, data_tag, origin in cmp_v2.NETWORKS:
        out[name] = {
            "name": name,
            "cell": cell,
            "act": act,
            "ob": ob,
            "seed": seed,
            "data": data_tag,
            "origin": origin,
            "holdout_mse_raw400": holdout[name],
            "new_general_mse_raw400": gen[name],
            "new_endgame_acc_100cp_cal": eg[name],
            "weight_audit": {"all_perspectives_fit_int32": fits.get(name, True)},
        }
    return out


class SelectionRuleTests(unittest.TestCase):
    def base(self):
        h = {
            "s0a": 0.01000, "s0b": 0.01002,       # mean = 0.01001, min = 0.01000
            "s_screlu": 0.00975, "s_screlu_b": 0.00977,  # d ~= -2.50
            "s_ob8": 0.00985, "s_ob8_b": 0.00987,        # d ~= -1.50
            "s_screlu_ob8": 0.00960, "s_screlu_ob8_b": 0.00962,  # d ~= -4.00
        }
        g = {n: 0.0100 for _, n, *_ in cmp_v2.NETWORKS}
        e = {n: 0.7500 for _, n, *_ in cmp_v2.NETWORKS}
        return h, g, e

    def test_rule1_selects_screlu_ob8_with_margin(self):
        h, g, e = self.base()
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertEqual(res["selected_head"], "screlu_ob8")
        self.assertEqual(res["selected_seed"], "s_screlu_ob8")
        self.assertTrue(res["decision_clause"].startswith("Rule 1:"))

    def test_rule1_beats_failing_singles_still_checked_against_min_d(self):
        h, g, e = self.base()
        # Make both single changes fail new_general, but screlu_ob8 still needs 1.0 below min_single_d
        g["s_screlu"] = 0.02
        g["s_ob8"] = 0.02
        h["s_screlu_ob8"] = 0.00969
        h["s_screlu_ob8_b"] = 0.00971  # d ~= -3.10, only 0.60 below screlu (-2.50)
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertIsNone(res["selected_head"])
        self.assertTrue(res["decision_clause"].startswith("Rule 3:"))

    def test_rule2_both_pass_within_0_3_selects_crelu_ob8(self):
        h, g, e = self.base()
        h["s_screlu"] = 0.00978
        h["s_screlu_b"] = 0.00980      # mean 0.00979
        h["s_ob8"] = 0.00980
        h["s_ob8_b"] = 0.00982         # mean 0.00981 (gap ~= 0.20 <= 0.3)
        h["s_screlu_ob8"] = 0.00976
        h["s_screlu_ob8_b"] = 0.00978  # no 1.0 margin
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertEqual(res["selected_head"], "crelu_ob8")
        self.assertEqual(res["selected_seed"], "s_ob8")
        self.assertIn("within 0.3", res["decision_clause"])

    def test_rule2_both_pass_gap_over_0_3_selects_lower_d(self):
        h, g, e = self.base()
        h["s_screlu_ob8"] = 0.00970
        h["s_screlu_ob8_b"] = 0.00972  # only 0.50 below screlu
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertEqual(res["selected_head"], "screlu_ob1")
        self.assertEqual(res["selected_seed"], "s_screlu")
        self.assertIn("gap > 0.3", res["decision_clause"])

    def test_rule2_one_passes_when_other_fails_endgame_named_seed(self):
        h, g, e = self.base()
        h["s_screlu_ob8"] = 0.00999
        h["s_screlu_ob8_b"] = 0.00999
        # Named seed s_screlu drops > 0.5 pp even though cell mean is within 0.5 pp!
        e["s_screlu"] = 0.7449
        e["s_screlu_b"] = 0.7600
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertFalse(res["checks"]["screlu_ob1"]["pass_3_new_endgame_within_0_5pp"])
        self.assertEqual(res["selected_head"], "crelu_ob8")

    def test_pass1_requires_both_seeds_below_both_ref_seeds(self):
        h, g, e = self.base()
        h["s_screlu_ob8"] = 0.00940
        h["s_screlu_ob8_b"] = 0.01001  # below mean? mean=0.009705 (-3%), but >= ref min 0.01000!
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertFalse(res["checks"]["screlu_ob8"]["pass_1_holdout_ge_1pct_and_each_seed_below_both_ref"])
        self.assertEqual(res["selected_head"], "screlu_ob1")

    def test_pass4_rejects_int32_overflow_head(self):
        h, g, e = self.base()
        res = cmp_v2.apply_task3_rule(make_records(h, g, e, fits={"s_screlu_ob8_b": False}))
        self.assertFalse(res["checks"]["screlu_ob8"]["pass_4_int32_limit"])
        self.assertEqual(res["selected_head"], "screlu_ob1")

    def test_pass2_rejects_named_seed_above_ref_general_mean(self):
        h, g, e = self.base()
        g["s_screlu_ob8"] = 0.01001
        g["s_screlu_ob8_b"] = 0.00950
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertFalse(res["checks"]["screlu_ob8"]["pass_2_new_general_not_above_ref"])
        self.assertEqual(res["selected_head"], "screlu_ob1")

    def test_rule3_null_when_all_fail(self):
        h, g, e = self.base()
        g["s_screlu"] = g["s_ob8"] = g["s_screlu_ob8"] = 0.02
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        self.assertIsNone(res["selected_head"])
        self.assertIsNone(res["selected_seed"])
        self.assertTrue(res["decision_clause"].startswith("Rule 3:"))

    def test_interaction_sign_and_spread(self):
        h, g, e = self.base()
        res = cmp_v2.apply_task3_rule(make_records(h, g, e))
        # d(both) ~= -4.0, d(screlu) ~= -2.5, d(ob8) ~= -1.5 => interaction ~= 0.0
        self.assertAlmostEqual(res["interaction_d_both_minus_screlu_minus_ob8"], 0.0, places=3)


if __name__ == "__main__":
    unittest.main()
