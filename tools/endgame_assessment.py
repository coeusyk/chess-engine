"""Does Vex keep and convert known endgame outcomes without tablebases? Plan: docs/engineering/2026-12-15-endgame-proficiency-plan.md

    python endgame_assessment.py --vex VEX.jar --stockfish SF.exe --out NEW_DIR --cache CACHE.jsonl --corpus FILE.epd ...

Needs python-chess. Run it under run_with_monitor.py and the host lock. Vex plays the side to move of every position. The outcome of
a position comes from the Lichess tablebase alone. Stockfish scores are heuristic bands and never count as an outcome.
"""
import argparse
import collections
import csv
import hashlib
import importlib.util
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import position_identity

try:
    import chess
except ImportError:  # the request handling and the classification work without it
    chess = None

ROOT = Path(__file__).resolve().parents[1]
X1 = ROOT / "docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py"
spec = importlib.util.spec_from_file_location("x1", X1)
x1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(x1)

URL = "https://tablebase.lichess.ovh/standard?fen="
TB_PIECES, PLY_CAP, SEARCH_SECONDS = 7, 200, 60
# Vex counts quiescence nodes in its limit and leaves them out of the count it reports. 2,000,000 take about 0.45 seconds.
VEX_NODES, VEX_DEEP_NODES, SF_NODES, SF_BAND_NODES = 2_000_000, 20_000_000, 200_000, (2_000_000, 8_000_000)
VEX_OPTIONS = {"Threads": 1, "Hash": 64, "OwnBook": "false", "SyzygyOnline": "false", "SyzygyPath": "", "Contempt": 0,
               "EvalType": "Classical"}
SF_OPTIONS = {"Threads": 1, "Hash": 64}

# The outcome under the fifty-move rule for the side to move. The service counts the halfmove clock of the FEN. The categories that
# are missing here (maybe-*, syzygy-*, unknown) do not settle the outcome.
OUTCOME = {"win": 1, "cursed-win": 0, "draw": 0, "blessed-loss": 0, "loss": -1}
INVERSE = {"win": "loss", "cursed-win": "blessed-loss", "draw": "draw", "blessed-loss": "cursed-win", "loss": "win",
           "maybe-win": "maybe-loss", "maybe-loss": "maybe-win", "syzygy-win": "syzygy-loss", "syzygy-loss": "syzygy-win",
           "unknown": "unknown"}
WORD = {1: "win", 0: "draw", -1: "loss", None: None}


class Unresolved(Exception):
    pass


class Tablebase:
    """Sequential cached requests. After a 429 it waits the full minute Lichess asks for."""

    def __init__(self, cache, max_requests, end, opener=urllib.request.urlopen, sleep=time.sleep, clock=time.monotonic):
        self.cache, self.max_requests, self.end = Path(cache), max_requests, end
        self.opener, self.sleep, self.clock = opener, sleep, clock
        self.last = None
        self.stats = {"requests": 0, "cache_hits": 0, "failures": 0, "rate_limited": 0, "seconds": 0.0}
        self.known = {}
        if self.cache.exists():
            for line in self.cache.read_text(encoding="ascii").splitlines():
                entry = json.loads(line)
                self.known[entry["fen"]] = entry

    def get(self, fen):
        if fen in self.known:
            self.stats["cache_hits"] += 1
            return self.known[fen]
        for pause in (2, 4, None):
            wait = 0 if self.last is None else max(0, self.last + 1 - self.clock())
            if self.stats["requests"] >= self.max_requests or self.clock() + wait > self.end:
                raise Unresolved("request or time budget used up")
            self.sleep(wait)
            self.stats["requests"] += 1
            started = self.clock()
            try:
                request = urllib.request.Request(URL + urllib.parse.quote(fen), headers={"User-Agent": "endgame-check/1.0"})
                with self.opener(request, timeout=20) as response:
                    return self.store(fen, json.load(response))
            except urllib.error.HTTPError as error:
                self.stats["failures"] += 1
                if error.code == 429:
                    self.stats["rate_limited"] += 1
                    pause = pause and 60
                elif error.code < 500:
                    raise Unresolved(f"tablebase status {error.code}") from error
            except (OSError, ValueError, KeyError):
                self.stats["failures"] += 1
            finally:
                self.last = self.clock()
                self.stats["seconds"] += self.last - started
            if pause:
                if self.clock() + pause > self.end:
                    break
                self.sleep(pause)
        raise Unresolved("tablebase request failed")

    def store(self, fen, data):
        if data["category"] not in INVERSE or any(m["category"] not in INVERSE for m in data["moves"]):
            raise ValueError("unknown category")
        entry = {"fen": fen, "category": data["category"], "dtz": data["dtz"],
                 "moves": [{k: m[k] for k in ("uci", "category", "dtz")} for m in data["moves"]]}
        with self.cache.open("a", encoding="ascii") as f:
            f.write(json.dumps(entry) + "\n")
        self.known[fen] = entry
        return entry


