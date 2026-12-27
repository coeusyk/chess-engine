"""Stockfish on the positions where Vex reports a mate shorter than the one in the file, and on lost or missed mates."""
import pathlib

import chess
import chess.engine

rows = pathlib.Path("lab/mates.tsv").read_text().split("\n")
with chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish") as engine:
    engine.configure({"Threads": 4, "Hash": 512})
    print(engine.id["name"])
    for k in (181, 238, 240, 245, 932, 493, 516):
        fen, white_mate, _ = rows[k].split("\t")
        info = engine.analyse(chess.Board(fen), chess.engine.Limit(time=25))
        print(f"mates-{k} file {abs(int(white_mate))} stockfish {info['score'].relative} depth {info['depth']} {fen} pv",
              " ".join(m.uci() for m in info.get("pv", [])), flush=True)
