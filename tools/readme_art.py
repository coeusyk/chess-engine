"""Renders the README artwork in the Vex release identity (DESIGN.md).

    python tools/readme_art.py      writes docs/assets/readme/vex-hero.svg and empyrean-forward.svg

vex-hero.svg is the project hero: Vex's own iterative deepening from the starting position, read
from the committed record docs/assets/readme/search-trace.json. It names no version or evaluator
and changes only when that record does. empyrean-forward.svg shows how Empyrean I turns one real
position into an evaluation, computed from the released network with the forward pass of
docs/architecture/empyrean/forward_pass.py, which refuses a score that differs from the engine's.
Lettering and colours come from tools/release_card.py.
"""
import json
import math
import re
import sys
from pathlib import Path

import release_card as rc

ROOT = rc.ROOT
sys.path.insert(0, str(ROOT / "docs/architecture/empyrean"))
import forward_pass as fp  # noqa: E402

OUT = ROOT / "docs/assets/readme"
ACCENT = "#1f3fbf"


def svg(w, h, alt, body, source):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-labelledby="t"><title id="t">{alt}</title>\n'
            f"<!-- Rendered by tools/readme_art.py from {source}. Lettering outlined from Archivo and Gloock\n"
            "     (SIL Open Font License 1.1; licences in tools/release_card_assets/fonts). -->\n"
            f'<rect width="{w}" height="{h}" fill="{rc.PAGE}"/>' + "".join(body) + "</svg>\n")


def lockup(x, base, size):
    """The Vex mark and wordmark, scaled from the release card's 22 px mark and 30 px wordmark."""
    m, s = 22 * size / 30, 2 * size / 30
    out = [f'<rect x="{rc.num(x + s / 2)}" y="{rc.num(base - m + s / 2)}" width="{rc.num(m - s)}" height="{rc.num(m - s)}" '
           f'fill="none" stroke="{rc.INK}" stroke-width="{rc.num(s)}"/>',
           f'<rect x="{rc.num(x)}" y="{rc.num(base - m)}" width="{rc.num(m / 2)}" height="{rc.num(m / 2)}" fill="{rc.INK}"/>',
           f'<rect x="{rc.num(x + m / 2)}" y="{rc.num(base - m / 2)}" width="{rc.num(m / 2)}" height="{rc.num(m / 2)}" fill="{rc.INK}"/>']
    out.append(rc.text("VEX", rc.SANS, size, x + m + 14 * size / 30, base, rc.WORDMARK, 0.06)[0])
    return out


def hero():
    rec = json.loads((OUT / "search-trace.json").read_text(encoding="utf-8"))
    rows = []
    for line in rec["info"]:
        f = dict(re.findall(r"\b(depth|nodes) (\d+)", line))  # \b keeps "seldepth" out
        if int(f["nodes"]) > 0:
            rows.append((int(f["depth"]), int(f["nodes"]), rec["san"]["first_move_by_depth"][f["depth"]]))
    # 1040 wide, so that the move labels and the line (24 px and up) still render near 8 px on a
    # 358 px phone column, where GitHub scales the image to about a third.
    W, H, x0, decade, top, pitch = 1040, 600, 548, 62, 132, 28
    pv = rec["san"]["final_pv"]
    cut = pv.index(" 5.")  # two lines of moves
    pv_lines = (pv[:cut], pv[cut + 1:])
    pv_size = min(26, min(rc.fit(s, rc.SANS, W - 48 - x0, {"wght": 600}) for s in pv_lines))
    if pv_size < 23:
        raise ValueError(f"principal variation would render at {pv_size:.1f} px")
    b = lockup(48, 150, 84)
    for k, s in enumerate(("An independently", "engineered chess", "engine, written in Java.")):
        b.append(rc.text(s, rc.SERIF, 36, 48, 236 + 44 * k)[0])
    for k, s in enumerate(("Its own move generation, search", "and evaluation. Plays over UCI.")):
        b.append(rc.text(s, rc.SANS, 23, 48, 396 + 32 * k, {"wght": 500}, fill=rc.INK2)[0])
    # The figure: depth rows on a log axis of nodes searched, 10 to 1,000,000.
    lx = lambda n: x0 + (math.log10(n) - 1) * decade
    bottom = top + (len(rows) - 1) * pitch
    b.append(rc.text("NODES SEARCHED TO COMPLETE EACH DEPTH", rc.SANS, 15, x0, top - 64, {"wght": 650}, 0.06, fill=rc.INK2)[0])
    for k in range(6):
        x = x0 + k * decade
        b.append(f'<rect x="{x}" y="{top - 20}" width="1" height="{bottom - top + 34}" fill="{rc.RULE}"/>')
        if k % 2 == 0:  # 10, 1,000 and 100,000
            tick = f"{10 ** (k + 1):,}"
            b.append(rc.text(tick, rc.SANS, 20, x - rc.width(tick, rc.SANS, 20, {"wght": 450}) / 2, top - 30, {"wght": 450},
                             fill=rc.INK2)[0])
    prev = None
    for i, (depth, nodes, move) in enumerate(rows):
        y, last = top + i * pitch, i == len(rows) - 1
        ink = ACCENT if last else rc.INK
        b.append(rc.text(str(depth), rc.SANS, 20, x0 - 22, y + 7, {"wght": 600 if last else 450}, anchor="end",
                         fill=ACCENT if last else rc.INK2)[0])
        x = lx(nodes)
        b.append(f'<rect x="{x0}" y="{y - 1}" width="{rc.num(x - x0)}" height="{3 if last else 1.5}" fill="{ink if last else rc.INK2}"/>')
        b.append(f'<rect x="{rc.num(x - 5)}" y="{y - 5}" width="10" height="10" fill="{ink}"/>')
        changed = move != prev
        b.append(rc.text(move, rc.SANS, 24, x + 14, y + 8, {"wght": 650 if changed or last else 450},
                         fill=ACCENT if last else (rc.INK if changed else rc.INK2))[0])
        prev = move
    for k, part in enumerate(pv_lines):
        b.append(rc.text(part, rc.SANS, pv_size, x0, bottom + 58 + 34 * k, {"wght": 600}, fill=ACCENT)[0])
    alt = ("Vex. An independently engineered chess engine, written in Java, with its own move generation, search and "
           "evaluation, playing through the UCI protocol. The figure shows one real search by Vex from the starting position: "
           "for each depth from 2 to 14, the nodes searched to complete it on a logarithmic scale, from 24 to 282,969, "
           "and the move preferred, which changes from d4 to e3, Nc3, e4 and back to d4. The final line is "
           "1.d4 Nf6 2.Nf3 d5 3.Nc3 e6 4.e3 Nc6 5.a3 Bd6 6.Bd3 O-O 7.O-O a6.")
    return svg(W, H, alt, b, "docs/assets/readme/search-trace.json")


