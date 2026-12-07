"""Tests for tools/tuning_qualification.py (#410): the acceptance rules for the null match and the planted defect, and
the refusal to count a match that is not valid evidence. No game is played. Matches come from the real 30-game fixture
`fixed-260-head-complete` (NEW 13 wins, 3 losses, 14 draws against OLD) with one defect applied in the test where a
failing match is needed, because no real run that failed in each way was captured. The 1,000, 100 and 400 game
verdicts are exercised on counts, since a valid match of that size is not in the repository."""

import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import match_validation as mv  # noqa: E402
import tuning_qualification as tq  # noqa: E402

MV_FIXTURES = ROOT / "tools/tests/fixtures/match_validation"
HEAD_LOG = (MV_FIXTURES / "fixed-260-head-complete.log.txt").read_text(encoding="utf-8")
HEAD_PGN = (MV_FIXTURES / "fixed-260-head-complete.pgn").read_text(encoding="utf-8")
CLOP_SCRIPT = ROOT / "tools/clop_tune.ps1"


def result(wins, losses, draws):
    return tq.MatchResult(wins, losses, draws)


def run_cli(*args, log_text=HEAD_LOG, pgn_text=HEAD_PGN):
    with tempfile.TemporaryDirectory() as tmp:
        log, pgn = Path(tmp) / "m.log", Path(tmp) / "m.pgn"
        log.write_text(log_text, encoding="utf-8")
        pgn.write_text(pgn_text, encoding="utf-8")
        done = subprocess.run([sys.executable, "-I", str(ROOT / "tools/tuning_qualification.py"), *args,
                               "--log", str(log), "--pgn", str(pgn)], capture_output=True, text=True)
    return done.returncode, done.stdout


class Statistics(unittest.TestCase):
    def test_the_standard_errors_are_the_ones_the_issue_states(self):
        self.assertAlmostEqual(28.5, tq.standard_error_elo(100), places=6)
        self.assertAlmostEqual(9.0, tq.standard_error_elo(1000), delta=0.02)
        self.assertAlmostEqual(14.25, tq.standard_error_elo(400), places=6)

    def test_elo_follows_the_logistic_model(self):
        self.assertAlmostEqual(0.0, result(5, 5, 10).elo, places=9)
        self.assertAlmostEqual(120.4, result(13, 3, 14).elo, delta=0.1)
        self.assertAlmostEqual(-result(3, 13, 14).elo, result(13, 3, 14).elo, places=9)

    def test_a_shutout_has_no_finite_elo(self):
        with self.assertRaises(tq.NotValidEvidence):
            result(10, 0, 0).elo


class NullMatch(unittest.TestCase):
    def test_an_even_match_passes(self):
        v = tq.null_match_verdict(result(300, 300, 400))
        self.assertTrue(v.passed, v.detail)

    def test_the_limit_is_two_point_six_points_of_score_over_a_thousand_games(self):
        # 526 points of 1000 is +2.6, the boundary, and passes; 527 is +2.7 and fails. Draws only move the score by halves.
        self.assertTrue(tq.null_match_verdict(result(526, 474, 0)).passed)
        self.assertFalse(tq.null_match_verdict(result(527, 473, 0)).passed)
        self.assertTrue(tq.null_match_verdict(result(474, 526, 0)).passed)
        self.assertFalse(tq.null_match_verdict(result(473, 527, 0)).passed)
        self.assertTrue(tq.null_match_verdict(result(400, 348, 252)).passed)   # 526.0 of 1000
        self.assertFalse(tq.null_match_verdict(result(400, 347, 253)).passed)  # 526.5 of 1000

    def test_the_tolerance_is_two_standard_errors_of_a_score_over_a_thousand_games(self):
        # Near 50 percent one Elo point is 100 * ln(10) / 400 / 4 = 0.1439 score points, so two standard errors of
        # 285 / sqrt(1000) = 9.0 Elo are 2.6 points.
        points_per_elo = 100.0 * math.log(10) / 400.0 / 4.0
        self.assertAlmostEqual(2.6, 2 * tq.standard_error_elo(1000) * points_per_elo, delta=0.02)

    def test_a_match_of_the_wrong_size_is_not_evidence(self):
        with self.assertRaises(tq.NotValidEvidence):
            tq.null_match_verdict(result(300, 300, 399))


