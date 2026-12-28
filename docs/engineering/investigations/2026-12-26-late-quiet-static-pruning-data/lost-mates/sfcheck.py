# Stockfish's view of the moves both builds play in the four positions at 10,000,000 calls, from the stored recheck rows.
import chess, chess.engine, glob, json
rows = [json.loads(l) for f in sorted(glob.glob("../vex-nnue-work/integration-20261226/588/recheck-lost-*.jsonl")) for l in open(f)]
with chess.engine.SimpleEngine.popen_uci("stockfish") as sf:
    print(sf.id["name"])
    for r in rows:
        if not any(k in r["id"] for k in ("mates-493", "mates-516", "mates-750", "mates-950")): continue
        b = chess.Board(r["fen"]); me = b.turn; b.push_uci(r["bestmove"])
        i = sf.analyse(b, chess.engine.Limit(depth=30, time=20))
        print(r["id"].split("-row")[0], r["eval"], r["build"], r["bestmove"], "->", i["score"].pov(me), "depth", i["depth"], flush=True)
