"""Known-mate screen of the variants against the reference. python3 mates_summary.py DIR"""
import glob, json, math, re, sys

import chess

R = {}
for f in glob.glob(sys.argv[1] + "/**/mates-*.jsonl", recursive=True):
    name = re.search(r"mates-(.+)-(classical|nnue)-\d+\.jsonl", f).group(1)
    for line in open(f):
        r = json.loads(line)
        if "id" in r:
            R[(name, r["eval"], r["id"])] = r


def mate_found(r):
    return r.get("kind") == "mate" and (r.get("value") or 0) > 0


def best_hit(r):
    board = chess.Board(r["fen"])
    return board.san(chess.Move.from_uci(r["bestmove"])).rstrip("+#") in {b.rstrip("+#") for b in r["bm"]}


def sign_p(a, b):
    n = a + b
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n)


names = sorted({k[0] for k in R})
for ev in ("classical", "nnue"):
    ref = {k[2]: r for k, r in R.items() if k[0] == "ref" and k[1] == ev}
    for name in names:
        V = {k[2]: r for k, r in R.items() if k[0] == name and k[1] == ev}
        ids = [i for i in V if i in ref and "error" not in V[i] and "error" not in ref[i]]
        M = [i for i in ids if ref[i]["mate"]]
        B = [i for i in ids if ref[i]["bm"]]
        only_ref = [i for i in M if mate_found(ref[i]) and not mate_found(V[i])]
        only_v = [i for i in M if mate_found(V[i]) and not mate_found(ref[i])]
        print("%s %-10s positions %d errors %d | mates found %d of %d (ref %d), lost %d gained %d, sign p %.3f | best-move set %d of %d (ref %d)"
              % (ev, name, len(V), sum("error" in r for r in V.values()), sum(mate_found(V[i]) for i in M), len(M),
                 sum(mate_found(ref[i]) for i in M), len(only_ref), len(only_v), sign_p(len(only_ref), len(only_v)),
                 sum(best_hit(V[i]) for i in B), len(B), sum(best_hit(ref[i]) for i in B)))
        print("   mate in 3 or less lost:", [i for i in only_ref if ref[i]["mate"] <= 3])
        print("   wrong mate lines:", [i for i in ids if V[i].get("pv_check") == "wrong"],
              "truncated", sum(V[i].get("pv_check") == "truncated" for i in ids),
              "(ref %d)" % sum(ref[i].get("pv_check") == "truncated" for i in ids),
              "illegal", sum(V[i].get("legal") is False for i in ids))
