#!/usr/bin/env python3
"""Do demonstrably wrong adjudications carry the verdict of a finished SPRT? Reads the PGN, plays nothing.

Every adjudicated game is judged by its final position, not a sample of them. Up to 5 men the Syzygy tables decide (a cursed
win is a draw, the half-move clock is ignored). Above that Stockfish decides, one thread, Hash 64, an empty table for each
position: a screen at 200,000 nodes, and 20,000,000 nodes for every position the screen does not clear.

  adjudicated win    confirmed at +300 cp or more for the winner, wrong at +50 cp or less, uncertain between
  adjudicated draw   confirmed within 50 cp, wrong at 300 cp or more for either side, uncertain between

A wrong win is corrected to a draw, or to a loss when the winner stands at -300 cp or less. A wrong draw is corrected to a win
of the better side. The LLR is then computed again with Cute Chess's own formula. A verdict needs the recorded LLR at its
registered bound AND the corrected LLR at the bound for twice the registered alpha. Otherwise it becomes "undecided". A
correction never turns one verdict into the other and never creates one.

usage: adjudication_check.py --pgn match.pgn --stockfish EXE --syzygy DIR --alpha 0.025 --out OUT.json [--elo0 0 --elo1 10]
       adjudication_check.py --self-test
"""
import argparse
import collections
import importlib.util
import io
import json
import math
import re
import subprocess
from multiprocessing import Pool
from pathlib import Path

import chess
import chess.pgn
import chess.syzygy

SCREEN, FINAL, WIN_CP, LEVEL_CP = 200_000, 20_000_000, 300, 50
POINTS = {"1-0": 1, "0-1": -1, "1/2-1/2": 0}  # from White's side

_spec = importlib.util.spec_from_file_location("rsa", Path(__file__).resolve().parents[4] / "tools" / "release-sprt-analyze.py")
rsa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rsa)


def bound(alpha):
    return math.log((1 - alpha) / alpha)


def judge(result, cp):
    """(class, corrected result) of an adjudicated result, both from White's side, for a score in cp from White's side."""
    if result == 0:
        return ("wrong", 1 if cp > 0 else -1) if abs(cp) >= WIN_CP else ("confirmed" if abs(cp) <= LEVEL_CP else "uncertain", 0)
    mine = cp * result
    if mine <= LEVEL_CP:
        return "wrong", -result if mine <= -WIN_CP else 0
    return ("confirmed" if mine >= WIN_CP else "uncertain"), result


def verdict(recorded, corrected, alpha):
    for sign, name in ((1, "accepted"), (-1, "rejected")):
        if sign * recorded >= bound(alpha):
            return name if sign * corrected >= bound(2 * alpha) else f"undecided ({name} as recorded, not robust to wrong adjudications)"
    return "undecided"


def read_game(block):
    tag = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', block))
    if tag.get("Result") not in POINTS:
        return None
    g = {"new_white": tag["White"] == "NEW", "result": POINTS[tag["Result"]]}
    if tag.get("Termination") == "adjudication":
        board = chess.pgn.read_game(io.StringIO(block)).end().board()
        g.update(fen=board.fen(), men=len(board.piece_map()))
    return g


def stockfish(job):
    exe, tables, nodes, fens = job
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    p.stdin.write(f"uci\nsetoption name Hash value 64\nsetoption name SyzygyPath value {tables}\n")
    scores = []
    for fen in fens:
        p.stdin.write(f"ucinewgame\nposition fen {fen}\ngo nodes {nodes}\n")
        p.stdin.flush()
        score = None
        for line in p.stdout:
            x = line.split()
            if "score" in x and "lowerbound" not in x and "upperbound" not in x:
                kind, value = x[x.index("score") + 1], int(x[x.index("score") + 2])
                score = value if kind == "cp" else (30_000 if value > 0 else -30_000)
            if x[:1] == ["bestmove"]:
                break
        scores.append(score if fen.split()[1] == "w" else -score)
    p.communicate("quit\n")
    return scores


def search(pool, workers, exe, tables, nodes, games):
    parts = [games[i::workers] for i in range(workers)]
    for part, scores in zip(parts, pool.map(stockfish, [(exe, tables, nodes, [g["fen"] for g in p]) for p in parts])):
        for g, cp in zip(part, scores):
            g["cp"], g["nodes"] = cp, nodes
            g["class"], g["corrected"] = judge(g["result"], cp)