class PlantedDefect(unittest.TestCase):
    def test_a_defect_of_100_elo_is_confirmed_at_three_and_a_half_standard_errors(self):
        # 100 games: 3.5 x 28.5 = 99.75 Elo. A score of 36 points is -99.1 Elo, 35.9 would pass; use counts.
        self.assertTrue(tq.defect_confirmation_verdict(result(15, 59, 26)).passed)     # 28 of 100, -164 Elo
        self.assertFalse(tq.defect_confirmation_verdict(result(30, 50, 20)).passed)   # 40 of 100, -70 Elo
        self.assertFalse(tq.defect_confirmation_verdict(result(25, 50, 25)).passed)   # 37.5 of 100, -88 Elo
        self.assertTrue(tq.defect_confirmation_verdict(result(24, 56, 20)).passed)    # 34 of 100, -115 Elo

    def test_half_of_the_defect_recovered_and_within_two_standard_errors_passes(self):
        # Defect 120 Elo deficit. End vector at -50 Elo recovers 70 of 120, needs 60, floor -28.5: recovery met, floor not.
        v = tq.planted_defect_verdict(120.0, result(150, 200, 50))
        self.assertFalse(v.passed, v.detail)
        # End vector at about -20 Elo recovers 100 of 120 and is above the floor.
        v = tq.planted_defect_verdict(120.0, result(170, 190, 40))
        self.assertTrue(v.passed, v.detail)

    def test_an_end_vector_above_production_passes(self):
        self.assertTrue(tq.planted_defect_verdict(110.0, result(230, 150, 20)).passed)

    def test_recovery_is_checked_separately_from_the_floor(self):
        # 300 Elo defect, end vector at -150: recovery met (150 of 300), floor not met.
        v = tq.planted_defect_verdict(300.0, result(110, 270, 20))
        self.assertFalse(v.passed, v.detail)
        self.assertIn("(needs 150.0, met)", v.detail)
        self.assertIn("not met", v.detail)
        # For a defect of at least 100 Elo the floor of -28.5 implies half recovered, so the recovery check can only
        # bind on a smaller defect: 40 Elo deficit, end vector at -24 recovers 16 of 40 (needs 20) and is inside the floor.
        v = tq.planted_defect_verdict(40.0, result(190, 210, 0))    # 47.5 of 400, -17.4 Elo recovers 22.6: passes
        self.assertTrue(v.passed, v.detail)
        v = tq.planted_defect_verdict(40.0, result(184, 216, 0))    # 46 of 400, -27.9 Elo recovers 12.1 of 40: fails
        self.assertFalse(v.passed, v.detail)
        self.assertIn("recovered 12.1 of 40.0 (needs 20.0, not met); floor -28.5 (met)", v.detail)

    def test_a_match_of_the_wrong_size_is_not_evidence(self):
        with self.assertRaises(tq.NotValidEvidence):
            tq.planted_defect_verdict(120.0, result(150, 200, 49))
        with self.assertRaises(tq.NotValidEvidence):
            tq.defect_confirmation_verdict(result(15, 59, 27))

    def test_a_defect_without_a_confirmed_deficit_is_refused(self):
        with self.assertRaises(tq.NotValidEvidence):
            tq.planted_defect_verdict(0.0, result(200, 200, 0))


class ValidatedEvidence(unittest.TestCase):
    """Only a match that match_validation accepts as complete, with exactly the expected games, becomes a result."""

    def verdict(self, log=HEAD_LOG, pgn=HEAD_PGN, expected=30):
        return mv.classify_run(log, pgn, expected_games=expected)

    def test_a_complete_match_gives_its_counts(self):
        r = tq.from_validated(self.verdict(), 30, "NEW")
        self.assertEqual((13, 3, 14), (r.wins, r.losses, r.draws))

    def test_the_wrong_side_is_refused(self):
        with self.assertRaisesRegex(tq.NotValidEvidence, "expected the candidate 'OLD'"):
            tq.from_validated(self.verdict(), 30, "OLD")

    def test_a_short_match_no_game_and_a_missing_closing_line_are_refused(self):
        for log, pgn, expected in ((HEAD_LOG, HEAD_PGN, 32),
                                   ("Indexing opening suite...\n", "", 30),
                                   (HEAD_LOG.replace("Finished match", ""), HEAD_PGN, 30)):
            with self.assertRaises(tq.NotValidEvidence):
                tq.from_validated(self.verdict(log, pgn, expected), expected, "NEW")

    def test_a_match_of_another_size_than_the_one_asked_for_is_refused(self):
        with self.assertRaisesRegex(tq.NotValidEvidence, "30 games, expected 1000"):
            tq.from_validated(self.verdict(), 1000)


