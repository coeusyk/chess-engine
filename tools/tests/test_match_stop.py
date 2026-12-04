"""Tests for the stop path (tools/match_stop.py, the stop handling in sprt_linux.py and fixed_count_match.py, and the
`stop_requested` mode of tools/match_validation.py).

Nothing here launches an engine match. The only process that reaches "Cute Chess" is a stub shell script that prints a
log, waits for SIGINT and then writes a recorded log tail and PGN the way the real one did when it was stopped
(`stopped-267-tail.*` are the last 20 recorded games of the 2026-12-03 #267 SPRT stop, movetext removed, plus the real
Started/Finished lines around it). POSIX only, like the other launcher tests: the stub is a shell script.
"""
import contextlib
import io
import json
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tools/, for match_stop
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/, for the helpers of the launcher tests

import test_fixed_count_match as fixed_tests  # noqa: E402

fixed, sprt_linux, mv_tests = fixed_tests.fixed, fixed_tests.sprt_linux, fixed_tests.mv_tests
mv = mv_tests.mv
FIXTURES = mv_tests.FIXTURES
TAIL_LOG, TAIL_PGN = mv_tests.read("stopped-267-tail.log.txt"), mv_tests.read("stopped-267-tail.pgn")
UNRECORDED, IN_FLIGHT = [5008, 5010], [5006, 5007, 5009, 5011, 5012, 5013]
SPRT_LINE = "SPRT: llr -1.33 (-45.2%), lbound -2.94, ubound 2.94"


class StoppedValidation(unittest.TestCase):
    def test_the_real_stop_tail_is_interrupted_with_the_missing_games_accounted_for(self):
        v = mv.classify_run(TAIL_LOG, TAIL_PGN, expected_games=30000, sprt=True, stop_requested=True)
        self.assertEqual(mv.INTERRUPTED, v.state, v.describe())
        self.assertEqual((22, UNRECORDED, IN_FLIGHT), (v.games, v.unrecorded, v.in_flight))
        self.assertTrue(any("2 finished but never written" in n and "6 in flight" in n for n in v.notes), v.notes)

    def test_without_the_stop_the_same_files_are_still_a_contradiction(self):
        v = mv.classify_run(TAIL_LOG, TAIL_PGN, expected_games=30000, sprt=True)
        self.assertEqual(mv.INVALID_EVIDENCE, v.state, v.describe())

    def test_a_game_finished_before_the_first_unfinished_one_and_missing_from_the_pgn_is_still_invalid(self):
        first_record = TAIL_PGN.index("[Event", 1)
        v = mv.classify_run(TAIL_LOG, TAIL_PGN[first_record:], expected_games=30000, sprt=True, stop_requested=True)
        self.assertEqual(mv.INVALID_EVIDENCE, v.state, v.describe())

    def test_the_score_line_must_agree_with_the_pgn_plus_the_unrecorded_games(self):
        for wrong in ("7 - 5 - 9  [0.545] 21", "7 - 5 - 11  [0.545] 23", "8 - 4 - 10  [0.545] 22"):
            v = mv.classify_run(TAIL_LOG.replace("7 - 5 - 10  [0.545] 22", wrong), TAIL_PGN, expected_games=30000,
                                sprt=True, stop_requested=True)
            self.assertEqual(mv.INVALID_EVIDENCE, v.state, wrong)

    def test_a_stop_after_the_run_completed_does_not_hide_the_completion(self):
        log, pgn = mv_tests.build(mv_tests.cap_run(2))
        v = mv.classify_run(log, pgn, expected_games=4, stop_requested=True)
        self.assertEqual(mv.COMPLETE_CAP, v.state, v.describe())

    def test_unfinished_games_lists_started_and_not_finished(self):
        self.assertEqual(IN_FLIGHT, mv.unfinished_games(TAIL_LOG))
        self.assertEqual([], mv.unfinished_games("Started game 1 of 2 (A vs B)\nFinished game 1 (A vs B): 1-0 {x}\n"))


STUB = """trap 'cat "{log}"; cp "{pgn}" "{out}"; exit 130' INT
echo "Indexing opening suite..."
echo stub-running
{ignore}
while :; do sleep 0.05; done
"""