def counts(games, key):
    """Wins, losses and draws of NEW."""
    own = [(g.get(key, g["result"])) * (1 if g["new_white"] else -1) for g in games]
    return own.count(1), own.count(-1), own.count(0)


def self_test():
    assert [judge(1, x) for x in (300, 299, 51, 50, -299, -300)] == [
        ("confirmed", 1), ("uncertain", 1), ("uncertain", 1), ("wrong", 0), ("wrong", 0), ("wrong", -1)]
    assert judge(-1, -300) == ("confirmed", -1) and judge(-1, 0) == ("wrong", 0) and judge(-1, 400) == ("wrong", 1)
    assert [judge(0, x) for x in (50, -51, 299, 300, -300)] == [
        ("confirmed", 0), ("uncertain", 0), ("uncertain", 0), ("wrong", 1), ("wrong", -1)]
    assert round(bound(0.025), 3) == 3.664 and round(bound(0.05), 3) == 2.944
    assert verdict(3.67, 2.95, 0.025) == "accepted" and verdict(3.67, 2.94, 0.025).startswith("undecided (accepted")
    assert verdict(-3.67, -2.95, 0.025) == "rejected" and verdict(-3.67, 9, 0.025).startswith("undecided (rejected")
    assert verdict(3.6, 9, 0.025) == "undecided" == verdict(-3.6, -9, 0.025)
    games = [{"new_white": True, "result": 1, "corrected": 0}, {"new_white": False, "result": 1}, {"new_white": False, "result": 0}]
    assert counts(games, "result") == (1, 1, 1) and counts(games, "corrected") == (0, 1, 2)
    print("self-test ok")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--pgn"), p.add_argument("--stockfish"), p.add_argument("--syzygy"), p.add_argument("--out")
    p.add_argument("--alpha", type=float), p.add_argument("--elo0", type=float, default=0), p.add_argument("--elo1", type=float, default=10)
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if None in (a.pgn, a.stockfish, a.syzygy, a.out, a.alpha):
        p.error("--pgn, --stockfish, --syzygy, --alpha and --out are required")
    text = Path(a.pgn).read_text(encoding="utf-8", errors="replace").replace("\r", "")
    with Pool(a.workers) as pool:
        blocks = [b for b in re.split(r"(?m)^(?=\[Event )", text) if b.strip()]
        games = [{"game": n, **g} for n, g in enumerate(pool.map(read_game, blocks, 100), 1) if g]  # n: position in the PGN
        adjudicated = [g for g in games if "fen" in g]
        with chess.syzygy.open_tablebase(a.syzygy) as tables:
            for g in (g for g in adjudicated if g["men"] <= 5):
                board = chess.Board(g["fen"])
                wdl = tables.probe_wdl(board) * (1 if board.turn else -1)
                g["corrected"] = (wdl == 2) - (wdl == -2)
                g["class"] = "confirmed" if g["corrected"] == g["result"] else "wrong"
        larger = [g for g in adjudicated if g["men"] > 5]
        search(pool, a.workers, a.stockfish, a.syzygy, SCREEN, larger)
        search(pool, a.workers, a.stockfish, a.syzygy, FINAL, [g for g in larger if g["class"] != "confirmed"])
    llr = lambda key: rsa.cutechess_llr(*counts(games, key), a.elo0, a.elo1)
    table = collections.Counter()
    for g in adjudicated:
        side = "draw" if g["result"] == 0 else "NEW" if (g["result"] == 1) == g["new_white"] else "OLD"
        table[f"{side} {'tablebase' if g['men'] <= 5 else 'Stockfish'} {g['class']}"] += 1
    report = {"games": len(games), "adjudicated": len(adjudicated), "alpha": a.alpha, "bound": round(bound(a.alpha), 3),
              "bound_for_corrected": round(bound(2 * a.alpha), 3), "wld_recorded": counts(games, "result"), "wld_corrected": counts(games, "corrected"),
              "llr_recorded": round(llr("result"), 3), "llr_corrected": round(llr("corrected"), 3), "by_winner_method_class": dict(sorted(table.items())),
              "verdict": verdict(llr("result"), llr("corrected"), a.alpha), "not_confirmed": [g for g in adjudicated if g["class"] != "confirmed"]}
    Path(a.out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "not_confirmed"}, indent=1))


if __name__ == "__main__":
    main()
