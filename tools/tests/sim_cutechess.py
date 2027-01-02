#!/usr/bin/env python3
"""Test double for cutechess-cli and for the engine command, used by the tuning loop tests (#410). It plays no chess.

Cute Chess mode (the arguments Cute Chess would get): reads the `--param-overrides` file of each side, takes the true Elo of
each parameter vector from a quadratic model, draws the games of the match from it, and writes a log on stdout and a PGN
at `-pgnout` in the exact shape tools/match_validation.py accepts (it reuses `build` of test_match_validation.py, which
the real fixtures are checked against). Games come in opening pairs with the colours reversed, as `-repeat` makes them.

Engine mode (`--sim-engine` first): what the real engine does with `--param-overrides`: echo the applied map on stderr,
exit 2 on an unknown key, and answer the handshake (`uci`, `isready`) and `quit`.

Environment: SIM_MODEL is the JSON model {"production": {K: int}, "optimum": {K: float}, "radius": {K: int},
"weight": {K: float}, "scale": Elo per unit of weighted squared distance, "draw": 0.33, optionally "range": {K: [min, max]},
the values the simulated engine accepts}. SIM_BREAK = "<srand>:<mode>" damages the match with that -srand: `abandon` (one
disconnect), `short` (no `Finished match`), `crash` (exit status 1), `forfeit` / `forfeit2` (one or two games lost on time),
`illegal` (one illegal move) and `orphan` (an opening whose colour-reversed twin is missing).
SIM_ENGINE = ok | ignore (no echo) | warn (an ignored-parameter warning) | evaluation (the keys belong to Classical) decides how the engine mode behaves.

Segmented SPRT tests (tools/segmented_sprt.py): with `order=sequential` the n-th pair is the n-th line of the -openings file
and its draws depend on the -srand and that line. SIM_EDGE is the true Elo of NEW over OLD (default: from the override
files). SIM_BREAK_SEGMENT = "<text of the -pgnout path>:<mode>[,...]" damages the matches whose PGN path holds that text,
with the modes above, `cut` (half the games and no `Finished match`), `stop` (writes the stop file, waits for SIGINT, then
finishes half way) and `stray` (one opening that is not in the file). Modes combine with "+", for example `cut+illegal`.
"""

import json
import math
import os
import random
import signal
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

KNOWN_KEYS = None  # engine mode accepts the keys of the model


def model():
    return json.loads(os.environ["SIM_MODEL"])


