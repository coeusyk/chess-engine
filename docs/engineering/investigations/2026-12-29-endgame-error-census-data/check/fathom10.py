import csv, subprocess, chess, re, random
E=list(csv.DictReader(open('@WORK@/work/d/out/errors.tsv'),delimiter='\t'))
P='@SHARED@/tb/men34:@SHARED@/tb/men5'
F='@SHARED@/fathom'
def fath(fen,path=P):
    o=subprocess.run([F,f'--path={path}',fen],capture_output=True,text=True).stdout
    w=re.search(r'\[WDL "(\w+)"\]',o); d=re.search(r'\[DTZ "(-?\d+)"\]',o)
    return (w.group(1) if w else None, d.group(1) if d else None, o[:200] if not w else '')
# the listed failures: (fen, uci) pairs taken from the census summary
listed=[('8/8/4k3/6RK/2r3P1/8/8/8 b - - 5 73','e6f7'),('q7/2QK2P1/8/8/8/8/1k6/8 b - - 56 87','a8a4'),('5k2/1R6/4K3/8/7b/8/8/8 b - - 70 115','h4e1'),
 ('8/4B3/k7/3K4/8/P7/8/8 b - - 10 98','a6b5'),('8/6p1/8/7k/8/7K/8/8 b - - 8 65','g7g5'),('8/4k3/8/8/4K3/4P3/8/8 b - - 0 83','e7d6'),
 ('1K6/8/N2k4/8/8/2r5/8/8 b - - 77 131','c3a3'),('8/8/8/2k5/8/3K4/2P5/8 w - - 3 70','c2c4'),('6k1/8/7n/4n3/8/1K6/7P/8 w - - 4 50','b3b4'),
 ('8/8/6k1/5p2/3K4/8/8/8 w - - 6 51','d4d5')]
extra=[(r['fen'],r['uci']) for r in random.Random(3).sample([r for r in E if int(r['halfmove_clock'])>40],10)]
for lab,L in (('LISTED',listed),('RANDOM clock>40',extra)):
    for fen,u in L:
        row=next(r for r in E if r['fen']==fen and r['uci']==u)
        b=chess.Board(fen); b.push_uci(u); a=b.fen()
        print(lab,fen,u,'men',row['men'],'census',row['before'],'->',row['after'],'| before',fath(fen),'| after(opp view)',fath(a),a)
