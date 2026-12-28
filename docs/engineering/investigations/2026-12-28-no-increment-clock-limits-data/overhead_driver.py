#!/usr/bin/env python3
"""What a move is charged beyond its limit, at the clocks of a long game without an increment (#601, PR #603).

    python -I overhead_driver.py --jar engine-uci-0.9.0.jar --out run-1
    python -I overhead_driver.py --jar engine-uci-0.9.0.jar --out run-1 --overhead-only      # F, F1 and c, no replay
    python -I overhead_driver.py --thresholds > thresholds.txt          # the decision rule in numbers, no engine

Standard library only. It replays recorded positions with a game history and keeps no score: no engine move is applied
and no game is played. Six streams run at once, each with two engines that take turns, as six games of a match do.
The charge of a move is measured the way Cute Chess 1.5.1 takes it off a clock: from just before "go" is written until
the "bestmove" line is read, in whole milliseconds. The engine runs with -Dvex.time.diagnostics=true, so each search also reports the
limits it applied, the depth it completed and its own elapsed time. That line is written before "bestmove" and so is
part of the charge.

Part A sends fixed clocks and records every answer. Part B keeps both clocks of recorded games at 10+0 and 60+0 for up
to 200 moves a side and counts the sides that run out. --overhead-only is the smallest run that gives the cost of a
move: three of the clocks of part A, no part B and no verdict on #603. The decision rule is in verdict() and in the
study. Only a run on native Windows is qualified.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import multiprocessing
import os
import platform
import random
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
LEVELS = [(600, 0), (450, 0), (300, 0), (150, 0), (80, 0), (40, 0), (33, 0), (400, 50)]   # (clock, increment), ms
CONTROL = (400, 50)                  # 50/100 ms: the archived screens bound what Cute Chess charged at this hard limit
FLOOR_CLOCKS = (450, 300, 150, 80, 40)                                                     # limits 1/5 ms under #603
ONE_MS_CLOCK = 33                                                                          # limits 1/1 ms
OVERHEAD_LEVELS = [(300, 0), (ONE_MS_CLOCK, 0), CONTROL]        # the other clocks of FLOOR_CLOCKS give the same limits
LOWEST_SCALE = 0.75     # the search can multiply the soft limit by this (Searcher, stable best move)
FIRST_PLY = 160                      # part A starts here, so every position is after move 80
REPLAYS = [("10+0", 10_000, 24), ("60+0", 60_000, 18)]                                     # as many games as #601 ran
WARM = [(1650, 150), (300, 150)]     # (clock, searches) per engine before anything is recorded
NETWORK = "nnue/empyrean-1.nnue"
EVALUATORS = [("Classical", [("EvalType", "Classical")]),
              ("Empyrean I", [("EvalType", "NNUE"), ("StrictNnue", "true")])]
FIELDS = ["part", "evaluator", "stream", "game", "ply", "legal", "clock", "inc", "soft", "hard", "charge_us",
          "charge_ms", "engine_ms", "depth", "scored", "bestmove"]
AT = {name: index for index, name in enumerate(FIELDS)}


def load_rules():
    spec = importlib.util.spec_from_file_location("frontier", os.path.join(HERE, "frontier.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def read_positions(path):
    games = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("#"):
                continue
            game, fen, moves, legal = line.rstrip("\n").split("\t")
            games.append((int(game), fen, moves.split(), [int(v) for v in legal.split()]))
    return games


class Engine:
    """One engine process, one command at a time, read by the thread that wrote it. Standard error is merged into
    standard output so that the diagnostic line arrives before "bestmove"."""

    def __init__(self, command, options):
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT)
        self.send("uci")
        self.until(b"uciok")
        for name, value in options:
            self.send("setoption name %s value %s" % (name, value))
        self.ready()

    def send(self, line):
        self.process.stdin.write(line.encode() + b"\n")
        self.process.stdin.flush()

    def until(self, prefix):
        lines = []
        while True:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("the engine ended, exit code %s, last output %r" % (self.process.poll(), lines[-3:]))
            lines.append(line)
            if line.startswith(prefix):
                return lines

    def ready(self):
        self.send("isready")
        self.until(b"readyok")

    def new_game(self):
        self.send("ucinewgame")
        self.ready()

    def search(self, position, wtime, btime, inc):
        """Nanoseconds charged, whether any info line carried a score, the diagnostic fields, and the bestmove."""
        self.send(position)
        go = "go wtime %d btime %d winc %d binc %d" % (wtime, btime, inc, inc)
        start = time.perf_counter_ns()
        self.send(go)
        lines = self.until(b"bestmove")
        nanos = time.perf_counter_ns() - start
        scored, diagnostics = 0, {}
        for line in lines[:-1]:
            tokens = line.split()
            if tokens[:1] == [b"info"] and b"score" in tokens:
                scored = 1
            elif tokens[:1] == [b"TIMEDIAG"]:
                diagnostics = dict(t.split(b"=", 1) for t in tokens[1:] if b"=" in t)
        return nanos, scored, diagnostics, lines[-1].split()[1].decode()

    def close(self):
        try:
            self.send("quit")
            self.process.wait(timeout=10)
        except Exception:
            self.process.kill()


def position(fen, moves, ply):
    return "position fen %s moves %s" % (fen, " ".join(moves[:ply])) if ply else "position fen " + fen


def start_pair(config, games):
    pair = [Engine(config["command"], config["options"]) for _ in range(2)]
    _, fen, moves, _ = games[0]
    for engine in pair:
        engine.new_game()
        for clock, count in config["warm"]:
            for i in range(count):
                engine.search(position(fen, moves, i % len(moves)), clock, clock, 0)
        engine.new_game()
    return pair


def record(config, engine, part, stream, game, ply, clock, inc, other):
    """One search. clock is the clock of the side to move, other the clock of its opponent."""
    number, fen, moves, legal = game
    white = (ply + (fen.split()[1] == "b")) % 2 == 0
    wtime, btime = (clock, other) if white else (other, clock)
    nanos, scored, diagnostics, best = engine.search(position(fen, moves, ply), wtime, btime, inc)
    # A forced move is answered without a search, so it has no diagnostic line.
    limits = [int(diagnostics.get(key, -1)) for key in (b"soft_ms", b"hard_ms", b"elapsed_ms", b"completed_depth")]
    soft, hard, engine_ms, depth = limits
    return [part, config["evaluator"], stream, number, ply, legal[ply], clock, inc, soft, hard, nanos // 1000,
            nanos // 1_000_000, engine_ms, depth, scored, best]


def part_a(job):
    config, stream = job
    games = read_positions(config["positions"])
    games = games[stream::config["streams"]] or games
    schedule = config["levels"] * math.ceil(config["per_clock"] / config["streams"])
    random.Random(config["seed"] * 1000 + stream).shuffle(schedule)
    pair, rows, index, ply = start_pair(config, games), [], 0, FIRST_PLY
    for clock, inc in schedule:
        if ply >= len(games[index % len(games)][2]):
            index, ply = index + 1, FIRST_PLY
            for engine in pair:
                engine.new_game()
        rows.append(record(config, pair[ply % 2], "A", stream, games[index % len(games)], ply, clock, inc, clock))
        ply += 1
    for engine in pair:
        engine.close()
    return rows


def part_b(job):
    """Replays of recorded games with both clocks kept, no increment. A side that runs out is not searched again."""
    config, stream = job
    games = read_positions(config["positions"])
    tasks = [(name, base, k) for name, base, count in config["replays"] for k in range(count)]
    pair, rows, results = start_pair(config, games), [], []
    for name, base, k in tasks[stream::config["streams"]]:
        game = games[k % len(games)]
        clocks, out = [base, base], [None, None]
        for engine in pair:
            engine.new_game()
        for ply in range(min(len(game[2]), 400)):
            side = ply % 2
            if out[side] is not None:
                continue
            row = record(config, pair[side], "B-%s-%d" % (name, k), stream, game, ply, clocks[side], 0,
                         clocks[1 - side])
            rows.append(row)
            if row[AT["charge_ms"]] > clocks[side]:          # Cute Chess forfeits when the charge exceeds the time left
                out[side] = (ply // 2, clocks[side], row[AT["charge_ms"]])
            else:
                clocks[side] -= row[AT["charge_ms"]]
        results.append({"control": name, "replay": k, "game": game[0], "out": out, "clocks_left": clocks})
    for engine in pair:
        engine.close()
    return rows, results


# ------------------------------------------------------------------ analysis
def quantile(values, q):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def mean(values):
    return sum(values) / len(values) if values else 0.0


def figures(rows):
    """F, F1 and c from the rows of part A, forced moves left out."""
    a = [r for r in rows if r[AT["part"]] == "A" and r[AT["legal"]] > 1]
    floor = [r for r in a if r[AT["inc"]] == 0 and r[AT["clock"]] in FLOOR_CLOCKS]
    one = [r for r in a if r[AT["inc"]] == 0 and r[AT["clock"]] == ONE_MS_CLOCK]
    cut = [r[AT["charge_ms"]] - r[AT["hard"]] for r in a
           if (r[AT["clock"]], r[AT["inc"]]) == CONTROL and r[AT["charge_ms"]] >= r[AT["hard"]]]
    return floor, one, cut


def charge_and_error(rows):
    """Mean charge and its standard error, with the recorded games as the independent units and not the moves."""
    if not rows:
        return 0.0, 0.0
    games, centre = {}, mean([r[AT["charge_ms"]] for r in rows])
    for r in rows:
        games[r[AT["game"]]] = games.get(r[AT["game"]], 0.0) + r[AT["charge_ms"]] - centre
    n = len(games)
    return centre, math.sqrt(sum(v * v for v in games.values()) * n / (n - 1)) / len(rows) if n > 1 else 0.0


def survives(rules, base, floor_charge, above, soft_use):
    """200 moves of one side's clock under #603. A move at a soft limit of 1 ms and a hard limit of 5 ms or less costs
    floor_charge, any other move its soft or hard limit plus above."""
    clock = float(base)
    for played in range(rules.GAME):
        soft, hard = rules.pr603(int(clock), 0, played)
        clock -= floor_charge if soft == 1 and hard <= 5 else (soft if soft_use else hard) + above
        if clock < 0:
            return False
    return True


def largest_floor_charge(rules, above, soft_use):
    """The largest charge per move at the 1/5 ms limits with which #603 plays 200 moves at 10+0 and 60+0."""
    tenths = 0
    while tenths < 1000 and all(survives(rules, base, (tenths + 1) / 10, above, soft_use) for _, base, _ in REPLAYS):
        tenths += 1
    return tenths / 10


