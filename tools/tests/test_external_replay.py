"""No engine processes. Contract tests for the frozen #414 replay."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import external_replay as replay


class Replay(unittest.TestCase):
    def setUp(self):
        self.row = replay.selection()[0]

    def test_history_and_fen_must_both_match(self):
        row = self.row
        plies = [SimpleNamespace(uci=m) for m in row["moves"]]
        plies.append(SimpleNamespace(uci=row["played"], fen_before=row["fen"]))
        game = SimpleNamespace(start_fen=row["start_fen"], plies=plies)
        self.assertEqual(replay.position(row, game), "position fen " + row["start_fen"] + " moves " + " ".join(row["moves"]))
        for field, value in [("moves", row["moves"][1:]), ("fen", row["fen"]+"0"),
                             ("start_fen", row["fen"]), ("played", "0000")]:
            with self.assertRaises(ValueError):
                replay.position(dict(row, **{field: value}), game)

    def test_exact_depth_only(self):
        line = "info depth 24 score cp 72 nodes 120 pv a2a3 a7a6"
        for suffix, best, reason in [("", None, "capped"), (" upperbound", "bestmove a2a3", "incomplete"),
                                     ("", "bestmove a2a4", "unstable")]:
            self.assertEqual(replay.finish([line.replace("72", "72"+suffix)], best, 24)["status"], reason)
        self.assertEqual(replay.finish([line], "bestmove a2a3", 25)["status"], "incomplete")
        self.assertEqual(replay.finish([line.replace("cp 72", "mate 2")], "bestmove a2a3", 24)["status"], "mate")

    def test_classification(self):
        row = self.row
        def rec(move, score):
            return dict(status="ok", move=move, score=score)
        for score, shallow, deep, expected in [
                (51, "x", "x", "below_threshold"), (101, "x", "x", "reference_unstable"),
                (50, "x", "x", "non_reproducing"), (50, row["played"], "best", "depth_sensitive"),
                (50, row["played"], row["played"], "persistent"),
                (50, row["played"], "third", "changed_inferior")]:
            values = iter([rec("best", 100), rec(row["played"], score), rec(shallow, 0), rec(deep, 0), rec("third", 30)])
            self.assertEqual(replay.assess(row, lambda *args: next(values)), expected)
        self.assertEqual(replay.assess(row, lambda *args: dict(status="mate")), "reference_mate")
        self.assertEqual(replay.assess(row, lambda *args: dict(status="capped")), "reference_capped")

    def test_deadline_limits_each_wait(self):
        with patch.object(replay.time, "monotonic", return_value=50):
            self.assertEqual(replay.remaining(65, 180), 15)
            self.assertEqual(replay.remaining(500, 60), 60)
            with self.assertRaises(TimeoutError):
                replay.remaining(50, 60)

    def test_first_position_timeout_preserves_unvisited_rows(self):
        records = []
        with patch.object(replay, "search", return_value={"status": "capped"}) as search, \
                patch.object(replay.time, "monotonic", return_value=601):
            replay.run([self.row]*30, ["fen"]*30, {"sf": ([], {}, 60)}, 0, records.append)
        self.assertEqual(search.call_count, 1)
        self.assertEqual(search.call_args.args[-1], 600)
        self.assertEqual([r["classification"] for r in records], ["reference_capped"] + ["unvisited"]*29)

    def test_second_position_does_not_restart_the_global_budget(self):
        records = []
        with patch.object(replay, "search", side_effect=[{"status": "mate"}, TimeoutError()]) as search, \
                patch.object(replay.time, "monotonic", return_value=300):
            replay.run([self.row]*3, ["fen"]*3, {"sf": ([], {}, 60)}, 0, records.append)
        self.assertEqual(search.call_args.args[-1], 7200)
        self.assertEqual([r["classification"] for r in records], ["reference_mate", "unvisited", "unvisited"])

    def test_mid_run_gate_failure_blocks_remaining_probes(self):
        records = []
        with patch.object(replay, "search", side_effect=replay.x1.GateFailure("busy")) as search:
            replay.run([self.row]*3, ["fen"]*3, {"sf": ([], {}, 60)}, replay.time.monotonic(), records.append)
        self.assertEqual(search.call_count, 1)
        self.assertEqual([r["classification"] for r in records], ["unvisited"]*3)
        self.assertEqual(records[0]["stop"], "busy")
