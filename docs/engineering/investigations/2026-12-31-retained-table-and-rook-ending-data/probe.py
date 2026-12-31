"""Compare the stored targets of the class samples (scan.py) with Syzygy WDL and DTZ. The target and the probe are
both for the side to move, which the record always shows as White."""
import json
import statistics
import time
from collections import Counter
from pathlib import Path

import chess
import chess.syzygy
import numpy as np

from scan import CLASSES, decode

HERE = Path(__file__).resolve().parent
TABLES = HERE.parents[1] / "tables"
VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
BINS = [(1, 4), (5, 10), (11, 20), (21, 30), (31, 50), (51, 1000)]


def material(board, color):
    return sum(VALUE[p.piece_type] for p in board.piece_map().values() if p.color == color)


def median(v):
    return statistics.median(v) if v else None


def quantiles(v):
    return [int(x) for x in np.percentile(v, [10, 25, 50, 75, 90])] if v else None


def ranks(v):
    v = np.asarray(v)
    order = np.argsort(v, kind="stable")
    _, inverse, counts = np.unique(v[order], return_inverse=True, return_counts=True)
    mean = np.cumsum(counts) - (counts - 1) / 2
    out = np.empty(len(v))
    out[order] = mean[inverse]
    return out


def spearman(x, y):
    return round(float(np.corrcoef(ranks(x), ranks(y))[0, 1]), 4) if len(x) > 2 else None


def draw_stats(rows):
    """rows: (target for the side with more material, fen)"""
    a = [abs(t) for t, _ in rows]
    return {
        "n": len(rows),
        "abs_gt_100": sum(x > 100 for x in a),
        "abs_ge_300": sum(x >= 300 for x in a),
        "abs_quantiles_10_25_50_75_90": quantiles(a),
        "median_target_for_stronger_material": median([t for t, _ in rows]),
    }


def decisive_stats(rows):
    """rows: (target for the winner, fen)"""
    return {
        "n": len(rows),
        "abs_lt_100": sum(abs(t) < 100 for t, _ in rows),
        "wrong_sign_ge_100": sum(t <= -100 for t, _ in rows),
        "winner_target_lt_300": sum(t < 300 for t, _ in rows),
        "abs_quantiles_10_25_50_75_90": quantiles([abs(t) for t, _ in rows]),
        "median_target_for_winner": median([t for t, _ in rows]),
    }


def main():
    start = time.process_time()
    samples = np.load(HERE / "samples.npz")
    tb = chess.syzygy.open_tablebase(str(TABLES))
    result, examples = {}, {}
    for name in CLASSES:
        wdl_count = Counter()
        draws, cursed, errors = [], [], 0
        wins = {"stronger_material_wins": [], "weaker_or_equal_material_wins": []}
        dtz_rows = []
        for r in samples[name]:
            board = decode(r)
            fen, t = board.fen(), int(r["score"])
            try:
                wdl = tb.probe_wdl(board)
                dtz = tb.probe_dtz(board) if name in ("KQvKR", "KQvKP") and abs(wdl) == 2 else None
            except KeyError:
                errors += 1
                continue
            wdl_count[wdl] += 1
            diff = material(board, chess.WHITE) - material(board, chess.BLACK)
            if wdl == 0:
                draws.append((t if diff >= 0 else -t, fen))
            elif abs(wdl) == 1:
                cursed.append((t if wdl > 0 else -t, fen))
            else:
                winner_stronger = (diff > 0) == (wdl > 0) and diff != 0
                wins["stronger_material_wins" if winner_stronger else "weaker_or_equal_material_wins"].append((t if wdl > 0 else -t, fen))
                if dtz is not None:
                    queen_to_move = bool(board.pieces(chess.QUEEN, chess.WHITE))
                    if queen_to_move == (wdl > 0):
                        dtz_rows.append((t if queen_to_move else -t, abs(dtz), queen_to_move))
        both = wins["stronger_material_wins"] + wins["weaker_or_equal_material_wins"]
        entry = {
            "sampled": int(len(samples[name])),
            "probe_errors": errors,
            "wdl_side_to_move": {k: wdl_count[k] for k in (-2, -1, 0, 1, 2)},
            "draw": draw_stats(draws),
            "cursed_or_blessed": decisive_stats(cursed),
            "decisive": decisive_stats(both),
            **{k: decisive_stats(v) for k, v in wins.items() if v},
        }
        if dtz_rows:
            entry["queen_side_wins_target_vs_dtz"] = {}
            for label, rows in [("all", dtz_rows), ("queen_side_to_move", [x for x in dtz_rows if x[2]]), ("defender_to_move", [x for x in dtz_rows if not x[2]])]:
                t, d = [x[0] for x in rows], [x[1] for x in rows]
                entry["queen_side_wins_target_vs_dtz"][label] = {
                    "n": len(rows),
                    "spearman": spearman(t, d),
                    "spearman_dtz_ge_31": spearman([a for a, b in zip(t, d) if b >= 31], [b for b in d if b >= 31]),
                    "n_dtz_ge_31": sum(b >= 31 for b in d),
                    "n_target_lt_1000": sum(a < 1000 for a in t),
                    "n_target_ge_3000": sum(a >= 3000 for a in t),
                    "spearman_target_lt_1000": spearman([a for a in t if a < 1000], [b for a, b in zip(t, d) if a < 1000]),
                    "target_quantiles_10_25_50_75_90": quantiles(t),
                    "by_dtz_plies": {f"{lo}-{hi}": {"n": sum(lo <= b <= hi for b in d), "median_target": median([a for a, b in zip(t, d) if lo <= b <= hi])} for lo, hi in BINS},
                }
        result[name] = entry
        examples[name] = {
            "draws_largest_target": sorted(draws, key=lambda x: -abs(x[0]))[:5],
            "decisive_lowest_winner_target": sorted(both)[:5],
        }
        print(name, len(samples[name]), round(time.process_time() - start, 1), flush=True)
    (HERE / "probe.json").write_text(json.dumps(result, indent=1) + "\n")
    (HERE / "examples.json").write_text(json.dumps(examples, indent=1) + "\n")


if __name__ == "__main__":
    main()
