from uci import *
import chess, chess.syzygy
tb=chess.syzygy.open_tablebase("@SHARED@/tb/men34")
F="8/8/3k4/5n2/3P4/8/1B6/4K3 b - - 0 1"
b=chess.Board(F); print("valid", b.is_valid())
b.push_uci("f5d4"); print("after f5d4 wdl",tb.probe_wdl(b),"insuff",b.is_insufficient_material())
for m in b.legal_moves:
    c=b.copy(); c.push(m)
    print("   reply",m.uci(),"wdl",0 if c.is_insufficient_material() else tb.probe_wdl(c), "dead" if c.is_insufficient_material() else "")
for ev in ("Classical","NNUE"):
    e=E([("MultiPV",30),("EvalType",ev)])
    for d in (1,2,3):
        out=e.go("position fen "+F,f"go depth {d}")
        r=lines(out); print(ev,"d",d,"f5d4",r.get("f5d4"),out[-1])
    e.close()
