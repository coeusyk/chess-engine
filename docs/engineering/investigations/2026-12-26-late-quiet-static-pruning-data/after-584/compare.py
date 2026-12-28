"""Single mates behind the totals of the screen, and parity. Run from the late quiet worktree root:
python3 compare.py            writes changed-mates.tsv, prints parity and the overlap with the screen of the build before the merge
python3 compare.py recheck I lost|gained  searches shard I of 4 of these mates at 10,000,000 nodes with both builds"""
import csv, glob, importlib.util, json, sys

E = "../vex-nnue-work/integration-20261226/588"
D = "docs/engineering/investigations"
load = lambda b, e: {r["id"]: r for f in glob.glob(f"{E}/tactics/{b}-{e}-*.jsonl") for r in map(json.loads, open(f))}
found = lambda r: r.get("kind") == "mate" and (r.get("value") or 0) > 0
rows = []
for ev in ("classical", "nnue"):
    ref, cand = load("base", ev), load("cand", ev)
    for i in ref:
        if ref[i].get("mate") and found(ref[i]) != found(cand[i]):
            rows.append([ev, "lost" if found(ref[i]) else "gained", i, ref[i]["mate"], f"{ref[i]['kind']}:{ref[i]['value']}", ref[i]["depth"],
                         f"{cand[i]['kind']}:{cand[i]['value']}", cand[i]["depth"], ref[i]["fen"]])

if sys.argv[1:2] == ["recheck"]:
    spec = importlib.util.spec_from_file_location("step1", f"{D}/2026-12-18-empyrean-1-qualification-data/step1.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    shard, change = int(sys.argv[2]), sys.argv[3]
    lost = [r for r in rows if r[1] == change][shard::4]
    with open(f"{E}/recheck-{change}-{shard}.jsonl", "w") as f:
        for ev in ("classical", "nnue"):
            for build in ("base", "lq"):
                engine = m.Engine(f"{E}/vex-{build}.jar", None if ev == "classical" else "networks/empyrean-1/empyrean-1.nnue")
                for r in [r for r in lost if r[0] == ev]:
                    engine.send("ucinewgame")
                    rec = {"id": r[2], "eval": ev, "build": build, "mate": r[3], "fen": r[8]}
                    rec.update(engine.search(r[8], None, "go nodes 10000000 movetime 300000", 400))
                    rec["pv_check"] = m.check_pv(r[8], rec)
                    f.write(json.dumps(rec) + "\n"); f.flush()
                engine.close()
    sys.exit()

with open(f"{E}/changed-mates.tsv", "w", newline="") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow("evaluator change id known_mate_in reference reference_depth candidate candidate_depth".split())
    w.writerows(r[:8] for r in rows)
old = {(r[0].replace("empyrean1", "nnue"), *r[1:3]) for r in list(csv.reader(open(f"{D}/2026-12-26-late-quiet-static-pruning-data/screen-changed-mates.tsv"), delimiter="\t"))[1:]}
new = {tuple(r[:3]) for r in rows}
for ev in ("classical", "nnue"):
    for change in ("lost", "gained"):
        a, b = {r for r in old if r[:2] == (ev, change)}, {r for r in new if r[:2] == (ev, change)}
        print(ev, change, "before the merge", len(a), "now", len(b), "the same", len(a & b), "| only before", sorted(x[2] for x in a - b), "| only now", sorted(x[2] for x in b - a))
print("lost by known length", sorted((r[0], r[3]) for r in rows if r[1] == "lost"))
for ev in ("classical", "nnue"):
    P = lambda n: json.load(open(f"{E}/parity-{n}-{ev}.json"))
    b, off, on = P("base"), P("off"), P("on")
    same = lambda a: sum(x["lines"] == y["lines"] for x, y in zip(a, b))
    n = lambda a: sum(r["nodes"] for r in a)
    print(ev, "key off:", same(off), "of", len(b), "identical, nodes", n(off), n(b), "| key on:", same(on), "identical, nodes", n(on), f"{n(on) / n(b):.4f}")
