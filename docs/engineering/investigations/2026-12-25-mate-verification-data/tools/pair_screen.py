"""pair_screen.py MATCH.pgn   the pass rule of a bounded screen, with the standard error of the opening pairs

NEW passes when its Elo estimate is not below -1.645 standard errors. Run from the repository root. `--self-test` needs no match.
"""
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "tools"))
import match_validation  # noqa: E402

POINTS = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}


def screen(pgn: str) -> dict:
    games = match_validation.parse_pgn(pgn)
    sides = defaultdict(lambda: ([], []))
    for g in games:
        white = g.white == "NEW"
        sides[g.opening][0 if white else 1].append(POINTS[g.result] if white else 1 - POINTS[g.result])
    pairs = [(a + b) / 2 for x, y in sides.values() for a, b in zip(x, y)]
    if 2 * len(pairs) != len(games):
        raise SystemExit(f"{len(games)} games are not complete opening pairs, the screen has no verdict")
    n, s = len(pairs), sum(pairs) / len(pairs)
    se = math.sqrt(sum((p - s) ** 2 for p in pairs) / (n - 1) / n)
    slope = 400 / math.log(10) / (s * (1 - s))
    elo = 400 * math.log10(s / (1 - s))
    return {"pairs": n, "score": s, "elo": elo, "se": se * slope, "threshold": -1.645 * se * slope,
            "verdict": "PASS" if elo >= -1.645 * se * slope else "FAIL"}


def self_test() -> None:
    def game(i, white, result):
        black = "OLD" if white == "NEW" else "NEW"
        return f'[Event "t"]\n[White "{white}"]\n[Black "{black}"]\n[Result "{result}"]\n[FEN "{i}"]\n\n1. e4 {result}\n'

    # Every opening decides for the same colour: each pair is 1 of 2, so the pairs have no variance at all.
    even = screen("\n".join(game(i, w, "1-0") for i in range(20) for w in ("NEW", "OLD")))
    assert even["score"] == 0.5 and even["se"] == 0 and even["verdict"] == "PASS"
    # NEW loses both games of 12 of 40 pairs and draws the rest: score 0.35, far below the threshold.
    lost = [game(i, w, ("0-1" if w == "NEW" else "1-0") if i < 12 else "1/2-1/2") for i in range(40) for w in ("NEW", "OLD")]
    r = screen("\n".join(lost))
    assert abs(r["score"] - 0.35) < 1e-12 and r["verdict"] == "FAIL"
    print("self-test ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        for k, v in screen(Path(sys.argv[1]).read_text(encoding="utf-8")).items():
            print(k, round(v, 4) if isinstance(v, float) else v)
