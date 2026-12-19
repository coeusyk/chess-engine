"""Does each evaluator's static score rise as the defending king is driven to the edge, the right corner, or the attacking king?

Reads positions.tsv and scores.tsv (EndingScores.java), writes gradient.json and prints the tables of the report.
Scores are from White's (the attacker's) point of view, White to move.

Usage: python analyse.py
"""
import json
import statistics as st

import chess


def cmd(sq):  # MopUp.CENTER_MANHATTAN_DISTANCE: 0 in the centre, 6 in a corner
    f, r = chess.square_file(sq), chess.square_rank(sq)
    return (3 - f if f <= 3 else f - 4) + (3 - r if r <= 3 else r - 4)


def cheb(a, b):
    return chess.square_distance(a, b)


def manh(a, b):
    return chess.square_manhattan_distance(a, b)


DARK = {chess.A1, chess.H8}
LIGHT = {chess.A8, chess.H1}


def main():
    pos = {}
    for line in open("positions.tsv", encoding="utf-8"):
        i, ending, fen = line.rstrip("\n").split("\t")
        pos[i] = (ending, chess.Board(fen))
    rows = []
    lines = open("scores.tsv", encoding="utf-8").read().splitlines()
    head = lines[0].split("\t")
    for line in lines[1:]:
        d = dict(zip(head, line.split("\t")))
        ending, b = pos[d["id"]]
        wk, bk = b.king(chess.WHITE), b.king(chess.BLACK)
        row = {"id": d["id"], "ending": ending, "net": int(d["net"]), "classical": int(d["classical"]),
               "mopup": int(d["mopup_weighted"]), "cmd": cmd(bk), "kd": manh(wk, bk)}
        row["classical_without_mopup"] = row["classical"] - row["mopup"]
        row["net_plus_mopup"] = row["net"] + row["mopup"]  # Classical's term added unchanged: an offline candidate

        if ending == "KBNK":
            bsq = next(iter(b.pieces(chess.BISHOP, chess.WHITE)))
            dark = (chess.square_file(bsq) + chess.square_rank(bsq)) % 2 == 0
            right, wrong = (DARK, LIGHT) if dark else (LIGHT, DARK)
            row["right_corner"] = min(cheb(bk, c) for c in right)
            row["wrong_corner"] = min(cheb(bk, c) for c in wrong)
        rows.append(row)

    out = {}
    for ending in ("KQK", "KRK", "KBBK", "KBNK"):
        rs = [r for r in rows if r["ending"] == ending]
        e = {"n": len(rs)}
        for key in ("net", "net_plus_mopup", "classical", "classical_without_mopup", "mopup"):
            v = [r[key] for r in rs]
            e[key] = {"mean": round(st.mean(v)), "sd": round(st.stdev(v)), "min": min(v), "max": max(v)}
        for metric in ("cmd", "kd") + (("right_corner", "wrong_corner") if ending == "KBNK" else ()):
            x = [r[metric] for r in rs]
            m = {}
            for key in ("net", "net_plus_mopup", "classical", "classical_without_mopup"):
                y = [r[key] for r in rs]
                slope = st.linear_regression(x, y).slope
                m[key] = {"spearman": round(st.correlation(x, y, method="ranked"), 3), "slope_cp": round(slope, 1)}
            m["bins"] = {}
            for v in sorted(set(x)):
                sub = [r for r in rs if r[metric] == v]
                m["bins"][v] = {"n": len(sub), "net": round(st.mean(r["net"] for r in sub)),
                                "net_plus_mopup": round(st.mean(r["net_plus_mopup"] for r in sub)),
                                "classical": round(st.mean(r["classical"] for r in sub)),
                                "classical_without_mopup": round(st.mean(r["classical_without_mopup"] for r in sub))}
            e[metric] = m
        if ending == "KBNK":
            # Defender on the edge, two or fewer king steps from a corner: right corner against wrong corner.
            for side in ("right_corner", "wrong_corner"):
                sub = [r for r in rs if r["cmd"] >= 5 and r[side] <= 2]
                e[f"near_{side}"] = {"n": len(sub), "net": round(st.mean(r["net"] for r in sub)),
                                     "net_plus_mopup": round(st.mean(r["net_plus_mopup"] for r in sub)),
                                     "classical": round(st.mean(r["classical"] for r in sub))}
        out[ending] = e
    json.dump(out, open("gradient.json", "w", encoding="utf-8"), indent=1)

    for ending, e in out.items():
        print(f"\n== {ending} n={e['n']}")
        for key in ("net", "net_plus_mopup", "classical", "classical_without_mopup", "mopup"):
            print(f"  {key:24s} mean {e[key]['mean']:6d} sd {e[key]['sd']:5d} min {e[key]['min']:6d} max {e[key]['max']:6d}")
        for metric in ("cmd", "kd", "right_corner", "wrong_corner"):
            if metric not in e:
                continue
            m = e[metric]
            print(f"  by {metric}: " + "  ".join(f"{k} rho {m[k]['spearman']:+.3f} slope {m[k]['slope_cp']:+.1f}"
                                                for k in ("net", "net_plus_mopup", "classical", "classical_without_mopup")))
            print("    bins " + " | ".join(f"{v}: n{b['n']} net {b['net']} cl {b['classical']} cl-mu {b['classical_without_mopup']}"
                                         for v, b in m["bins"].items()))
        for side in ("near_right_corner", "near_wrong_corner"):
            if side in e:
                print(f"  {side}: {e[side]}")


if __name__ == "__main__":
    main()
