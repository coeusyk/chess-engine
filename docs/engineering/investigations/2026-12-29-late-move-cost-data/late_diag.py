"""Where the time of a late move goes. The loop of no_increment.py (#601) with the engine's own stamps beside the driver's.

python3 -I late_diag.py JAR EPD OUT.jsonl BASE_MS GAMES MOVES PARALLEL OFFSET [engine args...]
time.perf_counter_ns and System.nanoTime read the same counter on Windows, so stamps of both processes are comparable there; `skew` checks it.
Each row: driver stamps before position, after position (the clock of #601 starts here), after go, bestmove read; the engine's nine stamps; depth, nodes, limits,
collections, ms of collection, ms of compilation."""
import json, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
jar, epd, out = sys.argv[1:4]
base, games, limit, parallel, offset = (int(x) for x in sys.argv[4:9])
extra = sys.argv[9:]
lines = [x.split(";")[0].strip() for x in open(epd, encoding="utf-8") if x.strip()]
step = max(1, len(lines) // games)
fens = [" ".join(x.split()[:4]) + " 0 1" for x in lines[offset::step][:games]]
lock, sink = threading.Lock(), open(out, "w", encoding="utf-8")


class Engine:
    def __init__(self):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar, *extra], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, bufsize=1)
        self.late, self.ready = [], threading.Semaphore(0)
        threading.Thread(target=self.read_err, daemon=True).start()
        self.ask("uci", "uciok")
        self.send("setoption name Hash value 16")
        self.ask("isready", "readyok")

    def read_err(self):
        for l in self.p.stderr:
            if l.startswith("LATE"):
                self.late.append([int(x) for x in l.split()[1:]])
                self.ready.release()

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
    sides, clock, moves, rows, end = [Engine(), Engine()], [base, base], [], [], "limit"
    white = " w " in fens[i]
    for ply in range(2 * limit):
        s = ply % 2
        w, b = (clock[0], clock[1]) if white else (clock[1], clock[0])
        e = sides[s]
        n = len(e.late)
        t0 = time.perf_counter_ns()
        e.send(f"position fen {fens[i]}" + (" moves " + " ".join(moves) if moves else ""))
        t1 = time.perf_counter_ns()
        e.send(f"go wtime {max(1, int(w))} btime {max(1, int(b))} winc 0 binc 0")
        t2 = time.perf_counter_ns()
        for line in e.p.stdout:
            if line.startswith("bestmove"):
                break
        t3 = time.perf_counter_ns()
        best = line.split()[1]
        if best in ("(none)", "0000"):
            end = "over"
            break
        if e.ready.acquire(timeout=0.05):  # no line for a forced move, which is answered without a search
            rows.append([i, s, len(moves), round(clock[s], 1), t0, t1, t2, t3, *e.late[-1]])
        else:
            rows.append([i, s, len(moves), round(clock[s], 1), t0, t1, t2, t3])
        clock[s] -= (t3 - t1) / 1e6
        if clock[s] < 0:
            end = "flag"
            break
        moves.append(best)
    for e in sides:
        e.send("quit")
        e.p.wait(10)
    with lock:
        sink.write(json.dumps({"game": i, "end": end, "clock": clock, "fen": fens[i], "moves": moves, "rows": rows}) + "\n")
        sink.flush()
    return end


with ThreadPoolExecutor(parallel) as pool:
    print(list(pool.map(play, range(games))))
