import subprocess, threading, queue, time, chess, random, sys

JAR = "@SHARED@/jars/develop-7b347c2b.jar"

class Eng:
    def __init__(self, opts=(), jvm=("-Xmx512m",)):
        self.p = subprocess.Popen(["java", *jvm, "--add-modules", "jdk.incubator.vector", "-jar", JAR],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.q = queue.Queue(); self.log = []; self.err = []
        threading.Thread(target=self._rd, daemon=True).start()
        threading.Thread(target=self._rde, daemon=True).start()
        self.send("uci"); self.wait("uciok", 30)
        for k, v in opts: self.send(f"setoption name {k} value {v}")
        self.send("isready"); self.wait("readyok", 30)
    def _rd(self):
        for l in self.p.stdout:
            l = l.rstrip("\n"); self.log.append((time.time(), l)); self.q.put(l)
        self.q.put(None)
    def _rde(self):
        for l in self.p.stderr:
            self.err.append(l.rstrip("\n"))
    def send(self, s):
        self.p.stdin.write(s + "\n"); self.p.stdin.flush()
    def wait(self, prefix, t=10, collect=None):
        end = time.time() + t
        while True:
            left = end - time.time()
            if left <= 0: return None
            try: l = self.q.get(timeout=left)
            except queue.Empty: return None
            if l is None: return None
            if collect is not None: collect.append(l)
            if l.startswith(prefix): return l
    def barrier(self, collect=None):
        self.send("isready"); return self.wait("readyok", 60, collect)
    def close(self):
        try: self.send("quit"); self.p.wait(10)
        except Exception: self.p.kill()

def check_answer(board, lines, root_moves=None):
    """Returns list of problems for info pv lines and the bestmove line."""
    probs = []
    legal = {m.uci() for m in board.legal_moves}
    for l in lines:
        if l.startswith("info ") and " pv " in l:
            b = board.copy()
            for u in l.split(" pv ")[1].split():
                m = chess.Move.from_uci(u)
                if m not in b.legal_moves: probs.append(f"illegal pv {u} in {l}"); break
                b.push(m)
    bm = [l for l in lines if l.startswith("bestmove")]
    if len(bm) != 1: probs.append(f"bestmove count {len(bm)}"); return probs
    parts = bm[0].split()
    mv = parts[1]
    if not legal:
        if mv != "0000": probs.append(f"move {mv} in terminal")
        return probs
    if mv not in legal: probs.append(f"illegal bestmove {mv}"); return probs
    if root_moves and mv not in root_moves: probs.append(f"bestmove {mv} outside searchmoves {root_moves}")
    if len(parts) > 2:
        if parts[2] != "ponder" or len(parts) != 4: probs.append(f"malformed {bm[0]}")
        else:
            b = board.copy(); b.push_uci(mv)
            if chess.Move.from_uci(parts[3]) not in b.legal_moves: probs.append(f"illegal ponder move {bm[0]}")
    return probs