def any_rule_plays(rules, base, cheapest, above):
    """Bound over every rule that changes limits only where a floor of develop acted, the constraint of #601. There a
    move costs the cheapest charge, elsewhere LOWEST_SCALE times develop's soft limit plus above, all in whole ms. A move
    that ends earlier still (forced, or a mate found) is not counted. The reachable clocks before a move are a set of
    single values plus every value from 0 to top."""
    points, top = {base}, -1
    for played in range(rules.GAME):
        next_points, next_top = set(), -1
        for clock in points | set(range(top + 1)):
            if any(rules.floors_acted(clock, 0, played)):
                next_top = max(next_top, clock - cheapest)
            else:
                left = clock - int(rules.develop(clock, 0, played)[rules.SOFT] * LOWEST_SCALE) - above
                if left >= 0:
                    next_points.add(left)
        points, top = next_points, next_top
        if not points and top < 0:
            return False
    return True


BOUND = {}      # any_rule_plays by its arguments, which are whole ms and repeat


def shorter_limits(rules, one_ms_charge, above):
    """For a host on which #603 fails: 'can', 'none' or 'not settled'."""
    rule = rules.one_ms(False)            # 1 ms for each limit that a floor of develop raised; the other limits stay

    def plays_all(base):
        clock = float(base)
        for played in range(rules.GAME):
            soft, hard = rule(int(clock), 0, played)
            clock -= one_ms_charge if (soft, hard) == (1, 1) else hard + above
            if clock < 0:
                return False
        return True

    if all(plays_all(base) for _, base, _ in REPLAYS):
        return "can"
    # The bound over all rules, taken generously: both costs rounded down, and no move cheaper than a 1 ms move was.
    costs = max(1, int(one_ms_charge)), max(0, int(above))
    for _, base, _ in REPLAYS:
        if (base, *costs) not in BOUND:
            BOUND[(base, *costs)] = any_rule_plays(rules, base, *costs)
    return "not settled" if all(BOUND[(base, *costs)] for _, base, _ in REPLAYS) else "none"


