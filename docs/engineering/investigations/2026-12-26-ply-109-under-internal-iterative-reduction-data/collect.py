# Writes the compact data of the ply 109 study for the repository. Run in this folder: python3 collect.py OUTDIR
# screen.tsv: one line per known mate and evaluator, with the mate score of each build at 1,000,000 nodes ("-" when none was found).
import glob, json, pathlib, shutil, sys
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
builds = ("develop", "v0", "v1", "v2")

def load(tag):
    return {r["id"]: r for f in sorted(glob.glob(f"diag/screen/{tag}-[0-9].jsonl")) for r in map(json.loads, open(f)) if r["mate"] is not None}

rows = ["\t".join(("evaluator", "id", "known_mate", *builds))]
for ev in ("classical", "nnue"):
    data = {b: load(f"{b}-s0-{ev}") for b in builds}
    for i in sorted(data["develop"]):
        rows.append("\t".join((ev, i, str(data["develop"][i]["mate"]), *(str(r["value"]) if (r := data[b][i])["kind"] == "mate" and r["value"] > 0 else "-" for b in builds))))
(out / "screen.tsv").write_text("\n".join(rows) + "\n")
for name in ("plan.md", "plan.sha256", "diag/m2-plies.txt", "research.patch", "recount.py", "collect.py", "diag/counterfactual.txt", "diag/salt-ply109.txt", "diag/d1.txt", "diag/lost-depth-classical.txt", "diag/lost-depth-nnue.txt", "diag/stockfish-ply109.json"):
    shutil.copy(name, out)
for name in glob.glob("diag/m3-*.txt") + glob.glob("diag/lead-*.txt") + ["diag/foldcheck.txt"]: shutil.copy(name, out)
bench = [f"{f[12:-5]}\t{sum(r['nodes'] for r in json.load(open(f)))}" for f in sorted(glob.glob("diag/parity/*.json"))]
(out / "bench-nodes.tsv").write_text("key-variant-evaluator\tnodes\n" + "\n".join(bench) + "\n")
