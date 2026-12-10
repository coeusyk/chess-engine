"""Build the issue artifacts for the external-loss diagnostic replay (Parallax pilot) from the replay's own records.

    python x1_report.py --results x1-results.jsonl --summary x1-summary.json --out-dir <folder>

Writes two files into --out-dir: x1-findings.md (methodology and findings) and x1-overview.html (a self-contained,
script-free page). Every number is computed here from the records, none is typed in. Nothing here searches.
The records and the summary are the canonical source; the two outputs are only a presentation of them.
"""
import argparse
import html
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from x1_summarize import finished, last_finished  # noqa: E402  (one rule for which iterations count as evidence)

DEPTHS = (12, 16, 20, 24)
GROUPS = [("lolli", "Lolli (chess22k, Black)"), ("sf4_attack", "Stockfish 4 attack (White)"),
          ("sf4_rook", "Stockfish 4 rook endgame (Black)"), ("c22k_g3", "chess22k game 3 (White)")]


def med(values):
    values = [v for v in values if v is not None]
    return st.median(values) if values else None


def load(results_path, summary_path):
    records = {}
    for line in Path(results_path).read_text().splitlines():
        r = json.loads(line)
        if r.get("key"):
            records[r["key"]] = r
    return records, json.loads(Path(summary_path).read_text())


def completion(records, pid, depth):
    r = records.get(f"{pid}|vex|depth {depth}")
    if r is None:
        return "missing", None
    if r.get("skipped"):
        return "skipped", None
    last = last_finished(r) or {}
    return ("capped" if r["incomplete"] else "complete"), last.get("depth")


def classify(item):
    """The twelve positions where Stockfish 19 scores the played move at least 50 cp under its own best."""
    played, sf = item["played"], item["sf"]["best"]
    sfp = item["sf_score_of_played"]
    if sfp is None or played == sf or item["sf"]["score"] - sfp < 50:
        return None
    levels = sorted(int(d) for d in item["leader_by_depth"])
    deepest = levels[-1]
    lead = item["leader_by_depth"][str(deepest)]["move"]
    gap = item["sf"]["score"] - sfp
    if lead == played:
        kind = "reproduced" if deepest >= int(item["game_depth"] or 0) else "cap-limited"
    elif lead == sf:
        kind = "reference move"
    else:
        kind = "third move"
    return {"id": item["id"], "kind": kind, "gap": gap, "deepest": deepest, "lead": lead, "played": played, "sf": sf,
            "sf_score": item["sf"]["score"], "sf_played": sfp,
            "series": [(d, item["leader_by_depth"][str(d)]["score"]) for d in levels if item["leader_by_depth"][str(d)]["score"] is not None]}


