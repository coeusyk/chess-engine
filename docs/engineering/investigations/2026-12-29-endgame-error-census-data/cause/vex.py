"""Minimal UCI driver for the develop jar (7b347c2b). One process per (evaluator); searches are fixed-node."""
import subprocess, os, time
JAR = '@SHARED@/jars/develop-7b347c2b.jar'
BASE = {'Threads': '1', 'Hash': '64', 'OwnBook': 'false', 'SyzygyOnline': 'false', 'Contempt': '0'}
EVALS = {'classical': {'EvalType': 'Classical'}, 'empyrean': {'EvalType': 'NNUE', 'EvalFile': '<empty>', 'StrictNnue': 'true'}}

class Vex:
    def __init__(self, evaluator, extra_java=()):
        env = dict(os.environ); env.pop('JAVA_TOOL_OPTIONS', None); env.pop('_JAVA_OPTIONS', None)
        self.p = subprocess.Popen(['java', '-Xss8m', '-XX:+UseSerialGC', '-XX:CICompilerCount=2', '--add-modules', 'jdk.incubator.vector', *extra_java, '-jar', JAR],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env, bufsize=1)
        self.evaluator = evaluator
        self.send('uci'); self.until('uciok')
        for k, v in {**BASE, **EVALS[evaluator]}.items():
            self.send(f'setoption name {k} value {v}')
        self.send('isready'); self.until('readyok')
        self.info = []

    def send(self, s):
        self.p.stdin.write(s + '\n'); self.p.stdin.flush()

    def until(self, prefix):
        out = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError('engine ended: ' + ' | '.join(out[-5:]))
            line = line.rstrip('\n'); out.append(line)
            if line.startswith(prefix):
                return out

    def newgame(self):
        self.send('ucinewgame'); self.send('isready'); self.until('readyok')

    def search(self, fen, moves=(), nodes=200000, only=(), newgame=False):
        if newgame:
            self.newgame()
        self.send('position fen ' + fen + ((' moves ' + ' '.join(moves)) if moves else ''))
        self.send(f'go nodes {nodes}' + ((' searchmoves ' + ' '.join(only)) if only else ''))
        lines = self.until('bestmove')
        r = {'move': lines[-1].split()[1], 'score_kind': None, 'score': None, 'depth': None, 'seldepth': None, 'nodes': None}
        for l in reversed(lines):
            t = l.split()
            if len(t) > 2 and t[0] == 'info' and 'score' in t and 'lowerbound' not in t and 'upperbound' not in t and 'depth' in t:
                i = t.index('score'); r['score_kind'] = t[i + 1]; r['score'] = int(t[i + 2])
                for k in ('depth', 'seldepth', 'nodes'):
                    if k in t: r[k] = int(t[t.index(k) + 1])
                break
        err = [l for l in lines if 'strict mode' in l or 'network unavailable' in l]
        if err:
            raise RuntimeError(err[0])
        r['info'] = next((l for l in lines if l.startswith('info string') and 'NNUE' in l), None)
        return r

    def close(self):
        try:
            self.send('quit'); self.p.wait(timeout=10)
        except Exception:
            self.p.kill()
