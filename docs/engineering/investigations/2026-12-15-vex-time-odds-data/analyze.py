#!/usr/bin/env python3
"""Validity checks and paired analysis of the time-odds match. Reads files only.

    analyze.py out/match [--pairs 200] [--book assets/noob_3moves.epd]    writes and prints out/match/result.json
    analyze.py --self-test

NEW is the 6+0.06 side. Elo is NEW minus OLD, so a loss from the smaller clock is negative.
Statistic: the mean of the pair scores, sample variance between pairs, normal 95 percent interval converted to Elo.
TIMEDIAG nodes are what UCI reports: they leave out quiescence, and they are pooled per side with no game id.
"""

import argparse
import importlib.util
import json
import math
import pathlib
import re
import statistics
import sys
import tempfile
from collections import Counter

BIN = pathlib.Path(__file__).resolve().parent
CLOCKS = {"NEW": "6+0.06", "OLD": "60+0.6"}
BUDGET = {"NEW": (6.0, 0.06), "OLD": (60.0, 0.6)}
RATIO_BAND = (8.0, 15.0)   # OLD over NEW mean time per move: a setup gate for the smoke pair, only a caveat for the match
MAX_OUTSIDE_SHARE = 0.10   # caveat: share of the NEW side's time per move that is spent outside its search
MAX_TIME_LOSSES = 4        # 1 percent of 400 games
MIN_FREE_MIB = 2048        # lowest acceptable free host memory during play
WARMUP_PAIRS = 6           # sensitivity only: the first 12 games, about two per slot, where the JVMs are still compiling


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), BIN / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


stats = load("release-sprt-analyze")
validation = load("match_validation")


def parse_games(text):
    games = []
    for block in re.split(r"(?m)^(?=\[Event\s)", text):
        tags = dict(re.findall(r'(?m)^\[(\w+) "((?:\\.|[^"\\])*)"\]\s*$', block))
        if not {"White", "Black", "Result", "FEN"} <= tags.keys():
            continue
        body = block.split("\n\n", 1)[1]
        colour = 0 if tags["FEN"].split()[1] == "w" else 1
        sides = (tags["White"], tags["Black"])
        times, depths = {s: [] for s in sides}, {s: [] for s in sides}
        # One entry per move, with "" for a move without a comment, so the side follows the moves and not the comments.
        for i, (_, comment) in enumerate(re.findall(r"(?:\d+\.+\s+)?([^\s{}]+)(?:\s+\{([^}]*)\})?", body)):
            side = sides[(i + colour) % 2]
            seconds = re.search(r"([\d.]+)s(?:,|$)", comment)
            if seconds:
                times[side].append(float(seconds.group(1)))
            depth = re.search(r"/(\d+) ", comment)
            if depth:
                depths[side].append(int(depth.group(1)))
        games.append({"tags": tags, "times": times, "depths": depths})
    return games


def elo_summary(tags):
    counts, pairs, unpaired, cancelled = stats.pair_counts(tags, "NEW")
    out = stats.summarize(pairs, 0.0, 5.0, sample_variance=True)
    out.pop("llr_normal_approximation")
    out.update(wins=counts[1.0], draws=counts[0.5], losses=counts[0.0], pair_scores={str(k): v for k, v in pairs.items()},
               unpaired_games=unpaired, cancelled_games=cancelled)
    return out


def time_diag(path):
    rows = bad = nodes = ms = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []:
        if "TIMEDIAG" not in line:
            continue
        f = dict(re.findall(r"(\w+)=(\S+)", line))
        try:
            last = f["depth_trace"].split(",")[-1]
            total = int(f["aborted_nodes"]) + (0 if last == "-" else int(last.split(":")[2]))
            elapsed = int(f["elapsed_ms"])
        except (KeyError, IndexError, ValueError):
            bad += 1
            continue
        if line.count("TIMEDIAG") != 1:
            bad += 1
            continue
        rows, nodes, ms = rows + 1, nodes + total, ms + elapsed
    return {"searches": rows, "unreadable_lines": bad, "nodes": nodes, "search_seconds": round(ms / 1000.0, 1),
            "nodes_per_search": round(nodes / rows) if rows else None, "nodes_per_second": round(1000 * nodes / ms) if ms else None}


