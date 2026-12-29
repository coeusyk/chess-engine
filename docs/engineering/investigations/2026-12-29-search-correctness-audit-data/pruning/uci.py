import subprocess, sys
JAR = '@SHARED@/jars/develop-7b347c2b.jar'
class E:
    def __init__(self, opts=(), jvm=()):
        self.p = subprocess.Popen(['java', '-XX:+UseSerialGC', '-Xmx512m', '--add-modules', 'jdk.incubator.vector', *jvm, '-jar', JAR],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send('uci'); self.opts = self.until('uciok')
        for n, v in opts:
            self.send('setoption name %s value %s' % (n, v))
        self.send('isready'); self.until('readyok')
    def send(self, s):
        self.p.stdin.write(s + '\n'); self.p.stdin.flush()
    def until(self, tok):
        out = []
        while True:
            l = self.p.stdout.readline()
            if not l: raise RuntimeError('eof ' + repr(out[-5:]))
            out.append(l.rstrip())
            if l.startswith(tok): return out
    def go(self, fen, args):
        self.send('ucinewgame'); self.send('isready'); self.until('readyok')
        self.send('position fen ' + fen)
        self.send('go ' + args)
        return self.until('bestmove')
    def quit(self):
        self.send('quit'); self.p.wait(timeout=10)
