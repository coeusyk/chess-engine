"""Tests for the lightweight PGN post-processing of finished matches (Phase 23, on top of #181).

Covers the per-engine summary (names with spaces, both colours, one-sided annotations, perspective), the never-raising
`postprocess_run`, label hygiene, and the launcher seam: a post-processing failure must not change a match verdict.
Nothing here starts an engine match, Stockfish, or Cute Chess. The real-replay test needs a built engine-uci jar and skips
without one, like test_pgn_pipeline_integration.py.
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sprt_pgn_pipeline as pipe  # noqa: E402
import test_fixed_count_match as fixed_tests  # noqa: E402
from pgn_pipeline.analysis import collect_diagnostics  # noqa: E402
from pgn_pipeline.archive import ReplayedGame, ReplayedPly, _label, resolve_engine_jar  # noqa: E402
from pgn_pipeline.summary import summarize  # noqa: E402

FIXTURE = ROOT / "tools/tests/fixtures/pgn_pipeline/mixed-engine-vex-stockfish-19.pgn"
SF = "Stockfish 19 8T-256MB"  # the name the GUI entry gives, spaces included


def ply(n, mover, cp=None, *, mate=None, t=0.1, pieces=30, kind=None, depth=10):
    kind = kind or ("mate" if mate is not None else "cp" if cp is not None else "time_only")
    return ReplayedPly(ply=n, san="x", uci="a1a2", fen_before=f"8/8/8/8/8/8/8/8 {mover} - - 0 1", fen_after="8/8/8/8/8/8/8/8 w - - 0 1",
                       is_capture=False, is_check=False, piece_count=pieces, halfmove_clock=0, rep_count=1, flags=(),
                       score_kind=kind, score_val=mate if mate is not None else cp, depth=depth, time_s=t, comment_note="")


def game(white, black, result, plies, *, perspective="verified_mover_at_ply", quarantined=False, dialect="cutechess"):
    return ReplayedGame(source_relpath="g.pgn", source_sha256="0" * 64, game_index=1, white=white, black=black, result=result,
                        termination_raw="", termination_category="natural", start_fen="8/8/8/8/8/8/8/8 w - - 0 1", meta={},
                        dialect=dialect, annotation_perspective=perspective, quarantined=quarantined, quarantine_reasons=(),
                        game_fingerprint="f" * 64, duplicate_of=None, plies=tuple(plies))


def run_of(side, cps, start=21):
    """Alternating plies where `side` plays the odd ones and reports `cps`, the other side reports nothing."""
    other = "b" if side == "w" else "w"
    out = []
    for i, cp in enumerate(cps):
        out.append(ply(start + 2 * i, side, cp))
        out.append(ply(start + 2 * i + 1, other, None))
    return out


class Attribution(unittest.TestCase):
    def test_results_and_head_to_head_follow_the_names_in_the_pgn_whatever_they_are(self):
        games = [game("Vex", SF, "0-1", run_of("w", [0, 0, 0])), game(SF, "Vex", "1/2-1/2", run_of("b", [0, 0, 0]))]
        s = summarize(games)
        self.assertEqual({"Vex", SF}, set(s["engines"]))
        self.assertEqual((0, 1, 1, 0.5), tuple(s["engines"]["Vex"][k] for k in ("wins", "draws", "losses", "points")))
        self.assertEqual((1, 1, 0, 1.5), tuple(s["engines"][SF][k] for k in ("wins", "draws", "losses", "points")))
        self.assertEqual([{"a": SF, "b": "Vex", "games": 2, "unfinished": 0, "a_points": 1.5, "b_points": 0.5}], s["head_to_head"])
        self.assertEqual({"games": 1, "points": 0.0}, s["engines"]["Vex"]["as_white"])
        self.assertEqual({"games": 1, "points": 0.5}, s["engines"]["Vex"]["as_black"])

    def test_the_sprt_names_new_and_old_need_no_special_case(self):
        s = summarize([game("NEW", "OLD", "1-0", run_of("w", [0])), game("OLD", "NEW", "1-0", run_of("w", [0]))])
        self.assertEqual((1, 1), (s["engines"]["NEW"]["wins"], s["engines"]["OLD"]["wins"]))
        self.assertEqual(1.0, s["head_to_head"][0]["a_points"])

    def test_an_unfinished_game_scores_nothing_and_is_counted_as_unfinished(self):
        s = summarize([game("Vex", SF, "*", run_of("w", [0]))])
        self.assertEqual((1, 1, 0.0), (s["engines"]["Vex"]["games"], s["engines"]["Vex"]["unfinished"], s["engines"]["Vex"]["points"]))

    def test_a_diagnostic_event_names_the_engine_that_moved_and_carries_a_neutral_score_field(self):
        """The opponent leads for six moves and draws: the event belongs to it, not to Vex, whatever the legacy key is called."""
        g = game("Vex", SF, "1/2-1/2", run_of("b", [250, 260, 270, 280, 290, 300]))
        events = collect_diagnostics([g])["events"]
        self.assertTrue(events)
        for e in events:
            self.assertEqual((SF, "b"), (e["player"], e["side"]))
            self.assertEqual(e["mover_cp"], e["vex_mover_cp"])  # the legacy name stays, with the same number

    def test_quarantined_games_are_left_out_unless_asked_for(self):
        g = game("Vex", SF, "1-0", run_of("w", [0]), quarantined=True)
        self.assertEqual({}, summarize([g])["engines"])
        self.assertEqual(1, summarize([g], include_quarantined=True)["engines"]["Vex"]["games"])


class ConversionAndRecovery(unittest.TestCase):
    def test_a_sustained_lead_is_counted_by_how_it_ended(self):
        won = game("Vex", SF, "1-0", run_of("w", [250, 260, 270]))
        drawn = game("Vex", SF, "1/2-1/2", run_of("w", [250, 260, 270]))
        lost = game("Vex", SF, "0-1", run_of("w", [250, 260, 270]))
        e = summarize([won, drawn, lost])["engines"]["Vex"]
        self.assertEqual({"games": 3, "won": 1, "drawn": 1, "lost": 1}, e["advantage_conversion"])
        self.assertEqual({"middlegame": 2}, e["lead_phase_in_non_wins"])

    def test_a_lead_shorter_than_the_sustain_length_is_not_a_lead(self):
        e = summarize([game("Vex", SF, "1/2-1/2", run_of("w", [250, 260, 0, 250, 260]))])["engines"]["Vex"]
        self.assertEqual(0, e["advantage_conversion"]["games"])

    def test_a_sustained_deficit_that_ends_in_a_draw_or_win_is_a_recovery(self):
        e = summarize([game("Vex", SF, "1/2-1/2", run_of("w", [-250, -260, -270])),
                       game("Vex", SF, "1-0", run_of("w", [-250, -260, -270]))])["engines"]["Vex"]
        self.assertEqual({"games": 2, "won": 1, "drawn": 1, "lost": 0}, e["defensive_recovery"])

    def test_a_loss_the_engine_saw_coming_names_the_phase_it_started_in(self):
        e = summarize([game("Vex", SF, "0-1", run_of("w", [-250, -260, -270], start=61))])["engines"]["Vex"]
        self.assertEqual((1, 0, {"middlegame": 1}), (e["losses_scored"], e["losses_without_prior_deficit"], e["deficit_onset_phase_in_losses"]))

    def test_a_loss_with_no_prior_deficit_is_the_engine_never_seeing_it(self):
        e = summarize([game("Vex", SF, "0-1", run_of("w", [0, 10, -50]))])["engines"]["Vex"]
        self.assertEqual((1, 1), (e["losses_scored"], e["losses_without_prior_deficit"]))

    def test_mate_scores_count_as_beyond_any_threshold_with_their_own_sign(self):
        plies = [p for i in range(3) for p in (ply(21 + 2 * i, "b", mate=3 - i), ply(22 + 2 * i, "w", mate=-(3 - i)))]
        s = summarize([game("Vex", SF, "0-1", plies)])
        self.assertEqual("won", [k for k, v in s["engines"][SF]["advantage_conversion"].items() if v == 1 and k != "games"][0])
        self.assertEqual(1, s["engines"]["Vex"]["defensive_recovery"]["lost"])

    def test_own_eval_drops_are_counted_by_phase(self):
        e = summarize([game("Vex", SF, "0-1", run_of("w", [100, -100, -120]))])["engines"]["Vex"]
        self.assertEqual({"opening": 0, "middlegame": 1, "endgame": 0}, e["own_eval_drops_by_phase"])


class DeficitUnderreport(unittest.TestCase):
    """Vex shows -0.50 while the opponent's own score is +1.50: Vex reports a deficit 100 cp smaller than the opponent's score implies."""

    def pairs(self, vex_cp, opp_cp, *, vex_depth=16, opp_depth=28):
        plies = []
        for i, (v, o) in enumerate(zip(vex_cp, opp_cp)):
            plies.append(ply(21 + 2 * i, "w", v, depth=vex_depth))
            plies.append(ply(22 + 2 * i, "b", o, depth=opp_depth))
        return plies

    def test_a_smaller_reported_deficit_is_positive_and_carries_both_depths(self):
        u = summarize([game("Vex", SF, "0-1", self.pairs([-50, -80], [150, 200]))])["engines"]["Vex"]["deficit_underreport"]
        self.assertEqual((2, 1, 110, 110), (u["pairs"], u["games"], u["mean_cp"], u["median_cp"]))  # gaps 100 and 120: the median of two is their mean
        self.assertEqual((16.0, 28.0, 1.0), (u["mean_own_depth"], u["mean_opponent_depth"], u["share_at_least_100cp"]))

    def test_only_pairs_where_the_opponent_is_ahead_are_counted(self):
        u = summarize([game("Vex", SF, "1/2-1/2", self.pairs([0, 0, -50], [20, 99, 150]))])["engines"]["Vex"]["deficit_underreport"]
        self.assertEqual(1, u["pairs"])

    def test_a_mate_printed_as_a_huge_centipawn_score_is_not_a_gap(self):
        u = summarize([game("Vex", SF, "0-1", self.pairs([-50, -3000], [150, 32726]))])["engines"]["Vex"]["deficit_underreport"]
        self.assertEqual((1, 100), (u["pairs"], u["mean_cp"]))

    def test_an_engine_that_agrees_with_its_opponent_reports_no_gap(self):
        u = summarize([game("Vex", SF, "0-1", self.pairs([-150, -200], [150, 200]))])["engines"]["Vex"]["deficit_underreport"]
        self.assertEqual((0, 0.0), (u["mean_cp"], u["share_at_least_100cp"]))

    def test_the_figure_needs_verified_perspective_and_centipawn_scores(self):
        unverified = game("Vex", SF, "0-1", self.pairs([-50], [150]), perspective="ambiguous_perspective")
        self.assertIsNone(summarize([unverified])["engines"]["Vex"]["deficit_underreport"])
        mate = game("Vex", SF, "0-1", [ply(21, "w", mate=-3), ply(22, "b", mate=3)])
        self.assertIsNone(summarize([mate])["engines"]["Vex"]["deficit_underreport"])


class Annotations(unittest.TestCase):
    def test_a_side_without_scores_gets_results_and_time_but_no_eval_figures(self):
        """A manual game: only one side's moves carry a score."""
        plies = run_of("b", [300, 310, 320])
        s = summarize([game("Operator for 2300 setting", "Vex", "0-1", plies, dialect="manual_chesscom")])
        self.assertEqual(1, s["engines"]["Vex"]["advantage_conversion"]["games"])
        op = s["engines"]["Operator for 2300 setting"]
        self.assertEqual((0, 0, 1), (op["advantage_conversion"]["games"], op["defensive_recovery"]["games"], op["losses"]))
        self.assertEqual(3, op["time_per_move_s"]["moves"])

    def test_without_verified_perspective_no_eval_figure_is_produced_but_results_still_are(self):
        g = game("Vex", SF, "1-0", run_of("w", [250, 260, 270]), perspective="ambiguous_perspective")
        e = summarize([g])["engines"]["Vex"]
        self.assertEqual((1, 0), (e["wins"], e["advantage_conversion"]["games"]))

    def test_the_perspective_check_flags_white_relative_scores(self):
        mover = game("Vex", SF, "1-0", run_of("w", [400] * 3) + run_of("b", [-400] * 3, start=41))
        white_relative = game("Vex", SF, "1-0", run_of("w", [400] * 3) + run_of("b", [400] * 3, start=41))
        self.assertEqual(1.0, summarize([mover])["perspective_check"]["cutechess"]["share"])
        self.assertEqual(0.5, summarize([white_relative])["perspective_check"]["cutechess"]["share"])

    def test_draws_neither_confirm_nor_contradict_the_perspective(self):
        self.assertEqual({}, summarize([game("Vex", SF, "1/2-1/2", run_of("w", [400] * 3))])["perspective_check"])

    def test_time_per_move_is_summarised_per_engine(self):
        plies = [ply(21, "w", 0, t=0.005), ply(22, "b", 0, t=0.2), ply(23, "w", 0, t=0.1), ply(24, "b", 0, t=0.3)]
        t = summarize([game("Vex", SF, "1/2-1/2", plies)])["engines"]["Vex"]["time_per_move_s"]
        self.assertEqual((2, 0.0525, 0.1, 0.5), (t["moves"], t["mean"], t["p95"], t["share_up_to_10ms"]))


