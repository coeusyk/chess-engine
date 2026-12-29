"""Plays the engine over UCI from tablebase positions against a perfect python-chess opponent, under the FIDE rules.

    python -I convert.py TABLES JAR OUT.jsonl --eval classical|empyrean [--no-tables] [--nodes N] [--slice I/K]
                         (--positions positions.tsv | --pilot PILOT_DATA_DIR)

The engine moves first. In a won position the opponent escapes where it can and otherwise makes the capture or pawn
move as late as the clock allows (the defence of four_men.py). In a drawn position it keeps the draw and picks the
move that leaves the fewest drawing replies, among those that leave nothing to take and repeat nothing, when
there are such moves.
"""
import argparse
import json
import subprocess
import sys

import chess
import chess.syzygy

PLY_CAP = 200
NET = "@WORK@/wt/a/networks/empyrean-1/empyrean-1.nnue"
# Order of a position's category as the side to move in it sees it.
VALUE = {"loss": -2, "blessed-loss": -1, "draw": 0, "cursed-win": 1, "win": 2}


class Judge:
    def __init__(self, path):
        self.tables = chess.syzygy.open_tablebase(path)

    def answer(self, board):
        if board.is_checkmate():
            return "loss", 0
        if board.is_stalemate() or board.is_insufficient_material():
            return "draw", 0
        wdl, dtz = self.tables.probe_wdl(board), self.tables.probe_dtz(board)
        if wdl == 0:
            return "draw", 0
        kept = abs(wdl) == 2 and abs(dtz) + board.halfmove_clock <= 100
        return ("win" if kept else "cursed-win") if wdl > 0 else ("loss" if kept else "blessed-loss"), dtz


class Engine:
    def __init__(self, jar, options):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar], text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=1)
        self.log = []
        self.send("uci")
        self.until("uciok")
        for name, value in options.items():
            self.send(f"setoption name {name} value {value}")
        self.send("isready")
        self.until("readyok")

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def until(self, prefix):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine ended: " + " | ".join(self.log[-5:]))
            line = line.rstrip("\n")
            if line.startswith("info string"):
                self.log.append(line)
            if line.startswith(prefix):
                return line

    def new_game(self):
        self.send("ucinewgame")
        self.send("isready")
        self.until("readyok")

    def move(self, start, moves, nodes):
        self.send(f"position fen {start}" + (" moves " + " ".join(moves) if moves else ""))
        self.send(f"go nodes {nodes}")
        return self.until("bestmove").split()[1]

    def close(self):
        self.send("quit")
        self.p.wait(timeout=30)


def opponent(judge, board):
    """The opponent's move."""
    scored = []
    for move in board.legal_moves:
        uci = move.uci()
        board.push(move)
        category, dtz = judge.answer(board)  # as the engine, now to move, sees it
        value = VALUE[category]
        if board.is_checkmate():
            tail = (-1, 0, 0)
        elif board.is_game_over():
            tail = (2, 0, 0, 0)  # a finished draw ends the game, the last choice while drawing
        elif value == 0 or abs(value) == 1:
            replies = losing = 0
            hanging = 0
            for reply in board.legal_moves:
                capture = board.is_capture(reply)
                board.push(reply)
                if capture and VALUE[judge.answer(board)[0]] != 2:
                    hanging = 1  # the engine could take material and keep its result
                if VALUE[judge.answer(board)[0]] == 2:  # the opponent wins
                    losing += 1
                else:
                    replies += 1
                board.pop()
            tail = (hanging, 1 if board.is_repetition(2) else 0, replies, -losing)
        elif value > 0:
            # The engine wins: the longest resistance.
            tail = (0, -(board.halfmove_clock + abs(dtz)), 0)
        else:
            # The opponent wins: the shortest way to a capture or pawn move.
            tail = (0, board.halfmove_clock and abs(dtz), 0)
        board.pop()
        sort_value = -1 if value == -2 else 1 if value == 2 else 0
        scored.append(((sort_value, *tail, uci), move))
    return min(scored)[1]


