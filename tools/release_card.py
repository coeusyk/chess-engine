"""Draws the release card: one self-contained SVG shown at the top of a GitHub release page.

Usage: python tools/release_card.py docs/releases/v0.9.0-card.json
writes docs/releases/v0.9.0-card.svg next to the JSON.

The JSON holds only what the card shows. The release workflow also names the release from it,
"Vex vX.Y.Z <em dash> <title>", the form the releases have used since v0.7.0:
  version   "0.9.0"
  title     the release's theme, the part after "Vex vX.Y.Z" in the release name
  tagline   one sentence
  accent    two hex colours, ["#38bdf8", "#a78bfa"]
  stats     one to three {"value", "label", "basis"}; basis says where the number comes from
  footer    one short line of limits

Standard library only. No scripts, fonts or external requests in the output, so GitHub can show it as an image.
The length limits keep every text inside its box without measuring fonts.
"""
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

# Measured on the widest common sans fonts at these sizes, with three stats (the narrowest tiles).
LIMITS = {"title": 27, "tagline": 86, "value": 8, "label": 26, "basis": 36, "footer": 110}
W, H = 1280, 640
PAD = 72


def check(card):
    for key in ("version", "title", "tagline", "accent", "stats", "footer"):
        if key not in card:
            raise ValueError(f"card has no {key}")
    if not re.fullmatch(r"\d+\.\d+\.\d+", card["version"]):
        raise ValueError(f"version {card['version']!r} is not X.Y.Z")
    accent = card["accent"]
    if len(accent) != 2 or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in accent):
        raise ValueError("accent must be two #rrggbb colours")
    if not 1 <= len(card["stats"]) <= 3:
        raise ValueError("a card shows one to three stats")
    texts = [("title", card["title"]), ("tagline", card["tagline"]), ("footer", card["footer"])]
    for stat in card["stats"]:
        texts += [(key, stat[key]) for key in ("value", "label", "basis")]
    for key, text in texts:
        if not text.isascii():
            raise ValueError(f"{key} is not plain ASCII: {text!r}")
        if len(text) > LIMITS[key]:
            raise ValueError(f"{key} is longer than {LIMITS[key]} characters: {text!r}")


def board():
    """A faded 8 by 8 board in the right half, as a pattern under a mask."""
    return (
        '<pattern id="sq" width="96" height="96" patternUnits="userSpaceOnUse">'
        '<rect width="48" height="48" fill="#ffffff"/><rect x="48" y="48" width="48" height="48" fill="#ffffff"/></pattern>'
        '<linearGradient id="fade" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>'
        '<mask id="m"><rect width="1280" height="640" fill="url(#fade)"/></mask>'
    )


def render(card):
    check(card)
    a, b = card["accent"]
    e = lambda s: escape(s, {'"': "&quot;"})
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="Vex v{e(card["version"])}: {e(card["title"])}">',
        f'<title>Vex v{e(card["version"])}: {e(card["title"])}</title>',
        "<defs>",
        f'<linearGradient id="ink" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>',
        f'<radialGradient id="glow" cx="0.18" cy="0.1" r="0.9"><stop offset="0" stop-color="{a}" stop-opacity="0.22"/>'
        f'<stop offset="0.5" stop-color="{b}" stop-opacity="0.06"/><stop offset="1" stop-color="#0b0d12" stop-opacity="0"/></radialGradient>',
        board(),
        "</defs>",
        '<style>text{font-family:Inter,"Segoe UI",Helvetica,Arial,sans-serif}</style>',
        f'<rect width="{W}" height="{H}" fill="#0b0d12"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow)"/>',
        '<g transform="translate(700 -40) rotate(12 300 360)" mask="url(#m)" opacity="0.07">'
        '<rect width="768" height="768" fill="url(#sq)"/></g>',
        f'<rect x="{PAD}" y="70" width="44" height="4" rx="2" fill="url(#ink)"/>',
        f'<text x="{PAD}" y="112" fill="#9aa4b2" font-size="20" font-weight="600" letter-spacing="5">VEX CHESS ENGINE</text>',
        f'<text x="{PAD}" y="200" fill="#e6edf3" font-size="76" font-weight="800">v{e(card["version"])}</text>',
        f'<text x="{PAD}" y="282" fill="url(#ink)" font-size="64" font-weight="800">{e(card["title"])}</text>',
        f'<text x="{PAD}" y="334" fill="#c9d1d9" font-size="26">{e(card["tagline"])}</text>',
    ]
    gap = 24
    n = len(card["stats"])
    width = (W - 2 * PAD - gap * (n - 1)) / n
    for i, stat in enumerate(card["stats"]):
        x = PAD + i * (width + gap)
        out += [
            f'<rect x="{x:.0f}" y="392" width="{width:.0f}" height="150" rx="16" fill="#ffffff" fill-opacity="0.04" '
            f'stroke="#ffffff" stroke-opacity="0.10"/>',
            f'<rect x="{x:.0f}" y="392" width="6" height="150" rx="3" fill="url(#ink)"/>',
            f'<text x="{x + 30:.0f}" y="458" fill="#e6edf3" font-size="52" font-weight="800">{e(stat["value"])}</text>',
            f'<text x="{x + 30:.0f}" y="494" fill="#c9d1d9" font-size="21" font-weight="600">{e(stat["label"])}</text>',
            f'<text x="{x + 30:.0f}" y="522" fill="#7d8590" font-size="16">{e(stat["basis"])}</text>',
        ]
    out += [
        f'<text x="{PAD}" y="590" fill="#7d8590" font-size="17">{e(card["footer"])}</text>',
        "</svg>",
    ]
    return "\n".join(out) + "\n"


def main(argv):
    if len(argv) != 2:
        sys.exit("usage: python tools/release_card.py docs/releases/vX.Y.Z-card.json")
    source = Path(argv[1])
    card = json.loads(source.read_text(encoding="utf-8"))
    target = source.with_suffix(".svg")
    target.write_text(render(card), encoding="ascii", newline="\n")
    print(target)


if __name__ == "__main__":
    main(sys.argv)
