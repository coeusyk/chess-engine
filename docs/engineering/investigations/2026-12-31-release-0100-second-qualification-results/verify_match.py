"""verify_match.py PGN [MARGIN] : the statistics of a match again, from the game records alone and without the code of the judge.

Every game is replayed for legal moves with python-chess. Pairs are the two games from one opening with colours reversed. Elo is the logistic figure of the
mean score, and its standard error comes from the spread of the pair scores. Bounds are one-sided 95 percent (1.645 standard errors)."""
import collections
import math
import statistics
import sys

import chess.pgn

games = []
with open(sys.argv[1], encoding="utf-8") as f:
    while (g := chess.pgn.read_game(f)) is not None:
        assert not g.errors, (len(games) + 1, g.errors)
        h, end = g.headers, g.end().board()
        assert {h["White"], h["Black"]} == {"NEW", "OLD"}
        if end.is_checkmate():
            assert h["Result"] == ("0-1" if end.turn else "1-0"), "a mate with the wrong result"
        white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[h["Result"]]
        games.append((h["FEN"], h["White"] == "NEW", white, h.get("Termination", "normal")))
pairs = collections.defaultdict(list)
for fen, new_white, white, _ in games:
    pairs[fen].append((new_white, white if new_white else 1 - white))
assert all(sorted(c for c, _ in p) == [False, True] for p in pairs.values()), "an opening without its two colours"
score = [sum(s for _, s in p) / 2 for p in pairs.values()]
mean, se = statistics.fmean(score), statistics.stdev(score) / math.sqrt(len(score))
elo = lambda s: -400 * math.log10(1 / s - 1)  # noqa: E731
se_elo = se * 400 / math.log(10) / (mean * (1 - mean))
new = collections.Counter(s for p in pairs.values() for _, s in p)
print(len(games), "games,", len(pairs), "pairs, ends", dict(collections.Counter(t for *_, t in games)))
print(f"NEW {new[1.0]} wins, {new[0.5]} draws, {new[0.0]} losses, score {mean:.4f}, {elo(mean):+.2f} Elo, standard error {se_elo:.2f}, bounds {elo(mean) - 1.645 * se_elo:+.2f} and {elo(mean) + 1.645 * se_elo:+.2f}")
for c in (True, False):
    part = [s for p in pairs.values() for w, s in p if w == c]
    print("NEW as", "White" if c else "Black", f"{statistics.fmean(part):.4f}")
