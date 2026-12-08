"""Tests for how tools/selfplay_batch.ps1 decides that a stability run passed (#428).

The script used to pass when Cute Chess played no game: the exit status was stored and never read, the game count came
from a final score line that was absent, and the three checks (crashes, time forfeits, illegal moves) count matching
lines, so with no games every count was 0 and the script printed `RESULT: PASS - 0 games`. It now fails unless Cute
Chess exits 0 and `tools/match_validation.py` accepts the log and PGN as a complete match of exactly `-Games` games,
the way `tools/clop_tune.ps1` does since #426.

The PowerShell cannot run everywhere, so the tests come in two layers.

1. Python only (these run on any host). They pin the interface the script reads (`match_validation.py --log --pgn
   --expected-games N --print-score` and its `SCORE <engine> <W> <L> <D>` line) on the real 30-game fixture
   `fixed-260-head-complete` (13 wins, 3 losses, 14 draws) and on the real #296 tail (a White disconnect), and they check
   the text of the script: it routes through the validator, reads the Cute Chess exit status, refuses an odd game count,
   and its crash pattern matches the wording for a stalled connection. The fixture's engine names are changed to the
   script's own (Vex-A, Vex-B). The no-game, short, long, stalled and truncated cases are that real log or PGN with one
   defect applied in the test, because a real run that fails in each of these ways was not captured.
2. `ScriptExecution` runs the real script under PowerShell 7 with the real validator and a stub in place of Cute Chess
   (`fixtures/clop_ingestion/stub_cutechess.ps1`, shared with the CLOP tests: it prints the log named by
   `CLOP_STUB_LOG`, copies the PGN named by `CLOP_STUB_PGN` to the `-pgnout` path and exits with `CLOP_STUB_EXIT`).
   These tests skip when `pwsh` is not installed and run where it is (CI).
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
STUB = ROOT / "tools/tests/fixtures/clop_ingestion/stub_cutechess.ps1"
SCRIPT = ROOT / "tools/selfplay_batch.ps1"

SCRIPT_SCORE_LINE = re.compile(r"^SCORE \S+ \d+ \d+ \d+$")


def as_script_engines(text):
    """Rename the engines of the real fixtures, NEW to Vex-A and OLD to Vex-B, the names selfplay_batch.ps1 gives its two
    engines. Only the names change; every result stays as captured."""
    return re.sub(r"\bNEW\b", "Vex-A", re.sub(r"\bOLD\b", "Vex-B", text))


HEAD_LOG = as_script_engines((MV_FIXTURES / "fixed-260-head-complete.log.txt").read_text(encoding="utf-8"))
HEAD_PGN = as_script_engines((MV_FIXTURES / "fixed-260-head-complete.pgn").read_text(encoding="utf-8"))
HEAD_SCORE_LINE = "Score of Vex-A vs Vex-B: 13 - 3 - 14  [0.667] 30"
TAIL_LOG = as_script_engines((MV_FIXTURES / "interrupted-296-tail.log.txt").read_text(encoding="utf-8"))
TAIL_PGN = as_script_engines((MV_FIXTURES / "interrupted-296-tail.pgn").read_text(encoding="utf-8"))


def run_validator(log_text, pgn_text, expected_games, *, pgn_exists=True):
    """Run match_validation.py the way selfplay_batch.ps1 does and return (exit code, stdout lines)."""
    with tempfile.TemporaryDirectory() as tmp:
        log, pgn = Path(tmp) / "m.log", Path(tmp) / "m.pgn"
        log.write_text(log_text, encoding="utf-8")
        if pgn_exists:
            pgn.write_text(pgn_text, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools/match_validation.py"), "--log", str(log), "--pgn", str(pgn),
             "--expected-games", str(expected_games), "--print-score"],
            capture_output=True, text=True)
    return done.returncode, done.stdout.splitlines()


def score_lines(lines):
    return [line for line in lines if SCRIPT_SCORE_LINE.match(line)]


def pgn_without_game(pgn_text, game_number):
    head, *games = pgn_text.split("[Event ")
    assert head == ""
    del games[game_number - 1]
    return "".join("[Event " + g for g in games)


def old_script_verdict(output):
    """The decision selfplay_batch.ps1 made before #428, from the Cute Chess output alone (lines 174-199 of develop f0e0acc)."""
    crashes = len(re.findall(r"disconnects|loses on time by disconnecting|forfeits", output))
    forfeits = len(re.findall(r"loses on time|time forfeit", output))
    illegal = len(re.findall(r"illegal move|Illegal move", output))
    scores = re.findall(r"Score of .*\]\s*(\d+)\s*$", output, re.MULTILINE)
    games = int(scores[-1]) if scores else 0
    return {"games": games, "pass": crashes == 0 and forfeits == 0 and illegal == 0}


