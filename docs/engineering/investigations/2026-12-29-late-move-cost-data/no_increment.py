"""Does Vex run out of time without an increment? One build plays both sides on a simulated clock. Measures time only, never a result.

python3 -I no_increment.py JAR EPD OUT.jsonl BASE_MS INC_MS GAMES MOVES PARALLEL [LAG_MS] [engine args...]
A side is out of time when its clock, less the measured time of the move and LAG_MS, falls below zero. The game then goes on with the clock
at zero counted once, that is, it ends there. No draw or repetition rule is applied, so a game lasts until mate, stalemate, the flag or MOVES moves
a side. The clock given to the engine is the one a GUI would send."""
import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

jar, epd, out = sys.argv[1:4]
base, inc, games, limit, parallel = (int(x) for x in sys.argv[4:9])
lag = int(sys.argv[9]) if len(sys.argv) > 9 else 0
extra = sys.argv[10:]
lines = [x.split(";")[0].strip() for x in open(epd, encoding="utf-8") if x.strip()]
fens = [" ".join(x.split()[:4]) + " 0 1" for x in lines[:: max(1, len(lines) // games)][:games]]
lock, sink = threading.Lock(), open(out, "a", encoding="utf-8")


class Engine:
    def __init__(self):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar, *extra], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.ask("uci", "uciok")
        self.send("setoption name Hash value 16")
        self.ask("isready", "readyok")

    def send(self, text):
        self.p.stdin.write(text + "\n")
        self.p.stdin.flush()

    def ask(self, text, wait):
        self.send(text)
        for line in self.p.stdout:
            if line.startswith(wait):
                return line.split()
        raise RuntimeError("engine ended")


def play(i):
    sides, clock, moves, used = [Engine(), Engine()], [base, base], [], [[], []]
    white = " w " in fens[i]
    end = "limit"
    for ply in range(2 * limit):
        s = ply % 2
        w, b = (clock[0], clock[1]) if white else (clock[1], clock[0])
        e = sides[s]
        e.send(f"position fen {fens[i]}" + (" moves " + " ".join(moves) if moves else ""))
        t = time.monotonic()
        best = e.ask(f"go wtime {max(1, int(w))} btime {max(1, int(b))} winc {inc} binc {inc}", "bestmove")[1]
        ms = 1000 * (time.monotonic() - t)
        if best in ("(none)", "0000"):
            end = "over"
            break
        used[s].append(round(ms, 1))
        clock[s] -= ms + lag
        if clock[s] < 0:
            end = "flag"
            break
        clock[s] += inc
        moves.append(best)
    for e in sides:
        e.send("quit")
        e.p.wait(10)
    row = {"game": i, "end": end, "moves": len(moves) // 2 + 1, "clock": [round(x) for x in clock], "used": used}
    with lock:
        sink.write(json.dumps(row) + "\n")
        sink.flush()
    return row


with ThreadPoolExecutor(parallel) as pool:
    rows = list(pool.map(play, range(games)))
flags = [r["moves"] for r in rows if r["end"] == "flag"]
print(f"base {base} inc {inc} lag {lag} {' '.join(x for x in extra if '/' not in x)}: games {len(rows)}, out of time {len(flags)} at moves {sorted(flags)}")
for k in (20, 40, 60, 80, 100, 150):
    t = [u[k] for r in rows for u in r["used"] if len(u) > k]
    left = [base - sum(u[:k]) - lag * k + inc * k for r in rows for u in r["used"] if len(u) > k]
    if t:
        print(f"  move {k}: sides {len(t)}, mean time {sum(t) / len(t):.1f} ms, clock before it, median {sorted(left)[len(left) // 2]:.0f} ms, least {min(left):.0f}")
