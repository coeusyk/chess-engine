"""A minimal UCI driver: one process per (jar, evaluator)."""
import subprocess


class Engine:
    def __init__(self, jar, evaluator):
        self.p = subprocess.Popen(["java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-jar", jar], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci")
        self.until("uciok")
        if evaluator == "nnue":
            # relative to the worktree root, where every script is started
            self.send("setoption name EvalFile value networks/empyrean-1/empyrean-1.nnue")
            self.send("setoption name EvalType value NNUE")
        self.send("isready")
        self.until("readyok")

    def send(self, line):
        self.p.stdin.write(line + "\n")

    def until(self, prefix):
        lines = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine ended: " + " | ".join(lines[-5:]))
            line = line.strip()
            lines.append(line)
            if line.startswith(prefix):
                return lines

    def search(self, position, go):
        """Returns (bestmove, score, nodes, lines). score is ('cp'|'mate', value, bound) or None."""
        self.send("ucinewgame")
        self.send(position)
        self.send(go)
        lines = self.until("bestmove")
        best = lines[-1].split()[1]
        score, nodes = None, 0
        for line in lines:
            t = line.split()
            if t[:1] == ["info"] and "score" in t:
                i = t.index("score")
                bound = t[i + 3] if i + 3 < len(t) and t[i + 3] in ("lowerbound", "upperbound") else ""
                score = (t[i + 1], int(t[i + 2]), bound)
                if "nodes" in t:
                    nodes = int(t[t.index("nodes") + 1])
        return best, score, nodes, lines

    def close(self):
        self.send("quit")
        self.p.wait(timeout=30)
