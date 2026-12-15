"""Endgame assessment: outcome rules, request handling and the game loop. No engine process, no network."""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import endgame_assessment as ea  # noqa: E402

# Answers of the service on 2026-12-15 for one KRK position with the clock at 0 and at 80, shortened to three moves.
KRK_CLOCK_0 = {"category": "win", "dtz": 19, "moves": [
    {"uci": "e3e4", "category": "loss", "dtz": -18}, {"uci": "e1d1", "category": "loss", "dtz": -20},
    {"uci": "e3f2", "category": "loss", "dtz": -26}]}
KRK_CLOCK_80 = {"category": "win", "dtz": 19, "moves": [
    {"uci": "e3e4", "category": "loss", "dtz": -18}, {"uci": "e1d1", "category": "blessed-loss", "dtz": -20},
    {"uci": "e3f2", "category": "blessed-loss", "dtz": -26}]}


class Outcomes(unittest.TestCase):
    def test_the_category_of_a_move_is_inverted_and_the_clock_counts(self):
        self.assertTrue(ea.first_move(KRK_CLOCK_0, "e1d1")["correct"])
        slow = ea.first_move(KRK_CLOCK_80, "e1d1")
        self.assertEqual((False, "cursed-win", 1, 3), (slow["correct"], slow["category"], slow["keeping"], slow["legal"]))
        self.assertTrue(ea.first_move(KRK_CLOCK_80, "e3e4")["correct"])

    def test_cursed_and_blessed_results_are_draws_and_uncertain_ones_are_nothing(self):
        entry = {"category": "cursed-win", "dtz": 110, "moves": [{"uci": "a1a2", "category": "draw", "dtz": 0},
                 {"uci": "a1b1", "category": "win", "dtz": 3}, {"uci": "a1b2", "category": "maybe-win", "dtz": 99}]}
        self.assertTrue(ea.first_move(entry, "a1a2")["correct"])
        self.assertFalse(ea.first_move(entry, "a1b1")["correct"])
        self.assertIsNone(ea.first_move(entry, "a1b2")["correct"])
        self.assertIsNone(ea.first_move(dict(entry, category="maybe-loss"), "a1a2")["correct"])
        for category, inverse in ea.INVERSE.items():
            self.assertEqual(category, ea.INVERSE[inverse])
            if category in ea.OUTCOME:
                self.assertEqual(-ea.OUTCOME[category], ea.OUTCOME[inverse])

    def test_bands(self):
        self.assertEqual("winning", ea.band([("cp", 300), ("mate", 9)]))
        self.assertEqual("level", ea.band([("cp", -50), ("cp", 50)]))
        self.assertIsNone(ea.band([("cp", 310), ("cp", 299)]))
        self.assertIsNone(ea.band([("cp", 0), (None, None)]))


class Summary(unittest.TestCase):
    def test_a_position_without_an_answer_stays_in_the_denominator(self):
        def record(name, goal, outcome, result, small=True):
            return {"id": name, "family": "f", "goal": goal, "tablebase_size": small, "reference": {"outcome": outcome},
                    "first_move": {"correct": outcome and True}, "game": {"result": result, "start": outcome}}
        out = ea.summarize([record("a", "win", "win", "completed win"), record("b", "win", None, "unresolved"),
                            record("c", "win", "draw", "completed draw"), record("d", "draw", None, "unresolved", small=False)])
        self.assertEqual({"positions": 2, "completed win": 1, "unresolved": 1}, out["win"])
        self.assertEqual({"positions": 1, "completed draw": 1}, out["draw"])
        self.assertEqual((["b"], ["c"], ["d"]), (out["without_verified_outcome"], out["goal_conflicts"],
                                                 [r["id"] for r in out["larger positions"]]))
        self.assertEqual({"correct": 2, "unresolved": 1}, out["first_move"])


