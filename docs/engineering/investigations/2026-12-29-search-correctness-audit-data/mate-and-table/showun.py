import json, chess, chess.syzygy
from verify import board_of
tb=chess.syzygy.open_tablebase('@SHARED@/tb/men34')
for l in open('../out/bad_unres3.jsonl'):
    r=json.loads(l)['rec']; b=board_of(r); c=b.copy(); c.push_uci(r['pv'][0])
    d=None
    if chess.popcount(c.occupied)<=4: d=tb.probe_dtz(c)
    print(r['ev'],r['mate'],b.fen(),'pv0',r['pv'][0],'dtz after',d,'men',chess.popcount(b.occupied),'pvlen',len(r['pv']),'go',r['go'],'mpv',r['mpv'],'nmoves',len(r['moves']))
import chess.engine
e=chess.engine.SimpleEngine.popen_uci('@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2'); e.configure({'Hash':32})
for l in open('../out/bad_unres3.jsonl'):
    r=json.loads(l)['rec']; b=board_of(r)
    i=e.analyse(b,chess.engine.Limit(nodes=3_000_000),root_moves=[chess.Move.from_uci(r['pv'][0])])
    print('claim',r['mate'],'SF',i['score'].relative)
e.quit()
