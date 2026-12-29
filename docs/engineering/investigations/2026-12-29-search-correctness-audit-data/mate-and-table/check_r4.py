import json, sys, chess
from uci import *
W='@WORK@/work/c1-verify'
recs=[json.loads(l)['rec'] for l in open(SP+'/work/c1/out/bad_2.jsonl') if json.loads(l)['verdict'].startswith('FALSE')]
def run(e,ev,fen,moves,go):
    e.send('setoption name EvalType value '+ev); e.send('ucinewgame'); e.cmd('isready','readyok')
    e.send('position fen '+fen+((' moves '+' '.join(moves)) if moves else ''))
    out=e.cmd(go,'bestmove'); sc=[l for l in out if ' score ' in l]
    return (sc[-1].split(' score ')[1].split(' nodes')[0] if sc else None), out[-1].split()[1]
fours=[eval(l) for l in open(SP+'/work/c1/out/find4.txt')]
for jar in [JAR, W+'/fixed.jar']:
    e=E(jar=jar); e.cmd('uci','uciok')
    for ev in ['Classical','NNUE']:
        wrong=sum(run(e,ev,f,[], 'go depth 6')[1] in fake for f,fake,wins in fours)
        mates=sum((run(e,ev,f,[], 'go depth 1')[0] or '').startswith('mate') for f,fake,wins in fours)
        print(jar.split('/')[-1],ev,'find4: drawing move played',wrong,'/',len(fours),' mate at d1',mates)
        print('  7man', run(e,ev,'6k1/5ppp/8/8/8/8/1r3PPP/Q5K1 w - - 98 80',[], 'go depth 10'))
    # replay the claims (cold table), same go command
    still=0; tot=0
    for r in recs:
        if r['moves']: continue
        tot+=1
        sc,bm=run(e,r['ev'],r['fen'],r['moves'],r['go'])
        if sc and sc.startswith('mate %d'%r['mate']) and bm==r['pv'][0]: still+=1
    print(jar.split('/')[-1],'replayed false claims still present:',still,'/',tot)
    e.quit()