def frame(x, y, w, h):
    return f'<rect x="{rc.num(x - .5)}" y="{rc.num(y - .5)}" width="{rc.num(w + 1)}" height="{rc.num(h + 1)}" fill="none" stroke="{rc.RULE}"/>'


def arrow(x0, x1, y):
    """One plain left-to-right step between stages."""
    return (f'<rect x="{rc.num(x0)}" y="{rc.num(y - 1)}" width="{rc.num(x1 - x0 - 9)}" height="2" fill="{rc.INK2}"/>'
            f'<path d="M{rc.num(x1)} {rc.num(y)} L{rc.num(x1 - 11)} {rc.num(y - 6)} L{rc.num(x1 - 11)} {rc.num(y + 6)}Z" fill="{rc.INK2}"/>')


def empyrean():
    """Position, inputs, the two accumulators, evaluation: four stages from left to right."""
    acc, active, score, qa = fp.forward(fp.FEN)
    if score != fp.ENGINE_SCORE:
        raise ValueError(f"forward pass gives {score}, the engine gives {fp.ENGINE_SCORE}")
    W, H, mid = 1040, 500, 196            # mid: the horizontal axis the stages hang on
    sq, cell, unit, pgap = 25, 5, 8, 6    # board square, input cell, accumulator cell, gap between input boards
    board, plane, grid = 8 * sq, 8 * cell, 16 * unit
    widths = (board, 6 * plane + 5 * pgap, grid, 160)
    gap = (W - 96 - sum(widths)) / 3
    xs = [48]
    for w in widths[:-1]:
        xs.append(xs[-1] + w + gap)
    gys = (mid - 20 - grid, mid + 20)     # the two views, 40 px apart to leave room for a label
    centres = [gy + grid / 2 for gy in gys]
    b = []
    # 1. The position.
    bx, by = xs[0], mid - board / 2
    b += [f'<rect x="{bx + f * sq}" y="{rc.num(by + r * sq)}" width="{sq}" height="{sq}" '
          f'fill="{fp.DARK_SQ if (r + f) % 2 else fp.LIGHT_SQ}"/>' for r in range(8) for f in range(8)]
    b += [fp.piece(c, t, bx + s % 8 * sq, by + s // 8 * sq, sq) for c, t, s in fp.pieces_of(fp.FEN)]
    b.append(frame(bx, by, board, board))
    # 2. The inputs, as white's accumulator sees them: one 8 x 8 board per piece type and colour,
    # white's pieces above, black's below, a filled square for each of the 21 active features.
    on = set(active[0])
    for row in range(2):
        py = mid - 8 - plane if row == 0 else mid + 8
        for t in range(6):
            px = xs[1] + t * (plane + pgap)
            b.append(f'<rect x="{px}" y="{rc.num(py)}" width="{plane}" height="{plane}" fill="{fp.LIGHT_SQ}"/>')
            for s in range(64):
                if (row * 6 + t) * 64 + s in on:
                    b.append(f'<rect x="{px + s % 8 * cell}" y="{rc.num(py + s // 8 * cell)}" width="{cell}" height="{cell}" fill="{rc.INK}"/>')
            b.append(frame(px, py, plane, plane))
            iy = py - 34 if row == 0 else py + plane + 6
            b.append(fp.piece(row, t + 1, px + plane / 2 - 14, iy, 28))
    # 3. The two accumulators after the clipped ReLU, 256 values each as a 16 x 16 grid. Both read
    # all 21 inputs (black's with the board turned round and the colours swapped), so the inputs
    # fork to both. Shade is linear in the value: page colour at 0, ink at 255.
    for k, gy in enumerate(gys):
        for j, v in enumerate(acc[k]):
            t = min(max(v, 0), qa) / qa
            if t > 0:
                b.append(f'<rect x="{xs[2] + j % 16 * unit}" y="{rc.num(gy + j // 16 * unit)}" width="{unit}" height="{unit}" '
                         f'fill="{rc.mix(rc.PAGE, rc.INK, t)}"/>')
        b.append(frame(xs[2], gy, grid, grid))
        b.append(rc.text(("White's view", "Black's view")[k], rc.SANS, 20, xs[2], gy - 9, {"wght": 600}, fill=rc.INK2)[0])
    ry = gys[1] + grid + 16              # the shade legend under the lower view
    for i in range(16):
        b.append(f'<rect x="{xs[2] + i * unit}" y="{ry}" width="{unit}" height="10" fill="{rc.mix(rc.PAGE, rc.INK, i / 15)}"/>')
    b.append(frame(xs[2], ry, grid, 10))
    b.append(rc.text("0", rc.SANS, 20, xs[2], ry + 34, {"wght": 450}, fill=rc.INK2)[0])
    b.append(rc.text(str(qa), rc.SANS, 20, xs[2] + grid, ry + 34, {"wght": 450}, anchor="end", fill=rc.INK2)[0])
    # 4. The evaluation, from the side to move (white).
    sign, sw = rc.text("+" if score >= 0 else "-", rc.SANS, 44, xs[3], mid + 20, {"wght": 500}, fill=ACCENT)
    b += [sign, rc.text(f"{abs(score) / 100:.2f}", rc.SERIF, 66, xs[3] + sw + 2, mid + 22, fill=ACCENT)[0]]
    # The steps: position to inputs; the inputs fork to both views; both views join into the evaluation.
    line = lambda x, y, w, h: f'<rect x="{rc.num(x)}" y="{rc.num(y)}" width="{rc.num(w)}" height="{rc.num(h)}" fill="{rc.INK2}"/>'
    b.append(arrow(xs[0] + widths[0] + 14, xs[1] - 14, mid))
    fork = xs[1] + widths[1] + gap / 2
    b.append(line(xs[1] + widths[1] + 12, mid - 1, fork - xs[1] - widths[1] - 11, 2))
    b.append(line(fork - 1, centres[0], 2, centres[1] - centres[0]))
    b += [arrow(fork, xs[2] - 12, c) for c in centres]
    join = xs[2] + grid + gap / 2
    b += [line(xs[2] + grid + 12, c - 1, join - xs[2] - grid - 11, 2) for c in centres]
    b.append(line(join - 1, centres[0], 2, centres[1] - centres[0]))
    b.append(arrow(join, xs[3] - 12, mid))
    captions = (("A position", "white to move"), ("768 inputs", "21 on, one per piece"),
                ("Two views", "each reads all 21"), ("Evaluation", "pawns, for white"))
    for x, (title, sub) in zip(xs, captions):
        b.append(rc.text(title, rc.SANS, 24, x, 440, {"wght": 650})[0])
        b.append(rc.text(sub, rc.SANS, 23, x, 472, {"wght": 450}, fill=rc.INK2)[0])
    alt = ("How Empyrean I evaluates a position, computed from the released network: a real position from one of its games "
           "with white to move; its 768 piece-square inputs as twelve small boards, one per piece type and colour, with the "
           "21 occupied squares filled; the inputs feeding both 256-value accumulators, white's view and black's view, drawn "
           "as grids shaded from 0 to 255; and both views joining into the evaluation of "
           f"+{score / 100:.2f} pawns for white, the same score the engine reports for this position.")
    return svg(W, H, alt, b, "networks/empyrean-1/empyrean-1.nnue")


ART = {"vex-hero.svg": hero, "empyrean-forward.svg": empyrean}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in ART.items():
        (OUT / name).write_text(draw(), encoding="ascii", newline="\n")
        print((OUT / name).relative_to(ROOT))
