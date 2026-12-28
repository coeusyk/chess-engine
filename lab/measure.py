"""One job: one arm, one evaluator, one slice of one set. Single thread; only moves, scores, lines and counts.
   python3 measure.py JOB.json OUT.jsonl
   arm: base, off, on (plain jars) or base-i, node-i, both-i (jars that print the counts)."""
import hashlib
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import time
import zipfile

import chess

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/engineering/investigations"
spec = importlib.util.spec_from_file_location("step1", DATA / "2026-12-18-empyrean-1-qualification-data/step1.py")
step1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step1)

NET = str(ROOT / "networks/empyrean-1/empyrean-1.nnue")
MATE_MIN = 100_000 - 128
job = json.load(open(sys.argv[1]))
out = open(sys.argv[2], "w")
mode, arm, ev, k, n = job["mode"], job["arm"], job["eval"], job["k"], job["n"]

jar = {"off": "both", "on": "both"}.get(arm, arm)
props = ["-Dvex.off=mate_distance"] if arm == "off" else []
p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx1g", *props, "-jar", f"lab-jars/{jar}.jar"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)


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
    if ev == "nnue":
        assert any("490f82163824" in x for x in boot), boot


def position(fen):
    send("ucinewgame")
    send("isready")
    until("readyok")
    send("position fen " + fen)


def counts(lines):
    found = []
    for line in lines:
        m = re.match(r"info string lab depth (\d+) entries (\d+) score (-?\d+) mw (\d+) cw (\d+) mc (\d+)", line)
        if m:
            found.append(dict(zip(("depth", "entries", "score", "mw", "cw", "mc"), map(int, m.groups()))))
    return found


def verify(fen, value, pv):
    """'verified', 'truncated' (ends before the claimed mate), 'illegal' or another wrong line, for either side."""
    board, plies = chess.Board(fen), 2 * value - 1 if value > 0 else -2 * value
    for i, uci in enumerate(pv):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            return "illegal"
        board.push(move)
        if board.is_checkmate():
            return "verified" if i + 1 == plies else "mate_at_other_ply"
    return "truncated" if len(pv) < plies else "wrong"


def summary(fen, lines):
    rec = {"best": next((x.split()[1] for x in lines if x.startswith("bestmove")), None)}
    info = [x for x in lines if x.startswith("info depth")]
    done = counts(lines)
    if done:
        last = done[-1]
        rec.update(depth=last["depth"], entries=last["entries"], mw=last["mw"], cw=last["cw"], mc=last["mc"])
        first = next((i for i, d in enumerate(done) if abs(d["score"]) >= MATE_MIN), None)
        if first is not None:
            rec["mate_depth"] = done[first]["depth"]
            rec["mate_iter"] = done[first]["entries"] - (done[first - 1]["entries"] if first else 0)
        line = next((x for x in reversed(info) if x.startswith(f"info depth {last['depth']} ")), "")
        m = re.search(r" score (cp|mate) (-?\d+)", line)
        if m and m[1] == "mate":
            pv = line.split(" pv ")[1].split() if " pv " in line else []
            rec.update(value=int(m[2]), check=verify(fen, int(m[2]), pv), pv0=pv[0] if pv else None)
    return rec


def after(fen, go, extra, seconds):
    """Keeps searching past the first mate (go mate 1 on a longer mate) for `extra` more completed depths."""
    position(fen)
    send(go)
    lines, found, start, stopped = [], None, time.time(), False
    for line in p.stdout:
        lines.append(line.rstrip())
        if line.startswith("bestmove"):
            break
        d = counts([line])
        if d:
            if found is None and abs(d[0]["score"]) >= MATE_MIN:
                found = d[0]["depth"]
            if not stopped and ((found and d[0]["depth"] >= found + extra) or time.time() - start > seconds):
                send("stop")
                stopped = True
    done = [d for d in counts(lines) if found and d["depth"] >= found][:extra + 1]
    info = {int(x.split()[2]): x for x in lines if x.startswith("info depth")}
    mates = []
    for d in done:
        m = re.search(r" score mate (-?\d+)", info.get(d["depth"], ""))
        mates.append(int(m[1]) if m else None)
    return {"found": found, "entries": [d["entries"] for d in done], "mates": mates}


def emit(rec):
    out.write(json.dumps(dict(set=mode, arm=arm, ev=ev, **rec), separators=(",", ":")) + "\n")
    out.flush()


def tactical():
    return step1.tactical_positions(ROOT / "lab/mates.tsv")


if mode == "parity":
    setup(16)
    positions = [(f"{name}-{i}", fen, depth) for name, depth in (("bench31", 13), ("middle40", 12))
                 for i, fen in enumerate(x for x in (ROOT / f"lab/{name}.fens").read_text().split("\n") if x.strip())]
    for name, fen, depth in positions[k::n]:
        position(fen)
        send(f"go depth {depth}")
        lines = until("bestmove")
        kept = [re.sub(r" (time|nps|hashfull) \d+", "", x) for x in lines if x.startswith(("info depth", "bestmove"))]
        done = counts(lines)
        emit(dict(id=name, h=hashlib.sha256("\n".join(kept).encode()).hexdigest()[:16], lines=len(kept),
                  mate_in_lines=any(" score mate " in x for x in kept),
                  **({f: done[-1][f] for f in ("entries", "mw", "cw", "mc")} if done else {})))
elif mode in ("screen", "heldout"):
    if mode == "screen":
        rows = tactical()
    else:
        z = zipfile.ZipFile(DATA / "2026-12-19-empyrean-1-razoring-ablation-data/results.zip")
        rows = [json.loads(x) for x in z.read("rows-disjoint.jsonl").decode().splitlines() if x.strip()]
        used = {x.split("\t")[0] for x in (ROOT / "lab/mates.tsv").read_text().split("\n") if x}
        assert len(rows) == 500 and not [r for r in rows if r["fen"] in used]
    setup(64)
    for row in rows[k::n]:
        position(row["fen"])
        send("go nodes 1000000")
        emit(dict(id=row["id"], mate=row["mate"], fen=row["fen"], **summary(row["fen"], until("bestmove"))))
elif mode == "after":
    # Every 8th known mate of three or more, chosen by position in the file.
    longer = [r for r in tactical() if r["mate"] and r["mate"] >= 3][3::8]
    setup(64)
    for row in longer[k::n]:
        emit(dict(id=row["id"], mate=row["mate"], **after(row["fen"], "go mate 1 nodes 30000000", 2, 90)))
elif mode == "named":
    setup(64)
    for name, fen, extra in (("gomate-1", "1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1", 3),
                             ("gomate-2", "1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1", 3),
                             ("ply109", "8/5p2/2b1k3/7p/3b3P/6K1/8/8 b - - 3 55", 2)):
        emit(dict(id=name, **after(fen, "go mate 1 nodes 100000000", extra, 300)))
send("quit")
p.wait(30)
