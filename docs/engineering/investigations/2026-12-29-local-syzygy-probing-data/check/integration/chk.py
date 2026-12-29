import sys, chess, chess.syzygy
S='@SHARED@/tb'
tb=chess.syzygy.Tablebase(); tb.add_directory(S+'/men34'); tb.add_directory(S+'/men5')
bad=[]; n=0
for l in open(sys.argv[1]):
    if '|' not in l: continue
    fen, mv = l.strip().split('|'); b=chess.Board(fen); n+=1
    b.push_uci(mv)
    if b.is_checkmate(): continue
    w=-tb.probe_wdl(b) if not b.is_insufficient_material() else 0
    z=tb.probe_dtz(b)
    if w != 2 or abs(z)+b.halfmove_clock > 100: bad.append((fen,mv,w))
print(sys.argv[1], n, 'answers that give up the win:', len(bad), bad[:4])
