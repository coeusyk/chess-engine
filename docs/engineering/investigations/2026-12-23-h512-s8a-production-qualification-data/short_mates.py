"""The figures of the short-mate assessment, from saved records only. It searches nothing.

    python -I short_mates.py STAGE1_DIR

1 the reverse futility decision at the defender's first node of each missed mate, per iteration: static score, beta, margin, clearance
2 how often each evaluator misses a mate when the defender has exactly one minor piece and no rook or queen, on the registered positions and on the second set of 2026-12-20

The beta of table 1 is derived, not traced: a later root move is searched with a null window on the iteration's best score, so the defender's beta is minus that score.
The correction history can move the static score by up to 32 centipawns, and an aspiration window can move beta, so a clearance within about 50 of zero is uncertain.
"""
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECOND_SET = HERE.parent / "2026-12-20-empyrean-1-adoption-policies-data/records.zip"
MARGIN, MAX_DEPTH, NULL_DEPTH = 80, 6, 4  # EvalParams.RFP_MARGIN, RFP_MAX_DEPTH, NULL_MOVE_DEPTH_THRESHOLD


def rows(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def found(r):
    return r["kind"] == "mate" and (r["value"] or 0) > 0


def lone_minor(fen):
    """The side that is to be mated (not to move at the root) has one knight or bishop and no rook or queen."""
    board, turn = fen.split()[:2]
    men = "".join(c for c in board if c.isalpha() and c.isupper() != (turn == "w")).upper()
    return not set("QR") & set(men) and men.count("N") + men.count("B") == 1


def decisions(diagnosis, iterations):
    for name, d in diagnosis.items():
        after = d["5_static_scores_for_the_attacker"][1]
        static, classical = -after["network"], -after["classical"]
        print(f"\n{name}: after {after['after']} the defender's static score is {static:+} (network) and {classical:+} (Classical)")
        print("iteration  remaining depth  beta  margin  clearance  null move possible")
        for depth, kind, score, _, _ in iterations[f"{name}|registered"]:
            left = depth - 1
            if left < 1 or left > MAX_DEPTH + 2:
                continue
            beta, margin = -score, MARGIN * left if left <= MAX_DEPTH else None
            clearance = "none, too deep" if margin is None else f"{static - margin - beta:+}"
            print(f"{depth:9} {left:16} {beta:5} {margin or '-':>7} {clearance:>10}  {left >= NULL_DEPTH and static >= beta}")


def classes(label, fens, classical, network):
    for limit in (3, 99):
        for lone in (True, False):
            ids = [i for i, r in classical.items() if r["mate"] and r["mate"] <= limit and lone_minor(fens[i]) == lone]
            c, n = ({i for i in ids if not found(side[i])} for side in (classical, network))
            print(f"{label}, mates in {limit if limit < 99 else 'any number'}, {'lone minor' if lone else 'the rest':10}: {len(ids):5} positions, "
                  f"Classical misses {len(c)}, network misses {len(n)}, only Classical finds {len(n - c)}, only the network finds {len(c - n)}")


def main():
    stage1 = Path(sys.argv[1])
    decisions(*(json.loads((stage1 / n).read_text()) for n in ("diagnosis.json", "iterations.json")))
    print()
    registered = rows((stage1 / "tactics.jsonl").read_text())
    side = {e: {r["id"]: r for r in registered if r["eval"] == e} for e in ("classical", "nnue")}
    classes("registered, h512_s8_a", {r["id"]: r["fen"] for r in registered}, side["classical"], side["nnue"])
    with zipfile.ZipFile(SECOND_SET) as z:
        fens, classical, network = ({r["id"]: r for r in rows(z.read(n).decode())} for n in ("rows-new.jsonl", "new-Classical.jsonl", "new-C.jsonl"))
    classes("second set, Empyrean I", {i: r["fen"] for i, r in fens.items()}, classical, network)


if __name__ == "__main__":
    assert lone_minor("8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1") and not lone_minor("8/8/8/8/8/k7/r7/K6Q w - - 0 1") and not lone_minor("8/8/8/8/8/K7/N7/k7 w - - 0 1")
    main()