def verdict(rules, floor_charge, one_charge, above, low, high, results):
    """The decision rule, fixed before any native number exists. Returns the outcome and why."""
    if not results:
        return "open", "no replay was run"
    lost = [r for r in results if any(r["out"])]
    if not lost:
        if floor_charge <= high:
            return "#603 as it is can pass", "F is %.1f ms or less and no side ran out in any replay" % high
        # The model charges a move above the floors its soft limit at least, and the engine can stop earlier.
        return "not settled for #603", "no side ran out in any replay but F is above %.1f ms" % high
    reason = "a side ran out in a replay"
    text = {"can": "#603 is not safe on this host, a rule with shorter limits can pass (1 ms for each limit that an old "
                   "floor raised plays 200 moves at these charges)",
            "none": "#603 is not safe on this host, and in the model no rule that keeps the constraints of #601 plays 200 "
                    "moves unless some of them end early (forced moves and mates found are not counted)",
            "not settled": "#603 is not safe on this host, and this run does not settle whether another rule can pass"}
    return text[shorter_limits(rules, one_charge, above)], reason


def settled_verdict(rules, floor_charge, one_charge, aboves, results):
    """An outcome stands only if it holds at every value of c given, and for F and F1 anywhere within two standard errors."""
    found = {}
    for above in aboves:
        low, high = largest_floor_charge(rules, above, False), largest_floor_charge(rules, above, True)
        for floor in {floor_charge[0] + k * 2 * floor_charge[1] for k in (-1, 0, 1)}:
            for one in {one_charge[0] + k * 2 * one_charge[1] for k in (-1, 0, 1)}:
                outcome, reason = verdict(rules, floor, one, above, low, high, results)
                found.setdefault(outcome, reason)
    if len(found) == 1:
        return "VERDICT: %s, because %s." % next(iter(found.items()))
    return "VERDICT: not settled, because the outcome depends on c or on the sampling error: " + " / ".join(sorted(found))


