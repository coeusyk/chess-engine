"""Tests for how tools/clop_tune.ps1 turns a Cute Chess run into an optimizer sample (#423).

The script runs on Windows and cannot be executed here, so everything it relies on is tested from Python: it hands
each match to `tools/match_validation.py --expected-games N --print-score` and uses only the `SCORE <engine> <W> <L> <D>`
line that comes back. The tests pin three things.

1. The column order of Cute Chess's `Score of` line is wins, losses, draws. The fixture `cutechess-running-score-real`
   is the first 62 lines of the real phase 21 stage 6 `match.log` (tools/results/phase21-stage6/*/match.log), with CR
   characters removed and nothing else changed. Cute Chess prints a Score line after every finished game, so the
   running tally of the `Finished game` lines in the same file shows which column is which.
2. A valid match gives the validated counts through the exact interface the script reads. The valid case is
   `fixed-260-head-complete` (a real fixed-count match, 30 games, 13 wins, 3 losses, 14 draws).
3. An invalid or incomplete match gives no SCORE line and a non-zero exit, so the script stops before it writes a
   CSV row. The disconnect wording is from the real #296 tail fixture. The other failure inputs are the real
   30-game log or PGN with one defect applied in the test, because a real run that fails in each of these ways was
   not captured.
"""

import os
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

MV_FIXTURES = ROOT / "tools/tests/fixtures/match_validation"
CLOP_FIXTURES = ROOT / "tools/tests/fixtures/clop_ingestion"
SCRIPT = ROOT / "tools/clop_tune.ps1"

# The same pattern clop_tune.ps1 applies to the validator's output.
SCRIPT_SCORE_LINE = re.compile(r"^SCORE \S+ \d+ \d+ \d+$")
SCORE_OF = re.compile(r"^Score of (\S+) vs (\S+): (\d+) - (\d+) - (\d+)\s+\[([0-9.]+)\]\s+(\d+)$")
FINISHED = re.compile(r"^Finished game \d+ \((\S+) vs (\S+)\): (1-0|0-1|1/2-1/2) ")

HEAD_LOG = (MV_FIXTURES / "fixed-260-head-complete.log.txt").read_text(encoding="utf-8")
HEAD_PGN = (MV_FIXTURES / "fixed-260-head-complete.pgn").read_text(encoding="utf-8")
HEAD_SCORE_LINE = "Score of NEW vs OLD: 13 - 3 - 14  [0.667] 30"


def run_cli(log_text, pgn_text, expected_games, extra=()):
    """Run match_validation.py the way clop_tune.ps1 does and return (exit code, stdout lines)."""
    with tempfile.TemporaryDirectory() as tmp:
        log, pgn = Path(tmp) / "m.log", Path(tmp) / "m.pgn"
        log.write_text(log_text, encoding="utf-8")
        pgn.write_text(pgn_text, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/match_validation.py"), "--log", str(log), "--pgn", str(pgn),
             "--expected-games", str(expected_games), "--print-score", *extra],
            capture_output=True, text=True)
    return done.returncode, done.stdout.splitlines()


def score_lines(lines):
    return [line for line in lines if SCRIPT_SCORE_LINE.match(line)]


def old_script_sample(output, games):
    """The reading clop_tune.ps1 applied before #423 (Run-Match, lines 348-355 of develop bc9fd94), as a sample or None."""
    matches = re.findall(r"Score of .+?: (\d+) - (\d+) - (\d+)", output)
    if matches:
        g = matches[-1]
        return {"wins": int(g[0]), "draws": int(g[1]), "losses": int(g[2])}
    return {"wins": 0, "draws": games, "losses": 0}


class ColumnOrder(unittest.TestCase):
    """The Score line of Cute Chess 1.5.1 is `Score of A vs B: W - L - D  [score] N`."""

    def test_the_running_score_of_a_real_log_follows_the_finished_games_as_wins_losses_draws(self):
        text = (CLOP_FIXTURES / "cutechess-running-score-real.log.txt").read_text(encoding="utf-8")
        w = l = d = 0
        checked = unequal = 0
        for line in text.splitlines():
            m = FINISHED.match(line)
            if m:
                white, _black, result = m.groups()
                if result == "1/2-1/2":
                    d += 1
                elif (result == "1-0") == (white == "NEW"):
                    w += 1
                else:
                    l += 1
                continue
            m = SCORE_OF.match(line)
            if m:
                self.assertEqual((w, l, d), tuple(int(m.group(i)) for i in (3, 4, 5)), line)
                # The bracketed score is (W + D/2) / N, which only the W - L - D reading reproduces.
                self.assertAlmostEqual((w + d / 2) / (w + l + d), float(m.group(6)), delta=0.0006)
                checked += 1
                unequal += l != d
        self.assertEqual(17, checked)
        self.assertGreater(unequal, 10)

    def test_the_old_wins_draws_losses_reading_contradicts_the_games(self):
        # What clop_tune.ps1 did before #423: the second number taken as draws and the third as losses.
        m = SCORE_OF.match(HEAD_SCORE_LINE)
        old_draws, old_losses = int(m.group(4)), int(m.group(5))
        v = mv.classify_run(HEAD_LOG, HEAD_PGN, expected_games=30)
        _, wins, losses, draws = v.score  # counted from the 30 finished games
        self.assertEqual((3, 14), (losses, draws))
        self.assertEqual((3, 14), (old_draws, old_losses))
        self.assertNotEqual(losses, old_losses)
        self.assertNotEqual(draws, old_draws)


