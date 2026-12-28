"""Stockfish on every position where an arm reports a mate shorter than the file says.
   python3 shorter.py OUTDIR"""
import glob
import json
import sys

import chess
import chess.engine

short = {}
for path in glob.glob(f"{sys.argv[1]}/screen.*.jsonl") + glob.glob(f"{sys.argv[1]}/heldout.*.jsonl"):
    for line in open(path):
        r = json.loads(line)
        if r["mate"] and 0 < r.get("value", 0) < r["mate"]:
            short.setdefault((r["id"], r["fen"], r["mate"]), []).append([r["arm"], r["ev"], r["value"]])

with open(f"{sys.argv[1]}/shorter.jsonl", "w") as out:
    if short:
        with chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish") as engine:
            engine.configure({"Threads": 4, "Hash": 512})
            for (name, fen, mate), arms in short.items():
                score = engine.analyse(chess.Board(fen), chess.engine.Limit(time=20))["score"].relative
                rec = {"id": name, "file": mate, "stockfish": engine.id["name"], "score": str(score), "arms": arms}
                print(rec, flush=True)
                out.write(json.dumps(rec) + "\n")
