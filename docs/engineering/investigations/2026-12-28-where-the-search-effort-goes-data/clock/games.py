"""Archived games of a 5+0.05 match, the clock rebuilt from the recorded times, and Vex's limit arithmetic."""
import re

INC, BASE, OVER = 50, 5000, 30
# A move can stand without a comment (no search output), so the comment is optional.
MOVE = re.compile(r"(O-O-O[+#]?|O-O[+#]?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?)(?:\s*\{([^}]*)\})?")
COMMENT = re.compile(r"\s*([+-]?M?\d+(?:\.\d+)?)/(\d+)\s+([\d.]+)(m?)s")
STRATA = [(0, 10), (10, 20), (20, 30), (30, 40), (40, 60), (60, 10_000)]


def stratum(k):
    return next(i for i, (a, b) in enumerate(STRATA) if a <= k < b)


def limits(r, soft):
    """TimeManager.configureClock after the soft allocation (ms, integers): hard limit, floors and cap."""
    soft = int(soft)
    hard = min(r // 3, soft * 2) - OVER
    soft_l = max(soft, 50)
    hard_l = max(hard, soft_l + 50)
    cap = max(1, (r - OVER) // 2)
    return min(soft_l, cap), min(hard_l, cap)


def present_soft(r, inc, k):
    return r // max(15, min(40, 50 - k)) + inc * 3 // 4 - OVER


def load(path):
    games = []
    for index, block in enumerate(open(path, encoding="utf-8").read().replace("\r", "").split("[Event ")[1:]):
        head = dict(re.findall(r'\[(\w+) "([^"]*)"\]', "[Event " + block.split("\n\n", 1)[0]))
        body = block.split("\n\n", 1)[1].replace("\n", " ")
        fen = head["FEN"]
        black_first, first = fen.split()[1] == "b", int(fen.split()[5])
        white = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}.get(head["Result"])
        if white is None:
            continue
        clock, moves = [BASE, BASE], []
        for ply, (san, comment) in enumerate(MOVE.findall(body)):
            m = COMMENT.match(comment)
            half = ply + black_first
            side, k = half % 2, first - 1 + half // 2
            t = float(m[3]) * (1 if m[4] else 1000) if m else 1.0
            r = int(clock[side])
            soft, hard = limits(r, present_soft(r, INC, k))
            moves.append(dict(san=san, depth=int(m[2]) if m else 0, t=t, r=r, k=k, soft=soft, hard=hard, timed=bool(m),
                              result=white if side == 0 else 1.0 - white))
            clock[side] += INC - t
        games.append(dict(index=index, pair=index // 2, fen=fen, moves=moves))
    return games
