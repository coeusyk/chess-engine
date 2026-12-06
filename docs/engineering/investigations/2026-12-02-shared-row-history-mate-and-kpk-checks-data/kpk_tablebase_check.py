"""Check kpk_solve against Syzygy results from the public tablebase API (FEN strings only are sent). Run from this folder."""
import json
import random
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, ".")
import kpk_solve as K  # noqa: E402
from kpk_crosscheck_fen import fen_of  # noqa: E402

URL = "https://tablebase.lichess.ovh/standard?fen="


def probe(fen):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(URL + urllib.parse.quote(fen), timeout=20) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + attempt * 2)
    raise SystemExit(f"tablebase request failed for {fen}: {last}")


states, order, succ, win, dist, immediate = K.solve()
keys = [("4k3/8/8/8/8/8/4P3/4K3 w - - 5 39", None)]
rng = random.Random(11)
for wk, bk, p, _ in rng.sample([o for o in order if o[3] == 0], 60):
    keys.append((fen_of(wk, bk, p), (wk, bk, p)))
bad = 0
for fen, key in keys:
    t = probe(fen)
    sf_win = t["category"] == "win"
    if key is None:
        wk, bk, p = 4, 60, 12
    else:
        wk, bk, p = key
    mine = win[states[(wk, bk, p, 0)]]
    if mine != sf_win:
        bad += 1
    print(("OK  " if mine == sf_win else "DIFF"), fen, "tablebase:", t["category"], "dtz", t.get("dtz"), "dtm", t.get("dtm"), "| solver:", "win" if mine else "draw")
    if key is None:
        print("     tablebase moves from the start position:")
        for m in t["moves"]:
            print(f"       {m['san']:5} {m['uci']}: after the move, black to move is '{m['category']}' for black (dtz {m['dtz']})")
    time.sleep(0.4)
print(f"{len(keys)} positions checked, {bad} differences")