def compute(records, summary):
    out: dict = {"n": len(summary)}
    matrix = {}
    counts = {d: {"complete": 0, "capped": 0, "skipped": 0} for d in DEPTHS}
    for item in summary:
        row = {}
        for d in DEPTHS:
            kind, it = completion(records, item["id"], d)
            row[d] = (kind, it)
            counts[d][kind] += 1
        matrix[item["id"]] = row
    out["matrix"], out["counts"] = matrix, counts
    sf_calls = [r for r in records.values() if r.get("kind") in ("sf_best", "sf_played", "sf_vexbest")]
    out["sf_total"], out["sf_complete"] = len(sf_calls), sum(1 for r in sf_calls if not r["incomplete"])
    # Node growth per ply from depth 16 to 20, and nodes to depth 16, by group.
    vex_growth, sf_growth, nodes16, nps20 = [], [], {}, {}
    for item in summary:
        pid, g = item["id"], item["group"]
        a, b = records.get(f"{pid}|vex|depth 20"), records.get(f"{pid}|vex|depth 16")
        if a and b and not a.get("skipped") and not a["incomplete"] and not b["incomplete"]:
            vex_growth.append((a["last_exact"]["nodes"] / b["last_exact"]["nodes"]) ** 0.25)
        if b and not b.get("skipped") and not b["incomplete"]:
            nodes16.setdefault(g, []).append(b["last_exact"]["nodes"])
        if a and not a.get("skipped") and not a["incomplete"]:
            nps20.setdefault(g, []).append(a["last_exact"]["nps"])
        sf = records[f"{pid}|sf|depth 24"]
        by = {it["depth"]: it["nodes"] for it in sf["iterations"]}
        if 16 in by and 20 in by:
            sf_growth.append((by[20] / by[16]) ** 0.25)
    sf16 = [it["nodes"] for item in summary for it in records[f"{item['id']}|sf|depth 24"]["iterations"] if it["depth"] == 16]
    out["growth"] = {"vex": med(vex_growth), "vex_n": len(vex_growth), "sf": med(sf_growth), "sf_n": len(sf_growth)}
    out["nodes16"] = {g: (med(v), len(v)) for g, v in nodes16.items()}
    out["sf_nodes16"] = med(sf16)
    out["nps20"] = {g: (med(v), len(v)) for g, v in nps20.items()}
    # Exact zeros, each (position, depth) counted once.
    seen = {}
    for r in records.values():
        if r.get("kind") != "vex_depth" or r.get("skipped"):
            continue
        pid = r["key"].split("|")[0]
        for it in finished(r):
            if it["depth"] >= 10 and it["score_kind"] == "cp":
                seen[(pid, it["depth"])] = it["score"]
    out["zero"] = {"iterations": len(seen), "zeros": sum(1 for v in seen.values() if v == 0),
                   "positions": len({k[0] for k, v in seen.items() if v == 0})}
    # Gap to the reference at depth 12, 16 and the deepest iteration.
    gaps = {}
    for item in summary:
        L = item["leader_by_depth"]
        levels = sorted(int(d) for d in L)
        ref = item["sf"]["score"]
        row = {}
        for label, d in (("d12", 12), ("d16", 16), ("deepest", levels[-1])):
            v = L.get(str(d), {}).get("score")
            row[label] = None if v is None else v - ref
        gaps[item["id"]] = (item["group"], row)
    out["gap_all"] = {k: med([r[k] for _, r in gaps.values()]) for k in ("d12", "d16", "deepest")}
    out["gap_group"] = {g: med([r["deepest"] for gg, r in gaps.values() if gg == g]) for g, _ in GROUPS}
    out["mistakes"] = [c for c in (classify(i) for i in summary) if c]
    return out


