"""Comprehensive unit tests for cross-platform PGN post-processing pipeline (#181)."""

import argparse
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import sprt_pgn_pipeline as pipe  # noqa: E402
from pgn_pipeline.extraction import ReferenceEvalCache  # noqa: E402

STARTPOS = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
FEN4_POS1 = "4k3/8/8/8/8/8/4P3/4K3 w - -"
FEN6_POS1 = f"{FEN4_POS1} 0 1"
FEN6_POS2 = "4k3/8/8/8/4P3/8/8/4K3 b - - 0 1"
FEN4_POS2 = "4k3/8/8/8/4P3/8/8/4K3 b - -"
FEN6_BEFORE_BLUNDER = "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2"
FEN6_AFTER_BLUNDER = "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"

STUB_SF = """import sys
pos = ""
for line in sys.stdin:
    line = line.strip()
    if line == "uci":
        print("id name StubSF-18\\nuciok", flush=True)
    elif line == "isready":
        print("readyok", flush=True)
    elif line.startswith("position "):
        pos = line
    elif line.startswith("go "):
        if "moves " in pos and "g1f3" in pos:
            print("info depth 16 score cp 0 nodes 200 pv e4e5\\nbestmove e4e5", flush=True)
        elif "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b" in pos:
            print("info depth 16 score cp 20 nodes 200 pv b8c6\\nbestmove b8c6", flush=True)
        elif "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w" in pos:
            print("info depth 16 score cp 220 nodes 200 pv f3e5\\nbestmove f3e5", flush=True)
        elif "4k3/8/8/8/4P3/8/8/4K3 b" in pos:
            print("info depth 16 score cp -110 nodes 150 pv e8d7\\nbestmove e8d7", flush=True)
        else:
            print("info depth 16 score cp 45 nodes 150 pv e2e4\\nbestmove e2e4", flush=True)
    elif line == "quit":
        break
"""


def _ply_line(
    gidx: int,
    ply: int,
    san: str,
    uci: str,
    fen_b: str,
    fen_a: str,
    *,
    cap: bool = False,
    chk: bool = False,
    pieces: int = 16,
    halfmove: int = 1,
    rep: int = 1,
    flags: str = "",
    sk: str = "cp",
    sv: str = "20",
    depth: str = "16",
    time_s: str = "0.20",
    note: str = "",
) -> str:
    return "\t".join([
        "PLY", str(gidx), str(ply), san, uci, fen_b, fen_a,
        str(cap).lower(), str(chk).lower(), str(pieces), str(halfmove), str(rep),
        flags, sk, sv, depth, time_s, note,
    ])


