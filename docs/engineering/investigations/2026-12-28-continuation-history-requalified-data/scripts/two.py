"""The two positions of stop rule 3: every build at growing budgets, and an exhaustive answer on which moves mate."""
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import chess
import requal as q

POS = {"mates-801": ("r1b1kb1r/pppp1pp1/2n5/1B2p3/3NPPpq/8/PPPP2P1/RNBQ1RK1 b kq f3 0 1", "classical"),
       "src-29-L33": ("8/1B6/8/5p2/8/8/5Qrq/1K1R2bk w - - 0 1", "nnue")}


def mates_in(board, n):
    """The side to move has a forced mate within n moves. Legal moves only, no evaluation."""
    moves = sorted(board.legal_moves, key=lambda m: not board.gives_check(m))
    for m in moves:
        if n == 1 and not board.gives_check(m):
            break
        if forces(board, m, n):
            return True
    return False


def forces(board, m, n):
    board.push(m)
    try:
        if board.is_checkmate():
            return True
        if n == 1 or board.is_stalemate():
            return False
        for r in list(board.legal_moves):
            board.push(r)
            ok = mates_in(board, n - 1)
            board.pop()
            if not ok:
                return False
        return True
    finally:
        board.pop()


for name, (fen, ev) in POS.items():
    b = chess.Board(fen)
    print(name, "moves that force mate in 3:", [m.uci() for m in list(b.legal_moves) if forces(b, m, 3)], flush=True)
    for jar in ("base", "cand", "old"):
        for props in ((),) if jar != "cand" else ((), ("-Dvex.off=late_quiet_static",)):
            e = q.Engine(jar, ev, 64, props)
            for nodes in (1_000_000, 10_000_000, 40_000_000):
                lines = e.search(fen, f"go nodes {nodes} movetime 300000")
                last = [x for x in lines if x.startswith("info depth")][-1]
                print(" ", jar, *props, nodes, lines[-1], "|", last[:120], flush=True)
            e.close()
