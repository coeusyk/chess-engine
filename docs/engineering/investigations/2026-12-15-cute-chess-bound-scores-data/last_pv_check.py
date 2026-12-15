"""Does the last reported variation start with bestmove? Node-limited searches, so no clock is involved.

    python3 last_pv_check.py SELECTED.json OLD.jar NEW.jar

SELECTED.json is the external assessment selection (30 positions). Each is searched with 30 node limits, one process per jar,
Hash 16, book off and ucinewgame before every search.
"""
import json, subprocess, sys
fens=[r['fen'] for r in json.load(open(sys.argv[1]))]
out={}
for jar in sys.argv[2:]:
    p=subprocess.Popen(['java','--add-modules','jdk.incubator.vector','-jar',jar],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
    def s(c): p.stdin.write(c+'\n'); p.stdin.flush()
    s('uci'); s('setoption name OwnBook value false'); s('setoption name Hash value 16')
    mism=totals=0; res=[]
    for f in fens:
        for n in range(1000,30001,1000):
            s('ucinewgame'); s('position fen '+f); s(f'go nodes {n}')
            pv=None
            for l in p.stdout:
                if l.startswith('info nodes '): totals+=1
                if ' pv ' in l: pv=l.split(' pv ')[1].split()[0]
                if l.startswith('bestmove'): break
            b=l.split()[1]; res.append(l.strip()); mism+=pv!=b
    s('quit'); p.wait(10); out[jar]=res
    print(jar.split('/')[-1],'searches',len(res),'last PV differs from bestmove',mism,'totals-only lines',totals)
a,b=out.values(); print('bestmove lines identical:',a==b)
