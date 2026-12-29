from uci import *
import chess
for f in ["4k3/8/8/8/8/4B3/8/2B1K3 w - - 0 1","2b1kb2/8/8/8/8/8/8/4K3 b - - 0 1"]:
    b=chess.Board(f); print(f,"python-chess insufficient:",b.is_insufficient_material())
    for ev in ("Classical","NNUE"):
        e=E([("EvalType",ev)]); out=e.go("position fen "+f,"go depth 8"); e.close()
        print(" ",ev,[l for l in out if l.startswith("info depth 8")][-1].split(" pv ")[0], out[-1])