class ValidMatch(unittest.TestCase):
    def test_the_real_30_game_match_is_accepted_and_gives_the_counts_the_script_sums(self):
        code, lines = run_validator(HEAD_LOG, HEAD_PGN, 30)
        self.assertEqual(0, code, lines)
        self.assertEqual(["SCORE Vex-A 13 3 14"], score_lines(lines))
        w, l, d = (int(x) for x in score_lines(lines)[0].split()[2:])
        self.assertEqual(30, w + l + d)


class RejectedMatch(unittest.TestCase):
    """Every case must exit non-zero with no SCORE line, so the script reports a failure and exits 1."""

    def assert_rejected(self, log_text, pgn_text, expected_games=30, *, state, pgn_exists=True):
        code, lines = run_validator(log_text, pgn_text, expected_games, pgn_exists=pgn_exists)
        self.assertNotEqual(0, code, lines)
        self.assertEqual([], score_lines(lines), lines)
        if pgn_exists:
            self.assertEqual(state, mv.classify_run(log_text, pgn_text, expected_games=expected_games).state)

    def test_no_game_played_because_the_engine_never_starts(self):
        # Cute Chess indexed the openings and finished no game; the PGN it was told to write is empty or absent.
        self.assert_rejected("Indexing opening suite...\n", "", state=mv.INVALID_EVIDENCE)
        self.assert_rejected("", "", state=mv.INVALID_EVIDENCE)
        self.assert_rejected("Indexing opening suite...\n", "", state=None, pgn_exists=False)

    def test_a_log_with_no_score_line(self):
        log = HEAD_LOG.replace(HEAD_SCORE_LINE + "\n", "")
        self.assertNotIn("Score of", log)
        self.assert_rejected(log, HEAD_PGN, state=mv.INVALID_EVIDENCE)

    def test_a_disconnected_engine_in_the_real_296_tail(self):
        self.assertIn("{White disconnects}", TAIL_LOG)
        code, lines = run_validator(TAIL_LOG, TAIL_PGN, 30000)
        self.assertNotEqual(0, code, lines)
        self.assertEqual([], score_lines(lines))
        # The tail comes from an SPRT run, so its log carries an SPRT line that a fixed-count match (what this script
        # runs) would not have, and the validator without --sprt calls it invalid evidence. Read as the SPRT it came
        # from, the disconnect is what stops it.
        self.assertEqual(mv.INTERRUPTED, mv.classify_run(TAIL_LOG, TAIL_PGN, expected_games=30000, sprt=True).state)

    def test_a_stalled_connection_is_an_abandoned_game(self):
        # Game 3 of the real log ends 0-1 {Black wins by adjudication}; its text and its PGN Termination become the
        # stall wording of Cute Chess, so log and PGN still agree about the game.
        adjudicated = "Finished game 3 (Vex-A vs Vex-B): 0-1 {Black wins by adjudication}"
        self.assertIn(adjudicated, HEAD_LOG)
        log = HEAD_LOG.replace(adjudicated, "Finished game 3 (Vex-A vs Vex-B): 0-1 {White's connection stalls}")
        head, *games = HEAD_PGN.split("[Event ")
        self.assertIn('[Termination "adjudication"]', games[2])
        games[2] = games[2].replace('[Termination "adjudication"]', '[Termination "abandoned"]')
        pgn = "".join("[Event " + g for g in games)
        v = mv.classify_run(log, pgn, expected_games=30)
        self.assertEqual(mv.INTERRUPTED, v.state, v.describe())
        self.assertEqual(1, v.abandoned)
        self.assert_rejected(log, pgn, state=mv.INTERRUPTED)

    def test_fewer_games_than_requested(self):
        self.assert_rejected(HEAD_LOG, HEAD_PGN, expected_games=32, state=mv.INTERRUPTED)

    def test_more_games_than_requested(self):
        self.assert_rejected(HEAD_LOG, HEAD_PGN, expected_games=28, state=mv.OVERRUN)

    def test_a_match_that_never_printed_its_closing_line(self):
        log = HEAD_LOG.replace("Finished match", "")
        self.assertNotIn("Finished match", log)
        self.assert_rejected(log, HEAD_PGN, state=mv.INTERRUPTED)

    def test_a_pgn_that_lost_a_game(self):
        self.assert_rejected(HEAD_LOG, pgn_without_game(HEAD_PGN, 1), state=mv.INVALID_EVIDENCE)