def loser_on_time(tags):
    return None if tags.get("Termination") != "time forfeit" else tags["Black" if tags["Result"] == "1-0" else "White"]


def analyze(log, pgn, book, pairs, diag, pressure, clocks=CLOCKS, budget=BUDGET, band=RATIO_BAND):
    games = parse_games(pgn)
    tags = [g["tags"] for g in games]
    verdict = validation.classify_run(log, pgn, expected_games=2 * pairs)
    uses = Counter(stats.position_key(t["FEN"]) for t in tags)
    wrong_clock = sum(1 for t in tags for colour in ("White", "Black")
                      if t.get(f"{colour}TimeControl", t.get("TimeControl")) != clocks[t[colour]])
    flags = Counter(filter(None, map(loser_on_time, tags)))
    time, move_time = {}, {}
    for side in ("NEW", "OLD"):
        per_game = [g["times"][side] for g in games]
        moves = [t for x in per_game for t in x]
        base, inc = budget[side]
        move_time[side] = statistics.mean(moves)
        time[side] = {"moves": len(moves), "seconds": round(sum(moves), 1), "mean_seconds_per_move": round(move_time[side], 4),
                      "mean_share_of_clock": round(statistics.mean(sum(x) / (base + inc * len(x)) for x in per_game if x), 3),
                      "mean_depth": round(statistics.mean(d for g in games for d in g["depths"][side]), 2)}
    ratio = move_time["OLD"] / move_time["NEW"]
    ram = [x["host_ram_free_mib"] for x in pressure if x.get("host_ram_free_mib") is not None]
    cpu = [x["host_cpu_pct"] for x in pressure if x.get("host_cpu_pct") is not None]

    invalid = []
    if verdict.state != "COMPLETE_CAP":
        invalid.append(f"validator state {verdict.state}")
    if len(uses) != pairs or set(uses.values()) != {2} or verdict.complete_pairs != pairs:
        invalid.append("openings are not all played exactly twice with colours reversed")
    if book is not None and set(uses) - book:
        invalid.append("an opening is not in the pinned book")
    if wrong_clock:
        invalid.append(f"{wrong_clock} clock tags do not match their engine")
    if any(t.get("Termination") in ("rules infraction", "abandoned", "unterminated") for t in tags):
        invalid.append("illegal move, disconnect or unfinished game")
    if any(t.get("Termination") == "adjudication" for t in tags):
        invalid.append("an adjudicated game in a match without adjudication")
    if sum(flags.values()) > MAX_TIME_LOSSES:
        invalid.append(f"{sum(flags.values())} time losses, more than {MAX_TIME_LOSSES}")
    caveats = []
    if not band[0] <= ratio <= band[1]:
        (invalid if pairs == 1 else caveats).append(f"time per move ratio {ratio:.2f} is outside {band}")
    if ram and min(ram) < MIN_FREE_MIB:
        invalid.append(f"free host memory fell to {min(ram):.0f} MiB")

    primary = elo_summary(tags)
    diags = {side: time_diag(path) for side, path in diag.items()}
    for side, d in diags.items():
        moves = time[side]["moves"]
        d["searches_per_move"] = round(d["searches"] / moves, 4)
        if d["searches"]:  # Cute Chess times go to bestmove, the engine times its search: the gap is pipe, scheduling and JVM cost
            outside = (time[side]["seconds"] - d["search_seconds"]) / moves
            d["outside_search_seconds_per_move"] = round(outside, 4)
            if side == "NEW" and outside > MAX_OUTSIDE_SHARE * move_time[side]:
                caveats.append(f"the short side spends {100 * outside / move_time[side]:.0f} percent of its time outside the search")
        if not 0.98 <= d["searches"] / moves <= 1.02:
            caveats.append(f"{side}: {d['searches']} time records for {moves} moves, so its node and overhead figures are partial")
    factors = {"nominal_clock": budget["OLD"][0] / budget["NEW"][0], "measured_time_per_move": ratio}
    if all(d["nodes_per_search"] for d in diags.values()) and diags:
        factors["measured_nodes_per_search"] = diags["OLD"]["nodes_per_search"] / diags["NEW"]["nodes_per_search"]

    def per_doubling(factor):  # loss per doubling, averaged over the whole range; the factor is treated as exact
        doublings = math.log2(factor)
        return {"factor": round(factor, 2), "doublings": round(doublings, 3),
                **{name: None if primary[key] is None else round(-primary[key] / doublings, 1)
                   for name, key in (("loss", "elo"), ("loss_95_low", "elo_95_high"), ("loss_95_high", "elo_95_low"))}}

    flagged = {stats.position_key(t["FEN"]) for t in tags if loser_on_time(t)}
    first = set(list(dict.fromkeys(stats.position_key(t["FEN"]) for t in tags))[:WARMUP_PAIRS])
    return {"schema": "time-odds-result/1", "valid": not invalid, "invalid_reasons": invalid, "caveats": caveats, "elo_new_minus_old": primary,
            "average_loss_per_doubling": {k: per_doubling(v) for k, v in factors.items() if v > 1},
            "clock_use": time, "time_losses": dict(flags), "time_diag": diags,
            "terminations": dict(Counter(t.get("Termination", "normal") for t in tags)),
            "sensitivity": {"without_time_loss_pairs": elo_summary([t for t in tags if stats.position_key(t["FEN"]) not in flagged]),
                            "without_first_pairs": elo_summary([t for t in tags if stats.position_key(t["FEN"]) not in first])},
            "host": {"free_memory_min_mib": min(ram, default=None), "cpu_mean_pct": round(statistics.mean(cpu), 1) if cpu else None,
                     "cpu_max_pct": max(cpu, default=None), "samples": len(pressure)}}