class ValidMatch(unittest.TestCase):
    def test_the_verdict_carries_the_counts_in_win_loss_draw_order(self):
        v = mv.classify_run(HEAD_LOG, HEAD_PGN, expected_games=30)
        self.assertEqual(mv.COMPLETE_CAP, v.state, v.describe())
        self.assertEqual(("NEW", 13, 3, 14), v.score)

    def test_the_command_line_the_script_calls_prints_the_validated_counts(self):
        code, lines = run_cli(HEAD_LOG, HEAD_PGN, 30)
        self.assertEqual(0, code)
        self.assertEqual(["SCORE NEW 13 3 14"], score_lines(lines))


class RejectedMatch(unittest.TestCase):
    """Every case must exit non-zero with no SCORE line, so clop_tune.ps1 stops and writes no CSV row."""

    def assert_rejected(self, log_text, pgn_text, expected_games=30, *, state=None, sprt=False):
        code, lines = run_cli(log_text, pgn_text, expected_games, extra=("--sprt",) if sprt else ())
        self.assertNotEqual(0, code, lines)
        self.assertEqual([], score_lines(lines), lines)
        if state:
            self.assertEqual(state, mv.classify_run(log_text, pgn_text, expected_games=expected_games, sprt=sprt).state)

    def test_a_missing_score_line(self):
        # The old script returned every game as a draw here.
        log = HEAD_LOG.replace(HEAD_SCORE_LINE + "\n", "")
        self.assertNotIn("Score of", log)
        self.assert_rejected(log, HEAD_PGN, state=mv.INVALID_EVIDENCE)

    def test_an_engine_that_never_starts_leaves_an_empty_pgn_and_no_games(self):
        # Cute Chess has indexed the openings and finished no game.
        self.assert_rejected("Indexing opening suite...\n", "", state=mv.INVALID_EVIDENCE)
        self.assert_rejected("", "", state=mv.INVALID_EVIDENCE)

    def test_a_disconnected_engine_in_the_real_296_tail(self):
        log = (MV_FIXTURES / "interrupted-296-tail.log.txt").read_text(encoding="utf-8")
        pgn = (MV_FIXTURES / "interrupted-296-tail.pgn").read_text(encoding="utf-8")
        self.assertIn("{White disconnects}", log)
        # The tail comes from an SPRT run, so its log carries an SPRT line that a fixed-count match would not have.
        self.assert_rejected(log, pgn, expected_games=30000, state=mv.INTERRUPTED, sprt=True)

    def test_a_short_match(self):
        # 30 games played where more were requested.
        self.assert_rejected(HEAD_LOG, HEAD_PGN, expected_games=32, state=mv.INTERRUPTED)

    def test_a_match_with_more_games_than_requested(self):
        self.assert_rejected(HEAD_LOG, HEAD_PGN, expected_games=28, state=mv.OVERRUN)

    def test_a_match_that_never_printed_its_closing_line(self):
        log = HEAD_LOG.replace("Finished match", "")
        self.assertNotIn("Finished match", log)
        self.assert_rejected(log, HEAD_PGN, state=mv.INTERRUPTED)

    def test_a_malformed_score_line(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE, "Score of NEW vs OLD: 13 - 3  [0.667] 30")
        self.assert_rejected(log, HEAD_PGN, state=mv.INVALID_EVIDENCE)

    def test_a_score_line_in_the_wrong_column_order_disagrees_with_the_games(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE, "Score of NEW vs OLD: 13 - 14 - 3  [0.667] 30")
        self.assert_rejected(log, HEAD_PGN, state=mv.INVALID_EVIDENCE)

    def test_a_disconnect_in_a_fixed_count_match_without_sprt(self):
        # The way CLOP runs it: game 3 of the real 30-game log ends 0-1 {Black wins by adjudication}. Its text and its
        # PGN Termination become a White disconnect, so log and PGN still agree about the game.
        adjudicated = "Finished game 3 (NEW vs OLD): 0-1 {Black wins by adjudication}"
        self.assertIn(adjudicated, HEAD_LOG)
        log = HEAD_LOG.replace(adjudicated, "Finished game 3 (NEW vs OLD): 0-1 {White disconnects}")
        head, *games = HEAD_PGN.split("[Event ")
        self.assertEqual("", head)
        self.assertIn('[Result "0-1"]', games[2])
        self.assertIn('[Termination "adjudication"]', games[2])
        games[2] = games[2].replace('[Termination "adjudication"]', '[Termination "abandoned"]')
        pgn = "".join("[Event " + g for g in games)
        v = mv.classify_run(log, pgn, expected_games=30)
        self.assertEqual(mv.INTERRUPTED, v.state, v.describe())
        self.assertEqual(1, v.abandoned)
        self.assert_rejected(log, pgn, state=mv.INTERRUPTED)

    def test_a_pgn_that_lost_a_game(self):
        pgn = HEAD_PGN.split("[Event ", 2)
        self.assertEqual(3, len(pgn))
        truncated = "[Event " + pgn[2]  # drops the first game record
        self.assert_rejected(HEAD_LOG, truncated, state=mv.INVALID_EVIDENCE)


