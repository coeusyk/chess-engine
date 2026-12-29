"""Mate cost study. Node-limited or depth-bounded single-thread searches; only counts, moves, scores and lines.
   python3 matecost.py JOB.json OUT.jsonl
   JOB: {"mode": screen|after|named|parity, "arm": off|mdp|noq|stop|prune|base, "eval": classical|nnue, "i": 0, "n": 1}"""
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import time

import chess

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "step1", ROOT / "docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py")
step1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step1)

NET = str(ROOT / "networks/empyrean-1/empyrean-1.nnue")
MATE_MIN = 100_000 - 128
job = json.load(open(sys.argv[1]))
out = open(sys.argv[2], "w")
arm, ev = job["arm"], job["eval"]


def jvm_command():
    if arm.split("+")[0] in ("nt", "lq"):
        name, mdp = arm.partition("+")[::2]
        return ["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", "-Dlab.count=true",
                "-Dlab.mdp=" + ("true" if mdp else "false"), "-jar", f"lab-jars/{name}.jar"]
    jar = "lab-jars/base.jar" if arm == "base" else "lab-jars/cand.jar"
    props = {"off": ["-Dvex.off=mate_dist"], "mdp": ["-Dlab.arm=mdp"], "noq": ["-Dlab.arm=noq"], "checks": ["-Dlab.arm=checks"], "base": [],
             "stop": ["-Dvex.off=mate_dist", "-Dlab.arm=stop"], "prune": ["-Dvex.off=mate_dist", "-Dlab.arm=prune"]}[arm]
    if job["mode"] == "exact":
        # Every selective rule off, so the search is full width apart from the two distance rules under test.
        off = ["nmp", "rfp", "razoring", "futility", "lmp", "lmr", "see_prune", "singular", "q_delta", "q_see"]
        if arm == "off":
            off.append("mate_dist")
        props = ["-Dvex.off=" + ",".join(off)] + [p for p in props if p.startswith("-Dlab.arm")]
    return ["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", "-Dlab.count=true", *props, "-jar", jar]


p = subprocess.Popen(jvm_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                     text=True, bufsize=1)


def send(s):
    p.stdin.write(s + "\n")
    p.stdin.flush()


def until(prefix):
    lines = []
    for line in p.stdout:
        lines.append(line.rstrip())
        if line.startswith(prefix):
            return lines
    raise SystemExit("engine ended: " + str(lines[-5:]))


loaded = False


def setup(hash_mb):
    send(f"setoption name Hash value {hash_mb}")
    send("setoption name OwnBook value false")
    send("setoption name SyzygyOnline value false")
    if ev == "nnue":
        send("setoption name StrictNnue value true")
        send("setoption name EvalFile value " + NET)
        send("setoption name EvalType value NNUE")
    send("isready")
    boot = until("readyok")
    global loaded
    if ev == "nnue" and not loaded:
        # The id is printed when the network is loaded, which happens once per process.
        assert any("490f82163824" in x for x in boot), boot
        loaded = True


def parse(lines):
    """Completed depths (from the lab lines) and the last info line of each depth."""
    info, done = {}, []
    for line in lines:
        m = re.match(r"info depth (\d+) ", line)
        if m:
            info[int(m[1])] = line
        m = re.match(r"info string lab depth (\d+) entries (\d+) score (-?\d+) mw (\d+)", line)
        if m:
            done.append({"depth": int(m[1]), "entries": int(m[2]), "score": int(m[3]), "mw": int(m[4])})
    return info, done


def summary(fen, lines):
    info, done = parse(lines)
    rec = {"done": done, "best": next((x.split()[1] for x in lines if x.startswith("bestmove")), None)}
    if not done:
        return rec
    last = done[-1]
    line = info.get(last["depth"], "")
    m = re.search(r" score (cp|mate) (-?\d+)", line)
    pv = line.split(" pv ")[1].split() if " pv " in line else []
    rec.update(kind=m[1] if m else None, value=int(m[2]) if m else None, pv=pv, depth=last["depth"],
               entries=last["entries"], mw=last["mw"])
    first = next((k for k, d in enumerate(done) if abs(d["score"]) >= MATE_MIN), None)
    if first is not None:
        rec["mate_depth"] = done[first]["depth"]
        rec["mate_iter_entries"] = done[first]["entries"] - (done[first - 1]["entries"] if first else 0)
        rec["mate_entries_total"] = done[first]["entries"]
    if rec["kind"] == "mate":
        rec["check"] = verify(fen, rec["value"], pv)
    return rec


