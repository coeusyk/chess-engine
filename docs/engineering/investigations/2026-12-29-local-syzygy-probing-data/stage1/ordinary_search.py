"""Does an open SyzygyPath cost anything in an ordinary search?

  python -I ordinary_search.py JAR TABLES FENS NETWORK

Searches every position with more than five men to depth 13 with cleared state, with and without the tables, in alternating order for seven
rounds in one process each. Moves, scores and nodes have to be the same. Prints the paired time ratios.
"""
import os
import statistics as st
import subprocess
import sys
import time

jar, tables, fens, network = sys.argv[1:5]
java = os.environ.get("JAVA", "java")
positions = [l.strip() for l in open(fens) if "/" in l and sum(c.isalpha() for c in l.split()[0]) > 5]


class Engine:
    def __init__(self, options):
        self.p = subprocess.Popen([java, "--add-modules", "jdk.incubator.vector", "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.ask("uci", "uciok")
        for name, value in options:
            self.say(f"setoption name {name} value {value}")
        self.ask("isready", "readyok")

    def say(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def ask(self, line, end):
        self.say(line)
        out = []
        while True:
            answer = self.p.stdout.readline()
            if not answer:
                raise SystemExit("the engine ended")
            out.append(answer.strip())
            if answer.startswith(end):
                return out

    def round(self):
        """Seconds for all positions, and what was answered (last info line without its times, and the move)."""
        took, said = 0.0, []
        for fen in positions:
            self.say("ucinewgame")
            self.say("position fen " + fen)
            self.ask("isready", "readyok")
            start = time.perf_counter()
            out = self.ask("go depth 13", "bestmove")
            took += time.perf_counter() - start
            words = next(l for l in reversed(out) if l.startswith("info depth")).split()
            said.append((words[words.index("nodes") + 1], words[words.index("score") + 1:words.index("score") + 3], out[-1]))
        return took, said


for name, options in (("Classical", [("EvalType", "Classical")]), ("Empyrean I", [("EvalFile", network), ("EvalType", "NNUE")])):
    common = [("Hash", "16"), ("OwnBook", "false"), *options]
    plain, tabled = Engine(common), Engine([*common, ("SyzygyPath", tables)])
    plain.round(), tabled.round()  # warm-up, not counted
    ratios, a, b, same = [], [], [], True
    for i in range(7):
        first, second = (plain, tabled) if i % 2 == 0 else (tabled, plain)
        x, y = first.round(), second.round()
        p, t = (x, y) if first is plain else (y, x)
        same &= p[1] == t[1]
        a.append(p[0]), b.append(t[0]), ratios.append(t[0] / p[0])
    print(f"{name}: {len(positions)} positions, depth 13, nodes {sum(int(s[0]) for s in p[1]):,}, answers the same {same}, median seconds without "
          f"{st.median(a):.2f} and with tables {st.median(b):.2f}, median paired ratio {st.median(ratios):.3f}, range {min(ratios):.3f} to {max(ratios):.3f}")
    for e in (plain, tabled):
        e.say("quit")
        e.p.wait(10)