def read_overrides(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            out[key.strip()] = int(value.strip())
    return out


def quad(m, values):
    return sum(m["weight"][k] * ((values[k] - m["optimum"][k]) / m["radius"][k]) ** 2 for k in m["production"])


def true_elo(m, values):
    """True Elo of a parameter vector against production, zero at production."""
    full = dict(m["production"])
    full.update(values)
    return m["scale"] * (quad(m, m["production"]) - quad(m, full))


def engine_main(argv):
    mode = os.environ.get("SIM_ENGINE", "ok")
    if "-version" in argv:
        print('openjdk version "sim"', file=sys.stderr)
        return 0
    if "--param-overrides" in argv and mode != "ignore":
        path = argv[argv.index("--param-overrides") + 1]
        values = read_overrides(path)
        unknown = [k for k in values if k not in model()["production"]]
        if unknown:
            print(f"error: override file line 1: unknown key '{unknown[0]}'", file=sys.stderr)
            return 2
        for key, value in values.items():
            low, high = model().get("range", {}).get(key, (None, None))
            if low is not None and not low <= value <= high:
                print(f"error: override file line 1: value {value} of '{key}' is outside {low}..{high}", file=sys.stderr)
                return 2
        print("info string param-overrides applied: {" + ", ".join(f"{k}={v}" for k, v in values.items()) + "}", file=sys.stderr)
        if mode == "warn":
            print("info string WARNING: CONTEMPT_VALUE has no effect under UCI, use the Contempt option", file=sys.stderr)
        if mode == "evaluation":
            print("info string WARNING: evaluation parameters belong to Classical, which is not the default evaluator", file=sys.stderr)
    answers = {"uci": "option name Hash type spin\noption name Threads type spin\noption name EvalType type combo\nuciok",
               "isready": "readyok"}
    for line in sys.stdin:
        if line.strip() == "quit":
            break
        if line.strip() in answers:
            print(answers[line.strip()], flush=True)
    return 0


def side_values(args):
    """The override map of each engine group, in the order of the groups."""
    out, current = [], None
    for i, token in enumerate(args):
        if token == "-engine":
            current = {}
            out.append(current)
        elif token == "arg=--param-overrides" and current is not None:
            current.update(read_overrides(args[i + 1][4:]))
    return out


def cutechess_main(args):
    if args[:1] == ["--version"]:
        print("Cute Chess simulator")
        return 0
    from test_match_validation import build, DRAW, OPEN_A, OPEN_B
    m = model()
    games_n = int(args[args.index("-games") + 1])
    srand = int(args[args.index("-srand") + 1])
    pgn_out = args[args.index("-pgnout") + 1]
    new_values, old_values = side_values(args)
    edge = true_elo(m, new_values) - true_elo(m, old_values)
    if "SIM_EDGE" in os.environ:  # the segmented SPRT tests have no parameter files, so the edge comes from here
        edge = float(os.environ["SIM_EDGE"])
    p = min(max(1.0 / (1.0 + 10.0 ** (-edge / 400.0)), 0.17), 0.83)
    p_win = p - m.get("draw", 0.33) / 2.0
    p_draw = p_win + m.get("draw", 0.33)
    fens = [OPEN_A, OPEN_B, "rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1",
            "rnbqkbnr/pppppppp/8/8/2P5/8/PP1PPPPP/RNBQKBNR b KQkq - 0 1"]
    # Sequential order (the segmented SPRT): the n-th pair is the n-th line of the -openings file, and its draws depend on
    # the srand and the line, so a replay of a segment gives the same games and two segments never give the same ones.
    sequential = "order=sequential" in args
    book = []
    if sequential:
        book_file = next(a[5:] for a in args if a.startswith("file="))
        book = [line for line in Path(book_file).read_text(encoding="utf-8").splitlines() if line.strip()]
    break_mode = None
    if os.environ.get("SIM_BREAK", "").startswith(f"{srand}:"):
        break_mode = os.environ["SIM_BREAK"].split(":", 1)[1]
    # SIM_BREAK_SEGMENT = "<text of the -pgnout path>:<mode>,..." damages the matches whose PGN path holds that text, for
    # instance "0002-attempt-1:illegal". Modes combine with "+". `cut` ends the match half way with no `Finished match`,
    # `stop` asks for a stop and finishes half way as a stopped Cute Chess does, and `stray` plays one opening that is not
    # in the file.
    for entry in os.environ.get("SIM_BREAK_SEGMENT", "").split(","):
        text, _, mode = entry.partition(":")
        if text and text in pgn_out:
            break_mode = mode
    modes = set((break_mode or "").split("+"))
    games = []
    for pair in range(games_n // 2):
        rng = random.Random(f"{srand}-{book[pair % len(book)]}" if sequential else f"{srand}-{pair}")
        fen = book[pair % len(book)] if sequential else fens[rng.randrange(len(fens))]
        for half in range(2):
            u = rng.random()
            new_result = "W" if u < p_win else "D" if u < p_draw else "L"
            white = "NEW" if half == 0 else "OLD"
            black = "OLD" if half == 0 else "NEW"
            if new_result == "D":
                result, text = "1/2-1/2", DRAW
            elif (new_result == "W") == (white == "NEW"):
                result, text = "1-0", "White mates"
            else:
                result, text = "0-1", "Black mates"
            games.append([2 * pair + half + 1, white, black, result, text, fen, None])
    if "stop" in modes:
        stop_file = Path(pgn_out).with_name("match.log.stop")  # the launcher watches <log path>.stop
        stop_file.write_text("stop requested\n", encoding="utf-8")
        interrupted = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: interrupted.set())
        interrupted.wait(30)
    if modes & {"cut", "stop"}:
        games = games[:max(2, games_n // 4 * 2)]
    if "stray" in modes:
        for index in (-2, -1):
            games[index][5] = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
    if "abandon" in modes:
        number, white, black, _, _, fen, _ = games[-1]
        games[-1] = [number, white, black, "0-1" if white == "NEW" else "1-0", "White disconnects" if white == "NEW" else "Black disconnects", fen, "abandoned"]
    for mode in ("forfeit", "forfeit2", "illegal"):
        if mode in modes:
            # Finished games in the eyes of match_validation: the log text and the PGN termination say how they ended.
            text, term = (("White loses on time", "time forfeit") if mode.startswith("forfeit")
                          else ("White makes an illegal move: e2e5", "rules infraction"))
            for index in range(-2 if mode == "forfeit2" else -1, 0):
                number, white, black, _, _, fen, _ = games[index]
                games[index] = [number, white, black, "0-1", text, fen, term]
    if "orphan" in modes:
        # The last opening is played twice by the same side as White: a game without its colour-reversed twin.
        number, white, black, result, text, fen, term = games[-1]
        games[-1] = [number, games[-2][1], games[-2][2], result, text, fen, term]
    log, pgn = build([tuple(g) for g in games], finished_match=not modes & {"short", "cut"})
    sys.stdout.write(log)
    sys.stdout.flush()
    Path(pgn_out).write_text(pgn, encoding="utf-8")
    return 1 if modes & {"crash", "cut"} else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--sim-engine"]:
        sys.exit(engine_main(sys.argv[2:]))
    sys.exit(cutechess_main(sys.argv[1:]))
