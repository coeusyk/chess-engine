"""Entries until the first mate, over the known mates of the screen.
   python3 study.py screen JAR EVAL(classical|PATH.nnue) I N CAP OUT.tsv LABEL [jvm args...]
   python3 study.py pinned JAR FIRST_SEED STEP CAP OUT.tsv LABEL [jvm args...]"""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ENTRIES = re.compile(r"info string entries (\d+) depth (\d+)")
PINNED = {"p1": "1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1",
          "p2": "1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1"}


def parse(line):
    d = re.search(r"info depth (\d+) ", line)
    sc = re.search(r" score (cp|mate) (-?\d+)", line)
    n = re.search(r" nodes (\d+)", line)
    if not (d and sc):
        return None
    return int(d[1]), sc[1], int(sc[2]), int(n[1]) if n else 0


class Engine:
    def __init__(self, jar, ev, jvm):
        self.p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx384m", "-Dlab.entries=true", *jvm,
                                   "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1)
        self.send("uci"); self.until("uciok")
        if ev != "classical":
            self.send("setoption name StrictNnue value true")
            self.send("setoption name EvalFile value " + ev)
            self.send("setoption name EvalType value NNUE")
        self.send("isready"); self.until("readyok")

    def send(self, s):
        self.p.stdin.write(s + "\n"); self.p.stdin.flush()

    def until(self, prefix, each=lambda l: None):
        for line in self.p.stdout:
            each(line.rstrip("\n"))
            if line.startswith(prefix):
                return
        raise SystemExit("engine ended")

    def close(self):
        self.send("quit"); self.p.wait(10)


def screen(jar, ev, i, n, cap, out, label, jvm):
    root = Path(__file__).resolve().parents[1]
    step1 = root / "docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py"
    spec = importlib.util.spec_from_file_location("step1", step1)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    everything = [r for r in m.tactical_positions(str(root / "lab/mates.tsv")) if r["mate"]]
    assert len(everything) == 1050, len(everything)
    e = Engine(jar, ev, jvm)
    name = "classical" if ev == "classical" else "nnue"
    with open(out, "w") as f:
        for k in range(int(i), len(everything), int(n)):
            row = everything[k]
            e.send("ucinewgame"); e.send("isready"); e.until("readyok")
            e.send("position fen " + row["fen"]); e.send(f"go nodes {cap}")
            ent, infos = {}, []

            def each(line):
                got = ENTRIES.match(line)
                if got:
                    ent[int(got[2])] = int(got[1])
                elif (p := parse(line)):
                    infos.append(p)

            e.until("bestmove", each)
            first = next((x for x in infos if x[1] == "mate" and x[2] > 0), None)
            last = infos[-1] if infos else (0, "none", 0, 0)
            f.write("\t".join(map(str, [label, name, k, row["id"], row["mate"],
                    first[0] if first else "", first[2] if first else "", ent.get(first[0], "") if first else "",
                    first[3] if first else "", last[0], last[1], last[2], ent.get(last[0], "")])) + "\n")
            f.flush()
    e.close()


def pinned(jar, first_seed, step, cap, out, label, jvm):
    with open(out, "w") as f:
        for seed in range(int(first_seed), 25, int(step)):
            for pid, fen in PINNED.items():
                e = Engine(jar, "classical", jvm + ([f"-Dlab.tie={seed}"] if seed else []))
                e.send("position fen " + fen)
                e.send(f"go mate 2 nodes {cap}")
                ent, st = {}, {"fd": None, "two": None, "stopped": False}

                def each(line):
                    got = ENTRIES.match(line)
                    if got:
                        ent[int(got[2])] = int(got[1])
                        return
                    p = parse(line)
                    if not p:
                        return
                    if st["fd"] is None and p[1] == "mate" and p[2] > 0:
                        st["fd"], st["fv"] = p[0], p[2]
                    if st["fd"] is not None and p[0] == st["fd"] + 2 and st["two"] is None:
                        st["two"] = ent.get(p[0])
                        e.send("stop")

                # without a second mate depth the node cap ends the search, then go mate waits for stop
                for line in e.p.stdout:
                    line = line.rstrip("\n")
                    each(line)
                    if line.startswith("bestmove"):
                        break
                    if ent and max(ent.values()) >= int(cap) and not st["stopped"]:
                        st["stopped"] = True
                        e.send("stop")
                e.close()
                fd = st["fd"]
                f.write("\t".join(map(str, [label, pid, seed, fd or "", st.get("fv", ""), ent.get(fd, "") if fd else "",
                                            st["two"] or "", max(ent.values()) if ent else ""])) + "\n")
                f.flush()
                print(label, pid, seed, "first", fd, ent.get(fd), "two", st["two"], flush=True)


if __name__ == "__main__":
    mode, a = sys.argv[1], sys.argv[2:]
    if mode == "screen":
        screen(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7:])
    else:
        pinned(a[0], a[1], a[2], a[3], a[4], a[5], a[6:])
