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

import json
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

    def test_the_fixture_with_the_script_engine_names_keeps_every_result(self):
        # The execution tests replay the 30-game fixture under the names clop_tune.ps1 uses. Only names change.
        log, pgn = as_clop_engines(HEAD_LOG), as_clop_engines(HEAD_PGN)
        self.assertEqual(62, log.count("Vex-candidate") + log.count("Vex-baseline"))
        self.assertEqual(60, pgn.count("Vex-candidate") + pgn.count("Vex-baseline"))
        self.assertEqual(HEAD_LOG, log.replace("Vex-candidate", "NEW").replace("Vex-baseline", "OLD"))
        self.assertEqual(HEAD_PGN, pgn.replace("Vex-candidate", "NEW").replace("Vex-baseline", "OLD"))
        v = mv.classify_run(log, pgn, expected_games=30)
        self.assertEqual(mv.COMPLETE_CAP, v.state, v.describe())
        self.assertEqual(("Vex-candidate", 13, 3, 14), v.score)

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

    def test_the_script_declares_its_powershell_version_and_probes_the_interpreter(self):
        self.assertTrue(self.text.startswith("#Requires -Version 7"))
        self.assertIn("-c pass", self.text)

    def test_the_csv_columns_are_in_cute_chess_order_and_a_different_header_is_refused(self):
        self.assertIn(',wins,losses,draws,elo_estimate,is_best"', self.text)
        self.assertIn("$iter,$valueFields,$w,$l,$d,$elo,$isBest", self.text)
        self.assertIn("-ne $header", self.text)

    def test_the_output_directory_is_made_absolute_and_the_validator_call_is_guarded(self):
        self.assertIn("GetUnresolvedProviderPathFromPSPath($OutputDir)", self.text)
        self.assertGreaterEqual(self.text.count("$ErrorActionPreference = 'Continue'"), 2)


PWSH = shutil.which("pwsh")
STUB = CLOP_FIXTURES / "stub_cutechess.ps1"
EXPECTED_HEADER = "iteration,TEMPO,wins,losses,draws,elo_estimate,is_best"


def as_clop_engines(text):
    """Rename the engines of the real fixtures, NEW to Vex-candidate and OLD to Vex-baseline, the names clop_tune.ps1 gives
    its two engines. Only the names change (62 places in the 30-game log, 60 in its PGN); every result stays as captured."""
    return re.sub(r"\bNEW\b", "Vex-candidate", re.sub(r"\bOLD\b", "Vex-baseline", text))