def summarise(rules, rows, results, levels):
    out = []
    a = [r for r in rows if r[AT["part"]] == "A"]
    out.append("Part A. Charge in ms by clock. Limits as the engine reported them.")
    out.append("clock inc soft hard     n  mean   p50   p99   max  >hard+50  forced  no depth  unscored")
    foreign = []
    for level in levels:
        chosen = [r for r in a if (r[AT["clock"]], r[AT["inc"]]) == level]
        searched = [r for r in chosen if r[AT["legal"]] > 1]
        limits = [(r[AT["soft"]], r[AT["hard"]]) for r in searched]
        soft, hard = max(set(limits), key=limits.count)
        if (soft, hard) != rules.pr603(level[0], level[1], 100):
            foreign.append(level)
        charge = [r[AT["charge_ms"]] for r in searched]
        out.append("%5d %3d %4d %4d %5d %5.1f %5d %5d %5d %9d %7d %9d %9d" % (
            level[0], level[1], soft, hard, len(searched), mean(charge), quantile(charge, 0.5),
            quantile(charge, 0.99), max(charge), sum(c > hard + 50 for c in charge), len(chosen) - len(searched),
            sum(r[AT["depth"]] == 0 for r in searched), sum(r[AT["scored"]] == 0 for r in searched)))
    floor, one, cut = figures(rows)
    floor_charge, one_charge, above = charge_and_error(floor), charge_and_error(one), mean(cut)
    low, high = largest_floor_charge(rules, above, False), largest_floor_charge(rules, above, True)
    out.append("F, mean charge at 1/5 ms limits: %.2f ms, standard error over games %.2f, over %d moves" % (*floor_charge, len(floor)))
    out.append("F1, mean charge at 1/1 ms limits: %.2f ms, standard error over games %.2f, over %d moves" % (*one_charge, len(one)))
    for label, lowest, highest in (("160 to 399", 160, 399), ("400 and more", 400, 10**9)):
        some = [r for r in floor if lowest <= r[AT["ply"]] <= highest]
        out.append("  at 1/5 ms limits after %s plies of history: %.2f ms over %d moves, of which outside the engine's own time %.2f"
                   % (label, mean([r[AT["charge_ms"]] for r in some]), len(some),
                      mean([r[AT["charge_us"]] / 1000 - r[AT["engine_ms"]] for r in some])))
    out.append("c, mean charge beyond the hard limit of 100 ms (control answers that reached it): %.2f ms over %d moves, "
               "of which %d were more than 5 ms beyond (Cute Chess in the archived screens: 0 of 3,620)"
               % (above, len(cut), sum(v > 5 for v in cut)))
    if len(cut) < 100:
        out.append("Fewer than 100 control answers reached the limit: c is not established by this run.")
    out.append("largest F with which #603 plays 200 moves at 10+0 and 60+0: %.1f ms if moves above the floors use their "
               "hard limit, %.1f ms if they use their soft limit" % (low, high))
    b = [r for r in rows if r[AT["part"]] != "A"]
    if b:
        out.append("Part B. Both clocks kept, no increment. Answers with more than one legal move, by clock before them:")
        for label, lowest, highest in (("below 40 ms", 0, 39), ("40 to 600 ms", 40, 600), ("above 600 ms", 601, 10**9)):
            chosen = [r for r in b if r[AT["legal"]] > 1 and lowest <= r[AT["clock"]] <= highest]
            out.append("  %-13s %6d answers, mean charge %5.1f ms, no depth completed %d, unscored %d"
                       % (label, len(chosen), mean([r[AT["charge_ms"]] for r in chosen]),
                          sum(r[AT["depth"]] == 0 for r in chosen), sum(r[AT["scored"]] == 0 for r in chosen)))
        for name, _, count in REPLAYS:
            these = [r for r in results if r["control"] == name]
            sides = [o for r in these for o in r["out"] if o]
            out.append("  %s: a side ran out in %d of %d replays; (move, clock, charge) %s"
                       % (name, sum(any(r["out"]) for r in these), len(these), sorted(sides)))
    if foreign:
        out.append("The limits are not those of #603 at %s: no verdict." % foreign)
    elif not results:
        out.append("No verdict: no replay was run (--overhead-only). See thresholds.txt for what F, F1 and c allow.")
    else:
        # c unknown: every tenth of a ms from 0 to 5 is tried, since the outcome is not monotonic in c. A c above 5 is not covered.
        out.append(settled_verdict(rules, floor_charge, one_charge,
                                   [above] if len(cut) >= 100 else [k / 10 for k in range(51)], results))
        out.append("This is not criterion 3 of #601, which needs the measurement of #601 again, with lag. One side that runs out "
                   "in one replay decides against #603, also when a stall of the host caused it.")
    return out


