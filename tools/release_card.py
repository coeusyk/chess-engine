"""Renders a Vex release card: a 1280x640 SVG shown at the top of a GitHub release page.

    python tools/release_card.py docs/releases/v0.9.0-card.json      writes docs/releases/v0.9.0-card.svg
    python tools/release_card.py --candidates <network.nnue>          prints the selection rule's candidates

The card follows the release design system in DESIGN.md: masthead, headline, statement, one lead
result with its basis, quiet limits, and one release-specific artwork. The JSON holds the content;
everything else is fixed here. GitHub shows the card as an image, so it cannot load fonts: every
letter is outlined from the fonts in tools/release_card_assets. The output is ASCII, deterministic,
and has no text elements, scripts or external references.

Needs fontTools and uharfbuzz (versions pinned in .github/workflows/ci.yml).
The release workflow names the release from the card's "title" (see release.yml).
"""
import hashlib
import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "release_card_assets"
SANS, SERIF = "fonts/Archivo-ascii.ttf", "fonts/Gloock-ascii.ttf"
W, H = 1280, 640
PAGE, INK, INK2, RULE = "#eeefeb", "#111111", "#4a4c44", "#b9bcb3"
COLUMN = (64, 656)                 # the text column; text may use 64..656
ART = (720, 40, 1216, 600)         # the artwork box
WORDMARK = {"wght": 900, "wdth": 125}
PLANES = ["pawn", "knight", "bishop", "rook", "queen", "king"]


def num(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


# Lettering -----------------------------------------------------------------------------------
@lru_cache(None)
def _font(name):
    return TTFont(ASSETS / name)


@lru_cache(None)
def _face(name):
    return hb.Face(hb.Blob.from_file_path(str(ASSETS / name)))


def _shape(s, name, size, axes, tracking):
    font = hb.Font(_face(name))
    if axes:
        font.set_variations(dict(axes))
    buf = hb.Buffer()
    buf.add_str(s)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    scale = size / _font(name)["head"].unitsPerEm
    order = _font(name).getGlyphOrder()
    glyphs, x = [], 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        glyphs.append((order[info.codepoint], x + pos.x_offset * scale, pos.y_offset * scale))
        x += pos.x_advance * scale + tracking * size
    return glyphs, (x - tracking * size if glyphs else 0.0), scale


def width(s, name, size, axes=(), tracking=0.0):
    return _shape(s, name, size, tuple(sorted(dict(axes).items())), tracking)[1]


def fit(s, name, room, axes=(), tracking=0.0):
    return 100 * room / width(s, name, 100, axes, tracking)


def text(s, name, size, x, y, axes=(), tracking=0.0, anchor="start", fill=INK):
    """s as one outlined path with its baseline at y. Returns (svg, advance width)."""
    key = tuple(sorted(dict(axes).items()))
    glyphs, adv, scale = _shape(s, name, size, key, tracking)
    x -= adv if anchor == "end" else 0
    gs = _font(name).getGlyphSet(location=dict(key) or None)
    pen = SVGPathPen(gs, ntos=num)
    for g, gx, gy in glyphs:
        gs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, x + gx, y - gy)))
    return f'<path d="{pen.getCommands()}" fill="{fill}"/>', adv


def line(s, name, size, x, y, axes=(), floor=None, room=None, fill=INK):
    """Set s at size, shrinking to fit the column down to floor; longer text is refused."""
    room = room or COLUMN[1] - x
    if width(s, name, size, axes) > room:
        size = fit(s, name, room, axes)
        if floor is None or size < floor:
            raise ValueError(f"too long for the card: {s!r}")
    return text(s, name, size, x, y, axes, fill=fill)


# Colour --------------------------------------------------------------------------------------
def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def contrast(a, b):
    def lum(c):
        ch = [v / 255 for v in rgb(c)]
        ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def mix(a, b, t):
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


