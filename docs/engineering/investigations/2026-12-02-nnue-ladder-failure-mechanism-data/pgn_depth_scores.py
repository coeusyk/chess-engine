"""Read-only. Depth, move time and reported score per side from the stored Stage 1 ladder PGNs. Standard library only.

Run from the repository root:

    python3 docs/engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism-data/pgn_depth_scores.py OUT.json

NEW is the NNUE side and OLD is Classical (same jar). The first COLD_GAMES games of each run are the first game of each
engine process (concurrency 6), so they are reported apart from the rest.
"""
import collections
import json
import math
import re
import statistics as st
import sys

BASE = "tools/output/nnue-ladder-stage1-2026-12-02"
ARMS = ("control-e3-repaired", "arm-100000-k62", "arm-100000-k400", "arm-1000000-k62", "arm-1000000-k400")
COLD_GAMES = 6
COMMENT = re.compile(r"\{([+-]?[\d.]+|[+-]?M\d+)/(\d+) ([\d.]+)s[^}]*\}")
BINS = ((-15, -6), (-6, -3), (-3, -1.5), (-1.5, -0.5), (-0.5, 0.5), (0.5, 15))


def parse(path):
    games = []
    for chunk in re.split(r"\n\n(?=\[Event)", open(path, encoding="utf-8").read().strip()):
        headers = dict(re.findall(r'\[(\w+) "([^"]*)"\]', chunk))
        body = chunk.split("\n\n", 1)[1] if "\n\n" in chunk else ""
        plies = []
        for token in re.findall(r"(\{[^}]*\}|[^\s{}]+)", body):
            if token.startswith("{"):
                m = COMMENT.match(token)
                if m and plies:
                    raw = m.group(1)
                    score = (100.0 if not raw.startswith("-") else -100.0) if "M" in raw else float(raw)
                    plies[-1] = (score, int(m.group(2)), float(m.group(3)))
            elif token in ("1-0", "0-1", "1/2-1/2", "*") or re.fullmatch(r"\d+\.(\.\.)?", token):
                continue
            else:
                plies.append(None)
        games.append((headers, plies))
    return games


def by_side(headers, plies):
    white_first = headers["FEN"].split()[1] == "w" if "FEN" in headers else True
    count = {"NEW": 0, "OLD": 0}
    for i, ply in enumerate(plies):
        if ply is None:
            continue
        name = headers["White"] if ((i % 2 == 0) == white_first) else headers["Black"]
        count[name] += 1
        yield name, count[name], ply


def report(path):
    games = parse(path)
    depth = collections.defaultdict(list)
    times = collections.defaultdict(list)
    pairs, cross, nnue_at_cross = [], [], []
    results = collections.Counter()
    for index, (headers, plies) in enumerate(games):
        result, nnue_white = headers["Result"], headers["White"] == "NEW"
        results["D" if result == "1/2-1/2" else ("W" if (result == "1-0") == nnue_white else "L")] += 1
        cold = "first_games" if index < COLD_GAMES else "later_games"
        seq = list(by_side(headers, plies))
        for name, k, (_, d, t) in seq:
            depth[(name, cold, "moves_1_3" if k <= 3 else "moves_4_plus")].append(d)
            times[name].append(t)
        if index < COLD_GAMES:
            continue
        old = [(k, s) for name, k, (s, _, _) in seq if name == "OLD"]
        new = [(k, s) for name, k, (s, _, _) in seq if name == "NEW"]
        first = next((k for j, (k, s) in enumerate(old) if s >= 1.5 and all(s2 >= 1.0 for _, s2 in old[j:j + 6])), None)
        cross.append(first)
        if first is not None:
            seen = [s for k, s in new if k in (first, first + 1)]
            if seen:
                nnue_at_cross.append(seen[0])
        old_by_move = dict(old)
        pairs += [(-old_by_move[k], s) for k, s in new if k in old_by_move and abs(old_by_move[k]) < 15 and abs(s) < 90]
    xs, ys = [p[0] for p in pairs], [p[1] for p in pairs]
    mx, my = st.mean(xs), st.mean(ys)
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    held = [c for c in cross if c is not None]
    return {
        "games": len(games), "nnue_results": dict(results),
        "mean_depth": {f"{name}/{cold}/{part}": round(st.mean(v), 2) for (name, cold, part), v in sorted(depth.items())},
        "median_move_seconds": {name: st.median(v) for name, v in times.items()},
        "classical_reaches_plus_1p5_and_holds": {"games": len(held), "of": len(cross), "median_own_move": st.median(held),
                                                 "quartiles": [round(q, 1) for q in st.quantiles(held, n=4)]},
        "nnue_own_score_at_that_move": {"median": round(st.median(nnue_at_cross), 2),
                                        "share_above_minus_half_pawn": round(sum(1 for s in nnue_at_cross if s > -0.5) / len(nnue_at_cross), 3)},
        "nnue_score_against_classical_score_same_move": {
            "pairs": len(pairs), "slope": round(sxy / sxx, 3), "pearson": round(sxy / math.sqrt(sxx * syy), 3),
            "mean_nnue_score_by_classical_bin": {
                f"{lo} to {hi}": {"pairs": sum(1 for x in xs if lo <= x < hi),
                                  "mean_nnue": round(st.mean([y for x, y in pairs if lo <= x < hi]), 2)}
                for lo, hi in BINS if any(lo <= x < hi for x in xs)}},
    }


def main():
    out = {arm: report(f"{BASE}/{arm}/match.pgn") for arm in ARMS}
    text = json.dumps(out, indent=1)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="ascii") as f:
            f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