def verify(fen, value, pv):
    """'verified', 'truncated' (ends before the claimed mate) or 'wrong', for a mate of either side."""
    board, plies = chess.Board(fen), 2 * value - 1 if value > 0 else -2 * value
    for i, uci in enumerate(pv):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            return "illegal"
        board.push(move)
        if board.is_checkmate():
            return "verified" if i + 1 == plies else "mate_at_other_ply"
    return "truncated" if len(pv) < plies else "wrong"


def search(fen, go):
    send("ucinewgame")
    send("isready")
    until("readyok")
    send("position fen " + fen)
    send(go)
    return summary(fen, until("bestmove"))


def after(fen, go, extra, seconds):
    """Keep searching past the first mate (go mate N with N below the mate) for `extra` more completed depths."""
    send("ucinewgame")
    send("isready")
    until("readyok")
    send("position fen " + fen)
    send(go)
    lines, found, start, stopped = [], None, time.time(), False
    for line in p.stdout:
        lines.append(line.rstrip())
        if line.startswith("bestmove"):
            break
        m = re.match(r"info string lab depth (\d+) entries (\d+) score (-?\d+)", line)
        if m:
            if found is None and abs(int(m[3])) >= MATE_MIN:
                found = int(m[1])
            if not stopped and ((found is not None and int(m[1]) >= found + extra) or time.time() - start > seconds):
                send("stop")
                stopped = True
    return summary(fen, lines)


rows = step1.tactical_positions(ROOT / "lab/mates.tsv")
TWO_GO_MATE = [("gomate-1", "1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1"),
               ("gomate-2", "1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1"),
               ("ply109", "8/5p2/2b1k3/7p/3b3P/6K1/8/8 b - - 3 55")]


def emit(rec):
    out.write(json.dumps(rec) + "\n")
    out.flush()


if job["mode"] == "screen":
    setup(64)
    for row in rows[job["i"]::job["n"]]:
        emit(dict(id=row["id"], fen=row["fen"], mate=row["mate"], bm=row["bm"], **search(row["fen"], "go nodes 1000000")))
elif job["mode"] == "after":
    # Every 8th known mate of three or more, chosen by position in the file before any result existed.
    longer = [r for r in rows if r["mate"] and r["mate"] >= 3][3::8]
    setup(64)
    for row in longer[job["i"]::job["n"]]:
        emit(dict(id=row["id"], mate=row["mate"], **after(row["fen"], "go mate 1 nodes 30000000", 2, 90)))
elif job["mode"] == "named":
    for hash_mb in (16, 64):
        setup(hash_mb)
        for name, fen in TWO_GO_MATE:
            emit(dict(id=name, hash=hash_mb, **after(fen, "go mate 1 nodes 100000000", 3 if name != "ply109" else 2, 300)))
    setup(64)
    for row in rows:
        if row["id"].startswith(("mates-60-", "mates-438-", "mates-443-", "mates-704-", "mirror-4-", "mates-181-", "mates-238-", "mates-240-",
                                  "mates-245-", "mates-287-", "mates-347-", "mates-354-", "mates-932-")):
            for nodes in (1_000_000, 10_000_000):
                emit(dict(id=row["id"], mate=row["mate"], limit=nodes, **search(row["fen"], f"go nodes {nodes}")))
elif job["mode"] == "exact":
    setup(64)
    short = [r for r in rows if r["mate"] and r["mate"] <= 4]
    for row in short[job["i"]::job["n"]]:
        emit(dict(id=row["id"], mate=row["mate"], **search(row["fen"], f"go depth {2 * row['mate']} nodes 4000000")))
elif job["mode"] == "parity":
    setup(16)
    for name, depth in (("bench31", 13), ("middle40", 12)):
        for k, fen in enumerate(x for x in (ROOT / f"lab/{name}.fens").read_text().split("\n") if x.strip()):
            send("ucinewgame")
            send("isready")
            until("readyok")
            send("position fen " + fen)
            send(f"go depth {depth}")
            lines = until("bestmove")
            info, done = parse(lines)
            emit({"set": name, "k": k, "fen": fen, "done": done,
                  "lines": [re.sub(r" (time|nps|hashfull) \d+", "", x) for x in lines
                            if x.startswith(("info depth", "bestmove"))]})
send("quit")
p.wait(30)
