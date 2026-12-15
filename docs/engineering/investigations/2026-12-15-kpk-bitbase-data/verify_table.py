"""Builds the king and pawn table twice without any engine code and compares both with the embedded file, byte by byte.

Reference 1 is Syzygy (python-chess, KPvK, KQvK and KRvK files), reference 2 is kpk_solve.py, the Python solver of the
2026-12-02 study. Illegal positions are never wins. Layout: side to move (0 the side without the pawn), pawn square on files a to d
and ranks 2 to 7, king of the pawn side, one big-endian 64-bit word per king, bit = the other king, a1 = 0.
Usage: python verify_table.py KPK_BIN SYZYGY_DIR KPK_SOLVE_PY"""
import hashlib, importlib.util, struct, sys
import chess, chess.syzygy

spec = importlib.util.spec_from_file_location("kpk_solve", sys.argv[3])
solver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(solver)
table = open(sys.argv[1], "rb").read()


def build(win):
    out, legal, wins = bytearray(), 0, 0
    for side in (0, 1):
        for p in range(8, 56):
            if p % 8 > 3:
                continue
            for wk in range(64):
                bits = 0
                for bk in range(64):
                    if chess.square_distance(wk, bk) < 2 or p in (wk, bk):
                        continue
                    b = chess.Board(None)
                    b.set_piece_at(wk, chess.Piece(6, True)); b.set_piece_at(bk, chess.Piece(6, False)); b.set_piece_at(p, chess.Piece(1, True))
                    b.turn = bool(side)
                    if not b.is_valid():
                        continue
                    legal += 1
                    if win(b, side, wk, bk, p):
                        wins += 1
                        bits |= 1 << bk
                out += struct.pack(">Q", bits)
    return bytes(out), legal, wins


with chess.syzygy.open_tablebase(sys.argv[2]) as t:
    syzygy = build(lambda b, side, wk, bk, p: abs(t.probe_wdl(b)) == 2)
states, _, _, win, _, _ = solver.solve()
solved = build(lambda b, side, wk, bk, p: win[states[(wk, bk, p, 1 - side)]])
for name, (data, legal, wins) in (("Syzygy", syzygy), ("kpk_solve.py", solved)):
    diff = sum(bin(x ^ y).count("1") for x, y in zip(data, table))
    print(f"{name}: {legal} legal positions with the pawn on files a to d, {wins} wins, {diff} bits differ, identical file: {data == table}")
print("SHA-256", hashlib.sha256(table).hexdigest())
