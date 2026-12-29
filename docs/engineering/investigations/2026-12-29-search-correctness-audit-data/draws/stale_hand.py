import chess, subprocess
SF="@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2"
def stale_moves(f):
    b=chess.Board(f); assert b.is_valid(), b.status()
    out=[]
    for m in b.legal_moves:
        c=b.copy(); c.push(m)
        if c.is_stalemate(): out.append(m.uci())
    return out
for f in ["kb6/p1p5/P7/2P5/8/8/8/6K1 w - - 0 1",
          "kb6/p1p5/P7/2P5/8/6K1/8/8 w - - 0 1",
          "kb6/p1p5/P7/2P5/8/8/5K2/8 w - - 0 1",
          "kb6/p1p5/P7/2P5/8/8/7K/8 w - - 0 1",
          "kbn5/p1p5/P7/2P5/8/8/8/6K1 w - - 0 1",
          "5bk1/5p1p/7P/5P2/8/8/8/1K6 w - - 0 1"]:
    b=chess.Board(f); print(f, stale_moves(f))
    p=subprocess.Popen([SF],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    p.stdin.write(f"setoption name MultiPV value 3\nposition fen {f}\ngo depth 30\n"); p.stdin.flush()
    last={}
    for l in p.stdout:
        t=l.split()
        if 'multipv' in t and 'score' in t:
            i=t.index('multipv'); s=t.index('score'); v=t.index('pv')
            last[t[i+1]]=(t[s+1],t[s+2],t[v+1])
        if l.startswith('bestmove'): break
    p.stdin.write("quit\n"); p.stdin.flush()
    print("  SF", sorted(last.items()))
