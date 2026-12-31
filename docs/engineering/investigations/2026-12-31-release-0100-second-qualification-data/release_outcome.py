"""release_outcome.py A|B|C MATCH.pgn   the registered outcome of one release match against v0.9.0

The rules are those of section 2 of docs/releases/v0.10.0-readiness-2.md. The estimate and its standard error come from the opening pairs
(pair_screen.py), and both one-sided 95 percent bounds are the estimate minus or plus 1.645 standard errors.
  A  PASS lower bound above 0, FAIL upper bound below 0, otherwise HELD
  B  FAIL upper bound below 0, PASS lower bound above -20, otherwise INCONCLUSIVE
  C  as B with -15
FAIL comes first in B and C: a loss that is shown counts as FAIL also when it is smaller than the margin.
`--self-test` needs no match.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-25-mate-verification-data" / "tools"))
from pair_screen import screen  # noqa: E402

PAIRS = {"A": 1000, "B": 500, "C": 1000}
MARGIN = {"B": 20.0, "C": 15.0}


def outcome(match, elo, se):
    low, high = elo - 1.645 * se, elo + 1.645 * se
    if high < 0:
        return low, high, "FAIL, weaker than v0.9.0" if match == "A" else "FAIL, a loss is shown"
    if match == "A":
        return low, high, "PASS, stronger than v0.9.0" if low > 0 else "HELD, no gain is shown, the owner decides"
    if low > -MARGIN[match]:
        return low, high, f"PASS, a loss of {MARGIN[match]:.0f} Elo or more is excluded"
    return low, high, f"INCONCLUSIVE, no loss is shown and a loss of {MARGIN[match]:.0f} Elo is not excluded"


def self_test():
    # One case on each side of every limit, with the standard errors of the document.
    for match, se, cases in (("A", 5.7, ((9.5, "PASS"), (9.3, "HELD"), (0, "HELD"), (-9.3, "HELD"), (-9.5, "FAIL"))),
                             ("B", 8.6, ((-5.8, "PASS"), (-5.9, "INCONCLUSIVE"), (-14.1, "INCONCLUSIVE"), (-14.2, "FAIL"))),
                             ("C", 5.7, ((-5.6, "PASS"), (-5.7, "INCONCLUSIVE"), (-9.3, "INCONCLUSIVE"), (-9.4, "FAIL"))),
                             ("C", 2.0, ((-4.0, "FAIL"),))):  # both rules hold: the loss is shown, and below the margin
        for elo, want in cases:
            got = outcome(match, elo, se)[2]
            assert got.startswith(want), (match, elo, se, got)
    print("self-test ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
    else:
        name, pgn = sys.argv[1:]
        r = screen(Path(pgn).read_text(encoding="utf-8"))
        if r["pairs"] != PAIRS[name]:
            raise SystemExit(f"match {name} is registered with {PAIRS[name]} pairs and the file has {r['pairs']}: no outcome")
        lower, upper, verdict = outcome(name, r["elo"], r["se"])
        print(f"pairs {r['pairs']}\nscore {r['score']:.4f}\nelo {r['elo']:.2f}\nse {r['se']:.2f}\nlower bound {lower:.2f}\nupper bound {upper:.2f}")
        print(f"MATCH {name}: {verdict}")