# The network ---------------------------------------------------------------------------------
def read_network(path, sha256):
    """The feature-transformer weights of a VNUE file (layout in NnueNetwork.java), after a checksum check."""
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"{path} does not have SHA-256 {sha256}")
    if data[:4] != b"VNUE":
        raise ValueError(f"{path} is not a VNUE network")
    hidden = int.from_bytes(data[16:20], "big")
    off = 36
    for _ in range(2):  # networkUuid, trainerCommit
        off += 2 + int.from_bytes(data[off:off + 2], "big")
    off += 8            # createdAtEpochSeconds
    count = 768 * hidden
    ft = [int.from_bytes(data[off + 2 * i:off + 2 * i + 2], "big", signed=True) for i in range(count)]
    return hidden, ft


def field(net, plane, neuron):
    """One hidden neuron's 64 weights for one plane, rows from rank 8 down to rank 1 as the side to move sees them.
    Planes 0-5 are the side to move's pawn..king, 6-11 the opponent's (FeatureExtractor.featureIndex)."""
    hidden, ft = net
    return [[ft[(plane * 64 + r * 8 + f) * hidden + neuron] for f in range(8)] for r in range(8)]


def candidates(net, plane, k=6, max_corr=0.6):
    """The selection rule: neurons ranked by the spread (standard deviation) of their 64 weights for
    the plane, skipping any whose absolute correlation with one already taken is max_corr or more."""
    flat = lambda n: [v for row in field(net, plane, n) for v in row]
    def spread(v):
        m = sum(v) / 64
        return math.sqrt(sum((x - m) ** 2 for x in v) / 64)
    def corr(a, b):
        ma, mb = sum(a) / 64, sum(b) / 64
        da = math.sqrt(sum((x - ma) ** 2 for x in a)) or 1
        db = math.sqrt(sum((y - mb) ** 2 for y in b)) or 1
        return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (da * db)
    chosen = []
    for n in sorted(range(net[0]), key=lambda n: (-spread(flat(n)), n)):
        if all(abs(corr(flat(n), flat(m))) < max_corr for m in chosen):
            chosen.append(n)
            if len(chosen) == k:
                break
    return chosen


# Artwork -------------------------------------------------------------------------------------
def weights_art(spec, accent):
    """Rows of learned weight tiles: zero is the page, positive weights run to the accent and negative
    ones to ink, each tile scaled to 70 percent of its own largest absolute weight."""
    net = read_network(ROOT / spec["network"], spec["sha256"])
    rows = spec["rows"]
    if not 1 <= len(rows) <= 3 or not all(1 <= len(r["tiles"]) <= 4 for r in rows):
        raise ValueError("weights artwork takes one to three rows of one to four tiles")
    x0, y = ART[0], ART[1] + 4
    cell, gap = 14, 16
    tile = 8 * cell
    out = []
    for row in rows:
        for k, (plane, neuron) in enumerate(row["tiles"]):
            if not (0 <= plane < 12 and 0 <= neuron < net[0]):
                raise ValueError(f"no plane {plane} or neuron {neuron} in this network")
            f = field(net, plane, neuron)
            scale = 0.7 * max(abs(v) for r in f for v in r) or 1
            x = x0 + k * (tile + gap)
            for r in range(8):
                for c in range(8):
                    t = max(-1.0, min(1.0, f[r][c] / scale))
                    col = mix(PAGE, accent, t) if t >= 0 else mix(PAGE, INK, -t)
                    out.append(f'<rect x="{x + c * cell}" y="{y + r * cell}" width="{cell}" height="{cell}" fill="{col}"/>')
            out.append(f'<rect x="{x - .5}" y="{y - .5}" width="{tile + 1}" height="{tile + 1}" fill="none" stroke="{RULE}"/>')
        out.append(text(row["label"].upper(), SANS, 13, x0, y + tile + 20, {"wght": 650}, 0.08, fill=INK2)[0])
        out.append(text("neurons " + ", ".join(str(n) for _, n in row["tiles"]), SANS, 13, ART[2], y + tile + 20,
                        {"wght": 450}, anchor="end", fill=INK2)[0])
        y += tile + 52
    return out


def pruned(depth, place, improving, score, node):
    """The late quiet rule of v0.10.0 (Searcher.canPruneLateQuietOnStatic): the static score, plus 40 for each ply left after the
    reduction, is not above alpha. Not at a node of the principal variation (node 0). score is the static score minus alpha."""
    reduction = max(1, int(1 + math.log(depth) * math.log(place) / 1.7)) + (not improving)
    return node != 0 and score + 40 * max(0, depth - 1 - reduction) <= 0


