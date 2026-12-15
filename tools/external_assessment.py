"""Offline #414 assessment of one or two external archives. Only the legal PGN replayer runs."""
import argparse
import json
import math
from collections import Counter, defaultdict, deque
from importlib import import_module
from pathlib import Path

import external_match
import match_validation as mv
from pgn_pipeline import archive, summary
from pgn_pipeline.analysis import classify_phase, result_to_white_score

stats = import_module("release-sprt-analyze")


def audit(log, pgn, opponent, expected=100):
    verdict = mv.classify_run(log, pgn, expected_games=expected)
    reasons = list(verdict.reasons)
    exceptions = []
    report = dict(valid=False, completion=verdict.state, reasons=reasons, exceptions=exceptions)
    if verdict.state == mv.INVALID_EVIDENCE:
        return report
    games = mv.parse_pgn(pgn)
    if opponent == "Vex" or any({g.white, g.black} != {"Vex", opponent} for g in games):
        reasons.append("Unexpected player names")
        return report

    flags = Counter()
    for i, g in enumerate(games, 1):
        if g.cls == mv.NORMAL:
            continue
        loser = {"1-0": g.black, "0-1": g.white}.get(g.result)
        exceptions.append(dict(game=i, termination=g.cls, loser=loser))
        if g.cls == mv.TIME_FORFEIT and loser == opponent:
            flags[archive.fen4_of(g.opening)] += 1
        else:
            reasons.append(f"Game {i}: {g.cls} ({loser})")
    if verdict.state != mv.COMPLETE_CAP or reasons:
        return report

    counts, pairs, unpaired, _ = stats.pair_counts(
        (dict(White=g.white, Result=g.result, FEN=g.opening) for g in games), candidate="Vex")
    n, score, variance = stats.moments(pairs, sample_variance=True)
    if unpaired or 2 * n != expected or any(g.opening == "startpos" for g in games):
        reasons.append("Expected distinct EPD openings with one game per colour")
        return report
    margin = 1.96 * math.sqrt(variance / n) if variance else None
    interval = [max(0, score - margin), min(1, score + margin)] if margin else None
    remaining = expected - sum(flags.values())
    points = counts[1] + counts[0.5] / 2 - sum(flags.values())
    colours = Counter()
    for g in games:
        value = result_to_white_score(g.result)
        colours["white" if g.white == "Vex" else "black"] += value if g.white == "Vex" else 1 - value
    report.update(valid=True, score_by_colour={k: v / n for k, v in colours.items()},
                  wins=counts[1], draws=counts[0.5], losses=counts[0], pairs=n,
                  pair_points={str(2 * k): v for k, v in pairs.items()}, score=score, score_95=interval,
                  elo=stats.elo_of(score), elo_95=[stats.elo_of(x) for x in interval] if interval else None,
                  without_opponent_flags=dict(games=remaining, score=points / remaining if remaining else None,
                                              broken_pairs=sum(v == 1 for v in flags.values())))
    return report


def cp(p):
    if p.score_kind == "cp" and p.score_val is not None and abs(p.score_val) < summary.MATE_CP:
        return p.score_val
    return None


def screen(game, suspect=False):
    white = game.white == "Vex"
    row = dict(game=game.game_index, source_sha256=game.source_sha256, start_fen=game.start_fen,
               opponent=game.black if white else game.white, colour="white" if white else "black",
               screen="unresolved")
    if suspect or game.annotation_perspective != "verified_mover_at_ply":
        return dict(row, reason="Unusable score perspective or missing scores")
    run = 0
    for i, p in enumerate(game.plies):
        if (archive.side_to_move(p.fen_before) == "w") == white:
            continue
        value = cp(p)
        run = run + 1 if value is not None and value >= 150 else 0
        if run != 3:
            continue
        # The first of three opponent moves is four plies back. Replay the decision before it.
        if i < 5:
            return dict(row, reason="Lead began before Vex moved")
        before, reply = game.plies[i-5:i-3]
        row.update(ply=before.ply, fen=before.fen_before, played=before.uci,
                   moves=[m.uci for m in game.plies[:i-5]], phase=classify_phase(before.ply, before.piece_count),
                   vex_cp=cp(before), vex_depth=before.depth, vex_seconds=before.time_s,
                   opponent_cp=cp(reply), opponent_depth=reply.depth, opponent_seconds=reply.time_s)
        if cp(before) is None or not before.depth:
            return dict(row, reason="Missing depth or unusable Vex score")
        return dict(row, screen="unseen" if cp(before) > -50 else "seen")
    return dict(row, reason="No three consecutive usable opponent scores at +150 cp")