@unittest.skipUnless(PWSH, "pwsh not installed")
class ScriptExecution(unittest.TestCase):
    """Runs the real clop_tune.ps1 under PowerShell 7 with the real validator and a stub in place of Cute Chess.

    The stub (fixtures/clop_ingestion/stub_cutechess.ps1) ignores the engines, prints a log and copies a PGN to the
    -pgnout path. The log and PGN are the real 30-game fixture with only the engine names changed to the ones the script
    uses (as_clop_engines), unless a test asks for the original NEW and OLD. The script needs at least 100 iterations, so
    the valid path runs 100 stub matches. Every rejecting test asserts the reason the script printed, so that none can
    pass because a different guard fired.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def run_clop(self, log_text, pgn_text, *, stub_exit=0, games=30, csv="clop_test.csv", existing_csv=None, rename=True,
                 extra_args=None, omit_args=()):
        # #410: the script refuses to start unless it is told it is not qualified for tuning, so every run here
        # passes the acknowledgement unless a test leaves it out.
        extra_args = {"AcknowledgeUnqualified": True, **(extra_args or {})}
        tmp = Path(self._tmp.name)
        out = tmp / "out"
        out.mkdir(exist_ok=True)
        if rename:
            log_text, pgn_text = as_clop_engines(log_text), as_clop_engines(pgn_text)
        (tmp / "stub.log").write_text(log_text, encoding="utf-8", newline="\n")
        (tmp / "stub.pgn").write_text(pgn_text, encoding="utf-8", newline="\n")
        (tmp / "params.json").write_text(
            '[{"name": "TEMPO", "current": 17, "min": 5, "max": 50, "step": 1}]', encoding="utf-8")
        (tmp / "baseline.jar").write_bytes(b"baseline")
        (tmp / "candidate.jar").write_bytes(b"candidate")
        if existing_csv is not None:
            (out / csv).write_text(existing_csv, encoding="utf-8", newline="\n")
        # The script's parameters travel as JSON in the environment and are splatted by name. The wrapper switches
        # PowerShell to plain output (no ANSI colour) and the classic error view (no gutter, no wrapped excerpt), so the
        # messages the tests match on are the exact text the script wrote.
        script_args = {"Params": str(tmp / "params.json"), "BaselineJar": str(tmp / "baseline.jar"),
                       "CandidateJar": str(tmp / "candidate.jar"), "Iterations": 100, "GamesPerIteration": games,
                       "CutechessPath": str(STUB), "OutputDir": str(out), "CsvFile": csv, "Concurrency": 2}
        script_args.update(extra_args or {})
        for name in omit_args:
            del script_args[name]
        wrapper = ("$PSStyle.OutputRendering = 'PlainText'; $ErrorView = 'NormalView'; "
                   "$a = $env:CLOP_ARGS | ConvertFrom-Json -AsHashtable; & $env:CLOP_SCRIPT @a; "
                   "if ($LASTEXITCODE) { exit $LASTEXITCODE }")
        command = [PWSH, "-NoProfile", "-NonInteractive"]
        if os.name == "nt":
            command += ["-ExecutionPolicy", "Bypass"]
        command += ["-Command", wrapper]
        env = {**os.environ, "NO_COLOR": "1", "CLOP_SCRIPT": str(SCRIPT), "CLOP_ARGS": json.dumps(script_args),
               "CLOP_STUB_LOG": str(tmp / "stub.log"), "CLOP_STUB_PGN": str(tmp / "stub.pgn"),
               "CLOP_STUB_EXIT": str(stub_exit)}
        done = subprocess.run(command, capture_output=True, text=True, env=env, timeout=600)
        return done, out

    def csv_lines(self, out, name="clop_test.csv"):
        return (out / name).read_text(encoding="utf-8").splitlines()

    @staticmethod
    def printed(done):
        """Everything the script printed, with runs of whitespace (including line wraps) collapsed to one space."""
        shown = done.stdout + done.stderr
        if "\x1b[" in shown:
            raise AssertionError("PowerShell printed ANSI escape codes despite PlainText output:\n" + shown)
        return " ".join(shown.split())

    def assert_stopped_without_a_row(self, done, out, *reasons, absent=()):
        shown = done.stdout + done.stderr
        self.assertNotEqual(0, done.returncode, shown)
        self.assertEqual([EXPECTED_HEADER], self.csv_lines(out), shown)
        self.assertTrue((out / "clop_iteration.log").exists(), "the rejected match's log is kept as evidence")
        for reason in reasons:
            self.assertIn(reason, self.printed(done), shown)
        for other in absent:
            self.assertNotIn(other, self.printed(done), shown)

    def test_a_valid_match_gives_a_row_with_the_right_counts_and_elo(self):
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        lines = self.csv_lines(out)
        self.assertEqual(EXPECTED_HEADER, lines[0])
        self.assertEqual(101, len(lines))
        rows = [line.split(",") for line in lines[1:]]
        # Iteration 1 uses the parameter's "current" value. 13 wins, 3 losses, 14 draws: 400 * log10(20 / 10) = 120.4.
        self.assertEqual(["1", "17", "13", "3", "14", "120.4", "1"], rows[0])
        for row in rows:
            self.assertEqual(["13", "3", "14", "120.4"], row[2:6])
        self.assertEqual(3000, (out / "clop_results.pgn").read_text(encoding="utf-8").count("[Event "))
        self.assertFalse((out / "clop_iteration.log").exists())

    def test_a_score_line_from_the_wrong_engine_stops_the_run_without_a_row(self):
        # The original NEW and OLD names: the validator accepts the match and the script's own side check refuses it.
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, rename=False)
        self.assert_stopped_without_a_row(done, out, "is not from the candidate's side", "'NEW'",
                                          absent=("not a valid sample",))

    def test_a_missing_score_line_stops_the_run_without_a_row(self):
        done, out = self.run_clop(HEAD_LOG.replace(HEAD_SCORE_LINE + "\n", ""), HEAD_PGN)
        self.assert_stopped_without_a_row(done, out, "not a valid sample", "INVALID_EVIDENCE",
                                          "the log has no final 'Score of' line",
                                          absent=("not from the candidate's side",))

    def test_a_nonzero_cute_chess_exit_code_stops_the_run_without_a_row(self):
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, stub_exit=3)
        self.assert_stopped_without_a_row(done, out, "cutechess-cli exited with code 3",
                                          absent=("not a valid sample", "not from the candidate's side"))

    def test_a_short_match_stops_the_run_without_a_row(self):
        # The stub plays the 30 games of the fixture and 32 are requested.
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, games=32)
        self.assert_stopped_without_a_row(done, out, "not a valid sample", "INTERRUPTED",
                                          "fewer than the expected 32", absent=("not from the candidate's side",))

    def test_a_score_line_in_the_wrong_order_stops_the_run_without_a_row(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE, "Score of NEW vs OLD: 13 - 14 - 3  [0.667] 30")
        done, out = self.run_clop(log, HEAD_PGN)
        self.assert_stopped_without_a_row(done, out, "not a valid sample", "INVALID_EVIDENCE",
                                          "13 - 14 - 3", "does not match", absent=("not from the candidate's side",))

    def test_an_odd_game_count_is_refused_before_anything_is_written(self):
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, games=15)
        self.assertNotEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("must be an even number", self.printed(done), done.stdout + done.stderr)
        self.assertFalse((out / "clop_test.csv").exists())

    def test_without_the_acknowledgement_the_script_refuses_before_any_match(self):
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, extra_args={"AcknowledgeUnqualified": False})
        self.assertNotEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("not qualified for tuning (#410)", self.printed(done), done.stdout + done.stderr)
        self.assertFalse((out / "clop_test.csv").exists())
        self.assertFalse((out / "clop_iteration.log").exists(), "no match was started")

    def test_the_stale_parameter_file_is_not_picked_up_by_default(self):
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, omit_args=("Params",))
        self.assertNotEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("-Params must be passed explicitly", self.printed(done), done.stdout + done.stderr)
        self.assertFalse((out / "clop_test.csv").exists())

    def test_a_result_file_with_the_old_header_is_never_appended_to(self):
        old = "iteration,TEMPO,wins,draws,losses,elo_estimate,is_best\n1,17,6,10,0,136.97,1\n"
        done, out = self.run_clop(HEAD_LOG, HEAD_PGN, existing_csv=old)
        self.assertNotEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("exists with a different header", self.printed(done), done.stdout + done.stderr)
        self.assertIn("Refusing to append", self.printed(done), done.stdout + done.stderr)
        self.assertEqual(old, (out / "clop_test.csv").read_text(encoding="utf-8"))
        self.assertFalse((out / "clop_iteration.log").exists(), "no match was started")


if __name__ == "__main__":
    unittest.main()
