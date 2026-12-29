import subprocess, sys, re, threading, queue, time

class Engine:
    def __init__(self, jar, opts=()):
        self.p = subprocess.Popen(['java', '-Xmx512m', '-jar', jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.q = queue.Queue()
        self.t = threading.Thread(target=self._read, daemon=True); self.t.start()
        self.send('uci'); self.wait('uciok')
        for o in opts: self.send(o)
        self.send('isready'); self.boot = self.wait('readyok')

    def _read(self):
        for line in self.p.stdout: self.q.put(line.rstrip('\n'))
        self.q.put(None)

    def send(self, s):
        self.p.stdin.write(s + '\n'); self.p.stdin.flush()

    def wait(self, prefix, timeout=60):
        out = []; end = time.time() + timeout
        while True:
            try: line = self.q.get(timeout=max(0.01, end - time.time()))
            except queue.Empty: raise TimeoutError(prefix + ' not seen: ' + '\n'.join(out[-5:]))
            if line is None: raise RuntimeError('engine died: ' + '\n'.join(out[-10:]))
            out.append(line)
            if line.startswith(prefix): return out

    def go(self, pos, gocmd, timeout=60):
        self.send(pos); self.send(gocmd)
        return self.wait('bestmove', timeout)

    def close(self):
        try: self.send('quit'); self.p.wait(5)
        except Exception: self.p.kill()

INFO = re.compile(r'info .*?depth (\d+).*?score (cp|mate) (-?\d+).*?(?: pv (.*))?$')
def infos(lines):
    res = []
    for l in lines:
        m = INFO.match(l)
        if m: res.append((int(m.group(1)), m.group(2), int(m.group(3)), (m.group(4) or '').split(), l))
    return res