def self_test():
    """Four synthetic games (two openings): NEW scores 0.25 and 0, then one clock tag is swapped and one game is flagged."""
    fens = ("8/8/8/8/8/8/8/K1k5 w - - 0 1", "8/8/8/8/8/8/8/K2k4 w - - 0 1")
    rows = [("NEW", "OLD", "1/2-1/2", fens[0]), ("OLD", "NEW", "1-0", fens[0]), ("NEW", "OLD", "0-1", fens[1]), ("OLD", "NEW", "1-0", fens[1])]
    words = {"1/2-1/2": "Draw by stalemate", "1-0": "White mates", "0-1": "Black mates"}

    def build(swap=False, flag=False):
        pgn, log = "", ""
        for i, (w, b, r, fen) in enumerate(rows):
            clock = {"NEW": "6+0.06", "OLD": "60+0.6"}
            if swap and i == 0:
                clock = {"NEW": "60+0.6", "OLD": "6+0.06"}
            lost = flag and i == 3
            spent = {"NEW": "0.10s", "OLD": "1.1s"}
            pgn += (f'[Event "?"]\n[Round "{i + 1}"]\n[White "{w}"]\n[Black "{b}"]\n[Result "{r}"]\n[FEN "{fen}"]\n'
                    f'[WhiteTimeControl "{clock[w]}"]\n[BlackTimeControl "{clock[b]}"]\n' + ('[Termination "time forfeit"]\n' if lost else "")
                    + f"\n1. Ka2 {{+0.10/9 {spent[w]}}} Kc2 {{0.00/12 {spent[b]}}} {r}\n\n")
            log += f"Started game {i + 1} of 4 ({w} vs {b})\nFinished game {i + 1} ({w} vs {b}): {r} {{{'Black loses on time' if lost else words[r]}}}\n"
        return log + "Score of NEW vs OLD: 0 - 3 - 1  [0.125] 4\nFinished match\n", pgn

    log, pgn = build()
    result = analyze(log, pgn, {stats.position_key(f) for f in fens}, 2, {}, [])
    assert result["valid"], result["invalid_reasons"]
    assert result["elo_new_minus_old"]["score"] == 0.125 and (result["elo_new_minus_old"]["losses"], result["elo_new_minus_old"]["draws"]) == (3, 1)
    assert result["average_loss_per_doubling"]["measured_time_per_move"]["factor"] == 11.0
    assert result["average_loss_per_doubling"]["nominal_clock"]["loss"] == round(400 * math.log10(7) / math.log2(10), 1)
    assert not analyze(*build(swap=True), None, 2, {}, [])["valid"]
    flagged = analyze(*build(flag=True), None, 2, {}, [])
    assert flagged["valid"] and flagged["time_losses"] == {"NEW": 1}
    assert flagged["sensitivity"]["without_time_loss_pairs"]["observations"] == 1
    assert not analyze(log, pgn, None, 2, {}, [{"host_ram_free_mib": 100.0}])["valid"]
    off = analyze(log, pgn, None, 2, {}, [], band=(20.0, 30.0))
    assert off["valid"] and len(off["caveats"]) == 1  # a ratio off the band is a caveat in a match
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "new.txt"
        path.write_text("NOTE: Picked up\n" + "TIMEDIAG aborted_nodes=5 elapsed_ms=80 depth_trace=1:0:10,2:1:95\n" * 4, encoding="utf-8")
        new = analyze(log, pgn, None, 2, {"NEW": path, "OLD": path}, [])
    assert new["time_diag"]["NEW"]["nodes_per_search"] == 100 and new["time_diag"]["NEW"]["searches_per_move"] == 1.0
    assert new["time_diag"]["NEW"]["outside_search_seconds_per_move"] == 0.025 and "outside the search" in new["caveats"][0]
    # Cute Chess writes no comment for a move played without a search: one by each colour, with White and then Black to move first.
    for first, body in (("w", "1. a1 {0.00/9 0.10s} b1 {0.00/12 1.1s} 2. a2 b2 {0.00/12 1.2s} 3. a3 {0.00/9 0.11s} b3 4. a4 {0.00/9 0.12s} b4 {0.00/12 1.3s} 1-0"),
                        ("b", "1... b1 {0.00/12 1.1s} 2. a1 {0.00/9 0.10s} b2 3. a2 {0.00/9 0.11s} b3 {0.00/12 1.2s} 4. a3 b4 {0.00/12 1.3s} 5. a4 {0.00/9 0.12s} 1-0")):
        [game] = parse_games(f'[Event "?"]\n[White "NEW"]\n[Black "OLD"]\n[Result "1-0"]\n[FEN "8/8/8/8/8/8/8/K1k5 {first} - - 0 1"]\n\n{body}\n')
        assert game["times"] == {"NEW": [0.10, 0.11, 0.12], "OLD": [1.1, 1.2, 1.3]}, (first, game["times"])
        assert game["depths"] == {"NEW": [9] * 3, "OLD": [12] * 3}, (first, game["depths"])
    # The smoke pair of 2026-12-17 has three such moves. Each side must have one timed move per engine TIMEDIAG line.
    smoke = BIN.parent / "preserved-smoke-20261217" / "out-smoke"
    games = parse_games((smoke / "match.pgn").read_text(encoding="utf-8"))
    for side, lines in (("NEW", 120), ("OLD", 124)):
        times = [t for g in games for t in g["times"][side]]
        record = time_diag(smoke / f"{side.lower()}.stderr.txt")
        assert len(times) == record["searches"] == lines, (side, len(times), record["searches"])
        assert abs(sum(times) - record["search_seconds"]) < 0.5, (side, sum(times), record["search_seconds"])
    print("self-test passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("stage", nargs="?")
    parser.add_argument("--pairs", type=int, default=200)
    parser.add_argument("--book", default=str(BIN.parent / "assets" / "noob_3moves.epd"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    out = pathlib.Path(args.stage)
    pressure = out / "monitor" / "pressure.jsonl"
    result = analyze((out / "match.log").read_text(encoding="utf-8"), (out / "match.pgn").read_text(encoding="utf-8"),
                     {stats.position_key(line) for line in pathlib.Path(args.book).read_text(encoding="utf-8").splitlines() if line.strip()},
                     args.pairs, {"NEW": out / "new.stderr.txt", "OLD": out / "old.stderr.txt"},
                     [json.loads(line) for line in pressure.read_text(encoding="utf-8").splitlines()] if pressure.is_file() else [])
    text = json.dumps(result, indent=2)
    (out / "result.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