class SuspectPerspective(unittest.TestCase):
    """A White relative PGN that carries a TimeControl tag is inferred to be mover relative. The result gives it away."""

    def white_relative_games(self, n=4):
        # White wins every game and the file says +400 on every ply, the way a White relative file does. Read as mover
        # relative, Black's plies claim a lead that ended in a loss: agreement is about half.
        plies = []
        for i in range(6):
            plies += [ply(21 + 2 * i, "w", 400), ply(22 + 2 * i, "b", 400)]
        return [game("Vex", SF, "1-0", plies) for _ in range(n)]

    def test_a_source_whose_scores_do_not_follow_the_result_is_left_out_of_every_eval_figure(self):
        s = summarize(self.white_relative_games())
        self.assertEqual(["g.pgn"], list(s["perspective_suspect_sources"]))
        self.assertEqual(0.5, s["perspective_suspect_sources"]["g.pgn"]["share"])
        for name in ("Vex", SF):
            self.assertEqual(0, s["engines"][name]["advantage_conversion"]["games"])
            self.assertIsNone(s["engines"][name]["deficit_underreport"])
        self.assertEqual((4, 0), (s["engines"]["Vex"]["games"], s["engines"]["Vex"]["losses"]))  # results still count

    def test_a_mover_relative_source_is_kept_and_a_small_one_is_not_judged(self):
        good = [game("Vex", SF, "1-0", [ply(21 + 2 * i, "w", 400) for i in range(25)])]
        self.assertEqual({}, summarize(good)["perspective_suspect_sources"])
        self.assertEqual({}, summarize(self.white_relative_games(1))["perspective_suspect_sources"])  # 12 strong plies, under the 20 needed


