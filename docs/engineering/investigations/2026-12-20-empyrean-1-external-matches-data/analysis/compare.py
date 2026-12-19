"""The registered analysis of the Empyrean I external matches, as fixed in the run folder's frozen decision record.

    python -I compare.py TOOLS_DIR OUT.json OPPONENT BASELINE.zip CANDIDATE_DIR [OPPONENT BASELINE.zip CANDIDATE_DIR]

TOOLS_DIR holds the launcher's tools (external_assessment.py and what it imports). Per opponent:
- audit() of tools/external_assessment.py, the baselines' own method, on the candidate's PGN and log and on the
  baseline's (W/D/L, score by colour, the score with its pair-based 95 percent interval, Elo);
- the termination classes and the void rule's fault count (time forfeit, rules infraction, abandoned, unterminated);
- the paired difference: per opening (the EPD start position), the candidate's pair score minus the baseline's, in
  points per game, with mean and 1.96 sample standard errors; openings present on one side only are counted.
Over both opponents together: the same paired difference, which the external rule requires to lie above zero.
"""
import collections
import io
import json
import math
import sys
import zipfile
from pathlib import Path

FAULTS = ("time forfeit", "rules infraction", "abandoned", "unterminated")


def vex_points(game):
    white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(game.result)
    if white is None:
        return None
    return white if game.white == "Vex" else 1.0 - white


def pairs(games):
    by = collections.defaultdict(list)
    for g in games:
        by[g.opening].append(g)
    return by


def interval(values):
    n = len(values)
    mean = sum(values) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1)) if n > 1 else 0.0
    se = sd / math.sqrt(n)
    return {"n": n, "mean": round(mean, 4), "sd": round(sd, 4), "se": round(se, 4),
            "low": round(mean - 1.96 * se, 4), "high": round(mean + 1.96 * se, 4)}


def main():
    tools, out = Path(sys.argv[1]).resolve(), sys.argv[2]
    sys.path.insert(0, str(tools))
    import external_assessment as ea
    import match_validation as mv

    rest = sys.argv[3:]
    report, all_diffs = {}, []
    for k in range(0, len(rest), 3):
        opponent, base_zip, cand_dir = rest[k], rest[k + 1], Path(rest[k + 2])
        with zipfile.ZipFile(base_zip) as z:
            base_pgn = z.read("match.pgn").decode("utf-8-sig")
            base_log = z.read("match.log").decode("utf-8-sig")
        cand_pgn = (cand_dir / "match.pgn").read_text(encoding="utf-8-sig")
        cand_log = (cand_dir / "match.log").read_text(encoding="utf-8-sig")
        cand_audit = ea.audit(cand_log, cand_pgn, opponent)
        base_audit = ea.audit(base_log, base_pgn, opponent)
        cg, bg = mv.parse_pgn(cand_pgn), mv.parse_pgn(base_pgn)
        classes = collections.Counter(g.cls for g in cg)
        faults = sum(classes[c] for c in FAULTS)
        cp, bp = pairs(cg), pairs(bg)
        matched = sorted(o for o in set(cp) & set(bp) if len(cp[o]) == 2 and len(bp[o]) == 2)
        diffs = [(sum(vex_points(g) for g in cp[o]) - sum(vex_points(g) for g in bp[o])) / 2 for o in matched]
        all_diffs += diffs
        report[opponent] = {
            "candidate": {k2: cand_audit.get(k2) for k2 in ("valid", "completion", "reasons", "wins", "draws", "losses",
                                                           "pairs", "score", "score_95", "elo", "elo_95", "score_by_colour",
                                                           "pair_points", "exceptions")},
            "baseline": {k2: base_audit.get(k2) for k2 in ("valid", "wins", "draws", "losses", "pairs", "score", "score_95",
                                                          "elo", "elo_95")},
            "termination_classes": dict(classes), "faults": faults, "fault_rule_void": faults > 0.01 * len(cg),
            "games": len(cg),
            "openings": {"candidate": len(cp), "baseline": len(bp), "matched": len(matched),
                         "candidate_only": len(set(cp) - set(bp)), "baseline_only": len(set(bp) - set(cp))},
            "paired_difference_points_per_game": interval(diffs) if diffs else None,
        }
    report["both"] = {"paired_difference_points_per_game": interval(all_diffs) if all_diffs else None}
    if all_diffs:
        report["both"]["rule_above_zero"] = interval(all_diffs)["low"] > 0
    Path(out).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
