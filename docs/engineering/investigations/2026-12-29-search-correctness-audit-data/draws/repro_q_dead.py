from uci_run import *
import chess, chess.syzygy
F = "8/8/3k4/5n2/3P4/8/1B6/4K3 b - - 0 1"
b = chess.Board(F); b.push_uci("f5d4")
print("table wdl after f5d4:", chess.syzygy.open_tablebase("@SHARED@/tb/men34").probe_wdl(b))
for d in (1, 2):
    out = run(["setoption name MultiPV value 30", "ucinewgame", "position fen " + F, f"go depth {d}"])
    for l in out:
        if l.endswith(" pv f5d4") or " pv f5d4 " in l or l.startswith("bestmove"):
            print(d, l)
