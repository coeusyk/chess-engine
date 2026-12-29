import uci
fen='3r2k1/5ppp/8/8/8/8/q2Q1PPP/3R2K1 w - - 0 1'
e=uci.Eng('Classical')
from collections import Counter
for go in ['go nodes 4','go movetime 1','go wtime 1 btime 1','go wtime 20 btime 20']:
    c=Counter()
    for i in range(40):
        e.new(); l=e.go('position fen '+fen,go); inf=uci.parse(l)
        c[(l[-1].split()[1], (inf[-1]['kind'],inf[-1]['val']) if inf else None)]+=1
    print(go,dict(c))
e.close()
