"""The info lines of searches that stage 1 has already run (same jar, network, budget and switches). Nothing new is searched."""
import importlib.util, json, re, sys
spec = importlib.util.spec_from_file_location("d", sys.argv[1]); d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
jar, net, research, old = sys.argv[2:6]
rows = {r["id"]: r for r in map(json.loads, open(research)) if r["eval"] == "nnue"}
prev = json.load(open(old)); out = {}
for i in prev:
    fen = rows[i]["fen"]
    for name, jvm in (("registered", ()), ("rfp off", ("-Dvex.off=rfp",)), ("nmp off", ("-Dvex.off=nmp",))):
        e = d.engine(jar, net, jvm=jvm); r = e.search(fen, None, d.GO, 180)
        same = prev[i]["record"] if name == "registered" else prev[i]["4_search"]["all"][name[:3]]
        assert all(r[k] == same[k] for k in d.KEYS), "not the recorded search"
        it = [(int(m[1]), m[2], int(m[3]), int(m[4]), m[5].split()[0]) for l in e.all if (m := re.search(r"info depth (\d+) .*score (cp|mate) (-?\d+) nodes (\d+).* pv (.+)", l))]
        out[f"{i}|{name}"] = it; e.close()
        print(i[:9], name.ljust(10), " ".join(f"{a}:{'#' if b == 'mate' else ''}{c}({p},{n})" for a, b, c, n, p in it[:12]))
json.dump(out, open(sys.argv[6], "w"), indent=0)