def play(judge, engine, start, moves, goal, nodes):
    board = chess.Board(start)
    for m in moves:
        board.push_uci(m)
    hero = board.turn
    history = list(moves)
    first_slip = None
    while True:
        if board.is_checkmate():
            ending = "checkmate"
        elif board.is_stalemate():
            ending = "stalemate"
        elif board.is_insufficient_material():
            ending = "insufficient material"
        elif board.halfmove_clock >= 100:
            ending = "fifty-move rule"
        elif board.is_repetition(3):
            ending = "threefold repetition"
        elif len(history) - len(moves) >= PLY_CAP:
            ending = "ply cap"
        else:
            ending = None
        if ending:
            break
        if board.turn == hero:
            uci = engine.move(start, history, nodes)
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                raise RuntimeError(f"illegal move {uci} in {board.fen()}")
        else:
            move = opponent(judge, board)
        before = board.fen()
        history.append(move.uci())
        board.push(move)
        if board.turn != hero and first_slip is None and not board.is_game_over():
            category = judge.answer(board)[0]  # as the opponent sees it
            kept = category == "loss" if goal == "win" else category != "win"
            if not kept:
                first_slip = {"ply": len(history) - len(moves), "fen": before, "move": history[-1], "after": category}
    mated_opponent = ending == "checkmate" and board.turn != hero
    if goal == "win":
        success = mated_opponent
    else:
        success = ending != "checkmate" or mated_opponent
        if ending == "ply cap" and first_slip:
            success = False
    return {"success": success, "ending": ending, "plies": len(history) - len(moves), "first_slip": first_slip,
            "final": board.fen(), "moves": history[len(moves):]}


def positions(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    for line in lines[1:]:
        row = dict(zip(lines[0].split("\t"), line.split("\t")))
        yield row["id"], row["fen"], [], row["goal"]


def pilot(path):
    """The four pilot failures: from the start of their game, and from the failed position with the game's history."""
    games = {d["id"]: d for d in map(json.loads, open(path + "/results.jsonl", encoding="utf-8"))}
    for failure in map(json.loads, open(path + "/failures.jsonl", encoding="utf-8")):
        game = games[failure["id"]]
        board, history = chess.Board(game["fen"]), []
        for uci in game["game"]["moves"]:
            if board.fen() == failure["position"]:
                break
            history.append(uci)
            board.push_uci(uci)
        assert board.fen() == failure["position"], failure["id"]
        goal = "win" if failure["before"] == "win" else "draw"
        yield failure["id"] + "@failure", game["fen"], history, goal
        yield failure["id"] + "@start", game["fen"], [], game["goal"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tables")
    ap.add_argument("jar")
    ap.add_argument("out")
    ap.add_argument("--judge", help="tables for the opponent and the judge, by default the engine's")
    ap.add_argument("--eval", choices=("classical", "empyrean"), required=True)
    ap.add_argument("--no-tables", action="store_true")
    ap.add_argument("--nodes", type=int, default=20000)
    ap.add_argument("--slice", default="0/1")
    ap.add_argument("--positions")
    ap.add_argument("--pilot")
    ap.add_argument("--goal", choices=("win", "draw"))
    args = ap.parse_args()
    options = {"Threads": 1, "Hash": 64, "OwnBook": "false", "SyzygyOnline": "false", "Contempt": 0}
    if args.eval == "empyrean":
        options |= {"EvalType": "NNUE", "EvalFile": NET}
    if not args.no_tables:
        options["SyzygyPath"] = args.tables
    index, count = map(int, args.slice.split("/"))
    rows = list(positions(args.positions) if args.positions else pilot(args.pilot))
    rows = [r for r in rows if not args.goal or r[3] == args.goal][index::count]
    judge = Judge(args.judge or args.tables)
    if args.judge:
        judge.tables.add_directory(args.judge)
    engine = Engine(args.jar, options)
    if not args.no_tables and not any("Syzygy tables found" in line for line in engine.log):
        sys.exit("no tables: " + " | ".join(engine.log))
    with open(args.out, "w", encoding="utf-8") as out:
        for ident, start, moves, goal in rows:
            engine.new_game()
            result = play(judge, engine, start, moves, goal, args.nodes)
            out.write(json.dumps({"id": ident, "goal": goal, "start": start, "history": len(moves), **result}) + "\n")
            out.flush()
    engine.close()


if __name__ == "__main__":
    main()
