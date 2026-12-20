"""Draws forward-pass.svg: one position through Empyrean I, from the pieces to the network's evaluation.

    python docs/architecture/empyrean/forward_pass.py

Every value in the figure is computed here from networks/empyrean-1/empyrean-1.nnue (checksum
checked) with the engine's integer arithmetic (NnueEvaluator.evaluate), and the script refuses to
write a figure whose score differs from the engine's own output for this position. The engine's
score was taken from the v0.9.0 jar with the UCI commands
"setoption name EvalType value NNUE", "position fen <FEN>", "eval": int16 score +1232 cp.
Lettering and the network check come from tools/release_card.py; pieces are the cburnett set in
tools/release_card_assets/pieces (GPLv2+, see the README there).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import release_card as rc  # noqa: E402

NETWORK = ROOT / "networks/empyrean-1/empyrean-1.nnue"
SHA256 = "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748"
FEN = "rn3r2/1p3pk1/6p1/1Pp3PR/p1BPpP2/b7/P3Q1K1/7R w - - 1 27"  # game 3, before 27.Rh7+
ENGINE_SCORE = 1232
OUT = Path(__file__).resolve().parent / "forward-pass.svg"
W, H = 560, 540
PAGE, INK, INK2, ACCENT, RULE = rc.PAGE, rc.INK, rc.INK2, "#1f3fbf", rc.RULE
LIGHT_SQ, DARK_SQ = "#f8f8f5", "#d2d5cd"
TYPES = "pnbrqk"


def pieces_of(fen):
    """(colour, type 1..6, Vex square with a8 = 0) for every piece, white is colour 0."""
    out = []
    for r, rank in enumerate(fen.split()[0].split("/")):
        f = 0
        for ch in rank:
            if ch.isdigit():
                f += int(ch)
            else:
                out.append((0 if ch.isupper() else 1, TYPES.index(ch.lower()) + 1, r * 8 + f))
                f += 1
    return out


def feature(perspective, colour, ptype, square):
    """FeatureExtractor.featureIndex."""
    rel = 0 if colour == perspective else 1
    return rel * 384 + (ptype - 1) * 64 + (square if perspective == 0 else square ^ 56)


def forward(fen):
    data = NETWORK.read_bytes()
    hidden, ft = rc.read_network(NETWORK, SHA256)
    qa, qb, scale = (int.from_bytes(data[o:o + 4], "big", signed=True) for o in (24, 28, 32))
    tail = data[-(6 * hidden + 4):]
    i16 = lambda b, i: int.from_bytes(b[2 * i:2 * i + 2], "big", signed=True)
    bias = [i16(tail, j) for j in range(hidden)]
    out = [i16(tail[2 * hidden:], j) for j in range(2 * hidden)]
    obias = int.from_bytes(tail[-4:], "big", signed=True)
    acc, active = [], []
    for persp in (0, 1):
        idx = sorted(feature(persp, c, t, s) for c, t, s in pieces_of(fen))
        a = list(bias)
        for f in idx:
            for j in range(hidden):
                a[j] += ft[f * hidden + j]
        acc.append(a)
        active.append(idx)
    stm = 0 if fen.split()[1] == "w" else 1
    clamp = lambda v: min(max(v, 0), qa)
    total = obias + sum(clamp(acc[stm][j]) * out[j] + clamp(acc[1 - stm][j]) * out[hidden + j] for j in range(hidden))
    num, den = total * scale, qa * qb
    score = abs(num) // den * (1 if num >= 0 else -1)  # Java long division truncates toward zero
    return acc, active, score, qa


def piece(colour, ptype, x, y, size):
    raw = (rc.ASSETS / "pieces" / f"{'wb'[colour]}{TYPES[ptype - 1].upper()}.svg").read_text(encoding="ascii")
    body = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", raw.strip(), flags=re.S)
    return f'<g transform="translate({rc.num(x)} {rc.num(y)}) scale({size / 45:.4f})">{body}</g>'


def label(s, x, y):
    return rc.text(s, rc.SANS, 12, x, y, {"wght": 650}, 0.06, fill=INK2)[0]


def figure():
    acc, active, score, qa = forward(FEN)
    if score != ENGINE_SCORE:
        raise SystemExit(f"forward pass gives {score}, the engine gives {ENGINE_SCORE}: not writing the figure")
    x0, y0, sq = 20, 20, 26
    b = [f'<rect x="{x0 + f * sq}" y="{y0 + r * sq}" width="{sq}" height="{sq}" fill="{DARK_SQ if (r + f) % 2 else LIGHT_SQ}"/>'
         for r in range(8) for f in range(8)]
    b += [piece(c, t, x0 + s % 8 * sq, y0 + s // 8 * sq, sq) for c, t, s in pieces_of(FEN)]
    b.append(f'<rect x="{x0 - .5}" y="{y0 - .5}" width="{8 * sq + 1}" height="{8 * sq + 1}" fill="none" stroke="{RULE}"/>')
    # The 768 inputs from white's side: twelve 8 x 8 planes, the side's own pawn..king, then the opponent's.
    cell, gap = 4, 6
    pw, fy = 8 * cell, y0 + 8 * sq + 72
    px = lambda p: x0 + p * (pw + gap)
    lines, cells = [], []
    for p in range(12):
        cells.append(f'<rect x="{px(p)}" y="{fy}" width="{pw}" height="{pw}" fill="{LIGHT_SQ}" stroke="{RULE}" stroke-width="0.6"/>')
    for c, t, s in pieces_of(FEN):
        f = feature(0, c, t, s)
        p, v = divmod(f, 64)
        cells.append(f'<rect x="{px(p) + v % 8 * cell}" y="{fy + v // 8 * cell}" width="{cell}" height="{cell}" fill="{INK}"/>')
        xa, ya = x0 + (s % 8 + .5) * sq, y0 + (s // 8 + .5) * sq
        xb, yb = px(p) + (v % 8 + .5) * cell, fy + (v // 8 + .5) * cell
        lines.append(f'<path d="M{rc.num(xa)} {rc.num(ya)} C{rc.num(xa)} {rc.num(y0 + 8 * sq + 30)} {rc.num(xb)} {rc.num(yb - 50)} '
                     f'{rc.num(xb)} {rc.num(yb)}" fill="none" stroke="{INK2}" stroke-width="0.8"/>')
    b += lines + cells
    b.append(label(f"768 INPUTS, {len(active[0])} ACTIVE", x0, fy + pw + 18))
    # Both accumulators after the clipped ReLU, one bar per hidden neuron.
    ay, bar_w, bar_h = fy + pw + 48, 496 / 256, 40
    for k, name in enumerate(("WHITE", "BLACK")):
        ya = ay + k * (bar_h + 26)
        b.append(f'<rect x="{x0}" y="{rc.num(ya + bar_h)}" width="496" height="1" fill="{INK}"/>')
        for j, v in enumerate(acc[k]):
            h = bar_h * min(max(v, 0), qa) / qa
            if h > 0:
                b.append(f'<rect x="{rc.num(x0 + j * bar_w)}" y="{rc.num(ya + bar_h - h)}" width="{rc.num(bar_w)}" '
                         f'height="{rc.num(h)}" fill="{ACCENT if k == 0 else INK}"/>')
        b.append(label(f"{name} ACCUMULATOR, 256, CLIPPED RELU", x0, ya + bar_h + 16))
    ox = x0 + 8 * sq + 32
    b.append(rc.text("Evaluation", rc.SANS, 18, ox, y0 + 40, {"wght": 600}, fill=INK2)[0])
    sign, sw = rc.text("+" if score >= 0 else "-", rc.SANS, 40, ox, y0 + 110, {"wght": 500})
    b += [sign, rc.text(f"{abs(score) / 100:.2f}", rc.SERIF, 64, ox + sw + 1, y0 + 110)[0]]
    for i, s in enumerate(("pawns for white, white to move", "Before 27.Rh7+, game 3", "768 -> 256 x 2 -> 1")):
        b.append(rc.text(s, rc.SANS, 16, ox, y0 + 138 + 24 * i, {"wght": 450}, fill=INK2)[0])
    alt = ("One position through Empyrean I: the game 3 position before 27.Rh7+, its 21 active inputs among the 768, "
           f"the white and black accumulators after the clipped ReLU, and the network's evaluation of +{score / 100:.2f} pawns for white.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="t"><title id="t">{alt}</title>\n'
            "<!-- Generated by docs/architecture/empyrean/forward_pass.py. Lettering outlined from Archivo and Gloock\n"
            "     (SIL Open Font License 1.1); pieces by Colin M.L. Burnett (GPLv2+). -->\n"
            f'<rect width="{W}" height="{H}" fill="{PAGE}"/>' + "".join(b) + "</svg>\n")


if __name__ == "__main__":
    OUT.write_text(figure(), encoding="ascii", newline="\n")
    print(OUT.relative_to(ROOT))