class Engine:
    """One engine process. Every search gets the start position and the moves, so the engine sees repetitions."""

    def __init__(self, argv, options, end):
        self.uci, self.end, self.searches = x1.Uci(argv), end, []
        try:
            sent = self.uci.handshake(options)
            if sent != options:
                raise RuntimeError("options not accepted: " + ", ".join(sorted(set(options) - set(sent))))
        except BaseException:
            self.uci.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.uci.close()

    def search(self, fen, moves, nodes, only=()):
        left = min(SEARCH_SECONDS, self.end - time.monotonic())
        if left <= 0:
            raise Unresolved("time budget used up")
        self.uci.send("position fen " + fen + (" moves " + " ".join(moves) if moves else ""))
        self.uci.send(f"go nodes {nodes}" + (" searchmoves " + " ".join(only) if only else ""))
        lines, best = self.uci.read_until(lambda s: s.startswith("bestmove"), left)
        if best is None:
            raise Unresolved("no bestmove")
        info = next((i for i in reversed([x1.parse_info(s) for s in lines]) if i and "bound" not in i), {})
        result = {"move": best.split()[1], **{k: info.get(k) for k in ("score_kind", "score", "depth", "nodes")}}
        self.searches.append(result)
        return result


def band(scores):
    """Heuristic reference band of a larger position, from (kind, value) scores for the side to move. It is no outcome."""
    values = [(100_000 if v > 0 else -100_000) if kind == "mate" else v for kind, v in scores]
    if any(v is None for v in values):
        return None
    if all(v >= 300 for v in values):
        return "winning"
    return "level" if all(abs(v) <= 50 for v in values) else None


