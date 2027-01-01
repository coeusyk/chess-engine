"""Per position: the discovery under every variant and the first block on the line in the iterations before it.
   python3 classify.py ROWS.tsv EVAL OUT.jsonl TRACE.jsonl...   (ROWS as written by screen.py)

Line position k is the one after k line moves, so even k is the solver to move. A position is followed when the deepest
visit of the iteration searched the next line move. The first position that is not followed gives the cause."""
import json
import sys

from screen import found

HORIZON, TT, RFP, RAZOR, NULL, LMP, FUT, LOSING, OTHER, SEARCHED = range(1, 11)
NAMES = {TT: "tt", RFP: "rfp", RAZOR: "razor", NULL: "null", LMP: "lmp", FUT: "fut", LOSING: "losing"}


def cause(rows, d):
    """(cause, k, detail) of one iteration."""
    reduced = []
    for k in range(1, len(rows)):
        depth, how, score, alpha, beta, sdepth, red, index, _ = rows[k]
        deficit = (d - k) - depth
        if depth < 0:
            return "unvisited", k, {}
        if sdepth >= depth:
            if red > 0:
                reduced.append((k, red, index))
            continue
        extra = {"depth": depth, "deficit": deficit, "solver": k % 2 == 0, "reduced": reduced}
        if how == HORIZON:
            return ("lmr" if reduced else "horizon"), k, extra
        if how in (LMP, FUT, LOSING):
            return NAMES[how], k, extra
        if how in (TT, RFP, RAZOR, NULL):
            against = score <= alpha if k % 2 == 0 else score >= beta
            if against:
                return NAMES[how], k, extra
            return "cut-in-favour", k, dict(extra, rule=NAMES[how])
        if how == OTHER:
            return ("other-move" if k % 2 == 0 else "side-defence"), k, extra
        return "unclear", k, extra
    return "followed", len(rows), {"reduced": reduced}


def main():
    rows_path, ev, out_path, traces = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    meta = {}
    for text in open(rows_path, encoding="utf-8"):
        f = text.rstrip("\n").split("\t")
        if f[5] == ev:
            meta[f[0]] = f
    positions = {}
    for path in traces:
        for text in open(path, encoding="utf-8"):
            rec = json.loads(text)
            sols = rec["bm"].split()
            f = meta[rec["id"]]
            p = positions.setdefault(rec["id"], {"id": rec["id"], "eval": ev, "kind": rec["kind"], "class": f[6],
                                                 "key": f[7], "half": int(f[8]), "line": rec["line"], "v": {}})
            hit = found(rec, sols)
            p["v"][rec["variant"]] = hit
            if rec["variant"] != "base":
                continue
            p["causes"] = []
            trace = {d: rows for d, rows in rec.get("trace", [])}
            done = [it[0] for it in rec["iters"] if hit is None or it[0] < hit[1]]
            for d in done[-3:]:
                if d in trace:
                    c, k, extra = cause(trace[d], d)
                    p["causes"].append([d, c, k, extra])
    with open(out_path, "w", encoding="utf-8") as out:
        for p in positions.values():
            out.write(json.dumps(p, separators=(",", ":")) + "\n")
    print(ev, "positions", len(positions))


if __name__ == "__main__":
    main()