def thresholds(rules):
    """The charges at which the outcomes of verdict() change. Computed from the model, nothing is measured."""
    print("Charge per move in ms. c is the charge beyond a hard limit of 100 ms, F the mean charge at limits of 1/5 ms,")
    print("F1 at 1/1 ms. #603 is checked at 10+0 and 60+0 over 200 moves.")
    print("A move above the floors costs its hard or soft limit plus c. The last column charges it %.2f of its soft limit,"
          % LOWEST_SCALE)
    print("the lowest the stability scale allows.")
    print("c   #603 plays 200: F up to      1 ms rule plays 200   no rule can:")
    print("    hard use    soft use         F1 up to              F1 from")
    for c in range(6):
        tenths = 0
        while shorter_limits(rules, (tenths + 1) / 10, c) == "can":
            tenths += 1
        none = 1
        while shorter_limits(rules, none, c) != "none":
            none += 1
        print("%d   %8.1f    %8.1f         %8.1f              %7d" % (
            c, largest_floor_charge(rules, c, False), largest_floor_charge(rules, c, True), tenths / 10, none))


# ------------------------------------------------------------------ driver calibration
def stub():
    """An engine that answers at once, to measure what the driver and the pipes cost by themselves."""
    for line in sys.stdin.buffer:
        word = line.split()[0] if line.split() else b""
        reply = {b"uci": b"uciok\n", b"isready": b"readyok\n",
                 b"go": b"info depth 1 score cp 0 pv a2a3\nTIMEDIAG completed_depth=1 elapsed_ms=0 soft_ms=1 hard_ms=1\n"
                        b"bestmove a2a3\n"}.get(word)
        if reply:
            sys.stdout.buffer.write(reply)
            sys.stdout.buffer.flush()
        if word == b"quit":
            break