class StopsALauncher(unittest.TestCase):
    def workspace(self, ignore="", sprt=False):
        self.restore_signals_after()
        ws = fixed_tests.FixedWorkspace(self)
        ws.log.parent.mkdir(parents=True, exist_ok=True)
        log_file, pgn_file = ws.dir / "recorded.log", ws.dir / "recorded.pgn"
        # a fixed-count run has the inactive status line where an SPRT run has its statistics line
        # the real Cute Chess prints "Finished match" after a delivered interrupt (the old #267 tail has none: its launcher died first)
        recorded = TAIL_LOG if sprt else TAIL_LOG.replace(SPRT_LINE, "SPRT: llr 0 (0.0%), lbound -inf, ubound inf")
        log_file.write_text(recorded.rstrip("\n") + "\nFinished match\n", encoding="utf-8")
        pgn_file.write_text(TAIL_PGN, encoding="utf-8")
        fixed_tests.fake_executable(ws.cutechess, STUB.format(log=log_file, pgn=pgn_file, out=ws.pgn, ignore=ignore))
        return ws

    def restore_signals_after(self):
        """A stopped launcher ignores signals until it exits; this puts the test process's handlers back."""
        import signal
        for number in (signal.SIGINT, signal.SIGTERM):
            self.addCleanup(signal.signal, number, signal.getsignal(number))

    def stop_when_running(self, ws, how=None):
        """Waits until the stub is running, then stops it with the stop file (how=None) or by sending signal `how` to this process."""
        def later():
            deadline = time.time() + 20
            while time.time() < deadline:
                if ws.log.exists() and "stub-running" in ws.log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.05)
            if how is None:
                import match_stop
                match_stop.request_stop(str(ws.log))
            else:
                os.kill(os.getpid(), how)
        thread = threading.Thread(target=later, daemon=True)
        thread.start()
        return thread

    def run_fixed(self, ws, sprt=False):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"), mock.patch.dict(os.environ, ws.env), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("JAVA", None)
            os.environ.pop("JAVA_HOME", None)
            if sprt:
                # the recorded tail is from a concurrency 6 run: six games were in flight when it was stopped
                code = sprt_linux.main(ws.argv("--provenance-path", str(ws.dir / "provenance.json"), "--concurrency", "6"))
            else:
                code = fixed.main(ws.fargv(games="4000"))
        return code, out.getvalue(), err.getvalue()

    def check_archive(self, ws, code, out, source):
        self.assertEqual(sprt_linux.STOPPED_EXIT_CODE, code, out)
        self.assertNotIn("Fixed-count run complete", out)
        self.assertNotIn("SPRT complete", out)
        self.assertIn("valid interrupted run", out)
        record = json.loads((ws.dir / "provenance.json").read_text())
        self.assertEqual("INTERRUPTED", record["completion"]["state"])
        stop = record["stop"]
        self.assertEqual((source, True, 130), (stop["source"], stop["archive_valid"], stop["cutechess_exit_code"]))
        self.assertEqual((UNRECORDED, IN_FLIGHT, 22),
                         (stop["finished_games_unrecorded_in_pgn"], stop["games_in_flight_discarded"], stop["finished_games_in_log"]))
        self.assertTrue(record["finished_utc"], "the record is finalized")
        self.assertIn("stub-running", ws.log.read_text(encoding="utf-8"))
        self.assertIn("Score of NEW vs OLD", ws.log.read_text(encoding="utf-8"), "the log has the closing statistics")
        self.assertFalse(Path(str(ws.log) + ".stop").exists(), "the stop file is consumed")

    def test_the_stop_file_ends_the_match_and_leaves_a_valid_interrupted_archive(self):
        ws = self.workspace()
        thread = self.stop_when_running(ws)
        code, out, _ = self.run_fixed(ws)
        self.check_archive(ws, code, out, "stop file")
        thread.join()

    def test_the_sprt_launcher_stops_and_archives_the_same_way(self):
        ws = self.workspace(sprt=True)
        thread = self.stop_when_running(ws)
        code, out, _ = self.run_fixed(ws, sprt=True)
        self.check_archive(ws, code, out, "stop file")
        thread.join()

    def test_sigint_to_the_launcher_does_the_same_and_does_not_kill_it(self):
        import signal
        ws = self.workspace()
        thread = self.stop_when_running(ws, how=signal.SIGINT)
        code, out, _ = self.run_fixed(ws)
        self.check_archive(ws, code, out, "SIGINT")
        thread.join()

    def test_cutechess_that_ignores_the_interrupt_is_killed_after_the_grace_period(self):
        ws = self.workspace(ignore="trap '' INT")
        stop = {}
        thread = self.stop_when_running(ws)
        code = sprt_linux.stream_cutechess(str(ws.cutechess), [], str(ws.log), stop, stop_grace_seconds=1.0)
        thread.join()
        self.assertEqual({"stop file"}, {stop["source"]})
        self.assertEqual(1.0, stop["killed_after_seconds"])
        self.assertNotEqual(0, code)

    def test_a_leftover_stop_file_does_not_end_the_next_run_at_once(self):
        ws = self.workspace()
        ws.log.parent.mkdir(parents=True, exist_ok=True)
        stale = Path(str(ws.log) + ".stop")
        stale.write_text("old")
        stop = {}
        fixed_tests.fake_executable(ws.cutechess, "echo normal-run\nexit 0")
        self.assertEqual(0, sprt_linux.stream_cutechess(str(ws.cutechess), [], str(ws.log), stop,
                                                        stale_before=time.time() + 5))
        self.assertEqual({}, stop)
        self.assertFalse(stale.exists())

    def test_a_stop_requested_during_preflight_launches_nothing(self):
        ws = self.workspace()
        ws.log.parent.mkdir(parents=True, exist_ok=True)
        Path(str(ws.log) + ".stop").write_text("stop requested\n")
        fixed_tests.fake_executable(ws.cutechess, "echo should-not-run\nexit 0")
        with self.assertRaises(sprt_linux.LauncherError):
            sprt_linux.stream_cutechess(str(ws.cutechess), [], str(ws.log), {}, stale_before=time.time() - 5)
        self.assertFalse(ws.log.exists(), "cutechess-cli was never started")
        self.assertFalse(Path(str(ws.log) + ".stop").exists())

    def test_the_kill_path_also_kills_the_engines_cutechess_started(self):
        ws = self.workspace(ignore="trap '' INT")
        engine_pid = ws.dir / "engine.pid"
        fixed_tests.fake_executable(ws.cutechess, f"sleep 300 &\necho $! > {engine_pid}\necho stub-running\ntrap '' INT\nwait")
        stop = {}
        self.restore_signals_after()
        thread = self.stop_when_running(ws)
        sprt_linux.stream_cutechess(str(ws.cutechess), [], str(ws.log), stop, stop_grace_seconds=1.0)
        thread.join()
        self.assertEqual(1.0, stop["killed_after_seconds"])
        pid = int(engine_pid.read_text())

        def running():  # a killed process that nobody has reaped yet is a zombie, not running
            try:
                return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
            except FileNotFoundError:
                return False
        deadline = time.time() + 5
        while running() and time.time() < deadline:
            time.sleep(0.05)
        alive = running()
        if alive:
            os.kill(pid, 9)
        self.assertFalse(alive, "the engine process outlived cutechess-cli")

    def test_a_second_signal_after_a_stop_does_not_end_the_launcher(self):
        import signal
        ws = self.workspace()
        stop = {}
        self.restore_signals_after()
        thread = self.stop_when_running(ws)
        sprt_linux.stream_cutechess(str(ws.cutechess), [], str(ws.log), stop)
        thread.join()
        self.assertEqual(signal.SIG_IGN, signal.getsignal(signal.SIGINT), "finalization cannot be interrupted")
        os.kill(os.getpid(), signal.SIGINT)  # would raise KeyboardInterrupt if the handler were back

    def test_a_stop_that_lost_the_race_to_completion_leaves_no_stop_block(self):
        log, pgn = mv_tests.build(mv_tests.cap_run(2))
        verdict = mv.classify_run(log, pgn, expected_games=4, stop_requested=True)
        provenance = {}
        with contextlib.redirect_stdout(io.StringIO()):
            valid = sprt_linux.record_stop({"source": "stop file"}, verdict, provenance)
        self.assertFalse(valid)
        self.assertNotIn("stop", provenance)

    def test_an_interrupted_log_without_closing_statistics_is_not_a_valid_archive(self):
        verdict = mv.classify_run(TAIL_LOG, TAIL_PGN, sprt=True, stop_requested=True)
        self.assertEqual(mv.INTERRUPTED, verdict.state)
        self.assertFalse(verdict.closed)
        provenance = {}
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(sprt_linux.record_stop({"source": "stop file"}, verdict, provenance))
        self.assertFalse(provenance["stop"]["archive_valid"])

    def test_more_unfinished_games_than_can_be_in_flight_is_invalid(self):
        v = mv.classify_run(TAIL_LOG, TAIL_PGN, sprt=True, max_unterminated=len(IN_FLIGHT) - 1, stop_requested=True)
        self.assertEqual(mv.INVALID_EVIDENCE, v.state, v.describe())
        v = mv.classify_run(TAIL_LOG, TAIL_PGN, sprt=True, max_unterminated=len(IN_FLIGHT), stop_requested=True)
        self.assertEqual(mv.INTERRUPTED, v.state, v.describe())

    def test_a_run_nobody_stops_is_unchanged(self):
        ws = self.workspace()
        ws.stub_files(*fixed_tests.good_run())
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sprt_linux, "first_line_of", return_value="x"), mock.patch.dict(os.environ, ws.env), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("JAVA", None)
            os.environ.pop("JAVA_HOME", None)
            code = fixed.main(ws.fargv())
        self.assertEqual(0, code, out.getvalue())
        self.assertNotIn("stop", json.loads((ws.dir / "provenance.json").read_text()))


class StopCommand(unittest.TestCase):
    def test_the_command_writes_the_stop_file_next_to_the_log(self):
        import match_stop
        ws = fixed_tests.FixedWorkspace(self)
        self.assertEqual(0, match_stop.main([str(ws.log)]))
        self.assertTrue(Path(str(ws.log) + ".stop").is_file())


if __name__ == "__main__":
    unittest.main()