class Requests(unittest.TestCase):
    def setUp(self):
        self.now, self.sleeps, self.asked = 0.0, [], []
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cache = Path(folder.name) / "cache.jsonl"

    def table(self, answers, **limits):
        def sleep(seconds):
            self.sleeps.append(seconds)
            self.now += seconds

        def opener(request, timeout):
            self.asked.append(request)
            answer = answers.pop(0)
            if isinstance(answer, int):
                raise urllib.error.HTTPError("url", answer, "", {}, None)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(json.dumps(answer).encode())

        limits = {"max_requests": 50, "end": 1000, **limits}
        return ea.Tablebase(self.cache, opener=opener, sleep=sleep, clock=lambda: self.now, **limits)

    def test_answers_are_cached_on_disk_by_the_full_fen_and_requests_are_a_second_apart(self):
        table = self.table([KRK_CLOCK_0, KRK_CLOCK_80])
        table.get("X 0 1")
        self.assertEqual("win", table.get("X 0 1")["category"])
        table.get("X 80 1")
        self.assertEqual(([0, 1], 2, 1), (self.sleeps, table.stats["requests"], table.stats["cache_hits"]))
        again = self.table([])
        self.assertEqual("blessed-loss", again.get("X 80 1")["moves"][1]["category"])
        self.assertEqual(0, again.stats["requests"])

    def test_a_429_waits_a_minute_and_attempts_are_bounded(self):
        table = self.table([429, OSError(), KRK_CLOCK_0])
        self.assertEqual("win", table.get("X")["category"])
        self.assertEqual([0, 60, 0, 4, 0], self.sleeps)
        self.assertEqual((3, 2, 1), tuple(table.stats[k] for k in ("requests", "failures", "rate_limited")))
        table = self.table([500, 500, 500, KRK_CLOCK_0])
        with self.assertRaises(ea.Unresolved):
            table.get("Y")
        self.assertEqual(3, table.stats["requests"])

    def test_no_retry_for_a_missing_table_and_none_past_the_budget(self):
        table = self.table([404, KRK_CLOCK_0])
        with self.assertRaises(ea.Unresolved):
            table.get("X")
        self.assertEqual(1, table.stats["requests"])
        for limits in ({"max_requests": 0}, {"end": -1}):
            with self.assertRaises(ea.Unresolved):
                self.table([KRK_CLOCK_0], **limits).get("Z")
        with self.assertRaises(ea.Unresolved):
            self.table([429, KRK_CLOCK_0], end=30).get("Z")
        self.assertLess(self.now, 30)

    def test_the_request_names_no_person_or_project(self):
        table = self.table([KRK_CLOCK_0])
        table.get("8/8 w - - 0 1")
        self.assertEqual(ea.URL + "8/8%20w%20-%20-%200%201", self.asked[0].full_url)
        self.assertEqual({"User-agent": "endgame-check/1.0"}, self.asked[0].headers)


class Scripted:
    """An engine that plays a list of moves."""

    def __init__(self, *moves):
        self.left, self.pools = list(moves), []

    def search(self, fen, moves, nodes, only=()):
        self.pools.append(list(only))
        return {"move": self.left.pop(0)}


class Table:
    """Gives every position the outcome 'hero' for White, with the legal moves in the order of python-chess."""

    def __init__(self, white, after=None):
        self.white, self.after = white, after or {}

    def get(self, fen):
        board = ea.chess.Board(fen)

        def category(b):
            c = self.after.get(b.board_fen(), self.white)
            return c if b.turn == ea.chess.WHITE else ea.INVERSE[c]
        out = {"fen": fen, "category": category(board), "dtz": 1, "moves": []}
        for m in list(board.legal_moves):
            board.push(m)
            out["moves"].append({"uci": m.uci(), "category": category(board), "dtz": 1})
            board.pop()
        return out