def calibrate(count):
    engine = Engine([sys.executable, os.path.abspath(__file__), "--stub-engine"], [])
    values = [engine.search("position startpos", 1000, 1000, 0)[0] / 1e6 for _ in range(count)]
    engine.close()
    return "driver with a stub engine, %d searches, ms: median %.3f, p99 %.3f, max %.3f" % (
        count, quantile(values, 0.5), quantile(values, 0.99), max(values))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jar", help="packaged engine jar with the bundled network (PR #603 head for the verdict)")
    parser.add_argument("--out", help="new folder for records.tsv, replays.json and summary.txt")
    parser.add_argument("--java", default="java")
    parser.add_argument("--positions", default=os.path.join(HERE, "overhead-positions.tsv"))
    parser.add_argument("--streams", type=int, default=6)
    parser.add_argument("--per-clock", type=int, default=3000, help="part A searches per clock and evaluator")
    parser.add_argument("--warm", type=int, default=150, help="warm-up searches per engine at each warm-up clock")
    parser.add_argument("--replays", type=int, default=None, help="override the number of replays per control")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--classical-only", action="store_true", help="for a jar without the network")
    parser.add_argument("--overhead-only", action="store_true", help="three clocks of part A only, no part B")
    parser.add_argument("--thresholds", action="store_true", help="print the decision rule in numbers and stop")
    parser.add_argument("--stub-engine", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stub_engine:
        return stub()
    if args.thresholds:
        return thresholds(load_rules())
    if not args.jar or not args.out:
        parser.error("--jar and --out are required")
    evaluators = EVALUATORS[:1] if args.classical_only else EVALUATORS
    with zipfile.ZipFile(args.jar) as jar:
        if not args.classical_only and NETWORK not in jar.namelist():
            parser.error("the jar holds no %s: build it with -Dvex.networkDir, or pass --classical-only" % NETWORK)
    os.makedirs(args.out)                                   # fails on an existing folder, so no run is overwritten
    java = subprocess.run([args.java, "-version"], capture_output=True, text=True).stderr.splitlines()
    out = ["host: %s %s, %s, %s logical CPUs, python %s" % (platform.system(), platform.release(), platform.machine(),
                                                             os.cpu_count(), platform.python_version()),
           "java: " + " | ".join(line for line in java if " version " in line),
           "jar sha256 " + sha256(args.jar),
           "positions sha256 " + sha256(args.positions),
           "streams %d, part A searches per clock %d, seed %d" % (args.streams, args.per_clock, args.seed)]
    if platform.system() != "Windows":
        out.append("NOT A QUALIFIED RUN: not native Windows. No figure below answers the question.")
    out.append(calibrate(2000))
    command = [args.java, "-Dvex.time.diagnostics=true", "--add-modules", "jdk.incubator.vector", "-jar",
               os.path.abspath(args.jar)]
    options = [("Threads", 1), ("Hash", 16), ("PawnHashSize", 1), ("MultiPV", 1), ("Contempt", 0),
               ("OwnBook", "false"), ("SyzygyOnline", "false")]
    rules, all_results = load_rules(), {}
    levels = OVERHEAD_LEVELS if args.overhead_only else LEVELS
    pool = multiprocessing.get_context("spawn").Pool(args.streams)
    with open(os.path.join(args.out, "records.tsv"), "w", encoding="utf-8", newline="\n") as records:
        records.write("\t".join(FIELDS) + "\n")
        for name, extra in evaluators:
            config = {"evaluator": name, "command": command, "options": options + extra, "positions": args.positions,
                      "streams": args.streams, "per_clock": args.per_clock, "seed": args.seed, "levels": levels,
                      "warm": [(clock, min(count, args.warm)) for clock, count in WARM],
                      "replays": [(n, b, args.replays or count) for n, b, count in REPLAYS]}
            jobs = [(config, stream) for stream in range(args.streams)]
            began = time.monotonic()
            rows = [row for part in pool.map(part_a, jobs, chunksize=1) for row in part]
            results = []
            if not args.overhead_only:
                for more, found in pool.map(part_b, jobs, chunksize=1):
                    rows += more
                    results += found
            records.writelines("\t".join(str(v) for v in row) + "\n" for row in rows)
            all_results[name] = results
            out.append("\n== %s (%.0f s)" % (name, time.monotonic() - began))
            out += summarise(rules, rows, results, levels)
    pool.close()
    pool.join()
    with open(os.path.join(args.out, "replays.json"), "w", encoding="utf-8", newline="\n") as handle:
        json.dump(all_results, handle, indent=1)
    text = "\n".join(out) + "\n"
    with open(os.path.join(args.out, "summary.txt"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print(text)


if __name__ == "__main__":
    main()
