"""Build a mate-in-3..6 suite from games that ended in checkmate and verify each position's forced mate with Stockfish.

Run from the repository root with RUNS_ROOT set: uv run --no-project --with chess python mate_suite_build.py OUT.json
Positions are taken 5, 7, 9 and 11 plies before the mating move (winner to move). Stockfish (one thread) gives the exact forced mate distance;
a position is kept in the bucket of that distance if it is 3 to 6, up to PER_BUCKET each. Sources are Classical games from earlier runs, no duplicates.
"""
import json
import os
import sys
from pathlib import Path

import chess
import chess.engine
import chess.pgn

# RUNS_ROOT is the folder that holds the native Windows run directories (set it in the environment, it is not written here).
RUNS_ROOT = os.environ.get("RUNS_ROOT", "runs")
SOURCES = [
    "tools/output/mate-tt-sprt-2026-11-28/match.pgn",
    f"{RUNS_ROOT}/pr315-sprt-2026-11-29/out/match.pgn",
    f"{RUNS_ROOT}/rfp-sprt-2026-12-02/out/match.pgn",
    f"{RUNS_ROOT}/classical-screen-2026-11-29/out/D-g2000-s22000/match.pgn",
    f"{RUNS_ROOT}/classical-screen-2026-11-29/out/B-g400-s22400/match.pgn",
]
PER_BUCKET = int(sys.argv[2]) if len(sys.argv) > 2 else 25
OFFSETS = (5, 7, 9, 11)

eng = chess.engine.SimpleEngine.popen_uci("stockfish")
eng.configure({"Threads": 1, "Hash": 64})
suite = {3: [], 4: [], 5: [], 6: []}
seen = set()
games = 0
mates = 0
for src in SOURCES:
    if all(len(v) >= PER_BUCKET for v in suite.values()):
        break
    with open(src, encoding="utf-8", errors="replace") as fh:
        while all(len(v) < PER_BUCKET for v in suite.values()) or any(len(v) < PER_BUCKET for v in suite.values()):
            game = chess.pgn.read_game(fh)
            if game is None:
                break
            games += 1
            moves = list(game.mainline_moves())
            board = game.board()
            for m in moves:
                board.push(m)
            if not board.is_checkmate():
                continue
            mates += 1
            for off in OFFSETS:
                if len(moves) < off + 1:
                    continue
                b = game.board()
                for m in moves[:len(moves) - off]:
                    b.push(m)
                fen = b.fen()
                key = " ".join(fen.split(" ")[:4])
                if key in seen:
                    continue
                seen.add(key)
                info = eng.analyse(b, chess.engine.Limit(depth=22, time=3.0))
                pov = info["score"].pov(b.turn)
                if not pov.is_mate() or pov.mate() is None or pov.mate() <= 0:
                    continue
                n = pov.mate()
                if n in suite and len(suite[n]) < PER_BUCKET:
                    # the same side's earlier positions, oldest first, for the warm-table replay (2, 4, 6 and 8 plies before this one)
                    warm = []
                    for back in (8, 6, 4, 2):
                        k = len(moves) - off - back
                        if k < 0:
                            continue
                        w = game.board()
                        for m in moves[:k]:
                            w.push(m)
                        warm.append(w.fen())
                    suite[n].append({"fen": fen, "mate_in": n, "sf_pv": [m.uci() for m in info.get("pv", [])[:2 * n]],
                                     "source": Path(src).parent.name, "warm_fens": warm})
            if all(len(v) >= PER_BUCKET for v in suite.values()):
                break
eng.quit()
out = {"games_scanned": games, "games_ending_in_mate": mates, "per_bucket": {str(k): len(v) for k, v in suite.items()},
       "positions": [p for k in sorted(suite) for p in suite[k]]}
Path(sys.argv[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="ascii")
print(json.dumps({k: v for k, v in out.items() if k != "positions"}))
