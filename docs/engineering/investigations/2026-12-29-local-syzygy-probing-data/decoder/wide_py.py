import sys, os, chess, chess.syzygy
folder = sys.argv[1]
tb = chess.syzygy.Tablebase(); tb.add_directory(folder)
converted = {f[:-5] for f in os.listdir(folder) if f.endswith(".rtbz") and not os.path.islink(os.path.join(folder, f))}
n = bad = 0; seen = {}
for path in sys.argv[2:]:
    for line in open(path):
        fen, wdl, dtz = line.rstrip("\n").split("|")
        b = chess.Board(fen)
        name = chess.syzygy.normalize_tablename(chess.syzygy.calc_key(b))
        if name not in converted or seen.get(name, 0) >= 100: continue
        seen[name] = seen.get(name, 0) + 1
        n += 1; bad += tb.probe_dtz(b) != int(dtz)
print("python-chess on converted tables: tables", len(seen), "rows", n, "mismatches", bad)