class OldScriptBehaviour(unittest.TestCase):
    """The decision the script made before #428, on the inputs above. It is why the validator is in the path."""

    def test_a_run_with_no_game_passed_with_zero_games(self):
        for output in ("Indexing opening suite...\n", ""):
            self.assertEqual({"games": 0, "pass": True}, old_script_verdict(output))

    def test_a_short_run_passed(self):
        # 30 games played where 32 were requested: the old script never compared the two numbers.
        self.assertEqual({"games": 30, "pass": True}, old_script_verdict(HEAD_LOG))

    def test_a_stalled_connection_passed(self):
        adjudicated = "Finished game 3 (Vex-A vs Vex-B): 0-1 {Black wins by adjudication}"
        log = HEAD_LOG.replace(adjudicated, "Finished game 3 (Vex-A vs Vex-B): 0-1 {White's connection stalls}")
        self.assertTrue(old_script_verdict(log)["pass"])


class ScriptText(unittest.TestCase):
    """The PowerShell cannot run everywhere. These guard the parts of it that the tests above depend on."""

    @classmethod
    def setUpClass(cls):
        cls.text = SCRIPT.read_text(encoding="utf-8")

    def test_the_match_is_validated_against_the_requested_game_count(self):
        self.assertIn("match_validation.py", self.text)
        self.assertIn("--expected-games $Games", self.text)
        self.assertIn("--print-score", self.text)
        self.assertIn("--log $LogOut --pgn $PgnOut", self.text)

    def test_the_cute_chess_exit_status_is_read_and_fails_the_run(self):
        self.assertIn("$ccExit -eq 0", self.text)
        self.assertRegex(self.text, r'Fail "Cute Chess exit status 0"')

    def test_an_invalid_match_fails_the_run(self):
        self.assertRegex(self.text, r'Fail "Valid match of exactly \$Games games"')
        self.assertIn("$validatorExit -eq 0", self.text)

    def test_the_game_count_comes_from_the_validated_score_line_and_not_from_a_regex_on_the_output(self):
        self.assertIn("$gamesPlayed = [int]$f[2] + [int]$f[3] + [int]$f[4]", self.text)
        self.assertNotIn('"Score of"', self.text)

    def test_an_odd_or_tiny_game_count_is_refused_up_front(self):
        self.assertIn("$Games -lt 2 -or $Games % 2 -ne 0", self.text)

    def test_the_log_is_written_as_utf8_for_the_validator(self):
        self.assertIn("System.Text.UTF8Encoding($false)", self.text)
        self.assertNotIn("Tee-Object", self.text)

    def test_the_interpreter_is_probed_before_any_game(self):
        self.assertIn("-c pass", self.text)
        self.assertLess(self.text.index("-c pass"), self.text.index("Launching cutechess-cli"))

    def test_the_crash_pattern_matches_a_stalled_connection_and_a_disconnect_and_nothing_in_a_clean_log(self):
        m = re.search(r'\$crashes\s*=\s*@\(\$ccOutput \| Select-String -Pattern "([^"]+)"\)', self.text)
        self.assertIsNotNone(m, "crash pattern not found")
        pattern = re.compile(m.group(1))
        self.assertTrue(pattern.search("Finished game 3 (Vex-A vs Vex-B): 0-1 {White's connection stalls}"))
        self.assertTrue(pattern.search("Finished game 3 (Vex-A vs Vex-B): 0-1 {White disconnects}"))
        self.assertTrue(pattern.search("Finished game 3 (Vex-A vs Vex-B): 0-1 {Black loses on time by disconnecting}"))
        self.assertEqual([], [line for line in HEAD_LOG.splitlines() if pattern.search(line)])

    def test_the_script_keeps_its_declared_version_and_the_three_stability_checks(self):
        self.assertTrue(self.text.startswith("#Requires -Version 5.1"))
        for label in ("Zero crashes", "Zero time forfeits", "Zero illegal moves"):
            self.assertIn(f'"{label}"', self.text)

    @unittest.skipUnless(shutil.which("pwsh"), "pwsh not installed")
    def test_the_script_parses(self):
        """Syntax only: the script is parsed, never run (it would start Cute Chess)."""
        command = ("$e = $null; $t = $null; "
                   "[void][System.Management.Automation.Language.Parser]::ParseFile($env:SELFPLAY_SCRIPT, [ref]$t, [ref]$e); "
                   "$e | ForEach-Object { $_.ToString() }; exit ([int]($e.Count -gt 0))")
        done = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command], capture_output=True, text=True,
                              env={**os.environ, "SELFPLAY_SCRIPT": str(SCRIPT)})
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)


