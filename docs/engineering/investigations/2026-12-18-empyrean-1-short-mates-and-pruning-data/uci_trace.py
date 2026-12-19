"""UCI searches of the four short mates with every info line kept, under named settings.

    python -I uci_trace.py JAR NETWORK|classical OUT.jsonl SETTING [SETTING ...]

A SETTING is NAME:HASH_MB:PRE:GO, for example registered:64:none:go nodes 10000000 movetime 120000. PRE is "none" or
"eval" (the tactics run sent an eval command for the static score before each search). Each position gets ucinewgame,
its position command, PRE and the go command, in one engine process per setting, as the step 1 harness did.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-18-empyrean-1-qualification-data"))
from step1 import Engine  # noqa: E402  (the qualification harness, unchanged)

POSITIONS = {
    "mates-438-row551320": "k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1",
    "mates-443-row56660": "7Q/P3k3/7p/6p1/2P5/4B3/1P3PPP/2K5 w - - 0 1",
    "mates-60-row1144629": "8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1",
    "mates-704-row374842": "3k4/R7/7p/2B3p1/1P6/1B2K3/P1P3PP/8 w - - 0 1",
}
FIELD = re.compile(r" (depth|seldepth|nodes|nps|time) (\d+)")
SCORE = re.compile(r" score (cp|mate) (-?\d+)")


def run(jar, network, setting, out):
    name, hash_mb, pre, go = setting.split(":", 3)
    nnue = network != "classical"
    engine = Engine(jar, network if nnue else None)
    engine.send(f"setoption name Hash value {hash_mb}")
    engine.send("isready")
    engine.wait(lambda l: l == "readyok", 60)
    try:
        for pid, fen in POSITIONS.items():
            engine.send("ucinewgame")
            if pre == "eval":
                engine.static(fen, nnue)
            engine.send(f"position fen {fen}")
            engine.send(go)
            seen = engine.wait(lambda l: l.startswith("bestmove"), 400)
            infos = []
            for line in seen:
                if not line.startswith("info") or " pv " not in line:
                    continue
                rec = {k: int(v) for k, v in FIELD.findall(line)}
                s = SCORE.search(line)
                rec["score"] = f"{s.group(1)} {s.group(2)}" if s else None
                rec["pv"] = line.split(" pv ", 1)[1].split()[:8]
                infos.append(rec)
            out.write(json.dumps({"id": pid, "setting": name, "hash": int(hash_mb), "pre": pre, "go": go,
                                  "eval": "nnue" if nnue else "classical",
                                  "bestmove": seen[-1].split()[1], "iterations": infos}) + "\n")
            out.flush()
    finally:
        engine.close()


if __name__ == "__main__":
    jar, network, path = sys.argv[1:4]
    with open(path, "a", encoding="utf-8") as f:
        for s in sys.argv[4:]:
            run(jar, network, s, f)
