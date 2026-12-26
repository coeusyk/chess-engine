"""diag.py OUT.jsonl   diagnosis after the gate, no verdict. Run in the folder with the jars, positions beside this script.

bench   the 31 bench positions at the settings of the gate (16 MB, depth 13), a fresh JVM per run, time per position, peak memory of the process
nodes   the searches with the most work in second passes (64 MB, the node budget of the record), warm JVM
depth   the late positions whose tree grew or shrank most at depth 10 (64 MB), warm JVM
"""
import ctypes, json, pathlib, subprocess, sys, time
from ctypes import wintypes

HERE = pathlib.Path(__file__).resolve().parent
VARIANTS = {"develop": ("develop-722c336a.jar", []), "mate-verify": ("mate-verify.jar", []), "switch-off": ("mate-verify.jar", ["-Dvex.off=mate_verify"])}


class Mem(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "peak_ws", "ws", "qpp", "qp", "qpnp", "qnp", "commit", "peak_commit")]


def memory(p):
    m = Mem(); m.cb = ctypes.sizeof(m)
    f = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    f.argtypes = [wintypes.HANDLE, ctypes.POINTER(Mem), wintypes.DWORD]
    if not f(wintypes.HANDLE(int(p._handle)), ctypes.byref(m), m.cb):
        raise SystemExit("no memory reading")
    return {"peak_working_set_mib": round(m.peak_ws / 2**20, 1), "peak_commit_mib": round(m.peak_commit / 2**20, 1)}


class Engine:
    def __init__(self, variant, ev, hash_mb):
        jar, jvm = VARIANTS[variant]
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", *jvm, "-jar", jar], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.say("uci"); self.until("uciok")
        for o in [f"Hash value {hash_mb}", "OwnBook value false"] + (["EvalType value NNUE", "EvalFile value empyrean-1.nnue"] if ev == "empyrean" else ["EvalType value Classical"]):
            self.say("setoption name " + o)
        self.say("isready"); self.until("readyok")

    def say(self, x):
        self.p.stdin.write(x + "\n"); self.p.stdin.flush()

    def until(self, w):
        out = []
        for line in self.p.stdout:
            out.append(line.strip())
            if line.startswith(w):
                return out
        raise SystemExit("engine died")

    def search(self, fen, go):
        self.say("ucinewgame"); self.say("isready"); self.until("readyok"); self.say("position fen " + fen)
        t = time.perf_counter(); self.say(go); lines = self.until("bestmove"); t = time.perf_counter() - t
        info = [x.split() for x in lines if x.startswith("info") and " nodes " in x]
        return {"ms": round(t * 1000, 2), "nodes": int(info[-1][info[-1].index("nodes") + 1]), "best": lines[-1].split()[1]}

    def close(self):
        m = memory(self.p); self.say("quit"); self.p.wait(); return m


def main():
    pos = json.loads((HERE / "diag-positions.json").read_text())
    out = open(sys.argv[1], "a")
    def write(**k):
        out.write(json.dumps(k) + "\n"); out.flush()
    names = list(VARIANTS)
    for ev in ("classical", "empyrean"):
        for r in range(6):
            for v in names[r % 3:] + names[:r % 3]:
                e = Engine(v, ev, 16)
                for warm in (0, 1):  # the second time through, the JVM has compiled the search
                    for i, fen in enumerate(pos["bench"], 1):
                        write(part="bench", ev=ev, round=r, variant=v, warm=warm, pos=i, **e.search(fen, "go depth 13"))
                write(part="memory", ev=ev, round=r, variant=v, **e.close())
        for part in ("nodes", "depth"):
            items = [x for x in pos[part] if x["ev"] == ev]
            for r in range(3):
                for v in names[r % 3:] + names[:r % 3]:
                    e = Engine(v, ev, 64)
                    for x in items:  # one untimed pass to warm the JVM, then two timed ones
                        e.search(x["fen"], x["go"])
                    for _ in range(2):
                        for x in items:
                            write(part=part, ev=ev, round=r, variant=v, pos=x["name"], **e.search(x["fen"], x["go"]))
                    e.close()


main()
