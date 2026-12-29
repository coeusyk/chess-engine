"""No table of five pieces or fewer has a 16 bit DTZ map (flag 16), so: rewrite every byte map as a 16 bit map with
the same entries, move what follows, and keep the other files as links. The values must not change."""
import os, sys, glob, chess, chess.syzygy
out, sources = sys.argv[1], sys.argv[2:]
converted, pawn_converted = 0, 0
for folder in sources:
    for path in sorted(glob.glob(os.path.join(folder, "*.rtb[wz]"))):
        target = os.path.join(out, os.path.basename(path))
        if path.endswith("w"):
            os.symlink(os.path.realpath(path), target); continue
        t = chess.syzygy._DtzTable(path, variant=chess.Board); t.init_table_dtz()
        flags = t.flags if isinstance(t.flags, list) else [t.flags]
        if not any(f & 2 for f in flags):
            os.symlink(os.path.realpath(path), target); continue
        old = open(path, "rb").read()
        if t.has_pawns:
            s = 1 + int(t.pawns[1] > 0)
            ptr = 5 + len(flags) * (t.num + s); ptr += ptr & 1
            headers = []
            for f in range(len(flags)):
                headers.append(ptr); t.setup_pairs(ptr, t.tb_size[f], 3 * f, False); ptr = t._next
            precomps = [t.files[f].precomp for f in range(len(flags))]
        else:
            ptr = 5 + t.num + 1; ptr += ptr & 1
            headers = [ptr]; t.setup_pairs(ptr, t.tb_size[0], 0, False); ptr = t._next
            precomps = [t.precomp]
        assert ptr == t.p_map, (path, ptr, t.p_map)
        new = bytearray(old[:t.p_map])
        at = t.p_map
        for f, fl in enumerate(flags):
            assert old[headers[f]] == fl and not fl & 16
            if not fl & 2: continue
            new[headers[f]] |= 16
            if t.has_pawns and len(new) & 1: new.append(0)
            for _ in range(4):
                n = old[at]
                new += n.to_bytes(2, "little")
                for value in old[at + 1:at + 1 + n]:
                    new += value.to_bytes(2, "little")
                at += 1 + n
        if len(new) & 1: new.append(0)
        index = precomps[0].indextable
        length = sum(t.size[3 * f] + t.size[3 * f + 1] for f in range(len(flags)))
        data = precomps[0].data
        assert (index + length + 63) & ~63 == data, (path, index, length, data)
        new += old[index:index + length]
        new += bytes(-len(new) % 64)
        new += old[data:]
        assert len(new) % 64 == 16, path
        open(target, "wb").write(new)
        converted += 1; pawn_converted += t.has_pawns
print("converted", converted, "of which pawn tables", pawn_converted)
