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

    def test_resume_only_untouched_suffix_after_memory_gate(self):
        rows = replay.selection()
        records = [dict(index=i, game=r["game"], opponent=r["opponent"], ply=r["ply"],
                        searches={}, classification="unvisited", stop="Insufficient host memory")
                   for i, r in enumerate(rows, 1)]
        records[0].update(classification="vex_deep_capped", searches={"vex_deep": {"status": "capped"}}, stop=None)
        self.assertEqual(replay.resume_index(rows, records), 1)
        records[1]["searches"] = {"reference": {}}
        with self.assertRaises(ValueError):
            replay.resume_index(rows, records)
        records[1]["searches"] = {}
        records[1]["stop"] = "first_position_limit"
        with self.assertRaises(ValueError):
            replay.resume_index(rows, records)

    def test_resume_keeps_original_absolute_deadline(self):
        records = []
        with patch.object(replay, "search", return_value={"status": "mate"}) as search, \
                patch.object(replay.time, "monotonic", return_value=4000):
            replay.run([self.row]*2, ["fen"]*2, {"sf": ([], {}, 60)}, 100, records.append, offset=1)
        self.assertEqual(search.call_args.args[-1], 7300)
        self.assertEqual([r["index"] for r in records], [2])

    def test_small_clock_skew_waits_and_rechecks(self):
        with patch.object(replay.time, "time", side_effect=[99.8, 100.01]), patch.object(replay.time, "sleep") as sleep:
            self.assertTrue(replay.fresh(100))
            self.assertAlmostEqual(sleep.call_args.args[0], .2)
        for now in (97, 161):
            with patch.object(replay.time, "time", return_value=now):
                self.assertFalse(replay.fresh(100))


class RecordedReplay(unittest.TestCase):
    def test_reconstruct_every_probe_and_classification_offline(self):
        import json
        import zipfile

        evidence = replay.INV / "2026-12-15-external-diagnostic-replay-data" / "records.zip"
        rows = replay.selection()
        with zipfile.ZipFile(evidence) as z:
            self.assertIsNone(z.testzip())
            self.assertFalse(any("processes.jsonl" in f for f in z.namelist()))
            prior = None
            for attempt in (2, 4, 5, 7):
                blob = z.read(f"{attempt}/replay.jsonl")
                meta, *records = map(json.loads, blob.splitlines())
                self.assertEqual(meta["selected"], replay.PIN)
                self.assertEqual(meta["verified"], 30)
                self.assertTrue(meta["preflight"]["passed"])
                self.assertEqual(len(records), 30)
                if prior:
                    import hashlib
                    self.assertEqual(meta["resumed_from"], hashlib.sha256(prior).hexdigest())
                    count = replay.resume_index(rows, previous)
                    self.assertEqual(records[:count], previous[:count])
                prior, previous = blob, records
        self.assertLess(records[-1]["elapsed_s"], 7200)
        self.assertLess(records[0]["elapsed_s"], 600)
        for i, (row, record) in enumerate(zip(rows, records), 1):
            with self.subTest(index=i):
                self.assertEqual(record["index"], i)
                for k in ("opponent", "game", "ply"):
                    self.assertEqual(record[k], row[k])
                probes = dict(record["searches"])

                def recorded(key, depth, move):
                    result = probes.pop(key)
                    self.assertEqual(result["go"], f"go depth {depth}" + (f" searchmoves {move}" if move else ""))
                    if result["status"] == "ok":
                        self.assertEqual(result["depth"], depth)
                        self.assertEqual(result["move"], result["pv"][0])
                        self.assertEqual(result["score_kind"], "cp")
                        self.assertLessEqual(result["seconds"], 180 if key.startswith("vex") else 60)
                        if move:
                            self.assertEqual(result["move"], move)
                    else:
                        self.assertEqual(result["status"], "capped")
                        self.assertNotIn("score", result)
                    return result

                self.assertEqual(replay.assess(row, recorded), record["classification"])
                self.assertFalse(probes)


class Deadline(unittest.TestCase):
    def test_setup_expiry_records_the_remaining_suffix_without_search(self):
        rows = replay.selection()
        records = []
        with patch.object(replay.time, "monotonic", return_value=7200), patch.object(replay, "search") as search:
            replay.run(rows, None, {}, 0, records.append, offset=27)
        search.assert_not_called()
        self.assertEqual([(r["index"], r["classification"]) for r in records],
                         [(28, "unvisited"), (29, "unvisited"), (30, "unvisited")])

    def test_pgn_replay_uses_only_the_remaining_second(self):
        with patch.object(replay.time, "monotonic", side_effect=[99, 100]), \
                patch.object(replay.archive, "run_pgn_replayer", side_effect=RuntimeError("timed out")) as call:
            with self.assertRaises(TimeoutError):
                replay.verify(replay.selection(), Path("unused"), "java", 100)
        self.assertEqual(call.call_args.kwargs["timeout"], 1)

    def test_handshake_timeout_at_deadline_is_a_recordable_stop(self):
        engine = replay.Engine.__new__(replay.Engine)
        engine.end = 100
        with patch.object(replay.time, "monotonic", side_effect=[99, 100]), \
                patch.object(replay.x1.Uci, "read_until", return_value=([], None)):
            with self.assertRaises(TimeoutError):
                engine.read_until(lambda line: line == "readyok", 30)
