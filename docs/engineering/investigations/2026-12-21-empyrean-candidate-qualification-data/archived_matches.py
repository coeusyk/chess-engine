"""What finished 5+0.05 matches say about pairing and about wrong adjudications. Reads PGN files, plays nothing.

For each file: draw rate, and the variance of the pair mean relative to independent games. For all files together: how many
adjudicated results are wrong by the rule of adjudication_check.py, split by whether the winning engine also stood at +400 cp or
more in its last 5 scores (the two-sided resign rule). Positions above 5 men are a sample of --sample per group.

usage: archived_matches.py --stockfish EXE --syzygy DIR [--sample 1500] NAME=match.pgn ...
"""
import argparse
import collections
import random
import re
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.syzygy

import adjudication_check as ac

SCORE = re.compile(r"\{([+-]?\d+\.\d+|[+-]?M\d+)/")


def cp(text):
    return (-10_000 if text[0] == "-" else 10_000) if "M" in text else round(float(text) * 100)


def read(block):
    g = ac.read_game(block)
    if g is None:
        return None
    g["opening"] = " ".join(re.search(r'\[FEN "([^"]*)"\]', block).group(1).split()[:4])
    if g["result"] and "fen" in g:
        scores = [cp(x) for x in SCORE.findall(block.split("\n\n", 1)[1])]
        white_first = g["opening"].split()[1] == "w"
        winner = scores[(0 if (g["result"] == 1) == white_first else 1)::2][-5:]
        g["agreed"] = len(winner) == 5 and min(winner) >= 400
    return g


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--stockfish", required=True), p.add_argument("--syzygy", required=True)
    p.add_argument("--sample", type=int, default=1500), p.add_argument("--workers", type=int, default=12)
    p.add_argument("pgn", nargs="+")
    a = p.parse_args()
    everything = []
    with Pool(a.workers) as pool:
        for name, path in (x.split("=", 1) for x in a.pgn):
            text = Path(path).read_text(encoding="utf-8", errors="replace").replace("\r", "")
            games = [g for g in pool.map(read, [b for b in re.split(r"(?m)^(?=\[Event )", text) if b.strip()], 100) if g]
            pairs = collections.defaultdict(list)
            for g in games:
                pairs[g["opening"]].append((g["result"] * (1 if g["new_white"] else -1) + 1) / 2)
            both = [x for x in pairs.values() if len(x) == 2]
            flat = [s for x in both for s in x]
            mean = sum(flat) / len(flat)
            ratio = 2 * sum((sum(x) / 2 - mean) ** 2 for x in both) / len(both) / (sum((s - mean) ** 2 for s in flat) / len(flat))
            print(f"{name}: {len(games)} games, {len(both)} pairs, draw rate {sum(g['result'] == 0 for g in games) / len(games):.3f}, pair variance ratio {ratio:.3f}", flush=True)
            everything += [g for g in games if "fen" in g]
        rng = random.Random(1)
        groups = {"win, both engines at 400": [g for g in everything if g["result"] and g["agreed"]],
                  "win, loser only": [g for g in everything if g["result"] and not g["agreed"]], "draw": [g for g in everything if not g["result"]]}
        with chess.syzygy.open_tablebase(a.syzygy) as tables:
            for name, group in groups.items():
                small, large = [g for g in group if g["men"] <= 5], [g for g in group if g["men"] > 5]
                wrong = 0
                for g in small:
                    board = chess.Board(g["fen"])
                    wdl = tables.probe_wdl(board) * (1 if board.turn else -1)
                    wrong += (wdl == 2) - (wdl == -2) != g["result"]
                sample = rng.sample(large, min(a.sample, len(large)))
                ac.search(pool, a.workers, a.stockfish, a.syzygy, ac.SCREEN, sample)
                ac.search(pool, a.workers, a.stockfish, a.syzygy, ac.FINAL, [g for g in sample if g["class"] != "confirmed"])
                k = collections.Counter(g["class"] for g in sample)
                share = (wrong + k["wrong"] / len(sample) * len(large)) / len(group)
                print(f"{name}: {len(group)} games | tablebase {wrong} wrong of {len(small)} | Stockfish {k['wrong']} wrong, {k['uncertain']} uncertain of {len(sample)} "
                      f"sampled from {len(large)} | estimated wrong share {100 * share:.2f} percent", flush=True)


if __name__ == "__main__":
    main()