def _make_args(tmp: Path, **overrides) -> argparse.Namespace:
    defaults = {
        "mode": "all",
        "pgn_dir": None,
        "pgn_file": [str(p) for p in overrides.pop("pgn_files")],
        "base_dir": str(tmp),
        "engine_jar": None,
        "java": None,
        "out_dir": str(tmp / "out"),
        "manifest_out": None,
        "stockfish": None,
        "sf_depth": 16,
        "sf_nodes": None,
        "sf_timeout_seconds": 10.0,
        "sampling_mode": "all-outcomes",
        "conflict_policy": "aggregate-mean",
        "deduplicate": True,
        "exclude_adjudicated": False,
        "include_quarantined": False,
        "skip_open_plies": 20,
        "min_quiet_plies": 2,
        "min_ply_gap": 1,
        "max_per_game": 20,
        "blunder_threshold_cp": 150,
        "max_abs_eval_cp": 500,
        "advantage_cp": 200,
        "moderate_advantage_cp": 100,
        "eval_gap_threshold_cp": 200,
        "dry_run": False,
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


class ReferenceEvalCacheTest(unittest.TestCase):
    def test_rejects_fen4_and_separates_history_engine_options_and_budget(self):
        c1 = ReferenceEvalCache("shaA", "SF18", (("Threads", "1"),), "go depth 16")
        with self.assertRaises(ValueError):
            c1.get_or_eval(history_mode="fen4", fen_or_start=FEN4_POS1, eval_fn=lambda: {"white_cp": 0})
        with self.assertRaises(ValueError):
            c1.get_or_eval(history_mode="fen6", fen_or_start=FEN6_POS1, moves_uci=("e2e4",), eval_fn=lambda: {"white_cp": 0})

        calls = []
        v1 = c1.get_or_eval(history_mode="fen6", fen_or_start=FEN6_POS1, eval_fn=lambda: calls.append(1) or {"white_cp": 40})
        v2 = c1.get_or_eval(history_mode="fen6", fen_or_start=FEN6_POS1, eval_fn=lambda: calls.append(2) or {"white_cp": 99})
        v3 = c1.get_or_eval(
            history_mode="full_history", fen_or_start=STARTPOS, moves_uci=("e2e4", "e7e5"),
            eval_fn=lambda: calls.append(3) or {"white_cp": 0},
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(v1["white_cp"], 40)
        self.assertEqual(v2["white_cp"], 40)
        self.assertEqual(v3["white_cp"], 0)
        self.assertEqual(c1.hits, 1)
        self.assertEqual(c1.misses, 2)


class SprtPgnPipelineTest(unittest.TestCase):
    def test_amendments_end_to_end_with_mocked_replay_and_stub_stockfish(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            # 1. Valid SPRT pair (natural game 1-0, adjudicated 0-1 conflicting same fen4, time forfeit excluded)
            sprt_pgn = tmp / "sprt_valid.pgn"
            sprt_log = tmp / "sprt_valid.log"
            sprt_pgn.write_text(
                f'[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1-0"]\n[FEN "{STARTPOS}"]\n[Termination "normal"]\n[TimeControl "5+0.05"]\n\n1. e4 1-0\n\n'
                f'[Event "?"]\n[White "OLD"]\n[Black "NEW"]\n[Result "1-0"]\n[FEN "{STARTPOS}"]\n[Termination "adjudication"]\n[TimeControl "5+0.05"]\n\n1. d4 1-0\n\n'
                f'[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "0-1"]\n[FEN "{STARTPOS}"]\n[Termination "time forfeit"]\n[TimeControl "5+0.05"]\n\n1. c4 0-1\n',
                encoding="utf-8",
            )
            sprt_log.write_text(
                "Started game 1 of 30000 (NEW vs OLD)\n"
                "Finished game 1 (NEW vs OLD): 1-0 {White mates}\n"
                "Finished game 2 (OLD vs NEW): 1-0 {White wins by adjudication}\n"
                "SPRT: llr 2.95 (100.2%), lbound -2.94, ubound 2.94 - H1 was accepted\n"
                "Score of NEW vs OLD: 1 - 1 - 0  [0.500] 2\n"
                "Finished match\n",
                encoding="utf-8",
            )
            # Note: sprt_valid.log has 2 games while sprt_valid.pgn has 3 -> match_validation marks INVALID_EVIDENCE -> quarantined!
            # Create a matching valid pair for corpus inclusion AND keep broken.pgn as quarantined!
            broken_pgn = sprt_pgn
            broken_log = sprt_log

            good_pgn = tmp / "sprt_good.pgn"
            good_log = tmp / "sprt_good.log"
            good_pgn.write_text(
                f'[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1-0"]\n[FEN "{STARTPOS}"]\n[Termination "normal"]\n[TimeControl "5+0.05"]\n\n1. e4 1-0\n\n'
                f'[Event "?"]\n[White "OLD"]\n[Black "NEW"]\n[Result "0-1"]\n[FEN "{STARTPOS}"]\n[Termination "adjudication"]\n[TimeControl "5+0.05"]\n\n1. d4 0-1\n\n'
                f'[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "0-1"]\n[FEN "{FEN6_POS1}"]\n[Termination "time forfeit"]\n[TimeControl "5+0.05"]\n\n1. e3 0-1\n\n'
                f'[Event "?"]\n[White "OLD"]\n[Black "NEW"]\n[Result "1-0"]\n[FEN "{FEN6_POS1}"]\n[Termination "normal"]\n[TimeControl "5+0.05"]\n\n1. e4 1-0\n',
                encoding="utf-8",
            )
            good_log.write_text(
                "Started game 1 of 30000 (NEW vs OLD)\n"
                "Finished game 1 (NEW vs OLD): 1-0 {White mates}\n"
                "Finished game 2 (OLD vs NEW): 0-1 {Black wins by adjudication}\n"
                "Finished game 3 (NEW vs OLD): 0-1 {White loses on time}\n"
                "Finished game 4 (OLD vs NEW): 1-0 {White mates}\n"
                "SPRT: llr 2.95 (100.2%), lbound -2.94, ubound 2.94 - H1 was accepted\n"
                "Score of NEW vs OLD: 2 - 2 - 0  [0.500] 4\n"
                "Finished match\n",
                encoding="utf-8",
            )

            manual_pgn = tmp / "manual_2500.pgn"
            manual_pgn.write_text("[Event \"?\"]\n[White \"Operator\"]\n[Black \"Vex\"]\n[Result \"1/2-1/2\"]\n", encoding="utf-8")

            unknown_pgn = tmp / "unknown_dialect.pgn"
            unknown_pgn.write_text("[Event \"?\"]\n[White \"A\"]\n[Black \"B\"]\n[Result \"1/2-1/2\"]\n", encoding="utf-8")

            dup_manual_pgn = tmp / "manual_2500_copy.pgn"
            dup_manual_pgn.write_bytes(manual_pgn.read_bytes())

            stub = tmp / "stub_sf.py"
            stub.write_text(STUB_SF, encoding="utf-8")

            tsv_map = {
                good_pgn.resolve(): (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tNEW\tOLD\t1-0\tnormal\t{STARTPOS}\t{{"TimeControl":"5+0.05","Opening":"King Pawn"}}',
                        _ply_line(1, 20, "a3", "a2a3", FEN6_BEFORE_BLUNDER, FEN6_BEFORE_BLUNDER, pieces=12),
                        _ply_line(1, 21, "e4", "e2e4", FEN6_BEFORE_BLUNDER, FEN6_POS2, pieces=12),
                        # Within-game duplicate of FEN6_POS2 at ply 22 should collapse:
                        _ply_line(1, 22, "Ke2", "e1e2", FEN6_AFTER_BLUNDER, FEN6_POS2, pieces=12),
                        f'GAME\t2\tOLD\tNEW\t0-1\tadjudication\t{STARTPOS}\t{{"TimeControl":"5+0.05","Opening":"Queen Pawn"}}',
                        _ply_line(2, 20, "a3", "a2a3", FEN6_BEFORE_BLUNDER, FEN6_BEFORE_BLUNDER, pieces=12),
                        # Same fen4 FEN4_POS2 in game 2 gives conflicting 0-1 vs game 1's 1-0!
                        _ply_line(2, 21, "d4", "d2d4", FEN6_BEFORE_BLUNDER, FEN6_POS2, pieces=12),
                        f'GAME\t3\tNEW\tOLD\t0-1\ttime forfeit\t{FEN6_POS1}\t{{"TimeControl":"5+0.05"}}',
                        _ply_line(3, 20, "a3", "a2a3", FEN6_BEFORE_BLUNDER, FEN6_BEFORE_BLUNDER, pieces=12),
                        _ply_line(3, 21, "e3", "e2e3", FEN6_BEFORE_BLUNDER, FEN6_POS1, pieces=12),
                        f'GAME\t4\tOLD\tNEW\t1-0\tnormal\t{FEN6_POS1}\t{{"TimeControl":"5+0.05"}}',
                        _ply_line(4, 20, "a3", "a2a3", FEN6_BEFORE_BLUNDER, FEN6_BEFORE_BLUNDER, pieces=12),
                        _ply_line(4, 21, "e4", "e2e4", FEN6_BEFORE_BLUNDER, FEN6_BEFORE_BLUNDER, pieces=12),
                    ]) + "\n",
                    "",
                ),
                broken_pgn.resolve(): (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tNEW\tOLD\t1-0\tnormal\t{STARTPOS}\t{{"TimeControl":"5+0.05"}}',
                        _ply_line(1, 21, "e4", "e2e4", FEN6_POS1, FEN6_POS2, pieces=12),
                    ]) + "\n",
                    "SKIP\t2\tIllegalStateException: unrecognised SAN 'BAD'\n",
                ),
                manual_pgn.resolve(): (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tOperator\tVex\t1/2-1/2\t\t{STARTPOS}\t{{"BlackTimeControl":"15/move","ECO":"B00"}}',
                        _ply_line(1, 21, "Kg3", "h3g3", FEN6_POS1, FEN6_POS2, sk="time_only", sv="", depth="", time_s="4.2"),
                        _ply_line(1, 22, "Kf6", "g7f6", FEN6_BEFORE_BLUNDER, FEN6_AFTER_BLUNDER, sk="mate", sv="+8", depth="14", time_s="0.001"),
                        _ply_line(1, 23, "Kh2", "g3h2", FEN6_BEFORE_BLUNDER, FEN6_AFTER_BLUNDER, rep=3, flags="threefold,rep_draw", sk="time_only", sv="", depth="", time_s="5.8", note="Draw by 3-fold repetition"),
                    ]) + "\n",
                    "",
                ),
                unknown_pgn.resolve(): (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tA\tB\t1/2-1/2\t\t{STARTPOS}\t{{}}',
                        # Fast move alone + ambiguous perspective score should NOT produce defects or ambiguous eval events
                        _ply_line(1, 22, "Nf3", "g1f3", FEN6_BEFORE_BLUNDER, FEN6_AFTER_BLUNDER, sk="cp", sv="450", depth="12", time_s="0.005"),
                    ]) + "\n",
                    "",
                ),
            }

            def fake_replay(pgn_path: Path):
                return tsv_map[pgn_path.resolve()]

            # Dry-run writes zero files
            dry_args = _make_args(tmp, pgn_files=[good_pgn, broken_pgn, manual_pgn, dup_manual_pgn, unknown_pgn],
                                  stockfish=str(stub), dry_run=True)
            dry_summary = pipe.run_pipeline(dry_args, replay_fn=fake_replay)
            self.assertFalse((tmp / "out").exists())
            self.assertEqual(dry_summary["deduplication_summary"]["duplicate_files"], 1)

            # Real run + second run determinism check
            out1 = tmp / "out1"
            out2 = tmp / "out2"
            s1 = pipe.run_pipeline(_make_args(tmp, out_dir=str(out1), pgn_files=[good_pgn, broken_pgn, manual_pgn, dup_manual_pgn, unknown_pgn], stockfish=str(stub)), replay_fn=fake_replay)
            s2 = pipe.run_pipeline(_make_args(tmp, out_dir=str(out2), pgn_files=[good_pgn, broken_pgn, manual_pgn, dup_manual_pgn, unknown_pgn], stockfish=str(stub)), replay_fn=fake_replay)
            self.assertEqual(s1["output_hashes"], s2["output_hashes"])

            # Verify quarantine captured both invalid SPRT and malformed SKIP
            qrep = json.loads((out1 / "quarantine_report.json").read_text(encoding="utf-8"))
            self.assertEqual(len(qrep), 2)

            # Conflicting outcomes on FEN4_POS2 (1-0 in good game 1, 0-1 in good game 2 -> mean 0.500000!)
            # Time forfeit game 3 excluded, quarantined broken_pgn excluded.
            epd = (out1 / "quiet-outcomes-sprt.epd").read_text(encoding="utf-8").splitlines()
            self.assertIn(f"{FEN4_POS2} [0.500000]", epd)
            self.assertNotIn(f"{FEN4_POS1}", "\n".join(epd))  # game 3 was time_forfeit -> excluded!

            # Outcome distributions preserved conflicting counts
            dists = [json.loads(line) for line in (out1 / "outcome_distributions.jsonl").read_text(encoding="utf-8").splitlines()]
            pos2_dist = [d for d in dists if d["fen4"] == FEN4_POS2][0]
            self.assertEqual((pos2_dist["wins"], pos2_dist["draws"], pos2_dist["losses"]), (1, 0, 1))

            # Stockfish CSV carries White-relative cp (+110 because black STM eval was -110!) and empirical game mean
            csv_lines = (out1 / "quiet-sf-sprt.csv").read_text(encoding="utf-8").splitlines()
            self.assertEqual(csv_lines[0], "fen,sf_cp,game_result")
            self.assertIn(f'"{FEN4_POS2}",110,0.500000', csv_lines)

            # Reference cache hits > 0 and never used fen4
            self.assertGreater(s1["reference_cache"]["hits"], 0)

            # Diagnostics: manual_pgn triggered mate conversion + repetition_after_advantage; unknown_pgn skipped score diagnostics
            diags = [json.loads(line) for line in (out1 / "pgn_diagnostics.jsonl").read_text(encoding="utf-8").splitlines()]
            dtypes = {d["diagnostic_type"] for d in diags}
            self.assertIn("observed_mate_conversion_failure", dtypes)
            self.assertIn("observed_repetition_after_advantage", dtypes)
            self.assertTrue(all(d["classification_tier"].startswith("observed_") for d in diags))
            self.assertFalse(any(d["source_file"] == "unknown_dialect.pgn" for d in diags))
            self.assertEqual(s1["diagnostics"]["timing_telemetry"]["ambiguous_perspective_games"], 1)
            self.assertGreaterEqual(s1["diagnostics"]["timing_telemetry"]["sub10ms_plies_total"], 2)

            # Pre-blunder carries full move history and observed_poor_move tier (black lost +20 -> -220 = -240 swing)
            blunders = [json.loads(line) for line in (out1 / "pre_blunders.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertTrue(any(b["classification_tier"] == "observed_poor_move" and isinstance(b["moves_uci_before"], list) for b in blunders))

            # Draw-only mode filters to draw games cleanly
            out_draw = tmp / "out_draw"
            sd = pipe.run_pipeline(
                _make_args(tmp, mode="quiet-corpus", out_dir=str(out_draw), pgn_files=[good_pgn, manual_pgn], sampling_mode="draw-only"),
                replay_fn=fake_replay,
            )
            self.assertEqual(sd["quiet_corpus"]["sampling_mode"], "draw-only")
            self.assertEqual(sd["quiet_corpus"]["selection_bias_metrics"]["raw_observation_outcomes"]["1-0"], 0)
            self.assertIn("aggregation_weighting_semantics", sd["quiet_corpus"])

    def test_preserves_independent_identical_games_and_recovers_manifest_revisions(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            run_a = tmp / "run_a"
            run_b = tmp / "run_b"
            run_a.mkdir()
            run_b.mkdir()
            pgn_a = run_a / "match.pgn"
            pgn_b = run_b / "match.pgn"
            pgn_a.write_text(f'[Event "?"]\n[Date "2026.10.01"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1-0"]\n\n1. e4 1-0\n', encoding="utf-8")
            pgn_b.write_text(f'[Event "?"]\n[Date "2026.10.02"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1-0"]\n\n1. e4 1-0\n', encoding="utf-8")
            (run_a / "identity.json").write_text(
                json.dumps({"Config": {"CandidateCommit": "candAAA", "ControlCommit": "ctrlAAA"}, "Sources": []}),
                encoding="utf-8",
            )
            (run_b / "05-environment.json").write_text(
                json.dumps({"candidate_actual_commit": "candBBB", "baseline_actual_commit": "ctrlBBB"}),
                encoding="utf-8",
            )

            def identical_moves_replay(pgn_path: Path):
                return (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tNEW\tOLD\t1-0\tnormal\t{STARTPOS}\t{{"TimeControl":"5+0.05","Round":"1"}}',
                        _ply_line(1, 20, "a3", "a2a3", FEN6_BEFORE_BLUNDER, FEN6_BEFORE_BLUNDER, pieces=12, sv="110"),
                        _ply_line(1, 21, "e4", "e2e4", FEN6_BEFORE_BLUNDER, FEN6_POS2, pieces=12, sv="107"),
                    ]) + "\n",
                    "",
                )

            out = tmp / "out_indep"
            summary = pipe.run_pipeline(
                _make_args(tmp, mode="all", out_dir=str(out), pgn_files=[pgn_a, pgn_b], conflict_policy="keep-per-game"),
                replay_fn=identical_moves_replay,
            )
            self.assertEqual(summary["games_total"], 2)
            self.assertEqual(summary["deduplication_summary"]["independent_identical_move_games"], 1)
            self.assertEqual(summary["deduplication_summary"]["duplicate_games"], 0)
            revs = {r["relpath"]: r["engine_revisions"] for r in summary["inputs"]}
            self.assertEqual(revs["run_a/match.pgn"]["candidate_commit"], "candAAA")
            self.assertEqual(revs["run_b/match.pgn"]["candidate_commit"], "candBBB")
            # keep-per-game emits 2 rows for the 2 independent games!
            epd = (out / "quiet-outcomes-sprt.epd").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(epd), 2)

            # Verify configurable advantage_cp=200 (substantial) vs moderate_advantage_cp=100 (moderate)
            loss_pgn = tmp / "moderate_loss.pgn"
            loss_pgn.write_text('[Event "?"]\n[White "Vex"]\n[Black "Bot"]\n[Result "0-1"]\n\n1. e4 0-1\n', encoding="utf-8")
            def loss_replay(_path: Path):
                return (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tVex\tBot\t0-1\tnormal\t{STARTPOS}\t{{"WhiteTimeControl":"15/move"}}',
                        _ply_line(1, 21, "Rc2", "c1c2", FEN6_AFTER_BLUNDER, FEN6_POS2, sv="107"),
                        _ply_line(1, 23, "Kh2", "g1h2", FEN6_AFTER_BLUNDER, FEN6_POS2, sv="240"),
                    ]) + "\n",
                    "",
                )
            out_sev = tmp / "out_sev"
            pipe.run_pipeline(_make_args(tmp, mode="diagnostics", out_dir=str(out_sev), pgn_files=[loss_pgn]), replay_fn=loss_replay)
            sev_rows = [json.loads(line) for line in (out_sev / "pgn_diagnostics.jsonl").read_text(encoding="utf-8").splitlines()]
            severities = [r["severity"] for r in sev_rows if r["diagnostic_type"] == "observed_eval_outcome_divergence"]
            self.assertEqual(severities, ["moderate", "substantial"])

    def test_quarantined_games_excluded_from_stats_and_diagnostics_unless_included(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            q_pgn = tmp / "q.pgn"
            q_pgn.write_text('[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1/2-1/2"]\n\n1. e4 1/2-1/2\n', encoding="utf-8")
            (tmp / "q.log").write_text("Finished game 1 (NEW vs OLD): 1/2-1/2 {White disconnects}\nFinished match\n", encoding="utf-8")

            def q_replay(_path: Path):
                return (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tNEW\tOLD\t1/2-1/2\t\t{STARTPOS}\t{{"TimeControl":"5+0.05","Opening":"Sicilian"}}',
                        _ply_line(1, 21, "Rc2", "c1c2", FEN6_POS1, FEN6_POS2, sk="mate", sv="+5"),
                        _ply_line(1, 23, "Kh2", "g1h2", FEN6_AFTER_BLUNDER, FEN6_POS2, sk="cp", sv="10"),
                    ]) + "\n",
                    "",
                )

            out_default = tmp / "out_default"
            s_def = pipe.run_pipeline(_make_args(tmp, mode="all", out_dir=str(out_default), pgn_files=[q_pgn]), replay_fn=q_replay)
            self.assertEqual(s_def["quarantine_count"], 1)
            self.assertEqual(s_def["games_total"], 0)
            self.assertEqual(s_def["coverage"]["distinct_openings"], 0)
            self.assertEqual(s_def["diagnostics"]["total_events"], 0)
            self.assertEqual((out_default / "pre_blunders.jsonl").read_text(encoding="utf-8"), "")

            out_inc = tmp / "out_inc"
            s_inc = pipe.run_pipeline(
                _make_args(tmp, mode="all", out_dir=str(out_inc), pgn_files=[q_pgn], include_quarantined=True),
                replay_fn=q_replay,
            )
            self.assertEqual(s_inc["games_total"], 1)
            self.assertEqual(s_inc["coverage"]["distinct_openings"], 1)
            self.assertGreater(s_inc["diagnostics"]["total_events"], 0)

    def test_respawns_stockfish_after_engine_timeout(self):
        with tempfile.TemporaryDirectory() as tmp_str:
            tmp = Path(tmp_str)
            pgn = tmp / "t.pgn"
            pgn.write_text('[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1-0"]\n\n1. e4 1-0\n', encoding="utf-8")

            from unittest.mock import Mock, patch

            first = Mock(engine_binary_sha256="stub", uci_id_name="TimeoutStub")
            first.evaluate.side_effect = pipe.ud.EngineTimeoutError("timed out")
            replacement = Mock(engine_binary_sha256="stub", uci_id_name="TimeoutStub")

            def t_replay(_path: Path):
                return (
                    "\n".join([
                        "SCHEMA\tpgn-replayer/2",
                        f'GAME\t1\tNEW\tOLD\t1-0\tnormal\t{STARTPOS}\t{{"TimeControl":"5+0.05"}}',
                        _ply_line(1, 21, "e4", "e2e4", FEN6_BEFORE_BLUNDER, FEN6_POS1, pieces=12),
                        _ply_line(1, 22, "Ke2", "e1e2", FEN6_AFTER_BLUNDER, FEN6_POS2, pieces=12),
                    ]) + "\n",
                    "",
                )

            out_dir = tmp / "out"
            replacement.evaluate.side_effect = lambda fen, config: Mock(
                eval_mate=None, eval_cp=-110 if fen == FEN6_POS2 else 110,
            )
            args = _make_args(
                tmp, mode="quiet-corpus", out_dir=str(out_dir), pgn_files=[pgn],
                stockfish="stub", min_quiet_plies=1,
            )
            with patch.object(pipe.ud, "UciEngine", side_effect=[first, replacement]) as engine:
                pipe.run_pipeline(args, replay_fn=t_replay)
            self.assertEqual(engine.call_count, 2)
            first.evaluate.assert_called_once()
            self.assertEqual(first.evaluate.call_args.args[0], FEN6_POS1)
            first.close.assert_called_once()
            replacement.start.assert_called_once()
            csv_text = (out_dir / "quiet-sf-sprt.csv").read_text(encoding="utf-8")
            self.assertIn(f'"{FEN4_POS2}",110,1.000000', csv_text)

            replacement.engine_binary_sha256 = "changed"
            with patch.object(pipe.ud, "UciEngine", side_effect=[first, replacement]):
                with self.assertRaisesRegex(RuntimeError, "Stockfish identity changed"):
                    pipe.run_pipeline(args, replay_fn=t_replay)
