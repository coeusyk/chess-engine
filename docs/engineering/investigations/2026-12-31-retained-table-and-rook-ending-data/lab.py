"""Bench for the four endgame failures of v0.10.0. Every search is limited by nodes, so the host's load changes nothing.

Run it through run.sh, which allows two engine processes at a time, with the environment of the qualification (RUN):

    lab.py replay  ID EVAL old|new                 repeat a recorded game search by search and compare
    lab.py game    ID EVAL JAR [--off a,b]         play the corpus position against the tablebase, as the check does
    lab.py many    SET JAR [--off a,b] [--n N]     play N random won positions of one material class, local tables only
    lab.py quality SET JAR [--off a,b] [--n N]     one search from an empty table on N positions, against the exact best move
    lab.py search  FEN JAR [--off a,b] [--nodes N] [--moves "..."] [--only "..."] [--net]    one search, all its lines

JAR is a name in jars/ (old, new or a commit). EVAL is classical or network.
"""
import argparse
import collections
import json
import os
import random
import sys
import time
from pathlib import Path

import chess
import chess.syzygy

HERE, RUN = Path(__file__).resolve().parent, Path(os.environ["RUN"])
sys.dont_write_bytecode = True  # the run folder stays as it is
sys.path.insert(0, str(RUN / "repo/tools"))
import endgame_assessment as ea  # noqa: E402  the registered tool, unchanged

NET = next(RUN.glob("*.nnue"))
JVM = ["-Xms256m", "-Xmx512m", "-XX:+UseSerialGC", "-XX:ActiveProcessorCount=2", "--add-modules", "jdk.incubator.vector"]
FOREVER = float("inf")


def engine(jar, off="", net=False, extra=()):
    options = dict(ea.VEX_OPTIONS)
    if net:
        options.update(EvalType="NNUE", EvalFile=str(NET if net is True else net), StrictNnue="true")
    argv = ["java", *JVM, *([f"-Dvex.off={off}"] if off else []), *extra, "-jar", str(HERE / "jars" / f"{jar}.jar")]
    return ea.Engine(argv, options, FOREVER)


def recorded(ident, evaluator, build):
    path = RUN / f"results/endgames/{build}-{evaluator}/results.jsonl"
    return next(r for r in map(json.loads, path.open()) if r["id"] == ident)


def replay(ident, evaluator, build):
    row = recorded(ident, evaluator, build)
    moves, bad = row["game"]["moves"], 0
    with engine(build, net=evaluator == "network") as vex:
        for k, was in enumerate(row["vex_searches"]):
            now = vex.search(row["fen"], moves[:2 * k], ea.VEX_NODES)
            bad += now != was
    print(json.dumps({"replay": ident, "eval": evaluator, "build": build, "searches": k + 1, "different": bad}))


class Local:
    """The registered tool's tablebase interface, answered by local Syzygy files."""

    def __init__(self):
        self.tb = chess.syzygy.open_tablebase(str(HERE / "tables"))

    def probe(self, board):
        """Category and distance to zeroing for the side to move, with the halfmove clock of the board."""
        if board.is_checkmate():
            return "loss", 0
        if board.is_stalemate() or board.is_insufficient_material():
            return "draw", 0
        wdl, dtz = self.tb.probe_wdl(board), self.tb.probe_dtz(board)
        if wdl in (2, -2) and abs(dtz) + board.halfmove_clock > 100:
            wdl //= 2
        return {2: "win", 1: "cursed-win", 0: "draw", -1: "blessed-loss", -2: "loss"}[wdl], dtz

    def get(self, fen):
        board = chess.Board(fen)
        category, dtz = self.probe(board)
        moves = []
        for move in sorted(board.legal_moves, key=chess.Move.uci):
            board.push(move)
            moves.append(dict(zip(("uci", "category", "dtz"), (move.uci(), *self.probe(board)))))
            board.pop()
        # The defender of a lost position resists as long as possible: the move after which the win needs the most plies.
        moves.sort(key=lambda m: -(m["dtz"] or 0))
        return {"fen": fen, "category": category, "dtz": dtz, "moves": moves}


