"""Run from trainer/ with the trainer venv (.venv/bin/python <this file> STAGE2.csv). Writes the 20,000 Stage 2 quiet
rows as fen,cp,mate to the path in argv[1], so probe_chess.py can read them without the trainer package."""
import csv
import sys
from pathlib import Path

from trainer.dataset.stockfish_provider import StockfishLabeledProvider

provider = StockfishLabeledProvider(directory=Path("outputs/datasets/stage2-quiet-sf-v1"), identifier="stage2", source_ref="stage2")
with open(sys.argv[1], "w", newline="", encoding="ascii") as f:
    w = csv.writer(f)
    for shard in provider.shards():
        for r in provider.positions(shard):
            w.writerow([r.fen, "" if r.label.eval_cp is None else r.label.eval_cp, "" if r.label.eval_mate is None else r.label.eval_mate])
