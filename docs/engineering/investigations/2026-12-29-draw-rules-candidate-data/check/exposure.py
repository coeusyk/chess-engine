"""Exposure of last night's games to the three corrections, and a stratified sample of their positions.

Arguments: output folder, then label=pgnpath pairs. PGNs are only read.
"""
import collections
import json
import os
import random
import sys

import chess
import chess.pgn

out = sys.argv[1]
LIGHT, DARK = chess.BB_LIGHT_SQUARES, chess.BB_DARK_SQUARES


def clock_bin(c):
    if c < 40:
        return "c00-39"
    if c < 80:
        return "c40-79"
    if c < 84:
        return "c80-83"
    if c < 90:
        return "c84-89"
    if c < 96:
        return "c90-95"
    return "c96-99"


def piece_bin(n):
    if n <= 4:
        return "p03-04"
    if n <= 6:
        return "p05-06"
    if n <= 8:
        return "p07-08"
    if n <= 12:
        return "p09-12"
    return "p13-32"


def bishop_class(b):
    others = b.pawns | b.knights | b.rooks | b.queens
    if others or not b.bishops:
        return None
    n = chess.popcount(b.bishops)
    if n >= 2 and (not b.bishops & LIGHT or not b.bishops & DARK):
        return "bishops-2plus-one-colour"
    return "bishops-other"


positions = []  # (stratum, label, game, ply)
games = {}
count = collections.Counter()
game_sets = collections.defaultdict(set)
endings = collections.Counter()

for arg in sys.argv[2:]:
    label, path = arg.split("=", 1)
    with open(path, encoding="utf-8", errors="replace") as f:
        index = 0
        while True:
            game = chess.pgn.read_game(f)
            if game is None:
                break
            index += 1
            if game.errors:
                count["games with parse errors"] += 1
            board = game.board()
            start = board.fen()
            moves = []
            node = game
            last_comment = ""
            key = (label, index)
            count["games"] += 1
            ply = 0
            while True:
                clock = board.halfmove_clock
                n = chess.popcount(board.occupied)
                bc = bishop_class(board)
                count["positions"] += 1
                if clock >= 80:
                    count["positions clock>=80"] += 1
                    game_sets["clock>=80"].add(key)
                for t in (84, 90, 96, 99, 100):
                    if clock >= t:
                        count["positions clock>=%d" % t] += 1
                        game_sets["clock>=%d" % t].add(key)
                if bc:
                    count["positions kings and bishops only"] += 1
                    game_sets["kings and bishops only"].add(key)
                    count["positions " + bc] += 1
                    game_sets[bc].add(key)
                if n <= 8:
                    count["positions pieces<=8"] += 1
                    game_sets["pieces<=8"].add(key)
                if n in (7, 8):
                    count["positions pieces 7-8"] += 1
                    game_sets["pieces 7-8"].add(key)
                over = not any(board.legal_moves)
                if over:
                    kind = "checkmate" if board.is_check() else "stalemate"
                    count["positions " + kind] += 1
                    if kind == "stalemate":
                        count["final stalemate with %s pieces" % ("<=8" if n <= 8 else ">=9")] += 1
                if not over and clock < 100:
                    stratum = bc if bc else clock_bin(clock) + "/" + piece_bin(n)
                    positions.append((stratum, label, index, ply))
                if not node.variations:
                    break
                node = node.variations[0]
                last_comment = node.comment or ""
                moves.append(node.move.uci())
                board.push(node.move)
                ply += 1
            games[key] = (start, moves)
            reason = last_comment.split(", ", 1)[1] if ", " in last_comment else "(no reason)"
            endings[(label, reason)] += 1
            if "fifty" in reason.lower():
                count["games ended by the fifty-move rule"] += 1
        print(label, "parsed", index, "games", flush=True)

for k in sorted(count):
    print("%-48s %d" % (k, count[k]))
for k in sorted(game_sets):
    print("games reaching %-33s %d" % (k, len(game_sets[k])))
reasons = collections.Counter()
for (label, reason), v in endings.items():
    reasons[reason] += v
print("endings", dict(reasons))

# stratified sample: an equal share for every stratum, capped by what the stratum holds, topped up until the total
by = collections.defaultdict(list)
for p in positions:
    by[p[0]].append(p)
rng = random.Random(20261229)
target = 2600
quota = {s: 0 for s in by}
while sum(quota.values()) < target:
    open_strata = [s for s in by if quota[s] < len(by[s])]
    if not open_strata:
        break
    for s in sorted(open_strata):
        quota[s] += 1
with open(out + "/sample.jsonl", "w") as f:
    for s in sorted(by):
        for _, label, index, ply in rng.sample(by[s], quota[s]):
            start, moves = games[(label, index)]
            f.write(json.dumps({"stratum": s, "set": label, "game": index, "ply": ply, "fen": start,
                                "moves": moves[:ply]}) + "\n")
with open(out + "/strata.json", "w") as f:
    json.dump({s: {"population": len(by[s]), "sample": quota[s]} for s in sorted(by)}, f, indent=1)
print("sample", sum(quota.values()), "strata", len(by))

# a second, plain random sample: it bounds the weighted rate far better than 84 positions of the largest stratum can
os.makedirs(out + "/uniform", exist_ok=True)
with open(out + "/uniform/sample.jsonl", "w") as f:
    for _, label, index, ply in random.Random(5).sample(positions, 4000):
        start, moves = games[(label, index)]
        f.write(json.dumps({"stratum": "all", "set": label, "game": index, "ply": ply, "fen": start,
                            "moves": moves[:ply]}) + "\n")
with open(out + "/uniform/strata.json", "w") as f:
    json.dump({"all": {"population": len(positions), "sample": 4000}}, f)
