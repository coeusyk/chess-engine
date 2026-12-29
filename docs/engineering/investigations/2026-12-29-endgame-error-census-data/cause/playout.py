"""playout.py JOBS.jsonl SHARD NSHARDS OUT.jsonl
Play a table ending from a start position with the develop jar at a fixed node budget against the four-man study's defence
(longest resistance by clock + DTZ; in drawn positions Stockfish 17.1 picks among drawing moves). Harness: play() of tools/endgame_assessment.py
and LocalTables of four_men.py, both from the committed code. Job: {key, evaluator, fen, nodes, goal}."""
import sys, json, time, importlib.util
from pathlib import Path
sys.path.insert(0, '@WORK@/work/d/classify')
import vex
WT = Path('@WORK@/wt/d')
FM = WT / 'docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities-data/four-men/four_men.py'
spec = importlib.util.spec_from_file_location('four_men', FM); fm = importlib.util.module_from_spec(spec); spec.loader.exec_module(fm)
tool = fm.tool
SF = '@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2'

class Wrap:
    def __init__(self, v): self.v, self.log = v, []
    def search(self, fen, moves, nodes, only=()):
        r = self.v.search(fen, moves, nodes, tuple(only))
        self.log.append([r['move'], r['score_kind'], r['score'], r['depth']])
        return r

jobs = [json.loads(l) for l in open(sys.argv[1])]
shard, n, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
done = set()
try:
    done = {json.loads(l)['key'] for l in open(outp)}
except FileNotFoundError:
    pass
tables = fm.LocalTables('@SHARED@/tb/men34')
# 5-man positions: all 5-man tables present at run time
tables.tables.add_directory('@SHARED@/tb/men5')
engines = {}
for i, job in enumerate(jobs):
    if i % n != shard or job['key'] in done:
        continue
    e = engines.get(job['evaluator'])
    if e is None:
        e = engines[job['evaluator']] = vex.Vex(job['evaluator'])
        e.search('8/8/4k3/6RK/2r3P1/8/8/8 b - - 5 73', nodes=300000, newgame=True)
    e.newgame()
    w = Wrap(e)
    tool.VEX_NODES = job['nodes']
    t = time.time()
    end = time.monotonic() + 3000
    if job['goal'] == 'win':
        g = tool.play(job['fen'], w, None, tables)
    else:
        with tool.Engine([SF], tool.SF_OPTIONS, end) as tester:
            g = tool.play(job['fen'], w, tester, tables)
    rec = {**job, 'result': g['result'], 'ending': g.get('ending'), 'after': g.get('after'), 'plies': g.get('plies'), 'moves': g['moves'], 'searches': w.log, 'seconds': round(time.time() - t, 1)}
    with open(outp, 'a') as out:
        out.write(json.dumps(rec) + '\n')
for e in engines.values():
    e.close()
