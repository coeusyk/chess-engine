"""Verdict of the match from its log and PGN. Usage: analyze.py RUN_DIR [GAMES THRESHOLD_ELO] [PGN LOG]. Prints JSON.

Pairs, score and interval come from release-sprt-analyze.py (two colour-reversed games on one opening are one observation, sample
variance, normal approximation), completion and termination classes from match_validation.py.
"""
import collections
import importlib.util
import json
import pathlib
import re
import statistics
import sys

BIN = pathlib.Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), BIN / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


stats, mv = load("release-sprt-analyze"), load("match_validation")
MOVE = re.compile(r"\{([+-]?(?:M?\d+(?:\.\d+)?))/(\d+) ([\d.]+)s[^}]*\}")


def ending(block, cls):
    if cls != mv.NORMAL:
        return cls
    last = re.findall(r"\{[^}]*?, ([^}]*)\}\s*(?:1-0|0-1|1/2-1/2)\s*$", block.strip())
    text = last[0] if last else "normal, no text"
    return re.sub(r"^(White|Black) ", "", text)


def verdict(low, high, threshold):
    if low is not None and low > threshold:
        return "SUCCESS"
    if high is not None and high < threshold:
        return "BELOW TARGET"
    return "INCONCLUSIVE"


def main():
    run = pathlib.Path(sys.argv[1])
    games, threshold = (int(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (400, 100.0)
    pgn_path, log_path = (sys.argv[4], sys.argv[5]) if len(sys.argv) > 5 else (run / "out/match.pgn", run / "out/match.log")
    pgn = pathlib.Path(pgn_path).read_text(encoding="utf-8", errors="replace")
    log = pathlib.Path(log_path).read_text(encoding="utf-8", errors="replace")
    completion = mv.classify_run(log, pgn, expected_games=games)
    res = stats.analyze(log, pgn, 0, 1, 0.05, 0.05, sample_variance=True)
    pair = res["pair_level"]
    blocks = [b for b in re.split(r"(?m)^(?=\[Event\s)", pgn) if b.strip()]
    parsed = mv.parse_pgn(pgn)
    assert len(blocks) == len(parsed)
    ends, faults = collections.Counter(), collections.Counter()
    depth, secs, early = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    plies = []
    for b, g in zip(blocks, parsed):
        ends[ending(b, g.cls)] += 1
        if g.cls != mv.NORMAL:
            faults[f"{g.cls} by {'OLD' if (g.white == 'NEW') == (g.result == '1-0') else 'NEW'}"] += 1
        body = b.split("\n\n", 1)[1]
        stm_white = re.search(r'\[FEN "\S+ (\w)', b).group(1) == "w"
        ms = MOVE.findall(body)
        plies.append(len(ms))
        for i, (_, d, t) in enumerate(ms):
            side = g.white if (i % 2 == 0) == stm_white else g.black
            depth[side].append(int(d)); secs[side].append(float(t))
            if i < 20:
                early[side].append(int(d))
    q = lambda x: dict(moves=len(x), mean=round(statistics.mean(x), 2), p10=sorted(x)[len(x) // 10], median=statistics.median(x), p90=sorted(x)[9 * len(x) // 10])
    out = dict(completion=completion.state, completion_reasons=completion.reasons, games=res["scored_games"], wins=res["wins"], draws=res["draws"],
               losses=res["losses"], complete_pairs=res["completed_pairs"], unpaired=res["unpaired_games"],
               pair_points=res["pair_points_histogram_0_to_2"], score=pair["score"],
               score_95=[stats.score_of(x) if x is not None else None for x in (pair["elo_95_low"], pair["elo_95_high"])],
               elo=pair["elo"], elo_95=[pair["elo_95_low"], pair["elo_95_high"]], log_score_agrees=res["games_reconcile_with_log_score"],
               endings=dict(ends.most_common()), faults=dict(faults),
               white_score_new=statistics.mean({"1-0": 1, "0-1": 0}.get(g.result, 0.5) for g in parsed if g.white == "NEW"),
               black_score_new=statistics.mean(1 - {"1-0": 1, "0-1": 0}.get(g.result, 0.5) for g in parsed if g.black == "NEW"),
               depth={s: q(v) for s, v in depth.items()}, depth_first_10_moves={s: q(v) for s, v in early.items()},
               seconds_per_move={s: round(statistics.mean(v), 4) for s, v in secs.items()}, mean_plies=round(statistics.mean(plies), 1))
    # Approved integrity rule: more than 4 games lost by time, crash or illegal move void the run.
    bad = sum(faults.values())
    valid = completion.state == mv.COMPLETE_CAP and res["completed_pairs"] * 2 == games and not res["unpaired_games"] and bad <= 4
    out["fault_games"] = bad
    out["verdict"] = verdict(*out["elo_95"], threshold) if valid else "VOID"
    json.dump(out, sys.stdout, indent=1)
    print()


assert [verdict(101, 200, 100), verdict(-5, 99, 100), verdict(90, 180, 100), verdict(None, None, 100)] == ["SUCCESS", "BELOW TARGET", "INCONCLUSIVE", "INCONCLUSIVE"]
if __name__ == "__main__":
    main()
