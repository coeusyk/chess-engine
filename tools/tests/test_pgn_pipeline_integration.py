"""Java-to-Python integration test covering real PgnReplayer JAR -> sprt_pgn_pipeline (#181)."""

import argparse
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import sprt_pgn_pipeline as pipe  # noqa: E402
from pgn_pipeline.archive import resolve_engine_jar  # noqa: E402


def _find_jar_or_skip():
    try:
        return resolve_engine_jar(None, ROOT)
    except (FileNotFoundError, ValueError) as exc:
        if os.environ.get("REQUIRE_JAVA_INTEGRATION") == "1":
            raise AssertionError(f"REQUIRE_JAVA_INTEGRATION=1 but engine-uci JAR unavailable: {exc}") from exc
        raise unittest.SkipTest(f"engine-uci JAR not built yet ({exc})")


class PgnPipelineIntegrationTest(unittest.TestCase):
    def test_real_jar_replays_manual_2500_black_and_archived_sprt_excerpt(self):
        jar = _find_jar_or_skip()
        manual_black = ROOT / "docs/engineering/investigations/2026-11-27-manual-games/games/2500_black.pgn"
        self.assertTrue(manual_black.is_file())

        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            out_dir = tmp / "out"
            args = argparse.Namespace(
                mode="all",
                pgn_dir=None,
                pgn_file=[str(manual_black)],
                base_dir=str(ROOT),
                engine_jar=str(jar),
                java=None,
                out_dir=str(out_dir),
                manifest_out=None,
                stockfish=None,
                sf_depth=16,
                sf_nodes=None,
                sf_timeout_seconds=30.0,
                sampling_mode="all-outcomes",
                conflict_policy="aggregate-mean",
                deduplicate=True,
                exclude_adjudicated=False,
                include_quarantined=False,
                skip_open_plies=20,
                min_quiet_plies=4,
                min_ply_gap=2,
                max_per_game=12,
                blunder_threshold_cp=150,
                max_abs_eval_cp=500,
                advantage_cp=200,
                moderate_advantage_cp=100,
                eval_gap_threshold_cp=200,
                dry_run=False,
            )
            summary = pipe.run_pipeline(args)
            self.assertEqual(summary["deduplication_summary"]["malformed_skipped_games"], 0)
            self.assertEqual(summary["games_total"], 1)
            diag_text = (out_dir / "pgn_diagnostics.jsonl").read_text(encoding="utf-8")
            self.assertIn("observed_mate_conversion_failure", diag_text)
            self.assertIn("observed_repetition_after_advantage", diag_text)
            self.assertTrue((out_dir / "quiet-outcomes-sprt.epd").is_file())