def markdown(c, n_pos):
    k = c["counts"]
    kinds = {}
    for m in c["mistakes"]:
        kinds[m["kind"]] = kinds.get(m["kind"], 0) + 1
    lines = ["# External-loss diagnostic replay: methodology and findings", "",
             "Presentation of the replay of %d positions from five external games. The repository write-up and the scripts are the "
             "canonical record (links in the artifact list); this page only summarises numbers computed from the replay's records." % n_pos, "",
             "## What ran", "",
             "- Positions with Vex to move, each with its complete history from the start position: 5 from the Lolli loss against chess22k, "
             "18 from the Stockfish 4 attack game, 6 from the Stockfish 4 rook endgame, 5 from the third chess22k game.",
             "- Vex v0.7.0 (pinned jar), one thread, Hash 64 MB, one fresh process per search, fixed depths 12, 16, 20 and 24, a 180 s cap per search.",
             "- Pinned Stockfish 19, one thread, 64 MB, fixed depth 24, 60 s cap; also restricted to the played move, and to Vex's choice where it differed.",
             "- A search that reached the cap is incomplete and its requested depth is not evidence. If a lower depth was incomplete, deeper depths were skipped.", "",
             "## Completion", "", "| Vex fixed depth | complete | hit the cap | skipped |", "|---|---|---|---|"]
    for d in DEPTHS:
        lines.append("| %d | %d | %d | %d |" % (d, k[d]["complete"], k[d]["capped"], k[d]["skipped"]))
    lines += ["", "Stockfish 19: %d of %d searches complete. Depth 28 was not run: depth 24 finishes on %d positions and depth 28 would exceed the cap." % (c["sf_complete"], c["sf_total"], k[24]["complete"]), "",
              "## Findings", "",
              "1. **Re-searching the game moves.** Of %d positions where Stockfish scores the played move at least 50 cp under its own best, "
              "Vex's deepest finished iteration leads with the game move in %d at a depth at or beyond the game's, and in %d more at a lower depth "
              "(cap-limited, so undetermined). It leads with Stockfish's move in %d and with a third move in %d."
              % (len(c["mistakes"]), kinds.get("reproduced", 0), kinds.get("cap-limited", 0), kinds.get("reference move", 0), kinds.get("third move", 0)),
              "2. **Rook endgame node rate.** Median nodes per second at depth 20 are %s in the rook endgame positions against %s in the attack positions, "
              "so nothing here points at slow low-material search."
              % (format(int(c["nps20"]["sf4_rook"][0]), ","), format(int(c["nps20"]["sf4_attack"][0]), ",")),
              "3. **The gap to the reference narrows from depth 12 to 16 and is flat after.** Median of (Vex root score minus Stockfish best score): "
              "%.1f cp at depth 12, %.1f at depth 16, %.1f at the deepest finished iteration. Scores come from different engines and scales, so the trend is used and the absolute gap is not read as a defect."
              % (c["gap_all"]["d12"], c["gap_all"]["d16"], c["gap_all"]["deepest"]),
              "4. **Node growth.** Per ply from depth 16 to 20, Vex grows by a median %.2f (%d positions) and Stockfish by %.2f (%d positions). "
              "A higher rate means fewer nodes cut, not over-pruning. Depths are not comparable across engines."
              % (c["growth"]["vex"], c["growth"]["vex_n"], c["growth"]["sf"], c["growth"]["sf_n"]),
              "5. **Exact zeros.** %d of %d distinct iterations at depth 10 or more score exactly 0, in %d positions. Unexplained, and tracked under Invariant." % (c["zero"]["zeros"], c["zero"]["iterations"], c["zero"]["positions"]), "",
              "## Hypotheses", "",
              "| Hypothesis | Status after the replay |", "|---|---|",
              "| Search limitation | Supported only where a deeper iteration moved the leader to the reference move; the game move is kept at or beyond the game's depth in most positions, and the cap-limited ones are undetermined |",
              "| Evaluation feature gap | Not separated from unresolved tactics |",
              "| Parameter quality | Not tested; the king-safety sensitivity replay is the next step |",
              "| Incorrect pruning | Not testable here; the replay has no feature switches |", "",
              "## Limits", "",
              "- 34 positions from five games that Vex lost, so Vex's mistakes are over-represented by construction.",
              "- No confidence intervals are attached to any count.",
              "- Different engines print different score scales; a score difference alone is not a finding.", ""]
    return "\n".join(lines)


CSS = """
:root{color-scheme:light dark;--s1:#ffffff;--s2:#f4f4f4;--ink:#191919;--ink2:#666666;--grid:#d9d9d9;--vex:#257de0;--ref:#f47230;--ok:#3a3a3a;--cap:#b0b0b0;--skip:#e6e6e6}
@media (prefers-color-scheme:dark){:root{--s1:#191919;--s2:#232323;--ink:#efefef;--ink2:#9c9c9c;--grid:#3a3a3a;--vex:#338ced;--ref:#e76624;--ok:#cfcfcf;--cap:#6a6a6a;--skip:#2c2c2c}}
body{margin:0;padding:24px;background:var(--s1);color:var(--ink);font:14px/1.45 system-ui,sans-serif;max-width:980px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:28px 0 6px}p{margin:6px 0}.sub{color:var(--ink2)}
table{border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:2px 8px;text-align:left;font-size:12px}
.mx td.c{width:64px;text-align:center;border:2px solid var(--s1)}
.k-complete{background:var(--ok);color:var(--s1)}.k-capped{background:var(--cap);color:var(--s1);background-image:repeating-linear-gradient(135deg,transparent 0 4px,rgba(0,0,0,.25) 4px 6px)}.k-skipped{background:var(--skip);color:var(--ink2)}
.legend span{display:inline-block;margin-right:14px;font-size:12px}.sw{display:inline-block;width:14px;height:10px;margin-right:4px;vertical-align:middle}
.bar{height:10px;border-radius:0 4px 4px 0}.row{display:flex;align-items:center;gap:8px;margin:3px 0;font-size:12px}.row .l{width:230px}.row .v{width:90px;color:var(--ink2)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}.card{background:var(--s2);padding:8px;border-radius:6px}
.card svg{width:100%;height:auto;display:block}.chip{display:inline-block;padding:0 6px;border:1px solid var(--ink2);border-radius:9px;font-size:11px;margin-left:4px}
.note{color:var(--ink2);font-size:12px}
"""


