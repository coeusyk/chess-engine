"""Tests for tools/optimizer_comparison.py (#410 step 0): the simulated engine, the three methods and the rules that keep the
comparison fair (equal budgets, settings fixed on seeds that the evaluation never uses). No game is played."""

import json
import random
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import optimizer_comparison as oc  # noqa: E402


class SimulatedEngine(unittest.TestCase):
    def test_the_elo_of_a_match_is_the_formula_of_the_old_script(self):
        # Compute-Elo in tools/clop_tune.ps1: 400 log10((W + D/2) / (L + D/2)), floored at 0.5, one decimal.
        self.assertEqual(120.4, oc.measured_elo(13, 14, 3))
        self.assertEqual(0.0, oc.measured_elo(5, 6, 5))
        self.assertEqual(520.4, oc.measured_elo(10, 0, 0))  # 400 log10(10 / 0.5)
        self.assertGreater(oc.measured_elo(16, 0, 0), 0)  # a shutout is finite thanks to the 0.5 floor
        self.assertLess(oc.measured_elo(0, 0, 16), 0)

    def test_one_game_has_the_noise_the_issue_states(self):
        rng = random.Random(1)
        scores = []
        for _ in range(20000):
            w, d, l = oc.play(rng, 0.0, 1)
            scores.append(w + d / 2.0)
        mean = statistics.fmean(scores)
        sd_elo = statistics.pstdev(scores) * 400.0 / (0.25 * 2.302585092994046)  # d(Elo)/d(score) at a score of 0.5
        self.assertAlmostEqual(0.5, mean, delta=0.01)
        self.assertAlmostEqual(285.0, sd_elo, delta=12.0)

    def test_the_response_has_zero_gain_at_the_start_and_the_headroom_at_the_optimum(self):
        for profile in oc.PROFILES:
            for family in oc.FAMILIES:
                r = oc.Response(3, 6, profile, family)
                self.assertAlmostEqual(0.0, r.elo([0.0] * 6), places=9)
                self.assertAlmostEqual(oc.HEADROOM_ELO, r.elo(r.optimum), places=9)

    def test_the_optimum_is_the_best_vector_of_the_box(self):
        rng = random.Random(7)
        for profile in oc.PROFILES:
            for family in oc.FAMILIES:
                r = oc.Response(5, 13, profile, family)
                for _ in range(400):
                    x = [rng.uniform(-1, 1) for _ in range(13)]
                    self.assertLessEqual(r.elo(x), oc.HEADROOM_ELO + 1e-9)

    def test_three_parameters_carry_ninety_percent_of_the_concentrated_curvature(self):
        r = oc.Response(2, 13, "concentrated", "quadratic")
        top3 = sum(sorted(r.c, reverse=True)[:3])
        self.assertAlmostEqual(0.9, top3 / sum(r.c), places=9)

    def test_the_nonideal_family_is_not_a_quadratic(self):
        q = oc.Response(4, 6, "even", "quadratic")
        n = oc.Response(4, 6, "even", "nonideal")
        # Same optimum (same seed) but a different surface away from it.
        self.assertEqual(q.optimum, n.optimum)
        x = [0.9, -0.8, 0.7, 0.0, 0.3, -0.6]
        self.assertNotAlmostEqual(q.elo(x), n.elo(x), places=3)
        # A quadratic is symmetric around its optimum, the skewed family is not.
        up = [o + 0.4 for o in n.optimum]
        down = [o - 0.4 for o in n.optimum]
        self.assertNotAlmostEqual(n.elo(up), n.elo(down), places=3)
        up_q = [o + 0.4 for o in q.optimum]
        down_q = [o - 0.4 for o in q.optimum]
        self.assertAlmostEqual(q.elo(up_q), q.elo(down_q), places=9)


