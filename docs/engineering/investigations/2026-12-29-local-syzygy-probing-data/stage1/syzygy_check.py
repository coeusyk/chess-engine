"""One run of the packaged engine over local Syzygy tables, the same on Linux and on Windows.

  python -I syzygy_check.py JAR TABLES POSITIONS OUT_DIR [NETWORK]

POSITIONS is a JSON list of {"start": FEN, "moves": [...], "keep": [moves that keep the exact result]}. Writes OUT_DIR/answers.txt, which holds no
time and no path and has to be equal on every system, and prints the timings and the checks. Exit 1 when a check fails.
"""
import json
import os
import pathlib
import shutil
import statistics as st
import subprocess
import sys
import time

jar, tables, positions, out = sys.argv[1], sys.argv[2], json.load(open(sys.argv[3], encoding="utf-8")), pathlib.Path(sys.argv[4])
network = sys.argv[5] if len(sys.argv) > 5 else None
out.mkdir(parents=True, exist_ok=True)
java = os.environ.get("JAVA", "java")
failed = []


def check(ok, text):
    print(("ok    " if ok else "WRONG ") + text)
    if not ok:
        failed.append(text)


class Engine:
    def __init__(self, options=()):
        t = time.monotonic()
        self.p = subprocess.Popen([java, "--add-modules", "jdk.incubator.vector", "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.ask("uci", "uciok")
        self.start_ms = 1000 * (time.monotonic() - t)
        for name, value in (("Hash", "16"), ("OwnBook", "false"), *options):
            self.say(f"setoption name {name} value {value}")
        self.lines = self.ask("isready", "readyok")

    def say(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def ask(self, line, end):
        self.say(line)
        got = []
        while True:
            text = self.p.stdout.readline()
            if not text:
                raise RuntimeError(f"the engine ended after '{line}'")
            got.append(text.strip())
            if text.startswith(end):
                return got

    def option(self, name, value):
        t = time.monotonic()
        self.say(f"setoption name {name} value {value}")
        lines = self.ask("isready", "readyok")
        return [x for x in lines if x.startswith("info string")], 1000 * (time.monotonic() - t)

    def search(self, start, moves=(), go="go depth 6", fresh=True):
        if fresh:
            self.say("ucinewgame")
        self.say(f"position {'startpos' if start == 'startpos' else 'fen ' + start}" + (" moves " + " ".join(moves) if moves else ""))
        t = time.monotonic()
        lines = self.ask(go, "bestmove")
        ms = 1000 * (time.monotonic() - t)
        info = [x for x in lines if " score " in x]
        return lines[-1].split()[1], (info[-1] if info else ""), ms

    def memory_mib(self):
        """(resident or working set, private) MiB of the engine process."""
        if os.name == "nt":
            text = subprocess.run(["powershell", "-NoProfile", "-Command", f"$p = Get-Process -Id {self.p.pid}; \"$($p.WorkingSet64) $($p.PrivateMemorySize64)\""],
                                  capture_output=True, text=True).stdout.split()
            return tuple(round(int(x) / 2 ** 20) for x in text)
        status = dict(x.split(":", 1) for x in open(f"/proc/{self.p.pid}/status"))
        return round(int(status["VmRSS"].split()[0]) / 1024), round(int(status["RssAnon"].split()[0]) / 1024)

    def quit(self):
        self.say("quit")
        try:
            return self.p.wait(10) == 0
        except subprocess.TimeoutExpired:
            self.p.kill()
            return False


def words(info):
    """An info line without what depends on the clock."""
    f = info.split()
    pick = {k: f[f.index(k) + 1] for k in ("depth", "nodes") if k in f}
    return f"depth {pick.get('depth')} nodes {pick.get('nodes')} score {' '.join(f[f.index('score') + 1:f.index('score') + 3]) if 'score' in f else None}"


evaluators = [("Classical", ())] + ([("Empyrean I", (("EvalFile", network), ("EvalType", "NNUE")))] if network else [])
answers = []

# 1. The moves the tables leave keep the exact result, by the census of endgame errors, which used other programs.
for name, options in evaluators:
    plain, ruled = Engine(options), Engine((*options, ("SyzygyPath", tables)))
    for engine, label in ((plain, "without tables"), (ruled, "with tables")):
        kept, times = 0, []
        for i, p in enumerate(positions):
            move, info, ms = engine.search(p["start"], p["moves"])
            kept += move in p["keep"]
            times.append(ms)
            answers.append(f"{name} {label} {i} {move} {words(info)}")
        print(f"      {name}, {label}: {kept} of {len(positions)} answers keep the result, median {st.median(times):.1f} ms at depth 6")
        if engine is ruled:
            check(kept == len(positions), f"{name}: every answer with tables keeps the exact result")
    # 2. Outside the tables nothing changes.
    same = True
    for fen in ("startpos", "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3", "8/5pk1/6p1/2R4p/r6P/5PK1/6P1/8 w - - 4 40",
                "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"):
        a, b = plain.search(fen, go="go depth 10"), ruled.search(fen, go="go depth 10")
        same &= (a[0], words(a[1])) == (b[0], words(b[1]))
        answers.append(f"{name} outside {a[0]} {words(a[1])}")
    check(same, f"{name}: roots with more pieces or castling rights search the same nodes with and without the option")
    print(f"      memory in MiB (resident, private): without tables {plain.memory_mib()}, with tables {ruled.memory_mib()}")
    # 3. searchmoves, a mate search and the clock.
    move, info, _ = ruled.search("8/8/8/4k3/8/8/8/R3K3 w - - 0 1", go="go depth 5 searchmoves a1a5")
    check(move == "a1a5", f"{name}: searchmoves with a losing move alone is obeyed ({move})")
    move, info, _ = ruled.search("7k/8/5K2/8/8/8/8/R7 w - - 0 1", go="go mate 2")
    check("mate" in info, f"{name}: go mate 2 finds the mate with tables open ({move}, {words(info)})")
    move, info, ms = ruled.search("8/8/8/4k3/8/8/8/R3K3 w - - 0 1", go="go movetime 100")
    check(ms < 400, f"{name}: go movetime 100 answers after {ms:.0f} ms")
    # A position that has occurred twice: with the tables the third occurrence is not chosen in a won ending.
    shuffle = ["a1a2", "e5e4", "a2a1", "e4e5"] * 2
    move, info, _ = ruled.search("8/8/8/4k3/8/8/8/R3K3 w - - 0 1", shuffle, go="go depth 6")
    check(move != "a1a2", f"{name}: a won ending does not repeat a third time ({move})")
    move, info, _ = ruled.search("8/8/8/4k3/8/8/8/R3K3 w - - 99 80", go="go depth 6")
    answers.append(f"{name} clock99 {move} {words(info)}")
    check(plain.quit() and ruled.quit(), f"{name}: both engines quit")

# 4. Paths. Each folder is made here, so nothing of the tables given is touched.
box = out / "folder with spaces"
shutil.rmtree(box, ignore_errors=True)
(box / "wdl").mkdir(parents=True)
(box / "dtz").mkdir()
for f in pathlib.Path(tables).iterdir():
    if f.stem in ("KRvK", "KQvK", "KPvK"):
        shutil.copy(f, box / ("wdl" if f.suffix == ".rtbw" else "dtz"))
e = Engine()
sep = os.pathsep
won = "8/8/8/4k3/8/8/8/R3K3 w - - 0 1"
line, _ = e.option("SyzygyPath", f"{box / 'wdl'}{sep}{box / 'dtz'}")
check(any("3" in x for x in line), f"two folders joined by '{sep}', with spaces: {[x.replace(str(out), '...') for x in line]}")
check(e.search(won)[0] != "0000", "it searches with them")
for value, label in ((str(out / "none"), "a folder that does not exist"), (str(out), "a folder without tables"), ("<empty>", "<empty>")):
    line, _ = e.option("SyzygyPath", value)
    check(e.search(won)[0] != "0000", f"{label}: {[x.replace(str(out), '...') for x in line]}")
# Damaged files: cut short, foreign, empty.
bad = out / "damaged"
shutil.rmtree(bad, ignore_errors=True)
bad.mkdir()
data = (box / "wdl" / "KRvK.rtbw").read_bytes()
(bad / "KRvK.rtbw").write_bytes(data[:len(data) - 64])
(bad / "KPvK.rtbw").write_bytes(bytes(208))
(bad / "KQvK.rtbw").write_bytes(b"")
line, _ = e.option("SyzygyPath", str(bad))
check(e.search(won)[0] != "0000" and e.search("4k3/8/8/8/8/4K3/4P3/8 w - - 0 1")[0] != "0000", f"damaged files: {[x.replace(str(out), '...') for x in line]}")
# Files removed or replaced while the engine has them open.
line, _ = e.option("SyzygyPath", str(box / "wdl") + sep + str(box / "dtz"))
e.search(won)
try:
    shutil.rmtree(box)
    print("      an open table folder can be deleted here")
except OSError as error:
    print(f"      an open table folder cannot be deleted here: {type(error).__name__}")
check(e.search(won)[0] != "0000", "the engine still answers after that")
line, _ = e.option("SyzygyPath", "<empty>")
check(e.search(won)[0] != "0000" and e.quit(), "it closes the tables, answers and quits")

# 5. Time to start and to open the folder, alternating.
starts, opens = {"no option": [], "with tables": []}, []
for _ in range(10):
    for label in starts:
        e = Engine()
        starts[label].append(e.start_ms)
        if label == "with tables":
            opens.append(e.option("SyzygyPath", tables)[1])
        e.quit()
print(f"      start to uciok: median {st.median(starts['no option'] + starts['with tables']):.0f} ms over 20 starts; setoption SyzygyPath to readyok: "
      f"median {st.median(opens):.1f} ms, most {max(opens):.1f} ({len(list(pathlib.Path(tables).iterdir()))} files)")

(out / "answers.txt").write_text("\n".join(answers) + "\n", encoding="utf-8", newline="\n")
print(f"{len(failed)} checks failed")
sys.exit(1 if failed else 0)