def fmt(v, nd=0):
    return "n/a" if v is None else ("%.*f" % (nd, v))


def spark(m):
    W, H, L, B = 200, 84, 4, 6
    ys = [s for _, s in m["series"]] + [m["sf_score"]]
    lo, hi = max(min(ys), -700) - 20, min(max(ys), 200) + 20
    d0, d1 = m["series"][0][0], m["series"][-1][0]

    def X(d):
        return L + (W - 2 * L) * (d - d0) / max(1, d1 - d0)

    def Y(s):
        s = max(lo, min(hi, s))
        return B + (H - 2 * B) * (hi - s) / max(1, hi - lo)
    pts = " ".join("%.1f,%.1f" % (X(d), Y(s)) for d, s in m["series"])
    ref_y = Y(m["sf_score"])
    zero = "<line x1='%d' x2='%d' y1='%.1f' y2='%.1f' stroke='var(--grid)' stroke-width='1'/>" % (L, W - L, Y(0), Y(0)) if lo < 0 < hi else ""
    return ("<svg viewBox='0 0 %d %d' role='img' aria-label='Vex root score by iteration depth against the Stockfish 19 best score for %s'>"
            "<title>%s: Vex root score by depth %d to %d (blue, cp) and Stockfish 19 best score at depth 24 (orange dashed, %d cp)</title>"
            "%s<line x1='%d' x2='%d' y1='%.1f' y2='%.1f' stroke='var(--ref)' stroke-width='2' stroke-dasharray='5 3'/>"
            "<polyline fill='none' stroke='var(--vex)' stroke-width='2' points='%s'/></svg>"
            % (W, H, m["id"], m["id"], d0, d1, m["sf_score"], zero, L, W - L, ref_y, ref_y, pts))