@unittest.skipUnless(ea.chess, "python-chess is not installed")
class Games(unittest.TestCase):
    def test_a_mate_in_a_verified_win_is_a_completed_win(self):
        game = ea.play("6k1/8/6K1/8/8/8/8/R7 w - - 0 1", Scripted("a1a8"), None, Table("win"))
        self.assertEqual(("completed win", "win", 1), (game["result"], game["start"], game["plies"]))

    def test_the_first_move_that_loses_the_outcome_ends_the_game(self):
        fen = "4k3/8/8/8/8/4K3/8/4R3 w - - 0 1"
        slip = ea.chess.Board(fen)
        slip.push_uci("e1e2")
        game = ea.play(fen, Scripted("e1e2"), None, Table("win", {slip.board_fen(): "cursed-win"}))
        self.assertEqual(("degraded", "e1e2", "win", "cursed-win"), tuple(game[k] for k in ("result", "move", "before", "after")))

    def test_real_answers_give_the_right_perspective_in_a_game(self):
        # The service on 2026-12-15 after Re1-d1 and after Ke3-e4, with Black to move and the clock at 81.
        real = {"4k3/8/8/8/8/4K3/8/4R3 w - - 80 60": KRK_CLOCK_80,
                "4k3/8/8/8/8/4K3/8/3R4 b - - 81 60": {"category": "blessed-loss", "dtz": -20, "moves": []},
                "4k3/8/8/8/4K3/8/8/4R3 b - - 81 60": {"category": "loss", "dtz": -18, "moves": [
                    {"uci": "e8d7", "category": "win", "dtz": 17}]}}
        table = type("Recorded", (), {"get": lambda self, fen: real[fen]})()
        fen = next(iter(real))
        slow = ea.play(fen, Scripted("e1d1"), None, table, cap=1)
        self.assertEqual(("degraded", "cursed-win"), (slow["result"], slow["after"]))
        self.assertEqual("preserved at the cap", ea.play(fen, Scripted("e3e4"), None, table, cap=2)["result"])

    def test_black_can_be_the_winning_side(self):
        game = ea.play("8/8/8/8/r7/6k1/8/6K1 b - - 0 1",
                       Scripted("a4a1"), None, Table("loss"))
        self.assertEqual(("completed win", "win"), (game["result"], game["start"]))

    def test_a_repetition_in_a_verified_win_is_a_lost_outcome(self):
        table = Table("win")
        fixed = {"uci": "e8e7"}, {"uci": "e7e8"}
        real = table.get

        def get(fen):  # the defender shuffles between e8 and e7
            entry = real(fen)
            if " b " in fen:
                wanted = fixed[0]["uci"] if fen.startswith("4k3") else fixed[1]["uci"]
                entry["moves"].sort(key=lambda m: m["uci"] != wanted)
            return entry
        table.get = get
        game = ea.play("4k3/8/8/8/8/K7/8/7R w - - 0 1", Scripted(*["a3a2", "a2a3"] * 4), None, table)
        self.assertEqual(("degraded", "threefold repetition"), (game["result"], game["ending"]))

    def test_the_opponent_keeps_the_draw_and_avoids_repetition(self):
        fen = "4k3/8/8/8/8/K7/8/7R b - - 0 1"  # Black is Vex here, the table calls everything but one move a draw
        losing = ea.chess.Board(fen)
        losing.push_uci("e8e7")
        losing.push_uci("h1h7")
        stockfish = Scripted("a3a2", "a2a3")
        with_slip = Table("draw", {losing.board_fen(): "loss"})
        game = ea.play(fen, Scripted("e8e7", "e7e8"), stockfish, with_slip, cap=4)
        self.assertEqual(("preserved at the cap", "draw", 4), (game["result"], game["start"], game["plies"]))
        self.assertNotIn("h1h7", stockfish.pools[0])
        self.assertIn("h1h2", stockfish.pools[0])
        self.assertNotIn("a2a3", stockfish.pools[1])  # it would repeat the start position

    def test_a_board_draw_in_a_verified_draw_is_completed(self):
        game = ea.play("8/8/8/8/8/2k5/p7/K7 b - - 0 80", Scripted("c3b3"), None, Table("draw"))
        self.assertEqual(("completed draw", "stalemate", 1), (game["result"], game["ending"], game["plies"]))
        game = ea.play("4k3/8/8/8/8/K7/8/7R w - - 99 80", Scripted("a3a2"), None, Table("draw"))
        self.assertEqual(("completed draw", "fifty-move rule"), (game["result"], game["ending"]))

    def test_failures_and_unsettled_categories_are_unresolved(self):
        class Broken:
            def get(self, fen):
                raise ea.Unresolved("tablebase request failed")
        fen = "4k3/8/8/8/8/K7/8/7R w - - 0 1"
        self.assertEqual("unresolved", ea.play(fen, Scripted(), None, Broken())["result"])
        self.assertEqual("unresolved", ea.play(fen, Scripted(), None, Table("maybe-win"))["result"])
        self.assertEqual("unresolved", ea.play(fen, Scripted("a3a9"), None, Table("win"))["result"])

    def test_a_larger_position_is_unresolved_until_the_tablebase_is_reached(self):
        fen = "8/ppp5/8/PPP5/8/8/8/k6K w - - 0 1"
        free = ea.play(fen, Scripted("h1g1", "g1h1"), Scripted("a1b1", "b1a1"), None, cap=4)
        self.assertEqual(("unresolved", None), (free["result"], free["start"]))
        reached = ea.play(fen, Scripted("b5b6", "a5b6"), Scripted("a7b6"), Table("win"), cap=3)
        self.assertEqual(("preserved at the cap", "win", 2), (reached["result"], reached["start"], reached["verified_at_ply"]))
        own = ea.play("k7/pppp4/8/8/8/8/8/K2Q3R w - - 0 1", Scripted("d1d7"), None, Table("win"), cap=1)
        self.assertEqual(("preserved at the cap", "win", 1), (own["result"], own["start"], own["verified_at_ply"]))
        shuffle = ea.play(fen, Scripted(*["h1g1", "g1h1"] * 4), Scripted(*["a1b1", "b1a1"] * 4), None)
        self.assertEqual(("unresolved", "threefold repetition"), (shuffle["result"], shuffle["ending"]))

    def test_the_position_file_is_legal_balanced_and_has_origins(self):
        rows, keys = ea.load(TOOLS / "endgame-positions.csv")
        self.assertEqual((20, 20), (len(rows), len(keys)))
        self.assertEqual(10, sum(r["goal"] == "win" for r in rows))
        with tempfile.TemporaryDirectory() as folder:
            corpus = Path(folder) / "c.epd"
            mirrored = ea.position_identity.mirror_fen4(" ".join(rows[0]["fen"].split()[:4]))
            short = rows[1]["fen"].replace("2B1KB2 w", "2B1KB w")
            self.assertNotEqual(rows[1]["fen"], short)
            corpus.write_text("# a comment of four words\n4k3/8/8/8/8/8/8/4K2R w - - c9 \"1-0\";\n" + mirrored + " c9 \"1-0\";\n"
                              + short + " c0 \"1-0\";\n", encoding="utf-8")
            self.assertEqual([[rows[0]["id"], "c.epd"], [rows[1]["id"], "c.epd"]], ea.leaks(keys, [corpus]))


if __name__ == "__main__":
    unittest.main()