class OldScriptBehaviour(unittest.TestCase):
    """The same inputs as RejectedMatch, read the way the script did before #423: each one became an optimizer sample."""

    def test_a_missing_score_line_became_a_match_of_all_draws(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE + "\n", "")
        self.assertEqual({"wins": 0, "draws": 16, "losses": 0}, old_script_sample(log, 16))
        self.assertEqual({"wins": 0, "draws": 16, "losses": 0}, old_script_sample("Indexing opening suite...\n", 16))

    def test_a_short_match_was_accepted_as_a_full_sample(self):
        sample = old_script_sample(HEAD_LOG, 32)
        self.assertEqual(30, sum(sample.values()))

    def test_a_malformed_score_line_became_a_match_of_all_draws(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE, "Score of NEW vs OLD: 13 - 3  [0.667] 30")
        self.assertEqual({"wins": 0, "draws": 30, "losses": 0}, old_script_sample(log, 30))

    def test_a_score_line_that_contradicts_the_games_was_accepted(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE, "Score of NEW vs OLD: 13 - 14 - 3  [0.667] 30")
        self.assertEqual({"wins": 13, "draws": 14, "losses": 3}, old_script_sample(log, 30))

    def test_a_log_with_disconnected_engines_was_accepted(self):
        log = (MV_FIXTURES / "interrupted-296-tail.log.txt").read_text(encoding="utf-8")
        self.assertIn("{White disconnects}", log)
        self.assertEqual(26, sum(old_script_sample(log, 26).values()))


class ScriptRoutesThroughTheValidator(unittest.TestCase):
    """The PowerShell cannot run here. These guard the parts of it that the tests above depend on."""

    @classmethod
    def setUpClass(cls):
        cls.text = SCRIPT.read_text(encoding="utf-8")

    def test_every_match_is_validated_against_the_requested_game_count(self):
        self.assertIn("match_validation.py", self.text)
        self.assertIn("--expected-games $GamesPerIteration", self.text)
        self.assertIn("--print-score", self.text)

    def test_there_is_no_all_draws_fallback_and_no_regex_reading_of_the_score_line(self):
        self.assertNotRegex(self.text, r"draws\s*=\s*\$GamesPerIteration")
        self.assertNotIn('Score of .+?', self.text)

    def test_an_odd_game_count_is_refused_up_front(self):
        # An odd count under -repeat leaves an unpaired opening, which the validator reports as an incomplete match.
        self.assertIn("$GamesPerIteration % 2 -ne 0", self.text)

    def test_the_counts_are_taken_from_the_validated_line_in_win_loss_draw_order(self):
        self.assertIn("wins = [int]$f[2]; losses = [int]$f[3]; draws = [int]$f[4]", self.text)

    @unittest.skipUnless(shutil.which("pwsh"), "pwsh not installed")
    def test_the_script_parses(self):
        """Syntax only: the script is parsed, never run (it would start Cute Chess)."""
        command = ("$e = $null; $t = $null; "
                   "[void][System.Management.Automation.Language.Parser]::ParseFile($env:CLOP_SCRIPT, [ref]$t, [ref]$e); "
                   "$e | ForEach-Object { $_.ToString() }; exit ([int]($e.Count -gt 0))")
        done = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True,
                              env={**os.environ, "CLOP_SCRIPT": str(SCRIPT)})
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
