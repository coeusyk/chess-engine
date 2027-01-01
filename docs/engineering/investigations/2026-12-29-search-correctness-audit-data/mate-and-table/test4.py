import chess, chess.syzygy, uci
tb=chess.syzygy.open_tablebase('@SHARED@/tb/men34')
cases=[eval(l) for l in open('../out/find4.txt')]
def outcome(b,m):
    b=b.copy(); b.push_uci(m)
    if b.is_checkmate(): return 'mate'
    d=tb.probe_dtz(b)
    if d==0 or abs(d)+b.halfmove_clock>100 or b.halfmove_clock>=100: return 'draw(dtz=%d,clk=%d)'%(d,b.halfmove_clock)
    return 'WIN' if d<0 else 'LOSS'
for ev in ['Classical','NNUE']:
    e=uci.Eng(ev,hash_mb=16); n=thrown=0
    for fen,fake,wins in cases:
        b=chess.Board(fen)
        e.new()
        lines=e.go('position fen '+fen,'go wtime 60000 btime 60000 winc 1000 binc 1000')
        inf=uci.parse(lines); best=lines[-1].split()[1]
        o=outcome(b,best)
        n+=1; thrown+= o.startswith('draw')
        print(ev,fen,'| best',best,o,'| score',inf[-1]['kind'],inf[-1]['val'],'depth',inf[-1]['depth'],'| winning:',wins)
    print(ev,'thrown',thrown,'of',n)
    e.close()
