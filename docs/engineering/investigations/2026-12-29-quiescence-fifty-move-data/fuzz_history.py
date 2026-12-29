"""Play random late positions on with game history and a warm table, clocks 70 to 99, and record every mate score.

Usage: python3 fuzz_history.py ENGINE.jar Classical|NNUE SEED SECONDS MATES.jsonl
"""
import json, random, subprocess, sys, time
import chess
jar, ev, seed, secs, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rng = random.Random(seed)
def pos():
    while True:
        b = chess.Board(None)
        extra = rng.randint(2, 9)
        sq = rng.sample(range(64), 2 + extra)
        b.set_piece_at(sq[0], chess.Piece(6, True)); b.set_piece_at(sq[1], chess.Piece(6, False))
        for s in sq[2:]:
            k = rng.choices([5,4,3,2,1],[5,4,2,2,3])[0]
            if k == 1 and chess.square_rank(s) in (0,7): break
            b.set_piece_at(s, chess.Piece(k, rng.random()<0.5))
        else:
            b.turn = rng.random()<0.5
            b.halfmove_clock = rng.randint(70,97); b.fullmove_number = 80
            if b.is_valid() and not b.is_game_over() and not b.is_insufficient_material(): return b
e = subprocess.Popen(["java","-Xmx512m","--add-modules","jdk.incubator.vector","-jar",jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
def send(line, until=None):
    e.stdin.write(line+"\n"); e.stdin.flush(); ls=[]
    while until:
        t=e.stdout.readline()
        if not t: sys.exit("engine stopped")
        ls.append(t.rstrip())
        if ls[-1].startswith(until): return ls
send("uci","uciok"); send("setoption name EvalType value "+ev); send("setoption name Hash value 16")
h=open(out,"w"); n=0; mates=0; t0=time.time()
while time.time()-t0 < secs:
    base = pos(); b = base.copy(); hist=[]
    send("ucinewgame"); send("isready","readyok")
    for ply in range(40):
        if b.is_game_over() or b.halfmove_clock>=100 or b.is_insufficient_material(): break
        fen = base.fen(en_passant="fen")
        go = rng.choice(["go depth 1","go depth 4","go depth 6","go depth 8","go depth 10","go nodes 100000"])
        ls = send("position fen "+fen+((" moves "+" ".join(hist)) if hist else "")+"\n"+go, "bestmove"); n+=1
        best = ls[-1].split()[1]
        for l in ls:
            if l.startswith("info ") and " score mate " in l:
                mates+=1
                m=int(l.split(" score mate ")[1].split()[0]); pv=l.split(" pv ",1)[1].split() if " pv " in l else []
                h.write(json.dumps({"base":fen,"hist":hist[:],"fen":b.fen(en_passant="fen"),"go":go,"mate":m,"pv":pv,"best":best})+"\n")
        if best=="0000": break
        mv = best if rng.random()<0.7 else rng.choice(list(b.legal_moves)).uci()
        b.push_uci(mv); hist.append(mv)
send("quit"); print("searches",n,"mate lines",mates)