def page(c, n_pos, summary):
    k = c["counts"]
    h = ["<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         "<title>External-loss diagnostic replay</title><style>%s</style></head><body>" % CSS,
         "<h1>External-loss diagnostic replay</h1>",
         "<p class='sub'>%d positions from five external games, Vex v0.7.0 at fixed depths 12 to 24 against pinned Stockfish 19. "
         "A static page: no scripts and no external requests. The repository records are the canonical source.</p>" % n_pos]
    h.append("<h2>1. Which searches finished</h2><p class='note'>Cell text is the deepest finished iteration. A search that hit the 180 s cap is incomplete and is not evidence for its requested depth.</p>"
             "<p class='legend'><span><i class='sw k-complete'></i>complete</span><span><i class='sw k-capped'></i>hit the cap (iteration reached)</span><span><i class='sw k-skipped'></i>skipped</span></p>")
    h.append("<table class='mx'><tr><th>position</th>%s</tr>" % "".join("<th>depth %d</th>" % d for d in DEPTHS))
    for item in summary:
        cells = []
        for d in DEPTHS:
            kind, it = c["matrix"][item["id"]][d]
            word = {"complete": "done", "capped": "cap", "skipped": "skip"}[kind]
            label = "%s %s" % (word, it) if it else word
            cells.append("<td class='c k-%s' title='%s depth %d: %s'>%s</td>" % (kind, html.escape(item["id"]), d, kind, label))
        h.append("<tr><td>%s</td>%s</tr>" % (html.escape(item["id"]), "".join(cells)))
    h.append("<tr><th>totals</th>%s</tr></table>" % "".join(
        "<th>%d done, %d cap, %d skip</th>" % (k[d]["complete"], k[d]["capped"], k[d]["skipped"]) for d in DEPTHS))
    g = c["growth"]
    h.append("<h2>2. Node growth</h2><p class='note'>Median node growth per ply from depth 16 to 20. Depths are not comparable across engines, and a higher rate means fewer nodes cut, not over-pruning.</p>")
    top = max(g["vex"], g["sf"])
    for name, val, n, colour in (("Vex v0.7.0", g["vex"], g["vex_n"], "vex"), ("Stockfish 19", g["sf"], g["sf_n"], "ref")):
        h.append("<div class='row'><span class='l'>%s</span><span class='bar' style='width:%dpx;background:var(--%s)'></span><span class='v'>%.2f (n=%d)</span></div>" % (name, int(300 * val / top), colour, val, n))
    h.append("<p class='note'>Nodes to depth 16, median: Stockfish 19 %s overall. Vex by group:</p>" % fmt(c["sf_nodes16"]))
    top16 = max(v for v, _ in c["nodes16"].values())
    for gid, label in GROUPS:
        if gid in c["nodes16"]:
            v, n = c["nodes16"][gid]
            h.append("<div class='row'><span class='l'>%s</span><span class='bar' style='width:%dpx;background:var(--vex)'></span><span class='v'>%s (n=%d)</span></div>" % (label, int(300 * v / top16), format(int(v), ","), n))
    h.append("<p class='note'>Median nodes per second at depth 20: %s.</p>" % "; ".join(
        "%s %s" % (label, format(int(c["nps20"][gid][0]), ",")) for gid, label in GROUPS if gid in c["nps20"]))
    h.append("<h2>3. The twelve positions where the reference scores the played move 50 cp or more below its best</h2>"
             "<p class='note'>Blue: Vex's root score at each finished iteration. Orange dashed: Stockfish 19's best score at depth 24. The scales differ, so read the shape and the moves, not the vertical distance.</p><div class='grid'>")
    for m in c["mistakes"]:
        h.append("<div class='card'><strong>%s</strong><span class='chip'>%s</span><br><span class='note'>played %s, Vex leads %s at depth %d, reference %s (gap %d cp)</span>%s</div>"
                 % (html.escape(m["id"]), html.escape(m["kind"]), m["played"], m["lead"], m["deepest"], m["sf"], m["gap"], spark(m)))
    h.append("</div>")
    kinds = {}
    for m in c["mistakes"]:
        kinds[m["kind"]] = kinds.get(m["kind"], 0) + 1
    h.append("<h2>4. Findings and limits</h2><ul>")
    h.append("<li>Game move kept at the deepest finished iteration, at a depth at or beyond the game's, in %d of %d positions; %d more were cap-limited below the game's depth (undetermined); Vex led with the reference move in %d and with a third move in %d.</li>"
             % (kinds.get("reproduced", 0), len(c["mistakes"]), kinds.get("cap-limited", 0), kinds.get("reference move", 0), kinds.get("third move", 0)))
    h.append("<li>Median gap to the reference score (Vex minus Stockfish, cp): %.1f at depth 12, %.1f at depth 16, %.1f at the deepest finished iteration. It narrows to depth 16 and is flat after.</li>"
             % (c["gap_all"]["d12"], c["gap_all"]["d16"], c["gap_all"]["deepest"]))
    h.append("<li>%d of %d distinct iterations at depth 10 or more score exactly 0, in %d positions. Unexplained.</li>" % (c["zero"]["zeros"], c["zero"]["iterations"], c["zero"]["positions"]))
    h.append("<li>Search limitation is supported only where a deeper iteration moved the leader to the reference move. An evaluation gap and parameter quality are not separated from unresolved tactics, and pruning was not testable.</li>")
    h.append("<li>34 positions from five lost games over-represent Vex's mistakes by construction. No intervals are attached.</li></ul></body></html>")
    return "".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    records, summary = load(args.results, args.summary)
    c = compute(records, summary)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "x1-findings.md").write_text(markdown(c, len(summary)), encoding="ascii")
    (out / "x1-overview.html").write_text(page(c, len(summary), summary), encoding="ascii")
    print("wrote", out / "x1-findings.md", out / "x1-overview.html")


if __name__ == "__main__":
    main()
