"""refute.py TSV STOCKFISH DEPTH_OUT: grades the cuts whose finished depth goes back to develop's move.
Each of the two moves is searched alone with 1,500,000 nodes, one thread, Hash 64, a cleared table, as in second-check/grade_sf.py."""
import sys

import chess
import chess.engine

rows = {}
for l in open(sys.argv[1]):
    tag, ev, fen, depth = l.rstrip("\n").split("\t")
    rows[tag, depth] = fen
back = []
for l in open(sys.argv[3]):
    f = l.split()
    tag, depth, move, score = f[0], f[2], f[3], f[4]
    if move == tag.split(":")[3]:
        back.append((tag, depth, score))
print(f"{len(rows)} cuts, {len(back)} go back to develop's move at the end of the depth")
with chess.engine.SimpleEngine.popen_uci(sys.argv[2]) as sf:
    print("judge", sf.id["name"])
    sf.configure({"Threads": 1, "Hash": 64})
    out = []
    for tag, depth, score in back:
        board, grade = chess.Board(rows[tag, depth]), []
        for move in tag.split(":")[2:4]:
            info = sf.analyse(board, chess.engine.Limit(nodes=1_500_000), root_moves=[chess.Move.from_uci(move)], game=object(),
                              info=chess.engine.INFO_ALL)
            pov = info["score"].pov(board.turn)
            wdl = info["wdl"].pov(board.turn) if "wdl" in info else pov.wdl()
            grade.append((str(pov), wdl.expectation()))
        out.append((grade[1][1] - grade[0][1], tag, depth, score, grade, rows[tag, depth]))
for diff, tag, depth, score, grade, fen in sorted(out, reverse=True):
    print(f"{diff:+.3f} {tag} depth {depth} finished {score} fail high {grade[0][0]} ({grade[0][1]:.3f}) develop {grade[1][0]} ({grade[1][1]:.3f}) | {fen}")