def load(path):
    with open(path, newline="", encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    keys = {}
    for row in rows:
        board = chess.Board(row["fen"])
        if not board.is_valid() or board.is_game_over(claim_draw=True):
            raise ValueError(f"{row['id']}: illegal or finished position")
        if row["goal"] not in ("win", "draw") or not row["origin"]:
            raise ValueError(f"{row['id']}: goal or origin missing")
        row["fen"] = board.fen()
        key = position_identity.canonical_key(" ".join(row["fen"].split()[:4]))
        if key in keys or row["id"] in keys.values():
            raise ValueError(f"{row['id']}: duplicate of {keys.get(key, 'an id')}")
        keys[key] = row["id"]
    return rows, keys


def full_rank(rank):
    """The self-play corpus leaves out the empty squares at the end of the last rank."""
    missing = 8 - sum(int(c) if c.isdigit() else 1 for c in rank)
    return rank + str(missing) if missing else rank


def leaks(keys, corpora):
    """Positions of the set that occur in an EPD corpus, colour-mirrored as well."""
    sizes = {sum(c.isalpha() for c in k.split()[0]) for k in keys}
    found = []
    for path in corpora:
        with open(path, encoding="utf-8") as f:
            for line in f:
                fields = line.split()[:4]
                if len(fields) == 4 and fields[0].count("/") == 7 and sum(c.isalpha() for c in fields[0]) in sizes:
                    fields[0] = "/".join(map(full_rank, fields[0].split("/")))
                    key = position_identity.canonical_key(" ".join(fields))
                    if key in keys:
                        found.append([keys[key], Path(path).name])
    return found


def first_move(entry, uci):
    """Whether a move keeps the outcome of its position, and how many moves do. The category of a move is the opponent's."""
    before = OUTCOME.get(entry["category"])
    after = {m["uci"]: INVERSE[m["category"]] for m in entry["moves"]}
    if before is None or OUTCOME.get(after.get(uci)) is None:
        return {"move": uci, "correct": None}
    best = {m["uci"]: m["dtz"] for m in entry["moves"]}
    return {"move": uci, "correct": OUTCOME[after[uci]] == before, "category": after[uci], "dtz": entry["dtz"],
            "dtz_after": best[uci], "keeping": sum(OUTCOME.get(c) == before for c in after.values()), "legal": len(after)}


def reply(board, entry, stockfish, start, moves):
    """The opponent's move in a position with at most seven pieces: longest resistance when lost, otherwise a test of the draw."""
    if OUTCOME.get(entry["category"]) == -1:
        return entry["moves"][0]["uci"]
    keep = [m["uci"] for m in entry["moves"] if OUTCOME.get(m["category"]) == 0]
    fresh = []
    for uci in keep:
        board.push_uci(uci)
        if not board.is_repetition(2):
            fresh.append(uci)
        board.pop()
    pool = fresh or keep
    return pool[0] if len(pool) == 1 else stockfish.search(start, moves, SF_NODES, pool)["move"]


def play(fen, vex, stockfish, tablebase, cap=PLY_CAP):
    """Play one position out. 'start' is the verified outcome for Vex, or None while no tablebase position was reached."""
    board, moves = chess.Board(fen), []
    hero, start, category, entry = board.turn, None, None, None
    record = {"start": None, "verified_at_ply": None, "moves": moves}

    def done(result, **extra):
        return dict(record, start=WORD[start], result=result, plies=len(moves), final_fen=board.fen(), **extra)

    try:
        while True:
            ending = ("checkmate" if board.is_checkmate() else "stalemate" if board.is_stalemate() else
                      "insufficient material" if board.is_insufficient_material() else
                      "fifty-move rule" if board.halfmove_clock >= 100 else
                      "threefold repetition" if board.is_repetition(3) else None)
            if ending == "checkmate":
                return done("completed win" if board.turn != hero else "unresolved" if start is None else "degraded", ending=ending)
            if ending:
                return done({1: "degraded", 0: "completed draw", None: "unresolved"}[start], ending=ending)
            if len(moves) >= cap:
                return done("unresolved" if start is None else "preserved at the cap", ending="ply cap")
            small = len(board.piece_map()) <= TB_PIECES
            if board.turn == hero:
                if small and start is None:
                    category = tablebase.get(board.fen())["category"]
                    start = OUTCOME.get(category)
                    if start is None:
                        raise Unresolved("category " + category)
                    record["verified_at_ply"] = len(moves)
                    if start == -1:
                        return done("unresolved", ending="lost for Vex when the tablebase was reached")
                move = vex.search(fen, moves, VEX_NODES)["move"]
                if move not in {m.uci() for m in board.legal_moves}:
                    raise Unresolved("illegal move by Vex: " + move)
                board.push_uci(move)
                moves.append(move)
                entry = None
                if len(board.piece_map()) <= TB_PIECES and not board.is_game_over():
                    entry = tablebase.get(board.fen())
                    after = INVERSE[entry["category"]]
                    if OUTCOME.get(after) is None:
                        raise Unresolved("category " + after)
                    if start is None:
                        start, record["verified_at_ply"] = OUTCOME[after], len(moves)
                        if start == -1:
                            return done("unresolved", ending="lost for Vex when the tablebase was reached")
                    elif OUTCOME[after] < start:
                        return done("degraded", ending="outcome changed", move=move, before=category, after=after)
                    elif OUTCOME[after] > start:
                        raise Unresolved("the outcome improved by a move of the side to move")
                    category = after
            else:
                move = reply(board, entry, stockfish, fen, moves) if small else stockfish.search(fen, moves, SF_NODES)["move"]
                if small:
                    category = {m["uci"]: m["category"] for m in entry["moves"]}[move]
                board.push_uci(move)
                moves.append(move)
    except (Unresolved, KeyError, ValueError, OSError) as error:
        return done("unresolved", ending=f"{type(error).__name__}: {error}")


def assess(row, vex_argv, sf_argv, tablebase, end):
    record = {k: row[k] for k in ("id", "family", "goal", "fen")}
    record["tablebase_size"] = len(chess.Board(row["fen"]).piece_map()) <= TB_PIECES
    started = time.monotonic()
    entry = None
    try:
        if record["tablebase_size"]:
            entry = tablebase.get(row["fen"])
            record["reference"] = {"kind": "tablebase", "category": entry["category"], "dtz": entry["dtz"],
                                   "outcome": WORD[OUTCOME.get(entry["category"])]}
        else:
            scores = []
            for nodes in SF_BAND_NODES:
                with Engine(sf_argv, SF_OPTIONS, end) as engine:
                    s = engine.search(row["fen"], [], nodes)
                    scores.append((s["score_kind"], s["score"]))
            record["reference"] = {"kind": "heuristic band", "scores": scores, "band": band(scores)}
        with Engine(vex_argv, VEX_OPTIONS, end) as vex, Engine(sf_argv, SF_OPTIONS, end) as stockfish:
            game_started = time.monotonic()
            record["game"] = play(row["fen"], vex, stockfish, tablebase)
            record["game"]["seconds"] = round(time.monotonic() - game_started, 1)
            record["vex_searches"] = vex.searches
        if entry and record["vex_searches"]:
            record["first_move"] = first_move(entry, record["vex_searches"][0]["move"])
        with Engine(vex_argv, VEX_OPTIONS, end) as vex:
            deep = vex.search(row["fen"], [], VEX_DEEP_NODES)
        record["first_move_deep"] = first_move(entry, deep["move"]) if entry else {"move": deep["move"], "correct": None}
    except (Unresolved, RuntimeError, OSError) as error:
        record["error"] = f"{type(error).__name__}: {error}"
    record.setdefault("game", {"start": None, "result": "unresolved", "ending": record.get("error")})
    record["seconds"] = round(time.monotonic() - started, 1)
    return record


def summarize(records):
    count = collections.Counter
    outcome = lambda r: r.get("reference", {}).get("outcome")  # noqa: E731
    small = [r for r in records if r["tablebase_size"]]
    out = {"positions": len(records), "tablebase_size": len(small),
           "without_verified_outcome": [r["id"] for r in small if not outcome(r)],
           "goal_conflicts": [r["id"] for r in small if outcome(r) not in (None, r["goal"])]}
    for wanted in ("win", "draw", "loss"):  # a position without a verified outcome stays in the group of its goal
        group = [r for r in small if (outcome(r) or r["goal"]) == wanted]
        if group:
            out[wanted] = {"positions": len(group), **count(r["game"]["result"] for r in group)}
    for name in ("first_move", "first_move_deep"):
        out[name] = dict(count({True: "correct", False: "wrong", None: "unresolved"}[r.get(name, {}).get("correct")] for r in small))
    out["larger positions"] = [{"id": r["id"], "goal": r["goal"], "band": r.get("reference", {}).get("band"),
                                "result": r["game"]["result"], "outcome_when_reached": r["game"]["start"]}
                               for r in records if not r["tablebase_size"]]
    families = sorted({r["family"] for r in records})
    out["families"] = {f: dict(count(r["game"]["result"] for r in records if r["family"] == f)) for f in families}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    for name in ("vex", "stockfish", "out", "cache"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--positions", type=Path, default=ROOT / "tools/endgame-positions.csv")
    p.add_argument("--corpus", type=Path, action="append", required=True, help="training corpus the positions must not occur in")
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--max-requests", type=int, default=1500)
    p.add_argument("--eval-file", help="play Vex with this NNUE network (EvalType NNUE, StrictNnue) instead of Classical")
    args = p.parse_args()
    if args.eval_file:
        VEX_OPTIONS.update(EvalType="NNUE", EvalFile=args.eval_file, StrictNnue="true")
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()  # noqa: E731
    pins = json.loads((ROOT / "tools/external-engines.json").read_text(encoding="utf-8"))["engines"]
    if sha(args.stockfish) != next(e["sha256"] for e in pins if e["id"] == "stockfish-19"):
        raise SystemExit("this is not the pinned Stockfish 19")
    started = time.monotonic()
    end = started + args.minutes * 60
    rows, keys = load(args.positions)
    found = leaks(keys, args.corpus)
    if found:
        raise SystemExit(f"positions also in a training corpus: {found}")
    tablebase = Tablebase(args.cache, args.max_requests, end)
    vex_argv = ["java", "--add-modules", "jdk.incubator.vector", "-jar", str(args.vex)]
    for argv, options in ((vex_argv, VEX_OPTIONS), ([str(args.stockfish)], SF_OPTIONS)):
        Engine(argv, options, end).uci.close()  # a missing option or a broken engine ends the run here
    args.out.mkdir(parents=True)  # fails on an existing folder
    records = []
    with (args.out / "results.jsonl").open("w", encoding="ascii") as log:
        for row in rows:
            records.append(assess(row, vex_argv, [str(args.stockfish)], tablebase, end))
            log.write(json.dumps(records[-1]) + "\n")
            log.flush()
            r = records[-1]
            print(r["id"], r["goal"], "|", r.get("first_move", {}).get("correct"), r.get("first_move_deep", {}).get("correct"), "|",
                  r["game"]["result"], "|", r["game"].get("ending"), "|", r["game"].get("plies"), "plies", r["seconds"], "s", flush=True)
    summary = {"vex_sha256": sha(args.vex), "stockfish_sha256": sha(args.stockfish), "positions_sha256": sha(args.positions),
               "corpora_checked": [c.name for c in args.corpus], "vex_options": VEX_OPTIONS, "vex_nodes": VEX_NODES,
               "vex_deep_nodes": VEX_DEEP_NODES, "stockfish_nodes": SF_NODES,
               "seconds": round(time.monotonic() - started, 1), "tablebase": tablebase.stats, **summarize(records)}
    summary["tablebase"]["seconds"] = round(summary["tablebase"]["seconds"], 1)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="ascii")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