def select(rows):
    queues = defaultdict(deque)
    for row in sorted(rows, key=lambda r: (r["opponent"], r["game"])):
        if row["screen"] == "unseen":
            queues[row["opponent"]].append(row)
    chosen, openings = [], set()
    while any(queues.values()) and len(chosen) < 30:
        for queue in queues.values():
            while queue and len(chosen) < 30:
                row = queue.popleft()
                key = archive.fen4_of(row["start_fen"])
                if key not in openings:
                    openings.add(key)
                    chosen.append(row)
                    break
    return chosen


def losses(pgn, jar, digest, expected=100):
    games, skipped = archive.parse_replayer_output(
        *archive.run_pgn_replayer(pgn, jar, archive.resolve_java(), timeout=600),
        source_relpath=pgn.name, source_sha256=digest, quarantined=False, quarantine_reasons=())
    if skipped or len(games) != expected or archive.sha256_file(pgn) != digest:
        raise ValueError("Incomplete replay or changed PGN")
    suspect = summary.summarize(games)["perspective_suspect_sources"]
    return [screen(g, g.source_relpath in suspect) for g in games
            if result_to_white_score(g.result) == (0 if g.white == "Vex" else 1)]


BOOK_SHA256 = "2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347"


def stage(pgn, log, provenance, jar, config):
    record = json.loads(provenance.read_text(encoding="utf-8"))
    opponent = record["external_engine"]["id"]
    engine = external_match.find_engine(config, opponent)
    digest = archive.sha256_file(pgn)
    report = audit(log.read_text(encoding="utf-8-sig"), pgn.read_text(encoding="utf-8-sig"), opponent)
    report.update(opponent=opponent, pgn_sha256=digest, log_sha256=archive.sha256_file(log),
                  provenance_sha256=archive.sha256_file(provenance))
    if not report["valid"]:
        return report
    params = record["parameters"]
    report["seed"] = params["seed"]
    if not (record["schema"] == external_match.SCHEMA and record["authoritative"] is True
            and record.get("exit_code") == 0 and record.get("pin_recheck", {}).get("ok") is True
            and record["engines"]["new"]["sha256"] == config["vex"]["sha256"]
            and record["engines"]["old"]["sha256"] == engine["sha256"]
            and record["config_sha256"] == archive.sha256_file(external_match.CONFIG)
            and record["completion"]["state"] == mv.COMPLETE_CAP and record["completion"]["complete_pairs"] == 50
            and params["games"] == 100 and params["tc"] == "10+0.1" and params["concurrency"] == 6
            and params["threads_per_engine"] == 1 and record["opening_book"]
            and record["opening_book"]["sha256"] == BOOK_SHA256):
        report["valid"] = False
        report["reasons"].append("Provenance does not match the registered native match")
        return report
    post = record.get("postprocess", {})
    if not post.get("manifest_sha256"):
        report["diagnostic_error"] = f"Archive verification unavailable: {post.get('error', 'missing light pass')}"
        return report
    manifest = pgn.with_name(pgn.stem + ".postprocess") / "manifest.json"
    try:
        if archive.sha256_file(manifest) != post["manifest_sha256"]:
            raise ValueError("Light pass manifest does not match provenance")
        inputs = json.loads(manifest.read_text(encoding="utf-8"))["inputs"]
        if len(inputs) != 1 or inputs[0]["sha256"] != digest or inputs[0]["quarantined"]:
            raise ValueError("PGN changed or quarantined")
    except (OSError, ValueError, KeyError) as exc:
        report["valid"] = False
        report["reasons"].append(f"Unverified archive: {exc}")
        return report
    try:
        report["positions"] = losses(pgn, jar, digest)
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        report["diagnostic_error"] = str(exc)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vex", type=Path, required=True)
    parser.add_argument("--stage", nargs=3, action="append", required=True, type=Path,
                        metavar=("PGN", "LOG", "PROVENANCE"))
    args = parser.parse_args()
    if len(args.stage) > 2:
        parser.error("Supply one or two stages")
    config = external_match.load_config()
    try:
        external_match.verify_pin("Vex jar", args.vex, config["vex"]["sha256"])
        stages = [stage(*paths, args.vex, config) for paths in args.stage]
    except (external_match.LauncherError, OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    if len(stages) == 2 and all(s["valid"] for s in stages):
        if stages[0]["opponent"] == stages[1]["opponent"] or stages[0]["seed"] == stages[1]["seed"]:
            parser.error("The two stages must use distinct opponents and opening seeds")
    ready = all(s["valid"] and "positions" in s for s in stages)
    chosen = select([r for s in stages for r in s["positions"]]) if ready else []
    print(json.dumps(dict(stages=stages, selected=chosen), indent=2))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