def outcome(row, vex, tablebase):
    g = ea.play(row["fen"], vex, None, tablebase)
    return {**{k: g.get(k) for k in ("result", "ending", "plies", "move", "after")}, "moves": g["moves"],
            "scores": [("#" if s["score_kind"] == "mate" else "") + str(s["score"]) for s in vex.searches],
            "depths": [s["depth"] for s in vex.searches]}


def dtz_line(fen, moves, local):
    """Distance to zeroing after every move of the side to move first."""
    board, line = chess.Board(fen), []
    for k, uci in enumerate(moves):
        board.push_uci(uci)
        if k % 2 == 0 and not board.is_game_over():
            line.append(abs(local.probe(board)[1]))
    return line


def game(a):
    row = recorded(a.id, a.eval, "new")
    cache = HERE / "tablebase-cache.jsonl"  # starts as a copy of the qualification's cache, which is not written to
    tablebase = ea.Tablebase(cache, 2000, FOREVER)
    with engine(a.jar, a.off, a.eval == "network") as vex:
        out = outcome(row, vex, tablebase)
    emit({"game": a.id, "eval": a.eval, "jar": a.jar, "off": a.off, **out, "dtz": dtz_line(row["fen"], out["moves"], Local())}, a.out)


MATERIAL = {"kbbkp": "BB/P", "kbbk": "BB", "kbnk": "BN", "kqkp": "Q/P", "kqkr": "Q/R", "kqk": "Q", "krk": "R"}