PWSH = shutil.which("pwsh")


@unittest.skipUnless(PWSH, "pwsh not installed")
class ScriptExecution(unittest.TestCase):
    """Runs the real selfplay_batch.ps1 under PowerShell 7 with the real validator and a stub in place of Cute Chess.

    Every case asserts the text the script printed, so that none can pass because a different guard fired, and checks
    that the verdict is the exit status: 0 only for the valid run, 1 for every other one.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def run_script(self, log_text, pgn_text, *, stub_exit=0, games=30, extra=None):
        tmp = Path(self._tmp.name)
        out = tmp / "out"
        (tmp / "stub.log").write_text(log_text, encoding="utf-8", newline="\n")
        (tmp / "stub.pgn").write_text(pgn_text, encoding="utf-8", newline="\n")
        (tmp / "engine.jar").write_bytes(b"jar")
        script_args = {"Games": games, "TC": "10+0.1", "JarPath": str(tmp / "engine.jar"), "OutputDir": str(out)}
        script_args.update(extra or {})
        # The wrapper switches PowerShell to plain output (no ANSI colour) and the classic error view, so the messages
        # the tests match on are the exact text the script wrote.
        wrapper = ("$PSStyle.OutputRendering = 'PlainText'; $ErrorView = 'NormalView'; "
                   "$a = $env:SELFPLAY_ARGS | ConvertFrom-Json -AsHashtable; & $env:SELFPLAY_SCRIPT @a; "
                   "if ($LASTEXITCODE) { exit $LASTEXITCODE }")
        command = [PWSH, "-NoProfile", "-NonInteractive"]
        if os.name == "nt":
            command += ["-ExecutionPolicy", "Bypass"]
        command += ["-Command", wrapper]
        env = {**os.environ, "NO_COLOR": "1", "SELFPLAY_SCRIPT": str(SCRIPT), "SELFPLAY_ARGS": json.dumps(script_args),
               "CUTECHESS": str(STUB), "CLOP_STUB_LOG": str(tmp / "stub.log"), "CLOP_STUB_PGN": str(tmp / "stub.pgn"),
               "CLOP_STUB_EXIT": str(stub_exit)}
        done = subprocess.run(command, capture_output=True, text=True, env=env, timeout=300)
        return done, out

    @staticmethod
    def printed(done):
        shown = done.stdout + done.stderr
        if "\x1b[" in shown:
            raise AssertionError("PowerShell printed ANSI escape codes despite PlainText output:\n" + shown)
        return " ".join(shown.split())

    def assert_failed(self, done, *reasons, absent=()):
        shown = done.stdout + done.stderr
        self.assertEqual(1, done.returncode, shown)
        text = self.printed(done)
        self.assertIn("RESULT: FAIL", text, shown)
        self.assertNotIn("RESULT: PASS", text, shown)
        for reason in reasons:
            self.assertIn(reason, text, shown)
        for other in absent:
            self.assertNotIn(other, text, shown)

    def test_a_valid_match_passes(self):
        done, out = self.run_script(HEAD_LOG, HEAD_PGN)
        shown = done.stdout + done.stderr
        self.assertEqual(0, done.returncode, shown)
        text = self.printed(done)
        self.assertIn("RESULT: PASS - 30 games, 0 crashes, 0 time forfeits, 0 illegal moves", text, shown)
        self.assertIn("[PASS] Valid match of exactly 30 games", text, shown)
        self.assertIn("[PASS] Cute Chess exit status 0", text, shown)
        # The log is kept as UTF-8 next to the PGN: it is the evidence the validator decided on.
        logs = list(out.glob("selfplay_*.txt"))
        self.assertEqual(1, len(logs))
        self.assertIn("Finished match", logs[0].read_text(encoding="utf-8"))

    def test_no_game_played_fails_and_never_reports_a_pass(self):
        done, _ = self.run_script("Indexing opening suite...\n", "")
        self.assert_failed(done, "[FAIL] Valid match of exactly 30 games", "INVALID_EVIDENCE", "Games played : 0 (of 30 requested)")

    def test_an_empty_cute_chess_output_fails(self):
        done, _ = self.run_script("", "")
        self.assert_failed(done, "[FAIL] Valid match of exactly 30 games")

    def test_a_nonzero_cute_chess_exit_status_fails_even_with_a_valid_log(self):
        done, _ = self.run_script(HEAD_LOG, HEAD_PGN, stub_exit=3)
        self.assert_failed(done, "[FAIL] Cute Chess exit status 0 - exit=3", absent=("[FAIL] Valid match",))

    def test_fewer_games_than_requested_fails(self):
        done, _ = self.run_script(HEAD_LOG, HEAD_PGN, games=32)
        self.assert_failed(done, "[FAIL] Valid match of exactly 32 games", "INTERRUPTED", "fewer than the expected 32",
                           absent=("[FAIL] Cute Chess exit status",))

    def test_more_games_than_requested_fails(self):
        done, _ = self.run_script(HEAD_LOG, HEAD_PGN, games=28)
        self.assert_failed(done, "[FAIL] Valid match of exactly 28 games", "OVERRUN")

    def test_a_disconnected_engine_fails_as_a_crash_and_as_an_invalid_match(self):
        adjudicated = "Finished game 3 (Vex-A vs Vex-B): 0-1 {Black wins by adjudication}"
        log = HEAD_LOG.replace(adjudicated, "Finished game 3 (Vex-A vs Vex-B): 0-1 {White disconnects}")
        head, *games = HEAD_PGN.split("[Event ")
        games[2] = games[2].replace('[Termination "adjudication"]', '[Termination "abandoned"]')
        pgn = "".join("[Event " + g for g in games)
        done, _ = self.run_script(log, pgn)
        self.assert_failed(done, "[FAIL] Zero crashes - count=1", "[FAIL] Valid match of exactly 30 games", "INTERRUPTED")

    def test_a_stalled_connection_counts_as_a_crash(self):
        adjudicated = "Finished game 3 (Vex-A vs Vex-B): 0-1 {Black wins by adjudication}"
        log = HEAD_LOG.replace(adjudicated, "Finished game 3 (Vex-A vs Vex-B): 0-1 {White's connection stalls}")
        head, *games = HEAD_PGN.split("[Event ")
        games[2] = games[2].replace('[Termination "adjudication"]', '[Termination "abandoned"]')
        pgn = "".join("[Event " + g for g in games)
        done, _ = self.run_script(log, pgn)
        self.assert_failed(done, "[FAIL] Zero crashes - count=1")

    def test_a_match_that_never_printed_its_closing_line_fails(self):
        done, _ = self.run_script(HEAD_LOG.replace("Finished match", ""), HEAD_PGN)
        self.assert_failed(done, "[FAIL] Valid match of exactly 30 games", "INTERRUPTED")

    def test_an_odd_game_count_is_refused_before_cute_chess_starts(self):
        done, out = self.run_script(HEAD_LOG, HEAD_PGN, games=15)
        self.assertNotEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("must be an even number", self.printed(done), done.stdout + done.stderr)
        self.assertFalse(out.exists(), "no match was started")


if __name__ == "__main__":
    unittest.main()
