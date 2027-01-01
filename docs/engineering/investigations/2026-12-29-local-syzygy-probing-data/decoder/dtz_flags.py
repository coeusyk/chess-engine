"""Which DTZ map formats the compared tables use: flag 2 is a value map, flag 16 makes it 16 bit."""
import sys, os, glob, collections, chess.syzygy
seen = collections.Counter(); wide = []
for folder in sys.argv[1:]:
    for path in glob.glob(os.path.join(folder, "*.rtbz")):
        t = chess.syzygy._DtzTable(path, variant=chess.Board); t.init_table_dtz()
        for flags in (t.flags if isinstance(t.flags, list) else [t.flags]):
            seen[flags & ~1] += 1
            if flags & 16: wide.append(os.path.basename(path))
print("flags without the side bit:", sorted(seen.items()))
print("wide maps:", sorted(set(wide)))
