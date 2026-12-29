"""With en passant the only legal move and the side in check, the position without the right is mate, so a KRPvKP
table that calls it a draw cannot occur. Split those rows off, add the other forced ones, and read the checked ones
with a KRPvKP table that says loss."""
import struct, sys, chess, chess.syzygy
src, fake, fake_mate, out_free, out_mate = sys.argv[1:]
exec(open(src.replace("expected_fake.txt", "fake_ep.py")).read().split("def constant_table")[0].split("folder, out")[0])
def forced(b): return all(b.is_en_passant(m) for m in b.legal_moves)
rows = [l.rstrip("\n").split("|") for l in open(src)]
free = [r for r in rows if not (forced(chess.Board(r[0])) and chess.Board(r[0]).is_check())]
checked = [r for r in rows if forced(chess.Board(r[0])) and chess.Board(r[0]).is_check()]
# KRPvKP = loss for the side to move, KRvKP as before
data = bytearray(open(f"{fake}/KRPvKP.rtbw", "rb").read())
assert data.count(bytes([0x80, 2])) == 8
data = data.replace(bytes([0x80, 2]), bytes([0x80, 0]))
open(f"{fake_mate}/KRPvKP.rtbw", "wb").write(data)
open(f"{fake_mate}/KRvKP.rtbw", "wb").write(open(f"{fake}/KRvKP.rtbw", "rb").read())
tb = chess.syzygy.Tablebase(); tb.add_directory(fake_mate)
with open(out_mate, "w") as fh:
    for r in checked:
        fh.write(f"{r[0]}|{tb.probe_wdl(chess.Board(r[0]))}|-\n")
with open(out_free, "w") as fh:
    fh.write("".join("|".join(r) + "\n" for r in free))
print("free", len(free), "of which forced", sum(forced(chess.Board(r[0])) for r in free), "forced in check", len(checked))
