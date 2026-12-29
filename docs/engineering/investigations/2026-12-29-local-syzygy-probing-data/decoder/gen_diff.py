"""The committed generator, restricted to a list of table names so the work can be split.
usage: gen_diff.py GENERATOR OUT PER_TABLE SEED NAMES_FILE TABLE_DIR..."""
import importlib.util, random, sys
import chess.syzygy
spec = importlib.util.spec_from_file_location("gen", sys.argv[1])
gen = importlib.util.module_from_spec(spec); spec.loader.exec_module(gen)
out, per_table, seed, names_file, folders = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6:]
tb = chess.syzygy.Tablebase()
for folder in folders:
    tb.add_directory(folder)
total = 0
with open(out, "w") as handle:
    for name in open(names_file).read().split():
        rng = random.Random(f"{seed}/{name}")
        lines = []; skipped = 0
        for board in gen.positions(name, per_table, rng):
            try:
                wdl = tb.probe_wdl(board)
            except chess.syzygy.MissingTableError:
                skipped += 1; continue
            try:
                dtz = tb.probe_dtz(board)
            except chess.syzygy.MissingTableError:
                dtz = "-"
            lines.append(f"{board.fen()}|{wdl}|{dtz}\n")
        lines = list(dict.fromkeys(lines))
        handle.writelines(lines); handle.flush()
        total += len(lines)
        print(name, len(lines), "wdl-missing", skipped, "dtz-missing", sum(l.endswith("|-\n") for l in lines), flush=True)
print("total", total)
