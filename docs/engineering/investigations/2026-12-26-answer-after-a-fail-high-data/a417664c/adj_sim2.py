# Replays Cute Chess 1.5.1 resign bookkeeping over the PGN of a finished one-sided match.
# For each game that ended by resignation, asks whether the two-sided rule would have fired at the same ply.
# Usage: gzip -dc docs/engineering/investigations/2026-12-25-mate-verification-data/desktop/run-empyrean/match.pgn.gz > WORK/match.pgn
#        python3 -I adj_sim2.py WORK/match.pgn
import re, sys, collections
txt = open(sys.argv[1], errors="replace").read()
games = re.split(r"(?=^\[Event )", txt, flags=re.M)
games = [g for g in games if g.startswith("[Event ")]
def cp(c):
    m = re.match(r"\s*([+-]?)(M?)(\d+(?:\.\d+)?)/(\d+)", c)
    if not m: return None
    s = -1 if m.group(1) == "-" else 1
    if m.group(2): return s * 100000, int(m.group(4))
    return s * int(round(float(m.group(3)) * 100)), int(m.group(4))
tot = collections.Counter()
for g in games:
    tags = dict(re.findall(r'^\[(\w+) "(.*)"\]$', g, re.M))
    body = g.split("\n\n", 1)[1]
    comments = []
    for tok in re.finditer(r"\{([^}]*)\}|([^\s{}]+)", body.replace("\n", " ")):
        if tok.group(1) is not None:
            comments[-1] = tok.group(1)
        else:
            t = re.sub(r"^\d+\.+", "", tok.group(2))
            if t and t not in ("1-0","0-1","1/2-1/2","*"):
                comments.append("")
    stm = 0 if tags.get("FEN", " w ").split()[1] == "w" else 1
    lose = [0, 0]; win = [0, 0]; fired1 = fired2 = None
    for ply, c in enumerate(comments):
        side = (stm + ply) % 2
        v = cp(c)
        if v is None:           # book move or missing: counters of the side reset
            lose[side] = win[side] = 0; continue
        score = v[0]
        lose[side] = lose[side] + 1 if score <= -400 else 0
        win[side] = win[side] + 1 if score >= 400 else 0
        if lose[side] >= 5:
            if fired1 is None: fired1 = ply
            if win[1 - side] >= 5 and fired2 is None: fired2 = ply
    # which games ended on resignation: adjudicated with a decisive result
    if tags.get("Termination") == "adjudication" and tags["Result"] in ("1-0", "0-1"):
        tot["resigned"] += 1
        if fired1 == len(comments) - 1: tot["replay_agrees_one_sided"] += 1
        if fired2 is not None and fired2 <= len(comments) - 1: tot["two_sided_fires_at_same_ply"] += 1
        else: tot["two_sided_would_play_on"] += 1
    tot["games"] += 1
print(dict(tot))
