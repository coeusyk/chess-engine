"""Round 2: fresh move orders on held-out positions.
   python3 held.py set JAR LABEL SEED EVAL I N CAP OUT.tsv [jvm args]     positions of held.tsv
   python3 held.py two JAR LABEL SEED PID CAP OUT.tsv [jvm args]             a go mate position, two depths past the mate
   python3 held.py ply JAR LABEL SEED CAP OUT.tsv [jvm args]              ply 109 of the mate repetition test
Rows: label seed evaluator position entries_to_the_mate depth value."""
import importlib.util
import re
import sys
from pathlib import Path

import study

ROOT = Path(__file__).resolve().parents[1]
NET = str(ROOT / "networks/empyrean-1/empyrean-1.nnue")


def solve(e, fen, cap, longest):
    """(entries, depth, value) of the first mate for the side to move in at most `longest`, else blanks."""
    e.send("ucinewgame"); e.send("isready"); e.until("readyok")
    e.send("position fen " + fen); e.send(f"go nodes {cap}")
    ent, hit = {}, []

    def each(line):
        got = study.ENTRIES.match(line)
        if got:
            ent[int(got[2])] = int(got[1])
            return
        p = study.parse(line)
        if p and p[1] == "mate" and 0 < p[2] <= longest and not hit:
            hit.append(p)

    e.until("bestmove", each)
    return (ent.get(hit[0][0], ""), hit[0][0], hit[0][2]) if hit else ("", "", "")


def engine(jar, ev, seed, jvm):
    return study.Engine(jar, "classical" if ev == "classical" else NET, jvm + [f"-Dlab.tie={seed}"])


mode, jar, label, seed, rest = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
if mode == "set":
    ev, i, n, cap, out, jvm = *rest[:5], rest[5:]
    spec = importlib.util.spec_from_file_location(
        "step1", ROOT / "docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/step1.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    known = [r for r in m.tactical_positions(str(ROOT / "lab/mates.tsv")) if r["mate"]]
    rows = [l.split("\t") for l in (ROOT / "lab/held.tsv").read_text().split("\n") if l.startswith(ev + "\t")]
    e = engine(jar, ev, seed, jvm)
    with open(out, "w") as f:
        for row in rows[int(i)::int(n)]:
            k = int(row[1])
            f.write("\t".join(map(str, [label, seed, ev, k, *solve(e, known[k]["fen"], cap, 10_000)])) + "\n")
    e.close()
elif mode == "two":
    pid, cap, out, jvm = rest[0], rest[1], rest[2], rest[3:]
    e = study.Engine(jar, "classical", jvm + [f"-Dlab.tie={seed}"])
    e.send("position fen " + study.PINNED[pid]); e.send(f"go mate 2 nodes {cap}")
    ent, st = {}, {}
    for line in e.p.stdout:
        got = study.ENTRIES.match(line)
        if got:
            ent[int(got[2])] = int(got[1])
            if int(got[1]) >= int(cap):
                e.send("stop")
            continue
        p = study.parse(line)
        if p and p[1] == "mate" and p[2] > 0:
            st.setdefault("fd", p[0])
        if p and "two" not in st and p[0] == st.get("fd", -9) + 2:
            st["two"] = ent.get(p[0], "")
            e.send("stop")
        if line.startswith("bestmove"):
            break
    e.close()
    with open(out, "w") as f:
        f.write("\t".join(map(str, [label, seed, "classical", pid, st.get("two", ""), st.get("fd", ""), ""])) + "\n")
else:
    import chess
    cap, out, jvm = rest[0], rest[1], rest[2:]
    java = (ROOT / "engine-core/src/test/java/coeusyk/game/chess/core/search/MateTtRepetitionRegressionTest.java").read_text()
    block = java.split("GAME_2500_BLACK_MOVES = List.of(", 1)[1].split(");", 1)[0]
    board = chess.Board()
    for uci in re.findall(r'"([a-h][1-8][a-h][1-8][qrbn]?)"', block)[:109]:
        board.push_uci(uci)
    e = engine(jar, "classical", seed, jvm)
    e.send("setoption name Contempt value 50"); e.send("isready"); e.until("readyok")
    with open(out, "w") as f:
        f.write("\t".join(map(str, [label, seed, "classical", "ply109", *solve(e, board.fen(), cap, 6)])) + "\n")
    print(board.fen())
    e.close()
