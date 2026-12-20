import json
from pathlib import Path
import sys
import unittest
import xml.dom.minidom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from release_card import render  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CARD = {
    "version": "1.2.3", "title": "Short Title", "tagline": "One sentence.", "accent": ["#38bdf8", "#a78bfa"],
    "stats": [{"value": "+1", "label": "a label", "basis": "where it comes from"}], "footer": "Limits.",
}


class ReleaseCardTests(unittest.TestCase):
    def test_a_card_renders_as_plain_ascii_svg_with_its_title(self):
        svg = render(CARD)
        self.assertTrue(svg.isascii())
        xml.dom.minidom.parseString(svg)
        self.assertIn("<title>Vex v1.2.3: Short Title</title>", svg)

    def test_text_that_would_overflow_its_box_or_is_not_ascii_is_refused(self):
        for key, value in (("title", "x" * 28), ("tagline", "x" * 87), ("footer", "caf\u00e9")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                render(dict(CARD, **{key: value}))
        with self.assertRaises(ValueError):
            render(dict(CARD, stats=[CARD["stats"][0]] * 4))

    def test_every_committed_card_matches_its_json(self):
        cards = sorted((ROOT / "docs/releases").glob("v*-card.json"))
        self.assertTrue(cards)
        for source in cards:
            with self.subTest(card=source.name):
                expected = render(json.loads(source.read_text(encoding="utf-8")))
                self.assertEqual(source.with_suffix(".svg").read_text(encoding="ascii"), expected)


if __name__ == "__main__":
    unittest.main()
