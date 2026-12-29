"""Builds the position sets of PREREGISTRATION.md.

python -I corpus.py REPO OUTDIR FILTER_ENGINE [JOBS]
Needs python-chess. Everything is drawn with one fixed seed.
"""
import collections
import concurrent.futures as cf
import gzip
import random
import subprocess
import sys
import threading
from pathlib import Path

import chess
import chess.engine
import chess.pgn

SEED = 20261229
INV = "docs/engineering/investigations/"
QUALITY = [
    INV + "2026-12-25-mate-verification-data/desktop/run-classical/match.pgn.gz",
    INV + "2026-12-25-mate-verification-data/desktop/run-empyrean/match.pgn.gz",
    INV + "2026-12-15-release-081-qualification-data/ltc-475-20261213/out/match.pgn.gz",
    INV + "2026-12-15-release-081-qualification-data/sprt-475-20261213/out/match.pgn.gz",
]
CALIBRATION = [
    INV + "2026-12-11-eval-candidates-screen-data/470/match.pgn.gz",
    INV + "2026-12-11-eval-candidates-screen-data/472/match.pgn.gz",
    INV + "2026-12-11-eval-candidates-screen-data/475/match.pgn.gz",
]


def key(fen):
    return " ".join(fen.split()[:4])


def one_per_game(path, rng):
    """One position per game, uniform over the plies after the first 16 and before the last 5."""
    out = []
    with gzip.open(path, "rt", errors="replace") as fh:
        while True:
            game = chess.pgn.read_game(fh)
            if game is None:
                return out
            board = game.board()
            fens = []
            for move in game.mainline_moves():
                fens.append(board.fen())
                board.push(move)
            pick = rng.random()
            if len(fens) < 23:
                continue
            ply = 16 + int(pick * (len(fens) - 21))
            b = chess.Board(fens[ply])
            if b.halfmove_clock <= 60 and b.legal_moves.count() >= 2:
                out.append((fens[ply], path.parent.parent.name if path.parent.name == "out" else path.parent.name, ply))


def phase(n):
    return "opening" if n >= 26 else "middlegame" if n >= 14 else "endgame"


def write(path, rows):
    path.write_text("".join("\t".join(map(str, r)) + "\n" for r in rows))


def main():
    repo, out, engine = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    rng = random.Random(SEED)

    bench = (repo / INV / "2026-12-29-node-accounting-audit-data/vex-bench31.fen").read_text().split("\n")
    bench = [f.strip() for f in bench if f.strip()]
    middle = subprocess.run(["git", "-C", str(repo), "show", "archive/lab-base:lab/middle40.fens"],
                            capture_output=True, text=True, check=True).stdout.split("\n")
    middle = [f.strip() for f in middle if f.strip()]
    assert len(bench) == 31 and len(middle) == 40
    bench = [(f"bench{i + 1:02d}", f) for i, f in enumerate(bench)]
    middle = [(f"mid{i + 1:02d}", f) for i, f in enumerate(middle)]
    write(out / "bench31.tsv", bench)
    write(out / "middle40.tsv", middle)

    seen = {key(f) for _, f in bench + middle}
    pool = []
    for rel in QUALITY:
        rows = one_per_game(repo / rel, rng)
        print(rel, len(rows))
        pool += rows
    rng.shuffle(pool)
    fresh = []
    for r in pool:
        if key(r[0]) not in seen:
            seen.add(key(r[0]))
            fresh.append(r)

    local = threading.local()

    def score(row):
        if not hasattr(local, "e"):
            local.e = chess.engine.SimpleEngine.popen_uci(engine)
            local.e.configure({"Threads": 1, "Hash": 16})
            engines.append(local.e)
        info = local.e.analyse(chess.Board(row[0]), chess.engine.Limit(nodes=100_000), game=object())
        return info["score"].relative.score(mate_score=100_000)

    engines = []
    kept, dropped, i = [], 0, 0
    with cf.ThreadPoolExecutor(jobs) as ex:
        while len(kept) < 3000 and i < len(fresh):
            block = fresh[i:i + 300]
            i += 300
            for row, cp in zip(block, ex.map(score, block)):
                if abs(cp) > 300:
                    dropped += 1
                elif len(kept) < 3000:
                    kept.append((*row, cp))
    for e in engines:
        e.quit()
    assert len(kept) == 3000
    print("dropped as decided", dropped, "drawn", i)
    quality = [(f"q{n:04d}", r) for n, r in enumerate(kept)]
    write(out / "quality.tsv", [(i, r[0]) for i, r in quality])
    meta = []
    for n, r in quality:
        pieces = len(chess.Board(r[0]).piece_map())
        meta.append((n, r[1], r[2], pieces, phase(pieces), r[3]))
    write(out / "quality-meta.tsv", meta)
    print(collections.Counter(m[1] for m in meta), collections.Counter(m[4] for m in meta))

    order = [(n, r[0]) for n, r in quality]
    random.Random(SEED + 1).shuffle(order)
    write(out / "growth.tsv", bench + middle + sorted(order[:129]))

    cal = []
    for rel in CALIBRATION:
        cal += one_per_game(repo / rel, rng)
    rng.shuffle(cal)
    rows = []
    for r in cal:
        if key(r[0]) not in seen and len(rows) < 5000:
            seen.add(key(r[0]))
            rows.append((f"c{len(rows):04d}", r[0]))
    print("calibration", len(rows))
    write(out / "calibration.tsv", rows)


if __name__ == "__main__":
    main()
