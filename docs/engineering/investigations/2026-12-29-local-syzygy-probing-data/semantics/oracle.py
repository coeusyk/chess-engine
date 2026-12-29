"""Syzygy oracle for reproductions, backed by python-chess over the 3/4-man tables.

Modes:
  oracle.py TBDIR stdio           line protocol: "WDL <fen>" or "DTZ <fen>"
  oracle.py TBDIR http PORT [LOG] a lichess-like /standard?fen=... server

The http mode follows lila-tablebase (commit 66cf731a): the category depends on the
halfmove clock, a position with castling rights has no DTZ (category "unknown"),
moves are sorted by child category (loss < unknown < ... < win), captures first
among equals, and the root category is the negation of the first move's category.
"""
import json
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import chess
import chess.syzygy

TB = chess.syzygy.open_tablebase(sys.argv[1])
ORDER = ["loss", "unknown", "syzygy-loss", "maybe-loss", "blessed-loss", "draw",
         "cursed-win", "maybe-win", "syzygy-win", "win"]
NEG = {"loss": "win", "win": "loss", "unknown": "unknown", "draw": "draw",
       "blessed-loss": "cursed-win", "cursed-win": "blessed-loss",
       "maybe-loss": "maybe-win", "maybe-win": "maybe-loss",
       "syzygy-loss": "syzygy-win", "syzygy-win": "syzygy-loss"}


def probe(board):
    """(wdl, dtz) from the side to move, or None."""
    try:
        return TB.probe_wdl(board), TB.probe_dtz(board)
    except (KeyError, chess.syzygy.MissingTableError):
        return None


def category(board):
    if board.is_checkmate():
        return "loss", -1
    if board.is_stalemate() or board.is_insufficient_material():
        return "draw", 0
    res = probe(board)
    if res is None:
        return "unknown", None
    wdl, dtz = res
    hm = board.halfmove_clock
    if wdl == 0:
        return "draw", dtz
    total = abs(dtz) + hm
    if wdl > 0:
        cat = "cursed-win" if (wdl == 1 or total > 100) else "maybe-win" if total == 100 else "win"
    else:
        cat = "blessed-loss" if (wdl == -1 or total > 100) else "maybe-loss" if total == 100 else "loss"
    return cat, dtz


def ranked_moves(board):
    out = []
    for move in board.legal_moves:
        zeroing = board.is_zeroing(move)
        capture = board.piece_type_at(move.to_square) if board.is_capture(move) else None
        conversion = board.is_capture(move) or move.promotion is not None
        board.push(move)
        cat, dtz = category(board)
        mate = board.is_checkmate()
        stale = board.is_stalemate()
        board.pop()
        positive = cat in ("cursed-win", "maybe-win", "syzygy-win", "win")
        key = (ORDER.index(cat), not mate, not stale,
               conversion ^ (not positive),
               zeroing ^ (not positive),
               -(dtz or 0),
               -(capture or 0))
        out.append((key, move.uci(), cat, dtz))
    out.sort(key=lambda t: t[0])
    return out


def respond(fen):
    board = chess.Board(fen)
    moves = ranked_moves(board)
    cat, dtz = category(board)
    if moves:
        cat = NEG[moves[0][2]]
    return {"dtz": dtz, "category": cat,
            "moves": [{"uci": u, "category": c, "dtz": d} for _, u, c, d in moves]}


def stdio():
    for line in sys.stdin:
        cmd, fen = line.rstrip("\n").split(" ", 1)
        board = chess.Board(fen)
        # A naive local prober: python-chess WDL ignores the halfmove clock, as the tables do.
        res = probe(board)
        if res is None:
            print("INVALID", flush=True)
            continue
        wdl, dtz = res
        if cmd == "WDL":
            print(f"{wdl}", flush=True)
        else:
            moves = ranked_moves(board)
            print(f"{wdl} {dtz} {moves[0][1] if moves else '-'}", flush=True)


class Handler(BaseHTTPRequestHandler):
    log_path = None
    delay = 0.0

    def do_GET(self):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        fen = query["fen"][0].replace("_", " ")
        if Handler.log_path:
            with open(Handler.log_path, "a") as f:
                f.write(fen + "\n")
        time.sleep(Handler.delay)
        body = json.dumps(respond(fen), separators=(",", ":")).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    mode = sys.argv[2]
    if mode == "stdio":
        stdio()
    else:
        Handler.log_path = sys.argv[4] if len(sys.argv) > 4 else None
        Handler.delay = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
        ThreadingHTTPServer(("127.0.0.1", int(sys.argv[3])), Handler).serve_forever()
