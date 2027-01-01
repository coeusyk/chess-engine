#!/usr/bin/env python3
"""Recomputes the result of a finished SPRT from its PGN and log, without the tools that ran or validated it.

Reads files and plays nothing. Standard library only. It does not import tools/, so that an error there would show as a difference.

  score          wins, losses and draws of NEW, by colour, from the PGN and again from the "Finished game" lines of the log,
                 which are also compared with the PGN game by game
  LLR            the BayesElo model of Cute Chess, for the totals and after every finished game in log order: the first
                 crossing of a bound has to be the last finished game, otherwise the match stopped at the wrong place
  pairs          every opening of a complete pair once with each colour, the five pair results, the pair variance ratio
  Elo            descriptive: all finished games, with an interval of 1.96 standard errors over the complete pairs
  pair LLR       a normal approximation on the pairs. Not registered and not used for the verdict

usage: recompute_match.py --pgn match.pgn --log match.log [--alpha 0.05] [--out OUT.json]
       recompute_match.py --self-test
"""
import argparse
import collections
import json
import math
import re

TAG = re.compile(r'^\[(\w+) "([^"]*)"\]', re.M)
DONE = re.compile(r"^Finished game (\d+) \((\w+) vs \w+\): (\S+) ", re.M)
WHITE = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}


def llr(w, l, d, elo0=0.0, elo1=10.0):
    w, l, d = w + 0.5, l + 0.5, d + 0.5
    n = w + l + d
    pw, pl = w / n, l / n
    draw_elo = 200 * math.log10((1 / pl - 1) * (1 / pw - 1))
    q = 10 ** (-draw_elo / 400)
    scale = 4 * q / (1 + q) ** 2

    def model(elo):
        b = elo / scale
        win = 1 / (1 + 10 ** ((draw_elo - b) / 400))
        loss = 1 / (1 + 10 ** ((draw_elo + b) / 400))
        return win, loss, 1 - win - loss
    return sum(c * math.log(b / a) for c, a, b in zip((w, l, d), model(elo0), model(elo1)))


def elo(score):
    return -400 * math.log10(1 / score - 1) if 0 < score < 1 else math.copysign(math.inf, score - 0.5)


def analyse(pgn, log, alpha):
    bound = math.log((1 - alpha) / alpha)
    games, unfinished, terminations, controls, written = [], 0, collections.Counter(), collections.Counter(), []
    for block in re.split(r"(?m)^(?=\[Event )", pgn):
        tag = dict(TAG.findall(block))
        if not tag:
            continue
        controls[tag.get("TimeControl")] += 1
        written.append((tag["White"], tag["Result"]))
        if tag["Result"] not in WHITE:
            unfinished += 1
            continue
        assert {tag["White"], tag["Black"]} == {"NEW", "OLD"} and " w " in tag["FEN"]
        white = WHITE[tag["Result"]]
        kind = tag.get("Termination", "normal")
        terminations[kind] += 1
        games.append((tag["FEN"], tag["White"], white if tag["White"] == "NEW" else 1 - white))

    def wld(points):
        c = collections.Counter(points)
        return [c[1.0], c[0.0], c[0.5]]
    total = wld(p for _, _, p in games)

    path, crossing, logged = [0, 0, 0], None, []
    entries = {}  # Cute Chess writes the PGN in the order of the game numbers
    for number, white, result in DONE.findall(log):
        entries[int(number)] = (white, result)
        point = WHITE.get(result)
        if point is None:
            continue
        point = point if white == "NEW" else 1 - point
        logged.append(point)
        path[{1.0: 0, 0.0: 1, 0.5: 2}[point]] += 1
        if crossing is None and abs(llr(*path)) >= bound:
            crossing = len(logged)

    openings = collections.defaultdict(list)
    for fen, white, point in games:
        openings[fen].append((white, point))
    pairs = [sum(p for _, p in v) / 2 for v in openings.values() if len(v) == 2 and {w for w, _ in v} == {"NEW", "OLD"}]
    odd = [fen for fen, v in openings.items() if len(v) > 2 or (len(v) == 2 and len({w for w, _ in v}) == 1)]

    n = len(games)
    mean = sum(p for _, _, p in games) / n
    variance = sum((p - mean) ** 2 for _, _, p in games) / (n - 1)
    m = len(pairs)
    pair_mean = sum(pairs) / m
    pair_variance = sum((p - pair_mean) ** 2 for p in pairs) / (m - 1)
    error = math.sqrt(pair_variance / m)
    low, high = pair_mean - 1.96 * error, pair_mean + 1.96 * error
    s0, s1 = 0.5, 1 / (1 + 10 ** (-10 / 400))
    return {
        "games_finished": n, "games_unfinished_in_pgn": unfinished, "wld_new": total,
        "wld_new_as_white": wld(p for _, w, p in games if w == "NEW"),
        "wld_new_as_black": wld(p for _, w, p in games if w == "OLD"),
        "wld_from_log": wld(logged),
        "log_and_pgn_agree_game_by_game": entries == dict(enumerate(written, 1)),
        "score": round(mean, 4), "draw_rate": round(total[2] / n, 4),
        "bound": round(bound, 4), "llr": round(llr(*total), 4),
        "first_crossing_after_finished_game": crossing, "finished_games_after_the_crossing": n - crossing if crossing else None,
        "complete_pairs": m, "games_without_partner": sum(1 for v in openings.values() if len(v) == 1),
        "openings_with_wrong_colours_or_more_than_two_games": len(odd),
        "pair_results_0_to_2_points": [sum(1 for p in pairs if p == k / 4) for k in range(5)],
        "pair_variance_ratio": round(pair_variance / (variance / 2), 4),
        "elo_all_games": round(elo(mean), 1), "score_95_pairs": [round(low, 4), round(high, 4)],
        "elo_95_pairs": [round(elo(low), 1), round(elo(high), 1)],
        "pair_llr_not_registered": round(m * (s1 - s0) * (2 * pair_mean - s0 - s1) / (2 * pair_variance), 3),
        "terminations": dict(terminations), "time_controls": dict(controls),
    }


def self_test():
    assert abs(llr(137, 53, 98) - 3.691) < 0.001  # the match of #562, as Cute Chess and adjudication_check.py gave it
    assert abs(llr(53, 137, 98)) > 3 and llr(53, 137, 98) < 0
    assert abs(elo(0.6458) - 104.3) < 0.2
    print("self-test ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pgn")
    ap.add_argument("--log")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
    else:
        with open(a.pgn, encoding="utf-8") as p, open(a.log, encoding="utf-8") as g:
            text = json.dumps(analyse(p.read(), g.read(), a.alpha), indent=2)
        print(text)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(text + "\n")
