"""Summarize x1-results.jsonl (Phase 23, X1) into one row per position, and the cross position checks. No search.

    python x1_summarize.py --results x1-results.jsonl --positions x1-positions.tsv --out x1-summary.json

All scores are centipawns from the point of view of the side to move at the root (UCI scores already are). A fixed depth
search that hit the time cap is incomplete: its requested depth is not evidence, only the iterations it finished are, and they
are reported as "iteration depth". The last iteration line of an incomplete search is dropped, because the engine prints an
aborted iteration exactly like a finished one (see finished()).
"""
import argparse
import json
from pathlib import Path

MATE = 10000


def finished(rec):
    """The iterations of a record that finished. Vex prints an iteration that the stop request aborted as an ordinary
    "info depth N" line, so in a search that was stopped (incomplete) the last line cannot be told from a finished one and is
    not used. If the aborted iteration printed nothing this drops one finished iteration, which understates and never overstates."""
    its = (rec or {}).get("iterations") or []
    return its[:-1] if (rec or {}).get("incomplete") else its


def last_finished(rec):
    """The last iteration that counts as evidence, or None. Complete searches keep the full principal variation."""
    if not rec:
        return None
    if rec.get("incomplete"):
        its = finished(rec)
        return its[-1] if its else None
    return rec.get("last_exact")


def cp(rec):
    """The score of the last finished iteration as centipawns, mate scores mapped to +-(MATE - moves)."""
    last = last_finished(rec)
    if not last:
        return None
    if last["score_kind"] == "mate":
        n = last["score"]
        return (MATE - abs(n)) * (1 if n > 0 else -1)
    return last["score"]


def load(path):
    out = {}
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        out[r["key"]] = r
    return out


def final_cp(breakdown):
    return breakdown.get("final") if breakdown else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--positions", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--depths", nargs="*", type=int, default=[12, 16, 20, 24])
    ap.add_argument("--sf-depth", type=int, default=24)
    args = ap.parse_args()

    records = load(args.results)
    lines = Path(args.positions).read_text().splitlines()
    header = lines[0].split("\t")
    rows = [dict(zip(header, l.split("\t"))) for l in lines[1:] if l.strip()]
    summary = []
    for row in rows:
        pid, played = row["id"], row["played_uci"]
        item = {"id": pid, "group": row["group"], "move": int(row["move"]), "played": played, "played_san": row["played_san"],
                "game_depth": row["vex_depth"], "game_score_cp": row["vex_score_cp"]}
        vex = {}
        for d in args.depths:
            r = records.get(f"{pid}|vex|depth {d}")
            if r is None:
                vex[d] = {"status": "missing"}
            elif r.get("skipped"):
                vex[d] = {"status": "skipped", "reason": r["reason"]}
            else:
                last = last_finished(r) or {}
                vex[d] = {"status": "incomplete" if r["incomplete"] else "complete", "best": r["bestmove"], "score": cp(r),
                          "iteration_depth": last.get("depth"), "nodes": last.get("nodes"), "nps": last.get("nps"),
                          "wall_s": r["wall_s"], "pv": last.get("pv", "").split()[:8]}
        item["vex"] = vex
        done = [d for d in args.depths if vex[d].get("status") == "complete"]
        item["vex_deepest_complete"] = max(done) if done else None
        probes = [(d, v) for d, v in vex.items() if v.get("iteration_depth")]
        item["vex_deepest_iteration"] = max((v["iteration_depth"] for _, v in probes), default=None)
        # Iterations seen by the deepest probe: which move led at each depth.
        deep = max((records[f"{pid}|vex|depth {d}"] for d in args.depths
                    if f"{pid}|vex|depth {d}" in records and not records[f"{pid}|vex|depth {d}"].get("skipped")),
                   key=lambda r: len(finished(r)), default=None)
        item["leader_by_depth"] = {str(i["depth"]): {"move": i["pv"].split()[0] if i["pv"] else None, "score": i["score"] if i["score_kind"] == "cp" else None}
                                   for i in finished(deep)}
        sf = records.get(f"{pid}|sf|depth {args.sf_depth}")
        item["sf"] = {"best": sf["bestmove"] if sf else None, "score": cp(sf), "wall_s": sf["wall_s"] if sf else None,
                      "nodes": (sf or {}).get("last_exact", {}).get("nodes"), "pv": (sf or {}).get("last_exact", {}).get("pv", "").split()[:10],
                      "complete": bool(sf) and not sf["incomplete"]}
        sfp = records.get(f"{pid}|sf|searchmoves {played}|depth {args.sf_depth}")
        item["sf_score_of_played"] = cp(sfp) if sfp else (item["sf"]["score"] if item["sf"]["best"] == played else None)
        vbest = vex[item["vex_deepest_complete"]]["best"] if item["vex_deepest_complete"] else None
        item["vex_choice"] = vbest
        sfv = next((r for k, r in records.items() if k.startswith(f"{pid}|sf|searchmoves ") and vbest and f"searchmoves {vbest}|" in k), None)
        item["sf_score_of_vex_choice"] = cp(sfv) if sfv else (item["sf"]["score"] if item["sf"]["best"] == vbest else None)
        alt = next((r for k, r in records.items() if k.startswith(f"{pid}|vex|searchmoves ") and not r["incomplete"]), None)
        if alt:
            item["vex_on_sf_move"] = {"move": alt["bestmove"], "score": cp(alt), "depth": (alt.get("last_exact") or {}).get("depth"),
                                      "vex_own_score_same_depth": vex[item["vex_deepest_complete"]]["score"] if item["vex_deepest_complete"] else None}
        # Static evaluation breakdowns, mover point of view.
        ev = records.get(f"{pid}|eval")
        if ev:
            leaf = {}
            for label, b in ev["breakdowns"].items():
                plies = 0 if label == "position" else (1 if label.startswith("after played") else int(label.split(" pv")[1].split()[0]))
                f = final_cp(b)
                leaf[label] = {"plies": plies, "static_mover_cp": None if f is None else (f if plies % 2 == 0 else -f),
                               "phase": b.get("phase"), "totals_white": b.get("totals")}
            item["static"] = leaf
        summary.append(item)
    Path(args.out).write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="ascii")
    print(len(summary), "positions summarized")


if __name__ == "__main__":
    main()
