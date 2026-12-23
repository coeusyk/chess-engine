"""Do the played games of two won endings make progress? The tablebase distance at every turn of the attacker, from saved games. No engine.

    python -I progress.py SYZYGY_DIR RESULTS_CLASSICAL.jsonl RESULTS_NETWORK.jsonl ENDGAME_REPLAY.json

The distance (DTZ) is the number of half-moves to the next capture or pawn move that keeps the win. With four men left that step decides these endings.
The second part asks whether either evaluator's static score follows that distance over the network's games (Spearman, 1 means the score rises as the win comes closer).
"""
import json
import sys

import chess
import chess.syzygy

GAMES = ("queen-knight-pawn", "imbalance-saavedra")


def ranks(v):
    order, r, i = sorted(range(len(v)), key=lambda k: v[k]), [0.0] * len(v), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2
        i = j + 1
    return r


def spearman(a, b):
    a, b = ranks(a), ranks(b)
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5


def main():
    tables = chess.syzygy.open_tablebase(sys.argv[1])
    replay = json.load(open(sys.argv[4], encoding="utf-8"))
    for side, path in (("Classical", sys.argv[2]), ("network", sys.argv[3])):
        rows = {r["id"]: r for r in map(json.loads, open(path, encoding="utf-8"))}
        for g in GAMES:
            board, turns, distance = chess.Board(rows[g]["fen"]), [], []
            for k, uci in enumerate(rows[g]["game"]["moves"]):
                if k % 2 == 0 and board.queens and chess.popcount(board.occupied) == 4:
                    turns.append(k // 2)
                    distance.append(abs(tables.probe_dtz(board)))
                board.push_uci(uci)
            print(g, side, rows[g]["game"]["result"], distance)
            if side == "network":
                for e, scores in replay[g]["attacker_static"].items():
                    print(f"   static score of {e} against closeness: {spearman([-d for d in distance], [scores[t] for t in turns]):+.2f} over {len(turns)} positions")


if __name__ == "__main__":
    assert spearman([1, 2, 3], [5, 6, 9]) == 1.0
    main()
