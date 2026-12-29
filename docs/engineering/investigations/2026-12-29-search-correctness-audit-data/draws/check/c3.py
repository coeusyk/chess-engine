from uci import *
import chess, chess.engine
SF="@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2"
sf=chess.engine.SimpleEngine.popen_uci(SF); sf.configure({"Hash":64,"SyzygyPath":"@SHARED@/tb/men34"})
cases=[("1k6/8/8/2QQ4/8/2BR4/3K4/Nq6 b - - 0 1",range(2,6)),
       ("1B4k1/8/1K3QP1/8/8/5P2/4R3/3q4 b - - 0 1",range(5,9)),
       ("k7/8/1RN5/3R4/7q/4Q3/2KR4/8 b - - 0 1",range(4,7)),
       ("4q2k/5Q2/6P1/1P6/5Q2/8/2P5/1K6 b - - 0 1",range(3,7)),
       ("7k/6R1/8/3P4/3Q4/5R2/8/1qRK4 b - - 0 1",range(1,5)),
       ("8/7k/5Q2/6R1/P2P3B/4q3/8/3K4 b - - 0 1",range(1,5))]
for fen,depths in cases:
    b=chess.Board(fen)
    print(fen,"pieces",len(b.piece_map()),"valid",b.is_valid())
    e=E()
    seen={}
    for d in depths:
        out=e.go("position fen "+fen,f"go depth {d}")
        info=[l for l in out if l.startswith(f"info depth {d} ")]
        t=info[-1].split(); sc=" ".join(t[t.index("score")+1:t.index("score")+3]); mv=out[-1].split()[1]
        print("   develop depth",d,sc,mv)
        seen[mv]=1
    e.close()
    for mv in seen:
        i=sf.analyse(b,chess.engine.Limit(nodes=1500000),root_moves=[chess.Move.from_uci(mv)],game=object())
        print("   stockfish",mv,i["score"].pov(b.turn),"depth",i["depth"])
    i=sf.analyse(b,chess.engine.Limit(nodes=1500000),game=object())
    print("   stockfish best",i["pv"][0],i["score"].pov(b.turn))
sf.quit()