def tree_art(spec, accent):
    """A sample of recorded late quiet moves as the twigs of a tree, grouped by search depth (8 and more as one branch) and then by
    place in the move order (up to 8th, up to 16th, later). Moves the rule leaves run on in the accent, moves it prunes stop short.
    The groups are statistics of many searches: the branches are not lines of play."""
    raw = (ROOT / spec["moves"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != spec["moves_sha256"]:
        raise ValueError(f"{spec['moves']} is not the named sample")
    groups, count = {}, 0
    for row in raw.decode("ascii").split()[1:]:
        move = [int(v) for v in row.split(",")]
        groups.setdefault(min(move[0], 8), {}).setdefault((move[1] > 8) + (move[1] > 16), []).append(pruned(*move))
        count += 1
    x0, x1, top, foot = ART[0], ART[2], ART[1] + 1, ART[3] - 38
    parts = sum(len(g) for g in groups.values())
    step = (foot - top + 1 - 14 * (len(groups) - 1) - 4 * (parts - len(groups))) / (count - 1)
    root, grey, y = (top - 1 + foot) / 2, mix(PAGE, INK, 0.48), top
    limbs, kept, cut = [], [], []

    def curve(xa, ya, xb, yb, w, fill, more=""):
        m = (xa + xb) / 2
        return (f'<path d="M{num(xa)} {num(ya)}C{num(m)} {num(ya)} {num(m)} {num(yb)} {num(xb)} {num(yb)}{more}" fill="none" '
                f'stroke="{fill}" stroke-width="{num(w)}"' + (' stroke-linecap="round"/>' if fill == INK else "/>"))

    for group in groups.values():
        mids = []
        for twigs in group.values():
            mid = y + (len(twigs) - 1) * step / 2
            mids.append((mid, len(twigs)))
            for i, out in enumerate(twigs):
                end = y + i * step
                if out:
                    cut.append(curve(x0 + 230, mid, x0 + 330, end, 1.1, grey, "h34"))
                else:
                    kept.append(curve(x0 + 230, mid, x0 + 330, end, 2, accent, f"H{x1}"))
            y += len(twigs) * step + 4
        y += 10
        size = sum(n for _, n in mids)
        node = sum(mid * n for mid, n in mids) / size
        limbs.append(curve(x0 + 8, root, x0 + 130, node, 1.2 + size ** 0.5 * 0.75, INK))
        limbs += [curve(x0 + 130, node, x0 + 230, mid, 1 + n ** 0.5 * 0.5, INK) for mid, n in mids]
    left, right = spec["labels"]
    return cut + kept + limbs + [
        f'<rect x="{x0}" y="{num(root - 11)}" width="22" height="22" fill="{INK}"/>',
        text(left.upper(), SANS, 13, x0, ART[3], {"wght": 650}, 0.04, fill=INK2)[0],
        text(right.upper(), SANS, 13, x1, ART[3], {"wght": 650}, 0.04, anchor="end", fill=INK2)[0]]


ARTWORK = {"weights": weights_art, "tree": tree_art}  # a release with another kind of artwork adds its drawing here


# The card ------------------------------------------------------------------------------------
def masthead(version, date):
    x0, x1, base, m = COLUMN[0], COLUMN[1], 66, 22
    out = [f'<rect x="{x0}" y="{base - m}" width="{m}" height="{m}" fill="none" stroke="{INK}" stroke-width="2"/>',
           f'<rect x="{x0}" y="{base - m}" width="{m // 2}" height="{m // 2}" fill="{INK}"/>',
           f'<rect x="{x0 + m // 2}" y="{base - m // 2}" width="{m // 2}" height="{m // 2}" fill="{INK}"/>']
    wx = x0 + m + 14
    out.append(text("VEX", SANS, 30, wx, base, WORDMARK, 0.06)[0])
    vx = wx + width("VEX", SANS, 30, WORDMARK, 0.06) + 18
    out.append(f'<rect x="{num(vx)}" y="{base - 22}" width="2" height="24" fill="{INK}"/>')
    out.append(text("v" + version, SANS, 22, vx + 16, base - 1, {"wght": 500})[0])
    out.append(text(date, SANS, 18, x1, base - 1, {"wght": 450}, anchor="end", fill=INK2)[0])
    out.append(f'<rect x="{x0}" y="{base + 20}" width="{x1 - x0}" height="2" fill="{INK}"/>')
    return out


def check(card):
    for key in ("version", "date", "title", "headline", "statement", "context", "accent", "result", "limits", "artwork", "alt"):
        if key not in card:
            raise ValueError(f"card has no {key}")
    if not re.fullmatch(r"\d+\.\d+\.\d+", card["version"]) or not re.fullmatch(r"\d{4}-\d\d-\d\d", card["date"]):
        raise ValueError("version must be X.Y.Z and date YYYY-MM-DD")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", card["accent"]) or contrast(card["accent"], PAGE) < 4.5:
        raise ValueError("accent must be #rrggbb with at least 4.5:1 contrast on the page")
    if not 1 <= len(card["statement"]) <= 2 or not 1 <= len(card["limits"]) <= 2:
        raise ValueError("one or two statement lines and one or two limit lines")
    if card["artwork"].get("kind") not in ARTWORK:
        raise ValueError(f"unknown artwork kind {card['artwork'].get('kind')!r}")
    if not json.dumps(card, ensure_ascii=False).isascii():
        raise ValueError("card text must be plain ASCII")


def render(card):
    check(card)
    accent, x = card["accent"].lower(), COLUMN[0]
    b = masthead(card["version"], card["date"])
    hsize = min(150, fit(card["headline"], SERIF, COLUMN[1] - x + 4))
    if hsize < 90:
        raise ValueError(f"headline too long: {card['headline']!r}")
    b.append(text(card["headline"], SERIF, hsize, x - 4, 204)[0])
    for i, s in enumerate(card["statement"]):
        b.append(line(s, SANS, 36, x, 256 + 42 * i, {"wght": 600})[0])
    b.append(line(card["context"], SANS, 18, x, 340, {"wght": 500}, floor=14, fill=INK2)[0])
    res, base = card["result"], 456
    sign = re.match(r"[+-]?", res["value"]).group()
    sx = x
    if sign:
        frag, sw = text(sign, SANS, 67, x, base, {"wght": 500}, fill=accent)
        b.append(frag)
        sx += sw + 2
    frag, vw = text(res["value"][len(sign):], SERIF, 108, sx, base, fill=accent)
    b.append(frag)
    b.append(line(res["unit"], SANS, 34, sx + vw + 20, base, {"wght": 650}, fill=accent)[0])
    b.append(line(res["basis"], SANS, 26, x, base + 42, {"wght": 550})[0])
    b.append(line(res["evidence"], SANS, 24, x, base + 74, {"wght": 450}, floor=20, fill=INK2)[0])
    for i, s in enumerate(card["limits"]):
        b.append(line(s, SANS, 20, x, 574 + 26 * i, {"wght": 500}, floor=18, fill=INK2)[0])
    b += ARTWORK[card["artwork"]["kind"]](card["artwork"], accent)
    alt = escape(card["alt"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="t"><title id="t">{alt}</title>\n'
            "<!-- Vex release card, rendered by tools/release_card.py. Lettering outlined from Archivo and Gloock\n"
            "     (SIL Open Font License 1.1; licences in tools/release_card_assets/fonts). -->\n"
            f'<rect width="{W}" height="{H}" fill="{PAGE}"/>' + "".join(b) + "</svg>\n")


def main(argv):
    if len(argv) == 3 and argv[1] == "--candidates":
        net = read_network(argv[2], hashlib.sha256(Path(argv[2]).read_bytes()).hexdigest())
        for p in range(12):
            print(("ours  " if p < 6 else "theirs") + f" {PLANES[p % 6]:<6} plane {p:2}: {candidates(net, p)}")
        return
    if len(argv) != 2:
        sys.exit(__doc__)
    source = Path(argv[1])
    target = source.with_suffix(".svg")
    target.write_text(render(json.loads(source.read_text(encoding="utf-8"))), encoding="ascii", newline="\n")
    print(target)


if __name__ == "__main__":
    main(sys.argv)
