import os
from pathlib import Path
import sys
import unittest
import xml.dom.minidom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import readme_art  # noqa: E402
except ImportError as missing:  # fontTools and uharfbuzz are pinned in ci.yml
    if os.environ.get("REQUIRE_RELEASE_CARD"):
        raise
    readme_art = None
    REASON = f"README artwork dependencies not installed: {missing}"


@unittest.skipIf(readme_art is None, "" if readme_art else REASON)
class ReadmeArtTests(unittest.TestCase):
    def test_committed_artwork_matches_its_records(self):
        for name, draw in readme_art.ART.items():
            with self.subTest(name=name):
                svg = draw()
                self.assertEqual((readme_art.OUT / name).read_text(encoding="ascii"), svg)
                self.assertTrue(svg.isascii())
                xml.dom.minidom.parseString(svg)
                for banned in ("<text", "<script", "href", "url(", "<image", "@import"):
                    self.assertNotIn(banned, svg)
                self.assertIn('<title id="t">', svg)

    def test_the_empyrean_figure_shows_the_engines_own_score(self):
        # forward_pass.ENGINE_SCORE is the int16 score the v0.9.0 jar prints for this position.
        _, active, score, _ = readme_art.fp.forward(readme_art.fp.FEN)
        self.assertEqual(score, 1232)
        self.assertEqual(len(active[0]), 21)
        self.assertIn("+12.32 pawns for white", readme_art.empyrean())

    def test_the_hero_names_no_version_or_evaluator(self):
        alt = readme_art.hero().split("</title>")[0]
        for word in ("0.9", "Classical", "NNUE", "Empyrean"):
            self.assertNotIn(word, alt)


if __name__ == "__main__":
    unittest.main()