def positions(name, n, seed, least):
    """Random won positions, White to move, both bishops on different colours, at least 'least' plies from zeroing."""
    rng, local, found = random.Random(seed), Local(), []
    white, _, black = MATERIAL[name].partition("/")
    while len(found) < n:
        squares = rng.sample(range(64), 2 + len(white) + len(black))
        board = chess.Board(None)
        for square, symbol in zip(squares, "Kk" + white + black.lower()):
            board.set_piece_at(square, chess.Piece.from_symbol(symbol))
        if black == "P":  # a pawn that is one step from promotion, as in the corpus position
            board.remove_piece_at(squares[-1])
            square = chess.square(rng.randrange(8), rng.randrange(1, 6) if name == "kbbkp" else 1)
            if board.piece_at(square):
                continue
            board.set_piece_at(square, chess.Piece(chess.PAWN, chess.BLACK))
        if not board.is_valid() or board.is_game_over():
            continue
        if white == "BB" and len({(s // 8 + s % 8) % 2 for s in squares[2:]}) < 2:
            continue
        category, dtz = local.probe(board)
        if category == "win" and dtz >= least:
            found.append(board.fen())
    return found


def many(a):
    local, tally, out = Local(), collections.Counter(), []
    for fen in positions(a.set, a.n, a.seed, a.least):
        with engine(a.jar, a.off, a.net) as vex:
            vex_nodes, ea.VEX_NODES = ea.VEX_NODES, a.nodes
            r = outcome({"fen": fen}, vex, local)
            ea.VEX_NODES = vex_nodes
        r["dtz"] = dtz_line(fen, r["moves"], local)
        tally[r["result"]] += 1
        out.append({"set": a.set, "jar": a.jar, "off": a.off, "net": a.net, "nodes": a.nodes, "fen": fen, **r})
        if a.out:
            with open(a.out, "a", encoding="ascii") as f:
                f.write(json.dumps(out[-1]) + "\n")
    won = [r["plies"] for r in out if r["result"] == "completed win"]
    print(json.dumps({"set": a.set, "jar": a.jar, "off": a.off, "net": a.net, "nodes": a.nodes, "n": a.n, "seed": a.seed, **tally,
                      "mean_plies_of_wins": round(sum(won) / len(won), 1) if won else None}))


def only_draws(n, seed):
    """Random rook against rook and bishop, the lone rook to move, drawn by exactly one move."""
    rng, local, found = random.Random(seed), Local(), []
    while len(found) < n:
        board = chess.Board(None)
        for square, symbol in zip(rng.sample(range(64), 5), "KRBkr"):
            board.set_piece_at(square, chess.Piece.from_symbol(symbol))
        board.turn = chess.BLACK
        if not board.is_valid() or board.is_game_over() or board.is_check():
            continue
        entry = local.get(board.fen())
        if entry["category"] == "draw" and sum(m["category"] == "draw" for m in entry["moves"]) == 1 and len(entry["moves"]) > 8:
            quiet = next(m["uci"] for m in entry["moves"] if m["category"] == "draw")
            if not board.is_capture(chess.Move.from_uci(quiet)):
                found.append(board.fen())
    return found


def quality(a):
    """One search from an empty table on each position. lost: plies further from the win than the best move. kept: outcome kept."""
    local, rows = Local(), []
    fens = only_draws(a.n, a.seed) if a.set == "krbkr" else positions(a.set, a.n, a.seed, a.least)
    with engine(a.jar, a.off, a.net) as vex:
        for fen in fens:
            vex.uci.send("ucinewgame")
            s = vex.search(fen, [], a.nodes)
            entry = {m["uci"]: m for m in local.get(fen)["moves"]}
            wins = [abs(m["dtz"]) for m in entry.values() if m["category"] == "loss"]
            m = entry[s["move"]]
            want = "loss" if wins else "draw"
            rows.append({"set": a.set, "jar": a.jar, "off": a.off, "net": a.net, "nodes": a.nodes, "fen": fen, **s,
                         "kept": m["category"] == want, "lost": abs(m["dtz"]) - min(wins) if wins and m["category"] == "loss" else None})
    if a.out:
        with open(a.out, "a", encoding="ascii") as f:
            f.writelines(json.dumps(r) + "\n" for r in rows)
    lost = [r["lost"] for r in rows if r["lost"] is not None]
    print(json.dumps({"set": a.set, "jar": a.jar, "off": a.off, "net": a.net, "nodes": a.nodes, "n": len(rows), "kept": sum(r["kept"] for r in rows),
                      "mean_lost": round(sum(lost) / len(lost), 3) if lost else None, "best": sum(x == 0 for x in lost)}))


def search(a):
    with engine(a.jar, a.off, a.net) as vex:
        send = vex.uci.send
        send("position fen " + a.fen + (" moves " + a.moves if a.moves else ""))
        send(f"go nodes {a.nodes}" + (" searchmoves " + a.only if a.only else ""))
        lines, best = vex.uci.read_until(lambda s: s.startswith("bestmove"), 600)
    print("\n".join(s for s in lines if " pv " in s))
    print(best)


def emit(record, path):
    if path:
        with open(path, "a", encoding="ascii") as f:
            f.write(json.dumps(record) + "\n")
    print(json.dumps({k: v for k, v in record.items() if k not in ("moves", "scores", "depths")}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=("replay", "game", "many", "quality", "search"))
    p.add_argument("args", nargs="+")
    p.add_argument("--off", default="")
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--least", type=int, default=20)
    p.add_argument("--nodes", type=int, default=ea.VEX_NODES)
    p.add_argument("--moves", default="")
    p.add_argument("--only", default="")
    p.add_argument("--net", action="store_true")
    p.add_argument("--h512", action="store_true")
    p.add_argument("--out")
    a = p.parse_args()
    if a.h512:  # SHA-256 31adc06f...
        a.net = str(HERE.parent / "h512-heads/qualification/h512_s8_a.nnue")
    started = time.monotonic()
    if a.command == "replay":
        replay(*a.args)
    elif a.command == "game":
        a.id, a.eval, a.jar = a.args
        game(a)
    elif a.command in ("many", "quality"):
        a.set, a.jar = a.args
        {"many": many, "quality": quality}[a.command](a)
    else:
        a.fen, a.jar = a.args
        search(a)
    print(f"{time.monotonic() - started:.0f} s", file=sys.stderr)


if __name__ == "__main__":
    main()
