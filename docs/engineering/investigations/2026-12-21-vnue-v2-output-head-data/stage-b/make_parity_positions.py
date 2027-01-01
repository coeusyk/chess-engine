#!/usr/bin/env python3
"""Writes sets/parity-positions.txt (200 positions) and sets/score-benchmark-positions.txt (64).

Per material bucket (pieces 2-5, 6-9, ..., 30-32): 25 and 8 positions, both sides to move, the two files
disjoint. Deterministic: candidates are sorted, then shuffled with a fixed seed.
Bucket 0 comes from the committed endgame set and only from classes in which both sides have more than
a king, so the Classical evaluator never owns them (it owns KPK and pawnless positions with a bare king).
Buckets 1 to 7 come from the committed general set (puzzle positions).

Usage: make_parity_positions.py [OUT_DIR]   (default: sets/ beside this script)
"""
import json
import pathlib
import random
import sys

import chess

HERE = pathlib.Path(__file__).resolve().parent
SOURCES = HERE.parent / "sets"
SEED = 2026122105
NOT_OWNED_CLASSES = ("KPvKP", "KRPKR", "KPPKP", "KBPKB", "KRKP", "KRKB", "KRKN", "KQKR")


def load():
    """bucket -> {stm: [(class, fen)]}, legal positions only, keyed on the board and mover."""
    cands = {b: {True: [], False: []} for b in range(8)}
    seen = set()

    def add(cls, fen):
        board = chess.Board(fen)
        if not board.is_valid():
            return
        pieces = len(board.piece_map())
        b = (pieces - 2) // 4
        if cls == "general" and b == 0:
            return  # puzzle endings may be owned by Classical
        key = board.board_fen() + str(board.turn)
        if key in seen:
            return
        seen.add(key)
        cands[b][board.turn].append((cls, board.fen()))

    for line in sorted((json.loads(l) for l in open(SOURCES / "vnue-v2-endgame.jsonl")), key=lambda j: j["id"]):
        if line["class"] in NOT_OWNED_CLASSES:
            add(line["class"], line["fen"])
    for line in sorted((json.loads(l) for l in open(SOURCES / "vnue-v2-general.jsonl")), key=lambda j: j["id"]):
        add("general", line["fen"])
    return cands


def interleave(items, rng):
    """Shuffle within each class, then deal the classes round robin, so bucket 0 mixes its classes."""
    by_cls = {}
    for cls, fen in items:
        by_cls.setdefault(cls, []).append(fen)
    lists = [by_cls[c] for c in sorted(by_cls)]
    for l in lists:
        rng.shuffle(l)
    return [l[i] for i in range(max(map(len, lists), default=0)) for l in lists if i < len(l)]


def main():
    out_dir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "sets"
    out_dir.mkdir(exist_ok=True)
    rng = random.Random(SEED)
    cands = load()
    main_set, bench_set = [], []
    for b in range(8):
        # 13 white-to-move in even buckets, 12 in odd ones, so the 200 split 100/100.
        n_main = {True: 13 if b % 2 == 0 else 12, False: 12 if b % 2 == 0 else 13}
        for stm in (True, False):
            pool = interleave(cands[b][stm], rng)
            need = n_main[stm] + 4
            if len(pool) < need:
                sys.exit(f"bucket {b} stm {'w' if stm else 'b'}: {len(pool)} candidates, need {need}")
            main_set += pool[: n_main[stm]]
            bench_set += pool[n_main[stm]: need]
    assert len(main_set) == 200 and len(bench_set) == 64 and not set(main_set) & set(bench_set)
    for name, fens in (("parity-positions.txt", main_set), ("score-benchmark-positions.txt", bench_set)):
        (out_dir / name).write_text("".join(f + "\n" for f in fens))
        counts = [0] * 8
        for f in fens:
            counts[(len(chess.Board(f).piece_map()) - 2) // 4] += 1
        print(name, len(fens), "per bucket", counts)


if __name__ == "__main__":
    main()
