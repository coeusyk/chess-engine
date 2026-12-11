"""tools/warm_tt_sequence.py against a fake UCI engine: no real search runs here."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("warm_tt_sequence", ROOT / "tools/warm_tt_sequence.py")
assert SPEC is not None and SPEC.loader is not None
wts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wts)

REPLAY = "\n".join([
    "SCHEMA\tpgn-replayer/2",
    "GAME\t0\tNEW\tOLD\t1-0\tx\tFEN0\t{}",
    "PLY\t0\t0\te4\te2e4\tA\tB\tfalse\tfalse\t32\t0\t1\t\tcp\t10\t5\t0.1\t",
    "PLY\t0\t1\te5\te7e5\tA\tB\tfalse\tfalse\t32\t0\t1\t\tcp\t10\t5\t0.1\t",
    "PLY\t0\t2\tNf3\tg1f3\tA\tB\tfalse\tfalse\t32\t1\t1\t\tcp\t10\t5\t0.1\t",
    "GAME\t1\tOLD\tNEW\t0-1\tx\tFEN1\t{}",
    "PLY\t1\t0\td4\td2d4\tA\tB\tfalse\tfalse\t32\t0\t1\t\tcp\t10\t5\t0.1\t",
    "PLY\t1\t1\td5\td7d5\tA\tB\tfalse\tfalse\t32\t0\t1\t\tcp\t10\t5\t0.1\t",
    "GAME\t2\tNEW\tOLD\t1/2-1/2\tx\tFEN2\t{}",
])

# Answers uci, isready and go; its node count encodes how many moves the position carried and whether ucinewgame came
# first, so the test sees the move history and the new-game boundary the runner sent.
FAKE = r'''
import sys
moves, fresh = 0, False
for line in sys.stdin:
    line = line.strip()
    if line == "uci":
        print("id name fake"); print("uciok")
    elif line == "isready":
        print("readyok")
    elif line == "ucinewgame":
        fresh = True
    elif line.startswith("position"):
        moves = len(line.split(" moves ")[1].split()) if " moves " in line else 0
    elif line.startswith("go depth"):
        nodes = 1000 + 10 * moves + (1 if fresh else 0)
        fresh = False
        print(f"info depth {line.split()[2]} score cp 5 nodes {nodes} pv a2a3")
        print("bestmove a2a3")
    elif line == "quit":
        break
    sys.stdout.flush()
'''


class WarmTtSequence(unittest.TestCase):
    def test_the_replay_is_cut_to_the_first_games_with_their_start_and_moves(self):
        games = wts.parse_replay(REPLAY, 2)
        self.assertEqual([{"index": 0, "start_fen": "FEN0", "moves": ["e2e4", "e7e5", "g1f3"]},
                          {"index": 1, "start_fen": "FEN1", "moves": ["d2d4", "d7d5"]}], games)
        with self.assertRaises(SystemExit):
            wts.parse_replay(REPLAY, 4)

    def test_a_forced_move_without_a_score_is_recorded_and_the_run_continues(self):
        # Like Vex's single-legal-move shortcut: at one move of history the fake prints bestmove with no info line.
        forced = FAKE.replace('    elif line.startswith("go depth"):\n',
                              '    elif line.startswith("go depth") and moves == 1:\n        print("bestmove d7d5")\n'
                              '    elif line.startswith("go depth"):\n')
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            engine = tmp / "fake_engine.py"
            engine.write_text(forced, encoding="utf-8")
            sequence = tmp / "sequence.json"
            sequence.write_text(json.dumps({"schema": wts.SCHEMA, "games": wts.parse_replay(REPLAY, 2)}), encoding="utf-8")
            out = tmp / "out.jsonl"
            wts.run(str(sequence), str(engine), 7, str(out))
            rows = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertEqual([(0, 0, 1001), (0, 2, 1020), (1, 1, 0)], [(r["game"], r["ply"], r["nodes"]) for r in rows])
            self.assertTrue(rows[2]["forced"])
            summary = wts.compare(str(out), str(out))
            self.assertEqual(([1, 1], 3, 2021), (summary["forced_moves"], summary["same_bestmove"], summary["base_nodes"]))

    def test_one_side_is_searched_per_game_alternating_between_games(self):
        self.assertEqual([0, 2, 4], wts.searched_plies(0, ["m"] * 5))
        self.assertEqual([1, 3], wts.searched_plies(1, ["m"] * 5))

    def test_run_sends_the_full_history_and_one_new_game_per_game_and_compare_pairs_the_searches(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            engine = tmp / "fake_engine.py"
            engine.write_text(FAKE, encoding="utf-8")
            sequence = tmp / "sequence.json"
            sequence.write_text(json.dumps({"schema": wts.SCHEMA, "games": wts.parse_replay(REPLAY, 2)}), encoding="utf-8")
            out = tmp / "out.jsonl"
            wts.run(str(sequence), str(engine), 7, str(out))
            rows = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertEqual([(0, 0), (0, 2), (1, 1)], [(r["game"], r["ply"]) for r in rows])
            # ply 0 of game 0 is a fresh game with no moves; ply 2 carries two moves; game 1 starts fresh with one move
            self.assertEqual([1001, 1020, 1011], [r["nodes"] for r in rows])
            self.assertEqual({7}, {r["depth"] for r in rows})
            summary = wts.compare(str(out), str(out))
            self.assertEqual({"searches": 3, "base_nodes": 3032, "candidate_nodes": 3032, "total_ratio": 1.0,
                              "median_ratio": 1.0, "searches_with_different_nodes": 0, "same_bestmove": 3,
                              "forced_moves": [0, 0]}, summary)
            other = tmp / "other.jsonl"
            changed = rows[:1] + [dict(rows[1], nodes=2040)] + rows[2:]
            other.write_text("".join(json.dumps(r) + "\n" for r in changed), encoding="utf-8")
            summary = wts.compare(str(out), str(other))
            self.assertEqual(1, summary["searches_with_different_nodes"])
            self.assertAlmostEqual((3032 + 1020) / 3032, summary["total_ratio"])


if __name__ == "__main__":
    unittest.main()
