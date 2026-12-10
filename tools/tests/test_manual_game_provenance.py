"""Build stamping of informal games (tools/stamp_manual_games.py) and its recovery by the PGN pipeline."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import stamp_manual_games as smg  # noqa: E402
from pgn_pipeline.archive import recover_engine_revisions  # noqa: E402

BUILD = {
    "build": {"commit": "8e697e2" + "0" * 33, "jar_sha256": "5919" + "0" * 60},
    "engine_options": {"EvalType": "Classical", "Threads": 8, "Hash": 256, "MoveOverhead": 30},
    "games": {"2026-12-07_vs_Kosteniuk": {"opponent": "Kosteniuk (Chess.com bot)", "provenance": "inferred",
                                          "engine_options": {"Threads": 1}}},
}

FINISHED = """[Event "?"]
[White "someone"]
[Black "Vex"]
[Result "0-1"]
[TimeControl "15/move"]

1. f3 e5 2. g4 Qh4# 0-1
"""


class Stamping(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "build.json").write_text(json.dumps(BUILD), encoding="utf-8")
        self.session = self.dir / "2026-12-07_vs_Kosteniuk"
        self.session.mkdir()

    def test_a_finished_game_gets_a_stamped_copy_and_the_original_is_unchanged(self):
        original = self.session / "black_classical.txt"
        original.write_text(FINISHED, encoding="utf-8")
        smg.main(self.dir)
        self.assertEqual(FINISHED, original.read_text(encoding="utf-8"))
        out = (self.session / "black_classical.stamped.pgn").read_text(encoding="utf-8")
        for tag in ('[VexSide "Black"]', f'[VexCommit "{BUILD["build"]["commit"]}"]', '[VexThreads "1"]',
                    '[GameKind "informal bot game, not strength evidence"]', '[Opponent "Kosteniuk (Chess.com bot)"]',
                    '[VexProvenance "inferred"]', '[TimeControl "15/move"]'):
            self.assertIn(tag, out)
        self.assertIn("2. g4 Qh4# 0-1", out)
        self.assertLess(out.index("[VexCommit"), out.index("1. f3"))

    def test_an_empty_or_unfinished_file_is_not_stamped(self):
        (self.session / "white_classical.txt").write_text("", encoding="utf-8")
        (self.session / "open.txt").write_text(FINISHED.replace('"0-1"', '"*"'), encoding="utf-8")
        smg.main(self.dir)
        self.assertEqual([], list(self.session.glob("*.stamped.pgn")))

    def test_the_opponent_defaults_to_the_folder_name(self):
        other = self.dir / "2026-12-08_vs_Nelson"
        other.mkdir()
        (other / "g.txt").write_text(FINISHED, encoding="utf-8")
        smg.main(self.dir)
        out = (other / "g.stamped.pgn").read_text(encoding="utf-8")
        self.assertIn('[Opponent "Nelson"]', out)
        self.assertIn('[VexThreads "8"]', out)  # no session override, so the build default applies

    def test_the_pipeline_recovers_the_build_from_the_session_folder(self):
        pgn = self.session / "black_classical.stamped.pgn"
        pgn.write_text(FINISHED, encoding="utf-8")
        got = recover_engine_revisions(pgn)
        self.assertEqual(("recovered", "informal", BUILD["build"]["commit"]), (got["status"], got["kind"], got["vex_commit"]))


if __name__ == "__main__":
    unittest.main()
