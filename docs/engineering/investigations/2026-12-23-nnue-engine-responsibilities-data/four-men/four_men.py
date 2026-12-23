"""Does Classical convert endings with four men better than the networks? The measurement of docs/superpowers/plans/2026-12-23-four-man-endings.md.

    python -I four_men.py draw SYZYGY_DIR POSITIONS.tsv [MINIMUM]                draws the 200 positions, MINIMUM 0 without the rule on the distance
    python -I four_men.py check SYZYGY_DIR POSITIONS.tsv LICHESS_CACHE.jsonl     known answers for the judge and the defence, no engine
    python -I four_men.py odds                                                    how the rules behave under assumed rates, no engine
    python -I four_men.py start SYZYGY_DIR JAR H512_S8_A EMPYREAN_1 STOCKFISH     one game outside the set per arm
    python -I four_men.py run SYZYGY_DIR POSITIONS.tsv JAR H512_S8_A EMPYREAN_1 STOCKFISH OUT.jsonl
    python -I four_men.py verdict POSITIONS.tsv OUT.jsonl

Games are played by play() of tools/endgame_assessment.py, the harness of the registered endgame check. New is only the source of the tablebase answers, local files instead of the Lichess service.
"""
import collections
import hashlib
import importlib.util
import json
import math
import random
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import chess
import chess.syzygy

ROOT = Path(__file__).resolve().parents[5]
SEED, NODES, WORKERS, MINUTES = 2026122304, 200_000, 4, 60
WON = {"KQvKR": ("Q", "R"), "KQvKP": ("Q", "P"), "KRvKP": ("R", "P"), "KQPvK": ("QP", ""), "KPPvK": ("PP", ""), "KBPvK": ("BP", "")}
DRAWN = {"KBvKR": ("B", "R"), "KNvKR": ("N", "R")}
ARMS = ("classical", "h512_s8_a", "empyrean-1")
PINS = {"positions": "afe1e21068b90bc3b9792822051ca78e552fbf4d38dd5bf0386d449c6b4dff33", "jar": "4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda",
        "h512_s8_a": "31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585", "empyrean-1": "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8749"}
PER_CLASS = 25
HARD, MIN_DISTANCE = ("KQvKR", "KQvKP", "KRvKP"), 11  # where a piece meets a piece or a pawn, the next step of the win is more than 10 half-moves away


