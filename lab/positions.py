"""Rows for LabTrace: id, fen, kind, solution moves (UCI or -), line (-), mate length in moves (0 if none).
   python3 positions.py OUTDIR  writes tactics.tsv (the 1,070 positions of the known mate screen) and quiet.tsv."""
import re
import sys
from pathlib import Path

import chess

out = Path(sys.argv[1])
rows = []
for name in ("engine-core/src/test/resources/regression/wac.epd", "engine-core/src/test/resources/tactical/mate_2_3_50.epd"):
    for line in Path(name).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        fen = " ".join(line.split()[:4]) + " 0 1"
        bm = re.search(r" bm ([^;]+);", line).group(1).strip()
        ident = re.search(r'id "([^"]+)"', line).group(1).replace(" ", "_")
        if bm.startswith("#"):
            rows.append((ident, fen, "mate", "-", "-", int(bm[1:])))
        else:
            board = chess.Board(fen)
            rows.append((ident, fen, "bm", " ".join(board.parse_san(s).uci() for s in bm.split()), "-", 0))
for k, line in enumerate(Path("lab/mates.tsv").read_text(encoding="utf-8").splitlines()[:1000]):
    fen, white_mate, _ = line.split("\t")
    rows.append((f"mates-{k}", fen, "mate", "-", "-", abs(int(white_mate))))
quiet = [(f"mid-{k}", f, "quiet", "-", "-", 0)
         for k, f in enumerate(l for l in Path("lab/middle40.fens").read_text().splitlines() if l.strip())]
for name, data in (("tactics.tsv", rows), ("quiet.tsv", quiet)):
    (out / name).write_text("".join("\t".join(map(str, r)) + "\n" for r in data), encoding="utf-8")
print("tactics", len(rows), "quiet", len(quiet))