class Methods(unittest.TestCase):
    def test_every_method_spends_the_budget_and_never_more(self):
        r = oc.Response(1, 6, "even", "nonideal")
        for method, settings, slack in (("existing", {"g": 16}, 16), ("existing", {"g": 64}, 64),
                                         ("regression", {"g": 32, "shrink": 0.8, "trust": 0.4, "ridge": 0.5}, 32),
                                         ("spsa", {"g": 32, "a": 1e-3, "c": 0.2}, 64)):
            _, used = oc.run_method(method, settings, r, 4800, f"test-{method}")
            self.assertLessEqual(used, 4800)
            self.assertGreater(used, 4800 - slack, f"{method} left {4800 - used} games unspent")

    def test_a_run_is_reproducible(self):
        r = oc.Response(9, 6, "concentrated", "nonideal")
        s = {"g": 16, "a": 2e-3, "c": 0.2}
        self.assertEqual(oc.run_method("spsa", s, r, 4800, "x"), oc.run_method("spsa", s, r, 4800, "x"))
        self.assertNotEqual(oc.run_method("spsa", s, r, 4800, "x"), oc.run_method("spsa", s, r, 4800, "y"))

    def test_the_regression_finds_the_optimum_of_a_noise_free_diagonal_quadratic(self):
        r = oc.Response(11, 6, "even", "quadratic")
        rng = random.Random("regression-exact")
        ledger = oc.Ledger(r, rng, 4800, exact=True)
        final = oc.run_regression(ledger, 6, rng, 16, 1.0, 0.4, 0.01)
        self.assertGreater(r.elo(final), 0.97 * oc.HEADROOM_ELO)

    def test_spsa_climbs_a_noise_free_quadratic(self):
        r = oc.Response(11, 6, "even", "quadratic")
        rng = random.Random("spsa-exact")
        ledger = oc.Ledger(r, rng, 24000, exact=True)
        final = oc.run_spsa(ledger, 6, rng, 16, 8e-3, 0.1)
        self.assertGreater(r.elo(final), 0.7 * oc.HEADROOM_ELO)

    def test_the_diagonal_fit_recovers_known_coefficients(self):
        fit = oc.DiagonalQuadraticFit(3, 1e-9)
        rng = random.Random(5)
        for _ in range(60):
            x = [rng.uniform(-1, 1) for _ in range(3)]
            fit.add(x, 4.0 + 2.0 * x[0] - 3.0 * x[1] - 5.0 * x[0] ** 2 - 1.0 * x[2] ** 2)
        b, c = fit.coefficients()
        for got, want in zip(b + c, [2.0, -3.0, 0.0, -5.0, 0.0, -1.0]):
            self.assertAlmostEqual(want, got, places=5)

    def test_the_old_rule_selects_noise_and_returns_a_worse_vector_on_an_evenly_curved_response(self):
        # The sign of the finding in section 5.1 of the parameter quality assessment: 12 parameters, even curvature,
        # 16 games per sample, 4,800 games. The mean final gain is negative and most runs end below the start.
        gains = [oc.run_method("existing", {"g": 16}, oc.Response(s, 12, "even", "quadratic"), 4800, f"old-{s}")[0]
                 for s in range(1, 41)]
        self.assertLess(statistics.fmean(gains), 0.0)
        self.assertGreater(sum(1 for g in gains if g < 0), 25)


class FairComparison(unittest.TestCase):
    def test_the_tuning_seeds_are_not_the_evaluation_seeds(self):
        self.assertTrue(set(oc.TUNE_SEEDS).isdisjoint(oc.EVAL_SEEDS))

    def test_the_settings_of_the_regression_and_spsa_come_from_a_grid_and_the_old_rule_is_not_tuned(self):
        self.assertEqual(72, len(oc._grid(oc.REGRESSION_GRID)))
        self.assertEqual(60, len(oc._grid(oc.SPSA_GRID)))
        self.assertEqual((16, 64), oc.EXISTING_GAMES)

    def test_a_quick_run_writes_results_with_the_settings_and_every_cell(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(0, oc.main(["--out", tmp, "--workers", "2", "--quick"]))
            data = json.loads((Path(tmp) / "results.json").read_text(encoding="utf-8"))
            self.assertTrue((Path(tmp) / "results.md").read_text(encoding="utf-8").startswith("Mean final gain"))
        self.assertTrue(set(data["tune_seeds"]).isdisjoint(data["eval_seeds"]))
        cell = data["cells"][0]
        self.assertEqual({"regression", "spsa"}, set(cell["chosen_settings"]))
        self.assertEqual({"even/quadratic", "even/nonideal", "concentrated/quadratic", "concentrated/nonideal"},
                         set(cell["evaluation"]))
        for row in cell["evaluation"].values():
            self.assertEqual({"existing_g16", "existing_g64", "regression", "spsa", "spsa_minus_regression"}, set(row))

    def test_the_confirmation_reuses_the_chosen_settings_on_new_seeds_and_selects_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(0, oc.main(["--out", tmp, "--workers", "2", "--quick"]))
            source_path = Path(tmp) / "results.json"
            source = json.loads(source_path.read_text(encoding="utf-8"))
            self.assertEqual(0, oc.main(["--out", tmp, "--workers", "2", "--quick", "--confirm-from", str(source_path)]))
            fresh = json.loads((Path(tmp) / "results-fresh-seeds.json").read_text(encoding="utf-8"))
            self.assertIn("No setting was selected", (Path(tmp) / "results-fresh-seeds.md").read_text(encoding="utf-8"))
        self.assertTrue(set(fresh["eval_seeds"]).isdisjoint(source["eval_seeds"] + source["tune_seeds"]))
        self.assertTrue(set(fresh["eval_seeds"]) <= set(oc.FRESH_SEEDS))
        for old, new in zip(source["cells"], fresh["cells"]):
            self.assertEqual(old["chosen_settings"], new["chosen_settings"])
            self.assertNotIn("tuning_scores", new)  # nothing was tuned again

    def test_the_confirmation_refuses_seeds_that_were_already_used(self):
        source = {"eval_seeds": [1, 2], "tune_seeds": [9001], "headroom_elo": 30.0, "cells": []}
        for seeds in ([2, 3], [9001]):
            with self.assertRaises(ValueError):
                oc.confirm(source, seeds, 1)


if __name__ == "__main__":
    unittest.main()
