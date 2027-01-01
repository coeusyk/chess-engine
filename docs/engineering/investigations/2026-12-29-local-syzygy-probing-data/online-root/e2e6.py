import sys, time, chess, chess.syzygy; sys.path.insert(0, "@WORK@/work/rootfix/scripts")
from drive import E
tb=chess.syzygy.Tablebase(); tb.add_directory("@SHARED@/tb/men34")
cases=[("8/r7/7K/8/4Q2k/8/8/8 b - - 1 1","h4h3 e4e8 h3h4 e8e4 h4h3 e4e8 h3h4"),
       ("5r2/8/5k2/8/7Q/8/K7/8 b - - 1 1","f6g7 h4h5 g7f6 h5h4 f6g7 h4h5 g7f6"),
       ("5rk1/8/8/8/1K6/7Q/8/8 b - - 1 1","g8g7 h3f1 g7g8 f1h3 g8g7 h3f1 g7g8")]
for which in ["develop","fix"]:
    for go in ["go movetime 100","go wtime 3000 btime 3000","go wtime 60000 btime 60000"]:
        e = E(which, port=18782); time.sleep(1.0)
        for fen,mv in cases:
            e.send("ucinewgame")
            e.send(f"position fen {fen} moves {mv}"); t=time.time(); e.send(go); got,ok=e.until("bestmove",10)
            bm=got[-1].split()[1]
            b=chess.Board(fen)
            for m in mv.split(): b.push_uci(m)
            b.push_uci(bm)
            v = "draw by threefold" if b.is_repetition(3) else {0:"draw",2:"LOSES",-2:"wins"}.get(tb.probe_wdl(b),tb.probe_wdl(b))
            print(f"{which:8s} {go:28s} {time.time()-t:.2f}s {fen.split()[0]:28s} bestmove {bm} infos={len(got)-1} -> {v}")
        e.quit()
