"""The drawn games of the Empyrean I match: where the network scored itself as winning, and what the tablebase says.

    python -I draws.py stats MATCH.pgn
    python -I draws.py classify MATCH.pgn CACHE.jsonl MAX_REQUESTS [OUT.json]

The network plays as NEW. Scores are the mover's own, read from the Cute Chess comments ("+3.12/11 0.21s", "+M5/20 ...").
Tablebase requests are sequential, cached in CACHE.jsonl, at most one a second, and never more than MAX_REQUESTS.
Needs python-chess.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import chess
import chess.pgn

PEAK = 300            # centipawns: the "+3 or more" of the match reading
MATE_CP = 100_000     # a reported mate counts as above any centipawn score
TB_PIECES = 7
URL = "https://tablebase.lichess.ovh/standard?fen="
WIN = {"win": 1, "cursed-win": 0, "draw": 0, "blessed-loss": 0, "loss": -1}  # outcome under the fifty-move rule

SCORE = re.compile(r"^([+-])(M?)(\d+(?:\.\d+)?)/(\d+)")


def own_score(comment):
    m = SCORE.match(comment.strip())
    if not m:
        return None
    sign = 1 if m.group(1) == "+" else -1
    if m.group(2):
        return sign * (MATE_CP - int(m.group(3)))
    return sign * round(float(m.group(3)) * 100)


def draws(pgn_path):
    number = 0
    with open(pgn_path, encoding="utf-8") as f:
        while (game := chess.pgn.read_game(f)) is not None:
            number += 1  # position in the PGN: Cute Chess wrote Round 1 for every game
            if game.headers["Result"] != "1/2-1/2":
                continue
            new_white = game.headers["White"] == "NEW"
            board = game.board()
            plies = []  # (board before the move, move, mover is NEW, mover's score)
            node = game
            while node.variations:
                nxt = node.variations[0]
                mover_new = board.turn == (chess.WHITE if new_white else chess.BLACK)
                plies.append((board.copy(stack=False), nxt.move, mover_new, own_score(nxt.comment)))
                board.push(nxt.move)
                node = nxt
            yield number, game, plies, board, node.comment.strip()


def peak_of(plies):
    best = None
    for i, (_, _, new, score) in enumerate(plies):
        if new and score is not None and (best is None or score > best[0]):
            best = (score, i)
    return best


class Tablebase:
    def __init__(self, cache, max_requests):
        self.cache, self.max_requests, self.requests, self.last = Path(cache), max_requests, 0, 0.0
        self.known = {}
        if self.cache.exists():
            for line in self.cache.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self.known[row["fen"]] = row["data"]

    def get(self, fen):
        key = " ".join(fen.split()[:4])  # the service ignores the clocks for the category key we store
        full = fen
        if full in self.known:
            return self.known[full]
        wait = self.last + 1.0 - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(URL + urllib.parse.quote(full), headers={"User-Agent": "endgame-check/1.0"})
        for attempt in range(3):
            # Every attempt counts against the ceiling, a retry after 429 included.
            if self.requests >= self.max_requests:
                raise RuntimeError(f"request ceiling of {self.max_requests} reached")
            self.requests += 1
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    time.sleep(61)
                    continue
                raise
        else:
            raise RuntimeError("tablebase kept answering 429")
        self.last = time.monotonic()
        self.known[full] = data
        with self.cache.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"fen": full, "key": key, "data": data}) + "\n")
        return data


def stats(pgn_path):
    total = high = 0
    for rnd, game, plies, final, ending in draws(pgn_path):
        total += 1
        peak = peak_of(plies)
        small_new = sum(1 for b, _, new, _ in plies if new and len(b.piece_map()) <= TB_PIECES)
        first_small = next((i for i, (b, *_rest) in enumerate(plies) if len(b.piece_map()) <= TB_PIECES), None)
        flag = peak is not None and peak[0] >= PEAK
        high += flag
        print(f"round {rnd:3d} {'HIGH' if flag else '    '} peak {peak[0] if peak else None:>7} at ply {peak[1] if peak else '-':>4}"
              f"  plies {len(plies):3d}  first<=7 at {first_small}  NEW-to-move<=7 {small_new:3d}  pieces at end"
              f" {len(final.piece_map())}  end: {ending}")
    print(f"draws {total}, peak >= {PEAK}: {high}")


def classify(pgn_path, cache, max_requests):
    tb = Tablebase(cache, max_requests)
    out = []
    for rnd, game, plies, final, ending in draws(pgn_path):
        peak = peak_of(plies)
        if peak is None or peak[0] < PEAK:
            continue
        new_white = game.headers["White"] == "NEW"
        rec = {"round": rnd, "new_colour": "white" if new_white else "black", "peak_cp": peak[0], "peak_ply": peak[1],
               "peak_pieces": len(plies[peak[1]][0].piece_map()), "plies": len(plies), "ending": ending,
               "material_at_end": material(final), "tablebase": []}
        # Positions with NEW to move and at most 7 pieces. The 16 games hold 776, above the request ceiling, so the
        # queried ones are: the first, every one NEW scored at +3 or more, every change of piece or pawn count, and
        # every fourth. Where a queried win is followed by a queried draw, the positions between are bisected to find
        # where the win was given up. A win that appears and is lost between two sampled positions can be missed.
        # One request gives the position's outcome and the outcome after each legal move.
        small = [i for i, (board, _, new, _) in enumerate(plies) if new and len(board.piece_map()) <= TB_PIECES]
        chosen, prev = set(small[:1]), None
        for k, i in enumerate(small):
            board, score = plies[i][0], plies[i][3]
            key = (len(board.piece_map()), len(board.pieces(chess.PAWN, chess.WHITE)) + len(board.pieces(chess.PAWN, chess.BLACK)))
            if (score is not None and score >= PEAK) or (prev is not None and key != prev) or k % 4 == 0:
                chosen.add(i)
            prev = key
        known = {}
        try:
            for i in sorted(chosen):
                known[i] = query(tb, plies, i)
            queried = sorted(known)
            for a, b in zip(queried, queried[1:]):
                if WIN.get(known[a]["category"]) == 1 and WIN.get(known[b]["category"]) == 0:
                    lo, hi = small.index(a), small.index(b)
                    while hi - lo > 1:
                        mid = (lo + hi) // 2
                        known[small[mid]] = query(tb, plies, small[mid])
                        if WIN.get(known[small[mid]]["category"]) == 1:
                            lo = mid
                        else:
                            hi = mid
            rec["tablebase"] = [known[i] for i in sorted(known)]
            rec["class"], rec["detail"] = verdict(rec)
        except RuntimeError as stop:
            rec["tablebase"] = [known[i] for i in sorted(known)]
            rec["class"], rec["detail"] = "not decided", str(stop)
        out.append(rec)
        print(json.dumps({k: rec[k] for k in ("round", "peak_cp", "peak_pieces", "class", "detail")}), flush=True)
    print(f"tablebase requests made: {tb.requests}", file=sys.stderr)
    return out


def query(tb, plies, i):
    board, move, _, score = plies[i]
    data = tb.get(board.fen())
    after = next((m["category"] for m in data["moves"] if m["uci"] == move.uci()), None)
    return {"ply": i, "fen": board.fen(), "category": data["category"], "after_move": after, "move": move.uci(),
            "score_cp": score, "material": material(board)}


def material(board):
    order = "KQRBNP"
    w = "".join(sorted((p.symbol() for p in board.piece_map().values() if p.color), key=lambda s: order.index(s.upper())))
    b = "".join(sorted((p.symbol().upper() for p in board.piece_map().values() if not p.color), key=order.index))
    return f"{w}v{b}"


def verdict(rec):
    rows = rec["tablebase"]
    if not rows:
        return "not decidable", "never reached 7 pieces with the network to move"
    wins = [r for r in rows if WIN.get(r["category"]) == 1]
    if wins:
        lost = next((r for r in rows if WIN.get(r["category"]) == 1 and r["after_move"] not in ("loss",)), None)
        # after_move is the category for the side to move after the network's move: "loss" for it keeps the win.
        return "failed conversion", (f"won for the network at ply {wins[0]['ply']} ({wins[0]['material']}, "
                                     f"{wins[0]['category']}); the win was given up at ply {lost['ply'] if lost else '?'} "
                                     f"by {lost['move'] if lost else '?'} ({lost['after_move'] if lost else '?'} for the opponent "
                                     f"afterwards)")
    high_draws = [r for r in rows if WIN.get(r["category"]) == 0 and r["score_cp"] is not None and r["score_cp"] >= PEAK]
    # The registered rule needs every queried position drawn: a lost one leaves the game undecided.
    if high_draws and all(WIN.get(r["category"]) == 0 for r in rows):
        r = high_draws[0]
        return "theoretical draw scored as won", (f"drawn {r['material']} scored {r['score_cp']} at ply {r['ply']}, "
                                                  f"{len(high_draws)} such positions")
    return "not decidable", (f"peak with {rec['peak_pieces']} pieces; the first tablebase position (ply {rows[0]['ply']}, "
                             f"{rows[0]['material']}) is {rows[0]['category']} and none was scored +3 or more")


if __name__ == "__main__":
    if sys.argv[1] == "stats":
        stats(sys.argv[2])
    elif sys.argv[1] == "classify":
        result = classify(sys.argv[2], sys.argv[3], int(sys.argv[4]))
        if len(sys.argv) > 5:
            Path(sys.argv[5]).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