def load_tool():
    sys.path.insert(0, str(ROOT / "tools"))
    spec = importlib.util.spec_from_file_location("endgame_assessment", ROOT / "tools/endgame_assessment.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.VEX_NODES = NODES
    return module


tool = load_tool()


class LocalTables:
    """get(fen) in the form of the harness's Tablebase, from local Syzygy files, with the fifty-move rule and the clock of the FEN.

    A won position counts as won while distance + clock is at most 100. The distance is to the next capture or pawn move and can be one half-move short,
    so a position at exactly 100 may already be a draw. It is then played on, and the rules of the game decide.
    """

    def __init__(self, path):
        self.tables, self.lock = chess.syzygy.open_tablebase(path), threading.Lock()

    def answer(self, board):
        if board.is_checkmate():
            return "loss", 0
        if board.is_stalemate() or board.is_insufficient_material():
            return "draw", 0
        with self.lock:
            wdl, dtz = self.tables.probe_wdl(board), self.tables.probe_dtz(board)
        if wdl == 0:
            return "draw", 0
        kept = abs(wdl) == 2 and abs(dtz) + board.halfmove_clock <= 100
        return ("win" if kept else "cursed-win") if wdl > 0 else ("loss" if kept else "blessed-loss"), dtz

    def get(self, fen):
        board = chess.Board(fen)
        category, dtz = self.answer(board)
        moves = []
        for move in board.legal_moves:
            board.push(move)
            c, d = self.answer(board)
            moves.append({"uci": move.uci(), "category": c, "dtz": d, "clock": board.halfmove_clock})
            board.pop()
        # Best move first for the side to move. The harness plays the first move for a lost side: a draw if there is one, otherwise the move after which
        # the next capture or pawn move comes closest to the fifty-move draw (clock plus distance), which is the longest resistance this rule rewards.
        # A winning side takes a capture or pawn move that keeps the win, otherwise the shortest way to one. Only the known-answer check uses that.
        value = {"loss": 2, "blessed-loss": 1, "draw": 0, "cursed-win": -1, "win": -2}
        moves.sort(key=lambda m: (-value[m["category"]], (m["clock"] and abs(m["dtz"])) if value[m["category"]] > 0 else -m["clock"] - abs(m["dtz"]), m["uci"]))
        return {"fen": fen, "category": category, "dtz": dtz, "moves": moves}


def forms(board):
    """The position with the side to move as White, in all its symmetries: eight without pawns, two with."""
    board = board if board.turn else board.mirror()
    men = [(s, p.symbol()) for s, p in board.piece_map().items()]
    turns = [lambda f, r: (f, r), lambda f, r: (7 - f, r)]
    if not board.pawns:
        turns += [lambda f, r: (f, 7 - r), lambda f, r: (7 - f, 7 - r), lambda f, r: (r, f), lambda f, r: (7 - r, f), lambda f, r: (r, 7 - f), lambda f, r: (7 - r, 7 - f)]
    return [frozenset((t(s % 8, s // 8), p) for s, p in men) for t in turns]


def draw(path, out, minimum=MIN_DISTANCE):
    """Random legal positions with the engine to move. Neither side can capture at once, nobody is in check, and no two of a class share three of their four squares.
    In the classes of HARD the win also has to be worked for. Without that rule most of them are decided by the next move or two."""
    minimum, tables, rng, rows = int(minimum), LocalTables(path), random.Random(SEED), []
    registered = [forms(chess.Board(line.split(",")[3])) for line in (ROOT / "tools/endgame-positions.csv").read_text().splitlines()[1:]]
    for name, (own, other) in {**WON, **DRAWN}.items():
        kept, tried = [], 0
        while len(kept) < PER_CLASS:
            tried += 1
            board = chess.Board(None)
            pieces = [("K", True), ("K", False), *((p, True) for p in own), *((p, False) for p in other)]
            for square, (p, white) in zip(rng.sample(range(64), 4), pieces):
                board.set_piece_at(square, chess.Piece.from_symbol(p if white else p.lower()))
            # The enemy pawn of KQvKP stands on its sixth or seventh rank, which are White's third and second
            if any(chess.square_rank(s) in (0, 7) for s in chess.SquareSet(board.pawns)):
                continue
            if name == "KQvKP" and not all(chess.square_rank(s) <= 2 for s in chess.SquareSet(board.pawns)):
                continue
            other_side = board.copy(stack=False)
            other_side.turn = False
            if not board.is_valid() or not other_side.is_valid() or board.is_game_over() or board.is_check():
                continue
            if any(board.is_capture(m) for m in board.legal_moves) or any(other_side.is_capture(m) for m in other_side.legal_moves):
                continue
            category, dtz = tables.answer(board)
            if category != ("win" if name in WON else "draw") or name in HARD and abs(dtz) < minimum:
                continue
            same = forms(board)
            if any(len(a & same[0]) >= 3 for b in kept for a in forms(b[0])) or any(same[0] in r for r in registered):
                continue
            kept.append((board, dtz))
        for k, (board, dtz) in enumerate(kept):
            board = board.mirror() if k % 2 else board  # the engine has White and Black in turn
            rows.append((f"{name}-{k:02}", name, "win" if name in WON else "draw", abs(dtz), board.fen()))
        print(name, "drawn from", tried, "tries, distance to the next capture or pawn move", sorted(abs(d) for _, d in kept))
    rng.shuffle(rows)  # the order of play
    Path(out).write_text("id\tclass\tgoal\tdtz\tfen\n" + "".join("\t".join(map(str, r)) + "\n" for r in rows), encoding="utf-8")


def positions(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [dict(zip(lines[0].split("\t"), line.split("\t"))) for line in lines[1:]]


class Scripted:
    """Stands in for an engine in the known-answer check. pick(moves, board) chooses from a tablebase answer."""

    def __init__(self, tables, pick):
        self.tables, self.pick = tables, pick

    def search(self, fen, moves, nodes, only=()):
        if only:
            return {"move": only[0]}
        board = chess.Board(fen)
        for m in moves:
            board.push_uci(m)
        return {"move": self.pick(self.tables.get(board.fen())["moves"], board)["uci"]}


def idle(moves, board):
    """Keeps the theoretical win but ignores the clock, always goes the longest way and repeats only when nothing else keeps the win."""
    def repeats(m):
        board.push_uci(m["uci"])
        seen = board.is_repetition(2)
        board.pop()
        return seen
    keep = [m for m in moves if m["category"] in ("loss", "blessed-loss")]
    return max(keep, key=lambda m: (not repeats(m), abs(m["dtz"]), m["uci"]))


PLAYERS = {"perfect": lambda moves, board: moves[0], "idle": idle}


def scripted_game(job):
    path, player, row = job
    tables = LocalTables(path)
    g = tool.play(row["fen"], Scripted(tables, PLAYERS[player]), Scripted(tables, PLAYERS["perfect"]), tables)
    return player, row["class"], g["result"], g.get("after") or g["ending"], g["plies"]


def check(path, table, cache):
    tables, rows = LocalTables(path), positions(table)
    seen = collections.Counter()
    for entry in map(json.loads, open(cache, encoding="ascii")):
        if sum(c.isalpha() for c in entry["fen"].split()[0]) > 5:
            continue
        mine = tables.get(entry["fen"])
        assert mine["category"] == entry["category"] or "maybe" in entry["category"], (entry["fen"], mine["category"], entry["category"])
        theirs = {m["uci"]: m["category"] for m in entry["moves"]}
        assert {m["uci"]: m["category"] for m in mine["moves"]} == theirs or any("maybe" in c for c in theirs.values()), entry["fen"]
        seen[entry["category"]] += 1
        if entry["category"] == "loss" and entry["moves"]:
            ours, best = mine["moves"][0], next(m for m in mine["moves"] if m["uci"] == entry["moves"][0]["uci"])
            assert ours["clock"] + abs(ours["dtz"]) >= best["clock"] + abs(best["dtz"]), entry["fen"]
            seen["defence: the move of Lichess" if ours is best else "defence: another move, equally long" if ours["clock"] + abs(ours["dtz"]) == best["clock"] + abs(best["dtz"]) else "defence: another move, longer by clock plus distance"] += 1
    print("answers equal to Lichess, category and every move:", dict(seen))
    assert len(rows) == 200 and collections.Counter(r["class"] for r in rows) == {c: PER_CLASS for c in (*WON, *DRAWN)}
    keys = [min(sorted(map(str, f)) for f in forms(chess.Board(r["fen"]))) for r in rows]
    assert len({str(k) for k in keys}) == 200
    jobs = [(path, p, r) for p in PLAYERS for r in rows if p == "perfect" or r["goal"] == "win"]
    results, longest = collections.Counter(), collections.Counter()
    with ProcessPoolExecutor(WORKERS) as pool:
        for player, name, result, ending, plies in pool.map(scripted_game, jobs, chunksize=5):
            results[player, name, result, ending] += 1
            longest[player, name] = max(longest[player, name], plies)
    for k, v in sorted(results.items()):
        print("  ", *k, v, "| longest game of the class", longest[k[:2]], "half-moves")
    assert sum(v for (p, c, r, _), v in results.items() if p == "perfect" and c in WON and r == "completed win") == 150
    assert sum(v for (p, c, r, _), v in results.items() if p == "perfect" and c in DRAWN and r in ("completed draw", "preserved at the cap")) == 50
    assert not any(p == "idle" and r == "completed win" for p, _, r, _ in results), "a player who makes no progress must not win"
    assert sum(v for (p, _, _, e), v in results.items() if p == "idle" and e == "cursed-win") >= 50, "the fifty-move rule has to be seen"
    p = sign_test(20, 5)
    assert abs(p - sum(math.comb(25, k) for k in range(20, 26)) / 2**25) < 1e-12 and sign_test(0, 0) == 1.0
    print("known answers ok")


def arms(jar, h512, empyrean):
    base = dict(tool.VEX_OPTIONS)
    return (["java", "--add-modules", "jdk.incubator.vector", "-jar", jar],
            {"classical": base, **{a: base | {"EvalType": "NNUE", "EvalFile": n, "StrictNnue": "true"} for a, n in (("h512_s8_a", h512), ("empyrean-1", empyrean))}})


def start(path, jar, h512, empyrean, stockfish):
    """One drawn game outside the set per arm, rook against rook. Shows that the parts work together and that the arms are three different evaluators."""
    tables, end, scores = LocalTables(path), time.monotonic() + 300, set()
    argv, options = arms(jar, h512, empyrean)
    for arm in ARMS:
        with tool.Engine(argv, options[arm], end) as vex, tool.Engine([stockfish], tool.SF_OPTIONS, end) as tester:
            first = vex.search(chess.STARTING_FEN, [], NODES)
            scores.add((first["score"], first["nodes"]))
            game = tool.play("8/8/3k4/8/2r5/8/4K3/6R1 w - - 0 1", vex, tester, tables)
        print(arm, "start position:", first, "| rook against rook:", game["result"], game["ending"], game["plies"], "half-moves")
        assert game["result"] != "unresolved"
    assert len(scores) == 3, "two arms search alike"


def verify(**files):
    pins = PINS | {"stockfish": next(e["sha256"] for e in json.loads((ROOT / "tools/external-engines.json").read_text(encoding="utf-8"))["engines"] if e["id"] == "stockfish-19")}
    for name, file in files.items():
        if hashlib.sha256(Path(file).read_bytes()).hexdigest() != pins[name]:
            raise SystemExit(f"this is not the registered file: {name}")


def run(path, table, jar, h512, empyrean, stockfish, out):
    verify(**{"positions": table, "jar": jar, "h512_s8_a": h512, "empyrean-1": empyrean, "stockfish": stockfish})
    tables, rows, lock = LocalTables(path), positions(table), threading.Lock()
    argv, options = arms(jar, h512, empyrean)
    started = time.monotonic()
    end = started + MINUTES * 60

    def game(row, arm):
        begun, side = time.monotonic(), "engine"
        try:
            with tool.Engine(argv, options[arm], end) as vex:
                if row["goal"] == "win":
                    played = tool.play(row["fen"], vex, None, tables)
                else:
                    side = "other"
                    with tool.Engine([stockfish], tool.SF_OPTIONS, end) as tester:
                        played = tool.play(row["fen"], vex, tester, tables)
                # The engine moves first, so after an even number of half-moves a fault is its own.
                played |= {"fault": "other" if len(played["moves"]) % 2 else "engine"} if played["result"] == "unresolved" else {}
                return played | {"searches": vex.searches, "seconds": round(time.monotonic() - begun, 2)}
        except Exception as error:  # an engine that does not start is a fault of the game, not the end of the run
            return {"result": "unresolved", "ending": f"{type(error).__name__}: {error}", "fault": side, "moves": [], "searches": [], "seconds": round(time.monotonic() - begun, 2)}

    def trio(row):
        for arm in ARMS:  # one position, all three arms, so an interrupted run stays paired
            for attempt in (1, 2):
                if time.monotonic() >= end:
                    return
                record = {"id": row["id"], "arm": arm, "attempt": attempt, **game(row, arm)}
                with lock, open(out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record) + "\n")
                if record["result"] != "unresolved":
                    break

    if Path(out).exists():
        raise SystemExit("already run")
    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(trio, rows))
    print(f"finished after {time.monotonic() - started:.0f} s")


def odds():
    """How often rules 1, 2 and 3a hold if every position were an independent draw. The easy classes are set to 0.99 for everyone, the three hard ones as listed."""
    rng, n = random.Random(SEED), 4000
    hard = [k in HARD for k in WON]
    for c, h, e in ((0.95, 0.95, 0.95), (0.95, 0.80, 0.90), (0.95, 0.70, 0.85), (0.95, 0.60, 0.80), (0.90, 0.60, 0.80), (0.80, 0.50, 0.70)):
        passed = 0
        for _ in range(n):
            wins = [[[rng.random() < (q if d else 0.99) for _ in range(PER_CLASS)] for d in hard] for q in (c, h, e)]
            total = [sum(map(sum, w)) for w in wins]
            pairs = [(x, y) for a, b in zip(wins[0], wins[1]) for x, y in zip(a, b)]
            passed += (total[0] >= 135 and total[0] - total[1] >= 15 and total[0] >= total[2] and sign_test(pairs.count((True, False)), pairs.count((False, True))) < 0.05
                       and all(sum(wins[0][k]) >= sum(w[k]) - 2 for k in range(len(WON)) for w in wins[1:]))
        print(f"hard classes won: Classical {c:.0%}, h512_s8_a {h:.0%}, Empyrean I {e:.0%}: the rules on wins hold in {passed / n:.1%}")

    print("the same thresholds on the draw without the rule on the distance: 25 of the 150 won positions need more than 5 half-moves, the other 125 are set to 0.99")
    for c, h in ((0.95, 0.60), (0.95, 0.40), (0.95, 0.20)):
        passed = 0
        for _ in range(n):
            pairs = [(rng.random() < (c if k < 25 else 0.99), rng.random() < (h if k < 25 else 0.99)) for k in range(150)]
            a, b = (sum(x) for x in zip(*pairs))
            passed += a >= 135 and a - b >= 15 and sign_test(pairs.count((True, False)), pairs.count((False, True))) < 0.05
        print(f"those 25 won: Classical {c:.0%}, h512_s8_a {h:.0%}: rules 1, 2a and 2b hold in {passed / n:.1%}")


def sign_test(better, worse):
    n = better + worse
    return sum(math.comb(n, k) for k in range(better, n + 1)) / 2**n


def verdict(table, out):
    rows = {r["id"]: r for r in positions(table)}
    last, faults = {}, []
    for r in map(json.loads, open(out, encoding="utf-8")):
        last[r["id"], r["arm"]] = r
        if r["result"] == "unresolved":
            faults.append([r["id"], r["arm"], r["attempt"], r["fault"], r["ending"]])
    # Not finished: never played, stopped by the cap, still waiting for its repeat, or without an answer twice, whatever the reason.
    # Only an illegal move, given twice, counts against the evaluator. A time-out or an engine that does not start can come from the machine.
    unfinished = lambda r: r["result"] == "unresolved" and (r["attempt"] < 2 or "illegal move by Vex" not in r["ending"])  # noqa: E731
    missing = [k for k in ((i, a) for i in rows for a in ARMS) if k not in last or unfinished(last[k])]
    good = {"win": {"completed win"}, "draw": {"completed draw", "preserved at the cap"}}
    ok = {k: r["result"] in good[rows[k[0]]["goal"]] for k, r in last.items()}
    won, drawn = ([i for i, r in rows.items() if r["goal"] == g] for g in ("win", "draw"))
    count = lambda arm, ids: sum(ok.get((i, arm), False) for i in ids)  # noqa: E731
    answer = {"complete": not missing, "missing": len(missing), "faults": faults,
              "won": {a: count(a, won) for a in ARMS}, "drawn": {a: count(a, drawn) for a in ARMS},
              "classes": {c: {a: count(a, [i for i in rows if rows[i]["class"] == c]) for a in ARMS} for c in (*WON, *DRAWN)}}
    for a in ARMS[1:]:
        better = sum(ok.get((i, "classical"), False) and not ok.get((i, a), False) for i in won)
        worse = sum(ok.get((i, a), False) and not ok.get((i, "classical"), False) for i in won)
        answer[f"classical against {a}"] = {"only classical": better, "only the network": worse, "both": count("classical", won) - better, "one-sided p": sign_test(better, worse)}
    failed = collections.defaultdict(collections.Counter)
    for (i, a), r in last.items():
        if not ok[i, a]:
            failed[a][f"{rows[i]['class']}: {r['ending']}" + (f" to {r['after']}" if r.get("after") else "")] += 1
    answer["failures"] = {a: dict(sorted(c.items())) for a, c in failed.items()}
    c, h, e = (answer["won"][a] for a in ARMS)
    answer["rules"] = {
        "1 at least 135 of 150 wins": c >= 135,
        "2a at least 15 more wins than h512_s8_a": c - h >= 15,
        "2b one-sided p below 0.05": answer["classical against h512_s8_a"]["one-sided p"] < 0.05,
        "2c no fewer wins than Empyrean I": c >= e,
        "3a no class of won positions more than 2 below either network": all(answer["classes"][k]["classical"] >= answer["classes"][k][a] - 2 for k in WON for a in ARMS[1:]),
        "3b at most 1 draw fewer than either network, of 50": all(answer["drawn"]["classical"] >= answer["drawn"][a] - 1 for a in ARMS[1:])}
    answer["verdict"] = ("pass" if all(answer["rules"].values()) else "fail") if answer["complete"] else "none, the run is incomplete"
    print(json.dumps(answer, indent=1))


if __name__ == "__main__":
    what, *a = sys.argv[1:]
    {"draw": draw, "check": check, "odds": odds, "start": start, "run": run, "verdict": verdict}[what](*a)
