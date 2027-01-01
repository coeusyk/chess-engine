import copy
import json
import math
import os
from pathlib import Path
import sys
import unittest
import xml.dom.minidom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import release_card  # noqa: E402
except ImportError as missing:  # fontTools and uharfbuzz are pinned in ci.yml
    if os.environ.get("REQUIRE_RELEASE_CARD"):
        raise
    release_card = None
    REASON = f"release card dependencies not installed: {missing}"

ROOT = Path(__file__).resolve().parents[2]
CARD = json.loads((ROOT / "docs/releases/v0.9.0-card.json").read_text(encoding="utf-8"))


@unittest.skipIf(release_card is None, "" if release_card else REASON)
class ReleaseCardTests(unittest.TestCase):
    def test_every_committed_card_matches_its_json(self):
        cards = sorted((ROOT / "docs/releases").glob("v*-card.json"))
        self.assertTrue(cards)
        for source in cards:
            with self.subTest(card=source.name):
                expected = release_card.render(json.loads(source.read_text(encoding="utf-8")))
                self.assertEqual(source.with_suffix(".svg").read_text(encoding="ascii"), expected)

    def test_a_card_is_self_contained_ascii_svg_carrying_its_alt_text(self):
        svg = release_card.render(CARD)
        self.assertTrue(svg.isascii())
        xml.dom.minidom.parseString(svg)
        for banned in ("<text", "<script", "href", "url(", "<image", "@import"):
            self.assertNotIn(banned, svg)
        self.assertIn('<title id="t">Vex v0.9.0 release card. Empyrean I,', svg)

    def test_text_that_does_not_fit_or_is_not_ascii_is_refused(self):
        changes = (
            ("statement", ["Vex's first independently trained neural evaluator, now shipped.", "x"]),
            ("headline", "Empyrean I and a much longer headline"),
            ("limits", ["caf\u00e9"]),
            ("limits", ["a", "b", "c"]),
        )
        for key, value in changes:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                release_card.render(dict(CARD, **{key: value}))
        long_evidence = copy.deepcopy(CARD)
        long_evidence["result"]["evidence"] += ", paired openings, adjudication off, one thread"
        with self.assertRaises(ValueError):
            release_card.render(long_evidence)

    def test_an_accent_without_enough_contrast_on_the_page_is_refused(self):
        with self.assertRaises(ValueError):
            release_card.render(dict(CARD, accent="#8fa3e8"))

    def test_weights_artwork_refuses_a_network_that_is_not_the_named_one(self):
        art = dict(CARD["artwork"], sha256="0" * 64)
        with self.assertRaises(ValueError):
            release_card.render(dict(CARD, artwork=art))

    def test_every_weight_tile_on_the_card_comes_from_the_selection_rule(self):
        # The documented rule (DESIGN.md): the six most structured neurons per plane, near-duplicates
        # skipped. Each tile drawn on the card must be one of those candidates for its plane.
        art = CARD["artwork"]
        net = release_card.read_network(ROOT / art["network"], art["sha256"])
        tiles = [tuple(tile) for row in art["rows"] for tile in row["tiles"]]
        for plane in sorted({p for p, _ in tiles}):
            chosen = release_card.candidates(net, plane)
            for p, neuron in tiles:
                if p == plane:
                    with self.subTest(plane=plane, neuron=neuron):
                        self.assertIn(neuron, chosen)

    def test_the_pairs_on_a_card_give_its_result(self):
        card = json.loads((ROOT / "docs/releases/v0.10.0-card.json").read_text(encoding="utf-8"))
        counts = card["artwork"]["counts"]
        score = sum(n * points for n, points in zip(counts, (2, 1.5, 1, 0.5, 0))) / (2 * sum(counts))
        self.assertEqual(card["result"]["value"], f"{400 * math.log10(score / (1 - score)):+.1f}")
        for wrong in ([1000], [1, 2, 3, 4, 5]):
            with self.subTest(counts=wrong), self.assertRaises(ValueError):
                release_card.render(dict(card, artwork=dict(card["artwork"], counts=wrong)))


if __name__ == "__main__":
    unittest.main()
