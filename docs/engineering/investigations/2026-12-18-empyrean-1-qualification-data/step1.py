"""Step 1 searches of the Empyrean I qualification: tactics and mates, simple mates, four threads.

    python -I step1.py tactics JAR NETWORK MATES_TSV OUT.jsonl [NODES]
    python -I step1.py research JAR NETWORK TACTICS.jsonl OUT.jsonl
    python -I step1.py kpk JAR NETWORK OUT.jsonl
    python -I step1.py simple JAR NETWORK OUT.jsonl
    python -I step1.py threads JAR NETWORK FENS OUT.jsonl

NETWORK is a .nnue path, or "bundled" for the jar's own network. Every result is appended to OUT.jsonl as it arrives.
Rules: docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md, step 1. Needs python-chess.
"""
import hashlib
import json
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[4]
MATE_SCORE, MAX_PLY = 100_000, 128
TOTAL_LIMIT_S = 90 * 60     # tactics, both evaluators together
GUARD_MS = 20_000           # per tactical position
SCORE = re.compile(r"score (cp|mate) (-?\d+)")
EVALS = ("classical", "nnue")


class Engine:
    """One UCI process. Lines are read on a thread so a hung engine cannot hang the harness."""

    def __init__(self, jar, network, threads=1, debug=False):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", "-jar", jar],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                  bufsize=1)
        self.lines, self.cond, self.all = [], threading.Condition(), []
        threading.Thread(target=self._read, daemon=True).start()
        for name, value in (("Threads", threads), ("Hash", 64), ("OwnBook", "false"), ("SyzygyOnline", "false")):
            self.send(f"setoption name {name} value {value}")
        if network:
            self.send("setoption name StrictNnue value true")
            if debug:
                self.send("setoption name NnueDebug value true")
            if network != "bundled":
                self.send(f"setoption name EvalFile value {network}")
            self.send("setoption name EvalType value NNUE")
        self.send("isready")
        self.wait(lambda l: l == "readyok", 60)

    def _read(self):
        for line in self.p.stdout:
            with self.cond:
                self.lines.append(line.rstrip("\n"))
                self.all.append(line.rstrip("\n"))
                self.cond.notify_all()
        with self.cond:
            self.lines.append(None)
            self.cond.notify_all()

    def send(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def wait(self, pred, timeout):
        """Lines up to and including the first that matches. Raises on exit or timeout."""
        end, seen = time.monotonic() + timeout, []
        with self.cond:
            while True:
                while self.lines:
                    line = self.lines.pop(0)
                    if line is None:
                        raise RuntimeError("engine exited: " + " | ".join(self.all[-5:]))
                    seen.append(line)
                    if pred(line):
                        return seen
                left = end - time.monotonic()
                if left <= 0:
                    raise TimeoutError("no answer in time")
                self.cond.wait(left)

    def search(self, fen, moves, go, timeout):
        self.send(f"position fen {fen}" + (" moves " + " ".join(moves) if moves else ""))
        self.send(go)
        seen = self.wait(lambda l: l.startswith("bestmove"), timeout)
        info = [l for l in seen if l.startswith("info") and " pv " in l and SCORE.search(l)]
        last = info[-1] if info else ""
        kind, value = SCORE.search(last).groups() if last else (None, None)
        depth = re.search(r" depth (\d+)", last)
        nodes = re.search(r" nodes (\d+)", last)
        pv = last.split(" pv ", 1)[1].split() if last else []
        return {"bestmove": seen[-1].split()[1], "kind": kind, "value": int(value) if value else None,
                "depth": int(depth.group(1)) if depth else None, "nodes": int(nodes.group(1)) if nodes else None,
                "pv": pv, "desync": sum("desync" in l.lower() for l in seen)}

    def static(self, fen, nnue):
        self.send(f"position fen {fen}")
        self.send("eval")
        pat = re.compile(r"int16 score\s+([+-]?\d+) cp" if nnue else r"final\s+([+-]?\d+) cp")
        seen = self.wait(lambda l: pat.search(l) is not None, 30)
        if nnue:
            self.wait(lambda l: "oracle score" in l, 30)
        return int(pat.search(seen[-1]).group(1))

    def close(self):
        try:
            self.send("quit")
            self.p.wait(10)
        except Exception:
            self.p.kill()


def check_pv(fen, result):
    """'verified', 'truncated', 'wrong' or None (no mate claimed for the side to move)."""
    if result["kind"] != "mate" or result["value"] is None or result["value"] <= 0:
        return None
    board, plies = chess.Board(fen), 2 * result["value"] - 1
    for i, uci in enumerate(result["pv"]):
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            return "wrong"
        if move not in board.legal_moves:
            return "wrong"
        board.push(move)
        if board.is_checkmate():
            return "verified" if i + 1 == plies else "wrong"
    return "truncated" if len(result["pv"]) < plies else "wrong"


def tactical_positions(mates_tsv):
    rows = []
    for name in ("engine-core/src/test/resources/regression/wac.epd", "engine-core/src/test/resources/tactical/mate_2_3_50.epd"):
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            fen4 = " ".join(line.split()[:4])
            bm = re.search(r" bm ([^;]+);", line).group(1).strip()
            ident = re.search(r'id "([^"]+)"', line).group(1)
            mate = int(bm[1:]) if bm.startswith("#") else None
            rows.append({"id": ident, "fen": fen4 + " 0 1", "mate": mate, "bm": None if mate else bm.split()})
    for k, line in enumerate(Path(mates_tsv).read_text(encoding="utf-8").splitlines()[:1000]):
        fen, white_mate, row = line.split("\t")
        rows.append({"id": f"mates-{k}-row{row}", "fen": fen, "mate": abs(int(white_mate)), "bm": None})
    return rows


def tactics(jar, network, mates_tsv, out, nodes=1_000_000):
    rows, start = tactical_positions(mates_tsv), time.monotonic()
    done = {(r["id"], r["eval"]) for r in map(json.loads, open(out))} if Path(out).exists() else set()
    with open(out, "a", encoding="utf-8") as f:
        for ev in EVALS:
            engine = Engine(jar, network if ev == "nnue" else None)
            try:
                for row in rows:
                    if (row["id"], ev) in done:
                        continue
                    if time.monotonic() - start > TOTAL_LIMIT_S:
                        f.write(json.dumps({"stop": "total limit reached, no verdict"}) + "\n")
                        return
                    engine.send("ucinewgame")
                    rec = dict(row, eval=ev, nodes_limit=nodes)
                    try:
                        rec["static"] = engine.static(row["fen"], ev == "nnue")
                        t = time.monotonic()
                        rec.update(engine.search(row["fen"], None, f"go nodes {nodes} movetime {GUARD_MS}", GUARD_MS / 1000 + 30))
                        rec["seconds"] = round(time.monotonic() - t, 3)
                        board = chess.Board(row["fen"])
                        rec["legal"] = chess.Move.from_uci(rec["bestmove"]) in board.legal_moves
                        rec["pv_check"] = check_pv(row["fen"], rec)
                    except (RuntimeError, TimeoutError) as e:
                        rec["error"] = str(e)
                        engine.close()
                        engine = Engine(jar, network if ev == "nnue" else None)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
            finally:
                engine.close()


def found(r):
    return r.get("kind") == "mate" and (r.get("value") or 0) > 0


def research(jar, network, results, out, nodes=10_000_000):
    """The registered follow-up: every known mate only Classical found is searched again by the network with ten times
    the nodes. For context only, every known mate only the network found is searched again by Classical."""
    rows = [json.loads(l) for l in open(results) if '"id"' in l]
    by = {(r["id"], r["eval"]): r for r in rows}
    ids = sorted({r["id"] for r in rows if r.get("mate")})
    todo = {"nnue": [i for i in ids if found(by[(i, "classical")]) and not found(by[(i, "nnue")])],
            "classical": [i for i in ids if found(by[(i, "nnue")]) and not found(by[(i, "classical")])]}
    with open(out, "a", encoding="utf-8") as f:
        for ev, todo_ids in todo.items():
            engine = Engine(jar, network if ev == "nnue" else None)
            try:
                for i in todo_ids:
                    row = by[(i, ev)]
                    engine.send("ucinewgame")
                    rec = {k: row[k] for k in ("id", "fen", "mate")}
                    rec.update(eval=ev, nodes_limit=nodes)
                    rec.update(engine.search(row["fen"], None, f"go nodes {nodes} movetime 120000", 180))
                    rec["pv_check"] = check_pv(row["fen"], rec)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
            finally:
                engine.close()


KPK_CASES = [  # KpkSearchTest, outcomes from Syzygy: (fen, moves, go, rule)
    ("8/8/5k2/8/8/4KP2/8/8 w - - 0 1", [], "go depth 10", "move e3f4, score > 300"),
    ("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1", [], "go depth 10", "move e3d4, score > 300"),
    ("8/8/2k5/8/8/2K1P3/8/8 w - - 0 1", [], "go depth 10", "move c3c4, score > 300"),
    ("8/2p1k3/8/8/8/4K3/8/8 w - - 0 1", [], "go depth 10", "move e3d3, score 0"),
    ("8/8/8/8/8/6k1/P2K4/8 b - - 0 1", [], "go depth 10", "move g3f4, score 0"),
    ("8/6k1/8/8/8/2P3K1/8/8 b - - 0 1", [], "go depth 10", "move g7f7, score 0"),
    ("8/8/8/8/3k4/7p/4K1P1/8 w - - 0 1", [], "go depth 6", "score 0"),
    ("8/1p6/P7/8/4k3/8/8/4K3 b - - 0 1", [], "go depth 6", "score 0"),
    ("8/pRk5/8/8/8/3K4/8/8 b - - 0 1", [], "go depth 6", "score 0"),
    ("4k3/8/6r1/5K2/8/8/2P5/8 w - - 0 1", [], "go depth 6", "score 0"),
    ("8/4P3/8/8/8/8/5k2/K7 w - - 0 1", [], "go depth 4", "move e7e8, score > 900"),
    ("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1", [], "go depth 6", "score > 300"),
    ("8/8/5k2/8/2P5/4K3/8/8 w - - 99 80", [], "go depth 6", "|score| < 100"),
    ("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1", [], "go depth 6 searchmoves e3d4", "score > 300"),
    ("8/8/5k2/8/2P5/4K3/8/8 w - - 0 1", "e3d4 f6e6 d4e3 e6f6 e3d4 f6e6 d4e3 e6f6".split(), "go depth 6 searchmoves e3d4",
     "|score| < 100"),
]


def kpk(jar, network, out):
    engine = Engine(jar, network)
    with open(out, "a", encoding="utf-8") as f:
        try:
            for fen, moves, go, rule in KPK_CASES:
                engine.send("ucinewgame")
                r = engine.search(fen, moves, go, 60)
                s = r["value"] if r["kind"] == "cp" else (MATE_SCORE if (r["value"] or 0) > 0 else -MATE_SCORE)
                parts = rule.split(", ")
                # As KpkSearchTest: the move is compared by its from and to squares only. The score thresholds are
                # Classical's and are recorded apart from the move.
                move_ok = all(r["bestmove"][:4] == p[5:] for p in parts if p.startswith("move "))
                score_ok = all(
                    (p == "score 0" and s == 0)
                    or (p.startswith("score > ") and s > int(p[8:]))
                    or (p.startswith("|score| < ") and abs(s) < int(p[10:]))
                    for p in parts if not p.startswith("move "))
                f.write(json.dumps({"fen": fen, "moves": moves, "go": go, "rule": rule, "bestmove": r["bestmove"],
                                    "score": s, "depth": r["depth"], "move_ok": move_ok, "score_ok": score_ok,
                                    "pass": move_ok and score_ok}) + "\n")
        finally:
            engine.close()


SIMPLE = {"KQK": "Q", "KRK": "R", "KBBK": "BB", "KBNK": "BN"}


def simple_positions(seed=20261218, per=25):
    rng, out = random.Random(seed), []
    for name, pieces in SIMPLE.items():
        made = 0
        while made < per:
            board = chess.Board(None)
            squares = rng.sample(range(64), 2 + len(pieces))
            board.set_piece_at(squares[0], chess.Piece(chess.KING, chess.WHITE))
            board.set_piece_at(squares[1], chess.Piece(chess.KING, chess.BLACK))
            for sq, sym in zip(squares[2:], pieces):
                board.set_piece_at(sq, chess.Piece.from_symbol(sym))
            board.turn = chess.WHITE
            if not board.is_valid() or board.is_game_over():
                continue
            if name == "KBBK" and len({chess.square_file(s) + chess.square_rank(s) & 1 for s in board.pieces(chess.BISHOP, chess.WHITE)}) < 2:
                continue
            flipped = board.copy()
            flipped.turn = chess.BLACK
            if not flipped.is_valid() or any(flipped.is_capture(m) for m in flipped.legal_moves):
                continue
            out.append({"id": f"{name}-{made}", "family": name, "fen": board.fen()})
            made += 1
    return out


def simple(jar, network, out, nodes=200_000):
    rows = simple_positions()
    listing = "\n".join(r["fen"] for r in rows) + "\n"
    Path(out).with_suffix(".fens").write_text(listing, encoding="utf-8")
    print("positions sha256", hashlib.sha256(listing.encode()).hexdigest(), flush=True)
    with open(out, "a", encoding="utf-8") as f:
        for ev in EVALS:
            attacker = Engine(jar, network if ev == "nnue" else None)
            defender = Engine(jar, None)
            try:
                for row in rows:
                    board, moves = chess.Board(row["fen"]), []
                    for e in (attacker, defender):
                        e.send("ucinewgame")
                    result = None
                    while result is None:
                        side = attacker if board.turn == chess.WHITE else defender
                        r = side.search(row["fen"], moves, f"go nodes {nodes}", 60)
                        move = chess.Move.from_uci(r["bestmove"])
                        if move not in board.legal_moves:
                            result = "illegal move"
                            break
                        board.push(move)
                        moves.append(move.uci())
                        # Only the rules end a game. (The first run used can_claim_draw(), which is also true one
                        # move before a third repetition, so it cut some games short.)
                        if board.is_checkmate():
                            result = "mate"
                        elif board.is_stalemate():
                            result = "stalemate"
                        elif board.is_insufficient_material():
                            result = "material lost"
                        elif board.is_repetition(3):
                            result = "threefold repetition"
                        elif board.halfmove_clock >= 100:
                            result = "fifty-move rule"
                        elif board.fullmove_number > 50 and board.turn == chess.WHITE:
                            result = "no mate in 50 moves"
                    rec = dict(row, eval=ev, result=result, attacker_moves=(len(moves) + 1) // 2, moves=moves)
                    f.write(json.dumps(rec) + "\n")
                    f.flush()
            finally:
                attacker.close()
                defender.close()


def threads(jar, network, fens, out):
    rows = [l.strip() for l in open(fens) if l.strip()][:50]
    engine = Engine(jar, network, threads=4, debug=True)
    with open(out, "a", encoding="utf-8") as f:
        try:
            for k, fen in enumerate(rows):
                engine.send("ucinewgame")
                rec = {"id": k, "fen": fen}
                try:
                    rec.update(engine.search(fen, None, "go movetime 5000", 60))
                    rec["legal"] = chess.Move.from_uci(rec["bestmove"]) in chess.Board(fen).legal_moves
                except (RuntimeError, TimeoutError) as e:
                    rec["error"] = str(e)
                    f.write(json.dumps(rec) + "\n")
                    break
                f.write(json.dumps(rec) + "\n")
                f.flush()
        finally:
            engine.close()


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "tactics":
        tactics(args[0], args[1], args[2], args[3], *(int(a) for a in args[4:5]))
    elif cmd == "research":
        research(*args)
    elif cmd == "kpk":
        kpk(*args)
    elif cmd == "simple":
        simple(*args)
    elif cmd == "threads":
        threads(*args)
