"""Does the state carried through a game change the quality of a move? The same positions, searched inside the recorded game
and from an empty table. lost of the recorded move (first time the position appears in that build's games) against lost of
the empty table search of the same build."""
import json
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import chess

import lab


def sign_flip(d, rounds=20000):
    rng, seen = random.Random(1), abs(sum(d))
    return (1 + sum(abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= seen for _ in range(rounds))) / (rounds + 1)


local = lab.Local()
pop = [r for r in map(json.loads, open(HERE.parent / "pop.jsonl", encoding="ascii")) if r["set"] == "kbbk" and not r["off"]]
for jar, path in (("new", "q-new.jsonl"), ("old", "q-old.jsonl")):
    empty = {r["fen"].rsplit(" ", 2)[0]: r for r in map(json.loads, open(HERE / path, encoding="ascii"))}
    seen, d, inside, outside, plies = set(), [], [], [], []
    for g in pop:
        if g["jar"] != jar:
            continue
        board = chess.Board(g["fen"])
        for k, uci in enumerate(g["moves"]):
            key = board.fen().rsplit(" ", 2)[0]
            if k % 2 == 0 and key in empty and key not in seen:
                seen.add(key)
                before = abs(local.probe(board)[1])
                board.push_uci(uci)
                lost = abs(local.probe(board)[1]) - (before - 1)
                board.pop()
                inside.append(lost)
                outside.append(empty[key]["lost"])
                d.append(lost - empty[key]["lost"])
            board.push_uci(uci)
    n = len(d)
    print(f"{jar}: n {n} | in game lost {sum(inside) / n:.3f} | empty table lost {sum(outside) / n:.3f} | difference {sum(d) / n:+.3f} p {sign_flip(d):.4f}")