class Labels(unittest.TestCase):
    def test_an_input_outside_the_base_never_puts_a_host_path_in_a_report(self):
        label = _label(Path("/somewhere/else/run-1/match.pgn"), Path("/base"))
        self.assertEqual("external/run-1/match.pgn", label)
        self.assertEqual("sub/match.pgn", _label(Path("/base/sub/match.pgn"), Path("/base")))

    def test_two_inputs_with_the_same_last_two_components_get_distinct_labels(self):
        from pgn_pipeline.archive import discover_pgn_files
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, tempfile.TemporaryDirectory() as base:
            files = []
            for root in (a, b):
                p = Path(root) / "run-1" / "match.pgn"
                p.parent.mkdir()
                p.write_text("x")
                files.append(p)
            labels = [rel for rel, _ in discover_pgn_files([], files, Path(base))]
        self.assertEqual(2, len(set(labels)))
        for label in labels:
            self.assertTrue(label.startswith("external/run-1/match.pgn"), label)
            self.assertNotIn(a, label)
            self.assertNotIn(b, label)


class PostprocessRun(unittest.TestCase):
    def test_a_failure_is_a_status_not_an_exception(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = pipe.postprocess_run(Path(tmp) / "missing.pgn")
            self.assertFalse(status["ok"])
            self.assertIn("FileNotFoundError", status["error"])
            written = json.loads((Path(tmp) / "missing.postprocess" / "postprocess_status.json").read_text())
            self.assertEqual((False, "missing.postprocess"), (written["ok"], written["output_dir"]))

    def test_the_cli_entry_exits_zero_even_when_the_pass_fails(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as out:
            code = pipe.main(["--post-run", str(Path(tmp) / "missing.pgn")])
        self.assertEqual(0, code)
        self.assertIn("match verdict is unaffected", out.getvalue())

    def test_a_mode_is_still_required_without_post_run(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            pipe.main([])

    def test_light_mode_runs_no_stockfish_and_extracts_no_corpus(self):
        self.assertEqual({"validate", "stats", "diagnostics"}, pipe.LIGHT_MODES)
        for corpus_mode in ("quiet-corpus", "blunder-corpus"):
            self.assertNotIn(corpus_mode, pipe.LIGHT_MODES)

    def test_light_mode_refuses_a_stockfish_instead_of_starting_it(self):
        args = pipe.build_parser().parse_args(["--mode", "light", "--pgn-file", "x.pgn", "--stockfish", "sf"])
        with mock.patch.object(pipe.ud, "UciEngine") as engine, self.assertRaises(ValueError):
            pipe.run_pipeline(args)
        engine.assert_not_called()

    def test_a_status_never_names_a_host_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text("[Event \"x\"]\n\n1. e4 *\n")
            status = pipe.postprocess_run(pgn, Path(tmp) / "no" / "such" / "engine.jar")
            written = (Path(tmp) / "m.postprocess" / "postprocess_status.json").read_text()
        self.assertFalse(status["ok"])
        for text in (status["error"], written):
            self.assertNotIn(tmp, text)
        self.assertEqual("see y.jar now", pipe.scrub_paths("see /home/someone/y.jar now"))  # the last component survives
        self.assertEqual("c.jar is gone", pipe.scrub_paths("C:\\Users\\someone\\c.jar is gone"))
        self.assertEqual("exit 1/2 of x", pipe.scrub_paths("exit 1/2 of x"))  # not a path

    def test_a_pass_that_replays_no_game_is_not_reported_as_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text("[Event \"x\"]\n\n1. e4 *\n")
            with mock.patch.object(pipe, "run_pipeline", return_value={"games_total": 0, "quarantine_count": 0}):
                status = pipe.postprocess_run(pgn)
        self.assertFalse(status["ok"])
        self.assertIn("no game", status["error"])

    def test_a_directory_that_is_not_ours_is_never_written_into(self):
        with tempfile.TemporaryDirectory() as tmp:
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text("x")
            foreign = Path(tmp) / "m.postprocess"
            foreign.mkdir()
            (foreign / "manifest.json").write_text("the match log")  # a log passed as --log-path would sit here
            status = pipe.postprocess_run(pgn)
            self.assertFalse(status["ok"])
            self.assertEqual(["manifest.json"], os.listdir(foreign))
            self.assertEqual("the match log", (foreign / "manifest.json").read_text())

    def test_an_interrupt_ends_the_pass_with_a_status_instead_of_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            pgn = Path(tmp) / "m.pgn"
            pgn.write_text("x")
            with mock.patch.object(pipe, "run_pipeline", side_effect=KeyboardInterrupt):
                status = pipe.postprocess_run(pgn)
        self.assertEqual((False, "interrupted"), (status["ok"], status["error"]))

    def test_a_replay_that_never_finishes_is_given_up_on(self):
        import subprocess
        from pgn_pipeline.archive import run_pgn_replayer
        with mock.patch("pgn_pipeline.archive.subprocess.run", side_effect=subprocess.TimeoutExpired("java", 5)):
            with self.assertRaises(RuntimeError) as caught:
                run_pgn_replayer(Path("m.pgn"), Path("x.jar"), "java", timeout=5)
        self.assertIn("did not finish", str(caught.exception))


def _jar_or_skip():
    try:
        return resolve_engine_jar(None, ROOT)
    except (FileNotFoundError, ValueError) as exc:
        if os.environ.get("REQUIRE_JAVA_INTEGRATION") == "1":
            raise AssertionError(f"REQUIRE_JAVA_INTEGRATION=1 but engine-uci JAR unavailable: {exc}") from exc
        raise unittest.SkipTest(f"engine-uci JAR not built yet ({exc})")


class RealMixedEnginePgn(unittest.TestCase):
    """The recorded Vex against Stockfish 19 games, replayed by the real PgnReplayer."""

    def test_external_screen_preserves_unscored_loss_and_black_history(self):
        from external_assessment import losses, select
        from pgn_pipeline.archive import sha256_file

        rows = losses(FIXTURE, _jar_or_skip(), sha256_file(FIXTURE), expected=2)
        self.assertEqual([r["screen"] for r in rows], ["unresolved", "unseen"])
        self.assertEqual(select(rows), [rows[1]])
        self.assertEqual((rows[1]["played"], rows[1]["ply"], len(rows[1]["moves"])), ("b7b5", 14, 13))

    def test_legal_replay_attribution_termination_and_perspective(self):
        jar = _jar_or_skip()
        with tempfile.TemporaryDirectory() as tmp:
            pgn = Path(tmp) / "match.pgn"
            shutil.copy(FIXTURE, pgn)
            status = pipe.postprocess_run(pgn, jar)
            self.assertTrue(status["ok"], status)
            out = Path(tmp) / "match.postprocess"
            manifest = json.loads((out / "manifest.json").read_text())
            self.assertEqual((2, 0), (manifest["games_total"], manifest["deduplication_summary"]["malformed_skipped_games"]))
            self.assertEqual(64, len(manifest["replay_tool"]["jar_sha256"]))
            s = json.loads((out / "engine_summary.json").read_text())
            self.assertEqual({"Vex", SF}, set(s["engines"]))
            self.assertEqual((2, 0), (s["engines"][SF]["wins"], s["engines"][SF]["losses"]))
            self.assertEqual({"natural": 2}, s["engines"]["Vex"]["losses_by_termination"])
            self.assertGreaterEqual(s["perspective_check"]["cutechess"]["share"], 0.9)
            for name in os.listdir(out):  # nothing a report says may name this host's layout
                self.assertNotIn(tmp, (out / name).read_text(encoding="utf-8"), name)


class LauncherSeam(unittest.TestCase):
    """A post-processing failure never changes a verdict (the dummy candidate jar makes the real pass fail)."""

    def run_main(self, ws):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(fixed_tests.sprt_linux, "first_line_of", return_value="x"), mock.patch.dict(os.environ, ws.env), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("JAVA", None)
            os.environ.pop("JAVA_HOME", None)
            code = fixed_tests.fixed.main(ws.fargv())
        return code, out.getvalue()

    def record(self, ws):
        return json.loads((ws.dir / "provenance.json").read_text())

    def test_a_valid_run_whose_post_processing_fails_is_still_a_valid_run(self):
        ws = fixed_tests.FixedWorkspace(self)
        ws.stub_files(*fixed_tests.good_run())
        code, out = self.run_main(ws)
        self.assertEqual(0, code)
        self.assertIn("Fixed-count run complete", out)
        self.assertIn("match verdict is unaffected", out)
        record = self.record(ws)
        self.assertEqual("COMPLETE_CAP", record["completion"]["state"])
        self.assertFalse(record["postprocess"]["ok"])
        self.assertTrue(record["postprocess"]["error"])
        self.assertTrue((ws.pgn.with_name("match.postprocess") / "postprocess_status.json").is_file())

    def test_an_incomplete_run_is_not_post_processed(self):
        ws = fixed_tests.FixedWorkspace(self)
        ws.stub_files(*fixed_tests.mv_tests.build(fixed_tests.mv_tests.cap_run(2), finished_match=False))
        code, out = self.run_main(ws)
        self.assertEqual(1, code)
        self.assertNotIn("postprocess", self.record(ws))
        self.assertNotIn("Post-processing", out)
        self.assertFalse(ws.pgn.with_name("match.postprocess").exists())

    def test_a_missing_pipeline_script_is_a_failed_status_too(self):
        record = {}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(fixed_tests.sprt_linux, "SCRIPT_DIR", Path(tmp)), \
                contextlib.redirect_stdout(io.StringIO()):
            status = fixed_tests.sprt_linux.run_postprocess(str(Path(tmp) / "m.pgn"), str(Path(tmp) / "x.jar"), record)
        self.assertFalse(status["ok"])
        self.assertIs(status, record["postprocess"])


if __name__ == "__main__":
    unittest.main()