class NullSymmetry(unittest.TestCase):
    A = ["name=Vex-A", "cmd=java", "arg=-jar", "arg=build.jar", "proto=uci"]

    def test_identical_sides_have_no_difference(self):
        self.assertEqual([], tq.engine_args_differences(self.A, ["name=Vex-B"] + self.A[1:]))

    def test_an_override_file_on_one_side_only_is_reported(self):
        b = ["name=Vex-B", "cmd=java", "arg=-jar", "arg=build.jar", "arg=--param-overrides", "arg=o.txt", "proto=uci"]
        diffs = tq.engine_args_differences(self.A, b)
        self.assertIn("side B has 'arg=--param-overrides' and side A has no such argument", diffs)
        self.assertIn("side B has 'arg=o.txt' and side A has no such argument", diffs)

    def test_a_different_jar_is_reported(self):
        b = ["name=Vex-B", "cmd=java", "arg=-jar", "arg=other.jar", "proto=uci"]
        self.assertEqual(2, len(tq.engine_args_differences(self.A, b)))

    def test_a_reordering_is_reported(self):
        b = ["name=Vex-B", "cmd=java", "arg=build.jar", "arg=-jar", "proto=uci"]
        self.assertEqual(["the arguments are in a different order"], tq.engine_args_differences(self.A, b))


class CommandLine(unittest.TestCase):
    def test_a_valid_match_that_misses_the_criterion_exits_one(self):
        # The real 30-game match scores 66.7 percent, far outside the null tolerance.
        code, out = run_cli("null", "--games", "30", "--candidate", "NEW")
        self.assertEqual(1, code, out)
        self.assertTrue(out.startswith("FAIL score 66.67 percent"), out)

    def test_a_match_that_is_not_valid_evidence_exits_two_and_evaluates_nothing(self):
        code, out = run_cli("null", "--games", "32", "--candidate", "NEW")
        self.assertEqual(2, code, out)
        self.assertTrue(out.startswith("NOT VALID EVIDENCE"), out)
        self.assertNotIn("PASS", out)
        self.assertNotIn("FAIL", out)

    def test_a_run_with_no_game_exits_two(self):
        code, out = run_cli("null", "--games", "30", log_text="Indexing opening suite...\n", pgn_text="")
        self.assertEqual(2, code, out)

    def test_the_wrong_side_exits_two(self):
        code, out = run_cli("null", "--games", "30", "--candidate", "OLD")
        self.assertEqual(2, code, out)
        self.assertIn("expected the candidate 'OLD'", out)


class OldScriptIsMarked(unittest.TestCase):
    """tools/clop_tune.ps1 is not the qualified loop and says so, and it cannot be started by accident (#410)."""

    @classmethod
    def setUpClass(cls):
        cls.text = CLOP_SCRIPT.read_text(encoding="utf-8")

    def test_the_help_says_it_is_not_qualified_for_tuning(self):
        self.assertIn("NOT QUALIFIED FOR TUNING (#410)", self.text)

    def test_it_refuses_without_the_acknowledgement_before_anything_else(self):
        self.assertIn("[switch] $AcknowledgeUnqualified", self.text)
        refuse = self.text.index("if (-not $AcknowledgeUnqualified)")
        self.assertLess(refuse, self.text.index("Resolve cutechess-cli"))

    def test_the_stale_parameter_file_is_not_a_default(self):
        self.assertNotIn("Join-Path $PSScriptRoot 'clop_params.json'", self.text)
        self.assertIn("-Params must be passed explicitly", self.text)


if __name__ == "__main__":
    unittest.main()
